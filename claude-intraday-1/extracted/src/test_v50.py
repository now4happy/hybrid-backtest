import math
import numpy as np, pandas as pd
import v30, v50
from v30 import P
from v50 import Sim50, Tower, Lot

def day(closes, date="20260301", sma=None, bear=(), bull=(), am=(), vol=1000):
    d = v30.Day(); n = len(closes)
    d.date = date; d.halt = False; d.c = np.array(closes, float); d.o = d.c.copy()
    d.h = d.c.copy(); d.l = d.c.copy(); d.v = np.full(n, float(vol)); d.hm = np.arange(n)
    d.bear = np.array([i in bear for i in range(n)]); d.bull = np.array([i in bull for i in range(n)])
    d.i = 0; d.last = n - 2; d.am = list(am); d.amv = [vol] * len(am); d.sma = sma; d.c1535 = None
    return d
def halt(date, mark):
    d = v30.Day(); d.date, d.halt, d.mark = date, True, mark; return d
def ok(name, cond):
    assert cond, name; print("PASS", name)
def sim(**kw):
    pk = {k: kw.pop(k) for k in list(kw) if k in P.__dataclass_fields__}
    return Sim50(P(seed=100_000_000, tax=False, **pk), True, True, **kw)
D = lambda k, px, **kw: day([px]*3, date=f"202603{k+1:02d}", **kw)

# 보유기간
s = sim(hold=10, vacuum=False); s.run([D(k, 10000) for k in range(10)])
ok("만기 전(나이 9) 매도 없음", s.st["time_sells"] == 0 and s.st["buys"] == 1)
s = sim(hold=10, vacuum=False); s.run([D(k, 10000) for k in range(11)])
ok("나이 10 에서 만기 매도, 그날 매수 없음", s.st["time_sells"] == 1 and s.st["buys"] == 1 and not s.stack)
ok("만기 매도 로그 kind=time, 가격=다음 봉 시가", s.log[-1][1] == "time" and s.log[-1][4] == 10000)
s = sim(hold=10, vacuum=False); s.run([D(k, 10000) for k in range(5)] + [D(k, 9900) for k in range(5, 11)])
ok("만기층만 매도(늦게 산 층 유지)", s.st["time_sells"] == 1 and len(s.stack) == 1 and s.stack[0].born == 5)
ok("손실 만기 매도 계수", s.st["time_loss_sells"] == 1)
s = sim(hold=0, vacuum=False); s.run([D(k, 10000) for k in range(15)])
ok("제한 없음: 만기 매도 없음", s.st["time_sells"] == 0 and len(s.stack) == 1)
# born: 병합
s = sim()
for n in range(7):
    s.k = n; s.push(1000.0 - 10 * n, 1)
ok("층별 born 보존", sorted(x.born for x in s.stack) == list(range(7)))
s.k = 7; s.push(900.0, 1)
merged = [x for x in s.stack if x[1] == 2]
ok("8번째: 새 층 born=7, 병합층 born=min(구L2=5, 구L7=0)=0", s.stack[0].born == 7 and len(merged) == 1 and merged[0].born == 0)
# 정지일
s = sim(vacuum=False); c, _ = s.run([D(0, 10000), halt("20260302", 10000), halt("20260303", 10000), D(3, 9900)])
ok("정지일 체결 없음·이월 평가·재개 후 판정", s.st["halt_days"] == 2 and s.st["buys"] == 2 and c[1][1] == c[0][1] and s.idle == 0)
s = sim(hold=3, vacuum=False); s.run([D(0, 10000), halt("20260302", 10000), halt("20260303", 10000), D(3, 10000)])
ok("정지일도 보유 나이에 포함, 만기 체결은 재개일", s.st["time_sells"] == 1 and s.log[-1][0] == "20260304")
# 배당
s = sim(divs={"20260302": 60}, vacuum=False); c, _ = s.run([D(0, 10000), D(1, 9940)])
q = s.log[0][3]
ok("배당: 전일 마감 보유 x 60, 현금 아닌 미수금", s.recv == q * 60 and abs(c[1][1] - (s.cash + s.recv + s.shares * 9940)) < 1e-6)
s = sim(divs={"20260301": 60}, vacuum=False); s.run([D(0, 10000)])
ok("배당락일 당일 매수분은 권리 없음", s.recv == 0)
# 유동성 진단
s = sim(vacuum=False); s.run([D(0, 10000, vol=10)])
ok("체결 수량 > 봉 거래량 계수", s.st["fill_gt_barvol"] == 1)
# 코어 비율
ok("코어 40%: 1회분=시드x0.4x0.19", abs(sim(core_share=0.4).b_stock() - 1e8*0.4*0.19) < 1e-6)
# 탑
def T(cap=100, n=5, rule="open", **kw): return Tower(100_000_000, cap, 0.1, n, rule, True, **kw)
t = T(); t.decide(D(0, 10000)); ok("T1 첫 매수", t.aq == 1000)
t.decide(D(1, 10499)); ok("T2 +4.99% 매수 없음", t.st["buys"] == 1)
t.decide(D(2, 10500)); ok("T2 +5% 매수", t.st["buys"] == 2)
t.decide(D(3, 9000)); ok("T 하락 시 매수·손절 없음", t.st["buys"] == 2 and t.st["sells"] == 0)
a = t.acost / t.aq; q = t.aq
t.decide(D(4, math.ceil(a*1.1/5)*5) if False else D(4, 11500))
ok("T3 +10% 50% 매도, 잔량 잠금", t.st["sells"] == 1 and t.log[-1][2] == int(q*0.5+0.5) and t.aq == 0 and t.lq == q - int(q*0.5+0.5))
lq = t.lq; t.decide(D(5, 13000)); ok("T3 잠금분은 다시 안 팜, 상승 매수 재개", t.st["sells"] == 1 and t.lq == lq and t.st["buys"] == 3)
t = T(cap=15); t.decide(D(0, 10000)); t.decide(D(1, 10600)); ok("T4 캡 차단", t.st["dep_cap"] == 1 and t.st["buys"] == 1)
t = T(); t.decide(D(0, 100_000_000)); ok("1주 미달 분리", t.st["unaffordable"] == 1 and t.st["dep_days"] == 0)
print("ALL PASS")
