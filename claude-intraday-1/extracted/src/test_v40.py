"""restart_v4 매수·매도 지정가 동시 모형 합성시험"""
import numpy as np
from v30 import P, Sim, Day

def day(closes, op=None, hi=None, lo=None):
    d = Day(); n = len(closes)
    d.date = "20260301"; d.c = np.array(closes, float); d.o = d.c.copy() if op is None else np.array(op, float)
    d.h = np.maximum(d.o, d.c) if hi is None else np.array(hi, float)
    d.l = np.minimum(d.o, d.c) if lo is None else np.array(lo, float)
    d.hm = np.arange(n); d.bear = np.zeros(n, bool); d.bull = np.zeros(n, bool)
    d.i = 0; d.last = n - 2; d.am = []; d.sma = None
    return d
def ok(name, cond):
    assert cond, name; print("PASS", name)

def sim(seed=100_000_000, **kw):
    s = Sim(P(seed=seed, tax=False, **kw), True, True); s.date = "20260301"; return s
def gapbuy(lo): return day([70000]*3, op=[70000,70250,70000], hi=[70000,70260,70000], lo=[70000,lo,70000])
def gapsell(hi): return day([10150]*3, op=[10150,10120,10150], hi=[10150,hi,10150], lo=[10150,10100,10150])
def state(s): return (s.stack, s.core, s.safe, s.res, s.lps, s.traded, s.lim, s.log)
for r in ("open", "reach", "through"):
    for lo in (70250, 70210, 70200):
        a, b = sim(buy_limit=r), sim(buy_limit=r, sell_limit=r)
        ra, rb = a.decide(gapbuy(lo), None), b.decide(gapbuy(lo), None)
        ok(f"BS-{r} 매수 경로 = B 단독 (저가 {lo})", ra == rb and state(a) == state(b))
    for hi in (10124, 10125, 10130):
        a, b = sim(sell_limit=r), sim(buy_limit=r, sell_limit=r)
        for s in (a, b): s.stack = [[10000, 10]]
        ra, rb = a.decide(gapsell(hi), None), b.decide(gapsell(hi), None)
        ok(f"BS-{r} 매도 경로 = S 단독 (고가 {hi})", ra == rb and state(a) == state(b))
# 두 쪽이 실제로 동시에 걸리는지: 한 실행에서 매수 미체결 1 + 매도 미체결 1
s = sim(buy_limit="open", sell_limit="open"); s.decide(gapbuy(70250), None)
s.stack = [[10000, 10]]; s.decide(gapsell(10124), None)
ok("BS 한 실행에서 매수·매도 미체결 각 1", (s.lim["buy_unfilled"], s.lim["sell_unfilled"]) == (1, 1) and s.stack == [[10000, 10]] and not s.log)
# 간섭 경로: 매수 미체결이면 뒤의 매도 대상 자체가 없어 매도 사건이 생기지 않음
def two(**kw):
    s = sim(**kw); s.decide(day([10000]*3, op=[10000,10005,10000]), None)
    s.decide(gapsell(10124), None); return s
s0, sB, sS, sBS = two(), two(buy_limit="open"), two(sell_limit="open"), two(buy_limit="open", sell_limit="open")
ok("끔: 매수 뒤 매도", [l[2] for l in s0.log] == ["B", "S"])
ok("S 단독: 매수 뒤 매도 미체결", sS.lim["sell_unfilled"] == 1 and sS.shares > 0)
ok("B·BS: 매수 미체결이면 매도 미체결도 안 생김 (합산 ≠ 동시)",
   sB.lim["sell_unfilled"] == 0 and sBS.lim["sell_unfilled"] == 0 and sBS.lim["buy_unfilled"] >= 1)
print("ALL PASS")
