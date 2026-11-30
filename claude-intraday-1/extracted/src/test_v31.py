"""restart_v3 지정가 합성시험"""
import numpy as np, v30
from v30 import P, Sim, Day, limit_fill, floor_tick

def day(closes, op=None, hi=None, lo=None):
    d = Day(); n = len(closes)
    d.date = "20260301"; d.c = np.array(closes, float); d.o = d.c.copy() if op is None else np.array(op, float)
    d.h = np.maximum(d.o, d.c) if hi is None else np.array(hi, float)
    d.l = np.minimum(d.o, d.c) if lo is None else np.array(lo, float)
    d.hm = np.arange(n); d.bear = np.zeros(n, bool); d.bull = np.zeros(n, bool)
    d.i = 0; d.last = n - 2; d.am = []; d.sma = None
    return d
def sim(**kw):
    s = Sim(P(seed=100_000_000, tax=False, **kw), True, True); s.date = "20260301"; return s
def ok(name, cond):
    assert cond, name; print("PASS", name)

for side, L, o, h, l, want in [
    ("B", 100, 100, 105, 99, (100, 100, 100)), ("B", 100, 98, 105, 97, (98, 98, 98)),
    ("B", 100, 101, 105, 101, (None, None, None)), ("B", 100, 101, 105, 100, (None, 100, None)),
    ("B", 100, 101, 105, 99, (None, 100, 100)),
    ("S", 100, 100, 101, 95, (100, 100, 100)), ("S", 100, 102, 103, 95, (102, 102, 102)),
    ("S", 100, 99, 99, 95, (None, None, None)), ("S", 100, 99, 100, 95, (None, 100, None)),
    ("S", 100, 99, 101, 95, (None, 100, 100))]:
    got = tuple(limit_fill(side, r, L, o, h, l) for r in ("open", "reach", "through"))
    ok(f"fill {side} o={o} h={h} l={l} -> {want}", got == want)
ok("floor_tick 주식 호가", floor_tick(171813.9, False) == 171800 and floor_tick(10882.5, True) == 10880)
# 매수 70000: Q=162, B/Q=70370 → L = floor(min(70210, 70370)) = 70210
def gapbuy(lo): return day([70000]*3, op=[70000,70250,70000], hi=[70000,70260,70000], lo=[70000,lo,70000])
s = sim(buy_limit="open"); s.core = 11_000_000; s.res = 20_000_000
before = (s.core, s.safe, s.res, s.lps, s.traded)
r = s.decide(gapbuy(70000), None)
ok("K17 매수 미체결: 원장·버킷·lps·플래그 불변, 재주문 없음", r == 1 and not s.stack and (s.core, s.safe, s.res, s.lps, s.traded) == before and s.lim["buy_unfilled"] == 1 and s.st["buys"] == 0)
s = sim(buy_limit="reach"); s.decide(gapbuy(70210), None); ok("reach 동가 → L 체결", s.stack == [[70210, 162]] and s.lim["buy_at_limit"] == 1)
s = sim(buy_limit="through"); s.decide(gapbuy(70210), None); ok("through 동가 → 미체결", not s.stack)
s = sim(buy_limit="through"); s.decide(gapbuy(70200), None); ok("through 관통 → L 체결", s.stack == [[70210, 162]])
s = sim(); s.decide(gapbuy(70250), None); ok("끔: 지정가 밖이어도 시가 체결 + 계수 + 사건 기록", s.stack == [[70250, 162]] and s.st["buy_over_limit"] == 1 and len(s.events) == 1)
s = sim(buy_limit="open"); s.decide(day([10000]*3, op=[10000,10005,10000]), None)
ok("B/Q 상한이 걸리면 L=현재가: 1틱 위 시가는 미체결", not s.stack and s.events[-1]["limit"] == 10000)
s = sim(buy_limit="open"); s.stack=[[10000,10]]; s.lps = 10200
s.decide(day([9900]*3, op=[9900,9990,9900]), None); ok("눌림 미체결: lps 유지", s.lps == 10200 and len(s.stack) == 1)
# 매도 L = ceil_tick(max(ceil(10000*1.01)=10100, 10150*0.9975=10124.6)) = 10125
def gapsell(hi): return day([10150]*3, op=[10150,10120,10150], hi=[10150,hi,10150], lo=[10150,10100,10150])
s = sim(sell_limit="open"); s.stack=[[10000,10]]; r = s.decide(gapsell(10124), None)
ok("매도 미체결: 층·현금 불변, 그날 종료", r is None and s.stack == [[10000,10]] and s.st["sells"] == 0 and s.lim["sell_unfilled"] == 1 and s.core == 6e7 and not s.traded)
s = sim(sell_limit="reach"); s.stack=[[10000,10]]; s.decide(gapsell(10125), None); ok("매도 reach 동가 → 10125 체결", s.log[-1][4] == 10125 and not s.stack)
s = sim(sell_limit="through"); s.stack=[[10000,10]]; s.decide(gapsell(10130), None); ok("매도 through 관통 → L", s.log[-1][4] == 10125)
s = sim(buy_limit="open"); s.stack=[[10000,10]]; s.decide(gapsell(10124), None); ok("매수 변형은 매도에 영향 없음", s.log[-1][4] == 10120)
s = sim(sell_limit="open"); s.decide(gapbuy(70250), None); ok("매도 변형은 매수에 영향 없음", s.stack == [[70250,162]])
def sim6(**kw):
    s = Sim(P(seed=60_000_000, tax=False, **kw), True, True); s.date = "20260301"; return s
s = sim6(buy_limit="open", limit_tick=False); s.decide(day([15686]*3), None)
ok("사후: 격자 밖 가격에서 호가 내림이 없으면 L>=현재가", len(s.stack) == 1)
s = sim6(buy_limit="open"); s.decide(day([15686]*3), None)
ok("K14: 격자 밖 가격에서는 L<현재가 → 미체결 (인공 효과 재현)", not s.stack and s.events[-1]["limit"] == 15685)
print("ALL PASS")
