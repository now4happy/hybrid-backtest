"""사후 보조(POSTHOC_NOTE.md): python3 run_posthoc.py <data> <out/posthoc_raw>"""
import sys, itertools
import pandas as pd, v30
from v30 import P
DATA, OUT = sys.argv[1:3]
T = {"000660": False, "005930": False, "229200": True}
days = {t: v30.prepare(pd.read_csv(f"{DATA}/{t}_1m.csv", dtype={"time": str})) for t in T}
VAR = {"off": {}, **{f"{a}-{r}": {("buy_limit" if a == "B" else "sell_limit"): r} for a in "BS" for r in ("open", "reach", "through")}}
rows, logs, curves, events = [], [], [], []
for v, kw in VAR.items():
    for t, seed, mode, vac in itertools.product(T, (20_000_000, 60_000_000, 200_000_000), ("simple", "compound"), (True, False)):
        key = dict(variant=v, code=t, seed=seed, mode=mode, vacuum=vac)
        m, c, s = v30.run(days[t], P(seed=seed, mode=mode, vacuum=vac, limit_tick=False, **kw), T[t], log=True)
        rows.append(dict(**key, core_pct=19.0, cap=100.0, **m, excluded_depletion=m["dep_days"] > 0, seed_short=m["unaffordable"] > 0))
        logs += [dict(**key, date=l[0], kind=l[1], side=l[2], qty=l[3], price=l[4], x=l[5], y=l[6]) for l in s.log]
        curves += [dict(**key, date=r[0], equity=r[1], cash=r[2], stock=r[3]) for r in c]
        events += [dict(**key, **{("order_kind" if k == "kind" else k): x for k, x in e.items()}) for e in s.events]
for n, x in (("results", rows), ("trades", logs), ("equity", curves), ("limit_events", events)):
    pd.DataFrame(x).to_csv(f"{OUT}/{n}.csv", index=False)
print(len(rows), len(events))
