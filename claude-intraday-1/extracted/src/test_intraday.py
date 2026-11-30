"""장중 반복 판정 합성 시험 (실데이터 미사용)"""
import numpy as np, v30
from v30 import P
from intraday import run

def ok(n, c):
    assert c, n; print("PASS", n)

def day(k, closes, hm=None, bear=(), bull=(), vol=None, i=None, last=None):
    d = v30.Day(); n = len(closes); d.date = f"203001{k+1:02d}"; d.halt = False
    c = np.array(closes, float); d.c = c; d.o = c.copy(); d.h = c + 5; d.l = c - 5
    d.v = np.full(n, 1e9) if vol is None else np.array(vol, float)
    d.hm = np.array(hm if hm is not None else [900 + x for x in range(n)])
    d.bear = np.isin(np.arange(n), bear); d.bull = np.isin(np.arange(n), bull)
    d.i = n - 3 if i is None else i; d.last = n - 2 if last is None else last
    d.am = []; d.amv = []; d.sma = None; d.c1535 = None
    return d

P0 = P(seed=1_000_000, mode="compound", vacuum=False, core_pct=19.0, sweep="off", buy_limit="open", sell_limit="open")
go = lambda days, mode, **k: run(days, P0, True, {}, mode, **k)
sides = lambda s: [(f["side"], f["signal_hm"], f["fill_hm"]) for f in s.fills]

# 하루 안에서 최초매수 -> 눌림 -> 매도 -> 재매수
px = [10000, 10000, 9890, 9890, 10000, 10000, 10000, 10000]
_, _, s = go([day(0, px)], "intra")
ok("같은 날 여러 번 체결", [x[0] for x in sides(s)][:3] == ["B", "B", "S"])
ok("확정봉 다음 봉 시가 체결", all(f["fill_hm"] == f["signal_hm"] + 1 for f in s.fills))
ok("봉당 매수·매도 중 하나만", len({(f["fill_hm"], f["side"]) for f in s.fills}) == len({f["fill_hm"] for f in s.fills}))
_, _, t = go([day(0, px)], "t1h")
ok("t1h 는 하루 최대 한 번", len({f["fill_hm"] for f in t.fills}) <= 1)
# HA 음봉이면 건너뛰고 다음 봉에서 다시 판정
_, _, s = go([day(0, [10000]*6, bear=(0, 1))], "intra")
ok("HA 음봉 대기 후 첫 정상 봉", sides(s)[0] == ("B", 902, 903))
# 강한 양봉이면 매도 유예, 조건 사라지면 미실행
_, _, s = go([day(0, [10000, 10000, 10200, 10000, 10000, 10000], bull=(2,))], "intra")
ok("강양봉 매도 유예 + 가격 이탈 시 매도 없음", [x[0] for x in sides(s)] == ["B"])
# 지정가 밖 시가는 버리고 다음 봉에서 새로 판정 (이월 없음)
d = day(0, [10000]*6); d.o = d.o.copy(); d.o[1] = 10100
_, _, s = go([d], "intra")
ok("미체결은 이월 없이 다음 봉 재판정", sides(s)[0] == ("B", 901, 902) and s.lim["buy_unfilled"] == 1)
# 마지막 판정 봉 뒤에는 주문 없음, 다음 날 새로
_, _, s = go([day(0, [10000]*6, bear=(0,1,2,3,4)), day(1, [10000]*6)], "intra")
ok("장 마감 뒤 대기 이월 없음", s.fills[0]["date"] == "20300102" and s.fills[0]["signal_hm"] == 900)
# 10분 게이트: 눌림 매수는 10분 버킷당 1회 판정
px = [10000]*3 + [9880]*20
_, _, a = go([day(0, px)], "intra"); _, _, g = go([day(0, px)], "gate10")
ok("게이트: 눌림은 다음 10분 버킷", [f["signal_hm"] for f in a.fills][:2] == [900, 903] and [f["signal_hm"] for f in g.fills][:2] == [900, 910])
# 거래량 0 체결 제외
_, _, s = go([day(0, [10000]*6, vol=[1, 0, 100, 100, 100, 100])], "intra", fill="nozero")
ok("거래량 0 봉 미체결 -> 상태 불변 -> 다음 봉", sides(s)[0] == ("B", 901, 902) and len(s.blocked) == 1 and s.st["buys"] == 1)
m, _, s = go([day(0, [10000]*6, vol=[100]*6)], "intra", fill="le_10pct")
ok("10% 제한 초과는 전량 미체결, 현금 불변", s.st["buys"] == 0 and m["final"] == 1_000_000)
# 현금 부족 진단
px = [10000]
for _ in range(9): px.append(int(px[-1] * 0.90))
px = [x for p_ in px for x in (p_, p_)]
big = P(seed=1_000_000, mode="compound", vacuum=False, core_pct=28.0, sweep="off", buy_limit="open", sell_limit="open")
m, _, s = run([day(0, px)], big, True, {}, "intra")
ok("현금 부족 신호 기록, 현금 음수 없음", len(s.short) == s.st["dep_cash"] > 0 and m["neg_cash"] == 0 and {x["why"] for x in s.short} == {"cash"})
# 분봉 MDD: 장중에 사고판 낙폭이 반영
m, c, s = go([day(0, [10000, 10000, 9000, 10200, 10200, 10200])], "intra")
ok("분봉 MDD >= 일별 MDD", m["mdd_minute"] >= m["mdd"] - 1e-12 and m["mdd_minute"] > 0)
print("ALL PASS")
