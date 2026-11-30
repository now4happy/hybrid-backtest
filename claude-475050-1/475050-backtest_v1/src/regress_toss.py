"""v50(확장 끔) = v30 회귀, 이번 토스 데이터. python3 regress_toss.py <config> <toss_csv>"""
import sys, itertools
import numpy as np, v30, v50
from common import *
ctx = Ctx(sys.argv[1], sys.argv[2]); days = ctx.days(); bad = n = 0
for var, seed, mode, vac, sw in itertools.product(("", "open", "reach", "through"), SEEDS, ("simple", "compound"), (True, False), ("off", "open_am")):
    p = P(seed=seed, mode=mode, vacuum=vac, buy_limit=var, sell_limit=var, sweep=sw)
    m0, c0, s0 = v30.run(days, p, ctx.etf, log=True); m1, c1, s1 = v50.run(days, p, ctx.etf, log=True)
    bad += not (s0.log == s1.log and s0.events == s1.events and [r[:4] for r in c0] == [tuple(r[:4]) for r in c1] and m0["final"] == m1["final"] and abs(m0["mdd_close"] - m1["mdd"]) < 1e-12 and m0["mdd_minute"] == m1["mdd_minute"]); n += 1
print(f"regression v50(ext off)=v30 on toss data: {n} runs, mismatch {bad}"); sys.exit(1 if bad else 0)
