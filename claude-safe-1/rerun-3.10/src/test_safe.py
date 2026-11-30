"""KOFR 안전자산 합성 시험 (실데이터 미사용)"""
import numpy as np, v30
from v30 import P
import intraday
from safe import KSim

def ok(n, c):
    assert c, n; print("PASS", n)

def day(k, closes, kcl=None, kvol=None):
    def mk(c, v):
        d = v30.Day(); n = len(c); d.date = f"203001{k+1:02d}"; d.halt = False
        c = np.array(c, float); d.c = c; d.o = c.copy(); d.h = c + 5; d.l = c - 5; d.v = np.array(v, float)
        d.hm = np.array([900 + x for x in range(n)]); d.bear = np.zeros(n, bool); d.bull = np.zeros(n, bool)
        d.i = n - 3; d.last = n - 2; d.am = []; d.amv = []; d.sma = None; d.c1535 = None
        return d
    n = len(closes)
    return mk(closes, [1e9] * n), mk(kcl or [100000] * n, kvol or [1e9] * n)

P0 = P(seed=1_000_000, mode="compound", vacuum=False, core_pct=19.0, sweep="off", buy_limit="open", sell_limit="open")
def go(pairs, kdivs=None, **kw):
    days = [a for a, _ in pairs]; kd = {a.date: b for a, b in pairs}
    s = KSim(P0, True, kd, kdivs or {}, **kw); curve, _ = s.run(days)
    return s, curve
def base(pairs):
    s = intraday.ISim(P0, True, "gate10", divs={}); curve, _ = s.run([a for a, _ in pairs]); return s, curve

flatpx = [10000] * 6
s, c = go([day(0, flatpx)])
ok("시작: 30만원 -> KOFR 2주 + 잔여 현금", s.kq == 2 and abs(s.safe - (300000 - 200000 * 1.0007)) < 1e-6)
ok("시작 매수 비용 140원만큼 평가액 감소 (첫 475050 매수 수수료 포함)", abs(c[-1][1] - (1_000_000 - 140 - sum(f["qty"] * f["price"] * 0.0007 for f in s.fills))) < 1e-6)

# 계단식 하락 (10분 게이트 때문에 날짜를 나눔): 코어+예비 소진 뒤 KOFR 매도
px = [10000]
for _ in range(7): px.append(int(px[-1] * 0.90))
down = [day(i, [p] * 6) for i, p in enumerate(px)]
s, c = go(down)
sells = [t for t in s.ktr if t["side"] == "S"]
ok("코어·예비 부족 시에만 KOFR 매도", len(sells) >= 1 and all(t["reason"] == "fund" for t in sells))
first = next(k for k in s.kdaily if k["kq"] < 2)
ok("KOFR 매도 전에 예비현금 먼저 소진", first["res"] <= 1e-6)
ok("정수주 매도, 음수 현금 없음", all(t["qty"] == int(t["qty"]) for t in sells) and min(min(k["safe_cash"], k["core"], k["res"]) for k in s.kdaily) > -1e-6 and s.st["neg_cash"] == 0)
b, bc = base(down)
z, zc = go(down, flat=100000, kfee=0.0)
ok("회귀: 가격 고정+비용 0 = 0% 현금 기준선", len(z.log) == len(b.log) and max(abs(x[1] - y[1]) for x, y in zip(zc, bc)) < 1e-6)

# 졸업: 매수 -> +2% 전량 매도 -> 재분배
up = [day(0, flatpx), day(1, [10200] * 6)]
up[1][0].bear[1:] = True                 # 졸업 직후 재매수 차단 (재분배 상태만 보기)
s, c = go(up)
gk = s.kdaily[-1]
T = gk["core"] + gk["res"] + gk["safe_cash"] + gk["kvalue"]
ok("졸업 발생, 안전 몫 = 정수주 + 잔여 현금 (1주 미만)", s.st["grads"] == 1 and gk["kq"] == int(gk["kq"]) and 0 <= gk["safe_cash"] < gk["kclose"] * 1.0007)
ok("졸업 때 총액 60/30/10 (안전 = 총액 30%)", abs((gk["kvalue"] + gk["safe_cash"]) / T - 0.3) < 1e-3 and abs(gk["res"] / T - 0.1) < 1e-3)
ok("졸업 때 KOFR 차이 수량만 매매", all(t["reason"] != "graduate_full" for t in s.ktr))
f, _ = go(up, grad_full=True)
ok("grad_full: 전량 매도 후 재매수", [t["side"] for t in f.ktr if t["reason"].startswith("graduate")][:2] == ["S", "B"])

# 가격 상승 = 평가이익, 분배금 = 전일 보유분
two = [day(0, flatpx, [100000] * 6), day(1, flatpx, [99900] * 6)]
s, c = go(two, {"20300102": 200})
a, d_ = go(two)
ok("분배금 = 전일 보유 2주 x 200원", s.kdivlog[0]["amount"] == 400 and abs(c[-1][1] - d_[-1][1] - 400) < 1e-6)
ok("KOFR 종가로 매일 평가", abs(d_[0][1] - d_[1][1] - 200) < 1e-6)
s, _ = go([day(0, flatpx)], {"20300101": 200})
ok("매수 당일 분배금 없음", not s.kdivlog)
s, _ = go([day(0, flatpx, kvol=[0, 0, 5, 5, 5, 5])], nozero=True)
ok("nozero: 거래량 0 이면 매수 보류, 첫 거래 봉에 체결", s.ktr[0]["reason"] == "deferred" and s.ktr[0]["fill_hm"] == 902)
s, _ = go([day(0, flatpx)], ktick=5.0, grad_full=False)
ok("tick 비용은 매도에만", s.ktr[0]["tick"] == 0)
s, _ = go(down, ktick=5.0)
ok("tick: 매도 1주당 5원", all(t["tick"] == 5 * t["qty"] for t in s.ktr if t["side"] == "S"))
print("ALL PASS")
