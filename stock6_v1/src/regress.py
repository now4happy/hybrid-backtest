"""v50(확장 끔) = v30 대조(v4 의 3종목·10변형 x 36 x 2식) + v30 재실행 = v4 results.csv"""
import sys, itertools
import numpy as np, pandas as pd, v30, v50
from v30 import P
DATA, V4 = sys.argv[1:3]
T = {"000660": False, "005930": False, "229200": True}
bad = n = badcsv = 0
for t, etf in T.items():
    days = v30.prepare(pd.read_csv(f"{DATA}/{t}_1m.csv", dtype={"time": str}))
    for d in days:
        d.halt, d.v, d.amv, d.c1535 = False, np.full(len(d.c), 1e12), [1e12] * len(d.am), None
    for sub, tick in (("", True), ("posthoc_raw/", False)):
        ref = pd.read_csv(f"{V4}/{sub}results.csv", dtype={"code": str}, float_precision="round_trip")
        for var, seed, mode, vac in itertools.product(["off"] + [f"{a}-{r}" for a in ("B", "S", "BS") for r in ("open", "reach", "through")], (20e6, 60e6, 200e6), ("simple", "compound"), (True, False)):
            kw = {} if var == "off" else {k: var.split("-")[1] for ch, k in (("B", "buy_limit"), ("S", "sell_limit")) if ch in var.split("-")[0]}
            p = P(seed=int(seed), mode=mode, vacuum=vac, limit_tick=tick, **kw)
            m0, c0, s0 = v30.run(days, p, etf, log=True)
            m1, c1, s1 = v50.run(days, p, etf, log=True)
            same = (s0.log == s1.log and s0.events == s1.events and [r[:4] for r in c0] == [tuple(r[:4]) for r in c1]
                    and m0["final"] == m1["final"] and abs(m0["mdd_close"] - m1["mdd"]) < 1e-12 and m0["mdd_minute"] == m1["mdd_minute"])
            r = ref[(ref.variant == var) & (ref.code == t) & (ref.seed == int(seed)) & (ref["mode"] == mode) & (ref.vacuum == vac)].iloc[0]
            badcsv += int(not (r.final == m0["final"] and r.mdd_close == m0["mdd_close"] and r.buys == m0["buys"]))
            bad += int(not same)
            n += 1
print(f"regression v50(ext off)=v30 : {n} runs, mismatch {bad}")
print(f"v30 rerun = restart_v4 results.csv (final, mdd_close, buys): {n} rows, mismatch {badcsv}")
sys.exit(1 if bad or badcsv else 0)
