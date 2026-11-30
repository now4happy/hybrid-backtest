"""python3 run_all.py <kiwoom_minute dir> <v2 out dir> <out>"""
import sys, itertools, datetime
import pandas as pd, v30
from v30 import P
DATA, V2, OUT = sys.argv[1:4]
open(f"{OUT}/run_time.txt","w").write("run_start " + datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") + "\n")
T = {"000660": False, "005930": False, "229200": True}
SEEDS = (20_000_000, 60_000_000, 200_000_000)
days = {t: v30.prepare(pd.read_csv(f"{DATA}/{t}_1m.csv", dtype={"time": str})) for t in T}
VAR = {"off": {}, "B-open": dict(buy_limit="open"), "B-reach": dict(buy_limit="reach"), "B-through": dict(buy_limit="through"),
       "S-open": dict(sell_limit="open"), "S-reach": dict(sell_limit="reach"), "S-through": dict(sell_limit="through")}
rows, logs, curves, events = [], [], [], []
for v, kw in VAR.items():
    for t, seed, mode, vac in itertools.product(T, SEEDS, ("simple", "compound"), (True, False)):
        key = dict(variant=v, code=t, seed=seed, mode=mode, vacuum=vac)
        m, c, s = v30.run(days[t], P(seed=seed, mode=mode, vacuum=vac, **kw), T[t], log=True)
        rows.append(dict(**key, core_pct=19.0, cap=100.0, **m, excluded_depletion=m["dep_days"] > 0, seed_short=m["unaffordable"] > 0))
        logs += [dict(**key, date=l[0], kind=l[1], side=l[2], qty=l[3], price=l[4], x=l[5], y=l[6]) for l in s.log]
        curves += [dict(**key, date=r[0], equity=r[1], cash=r[2], stock=r[3]) for r in c]
        events += [dict(**key, **{("order_kind" if k == "kind" else k): x for k, x in e.items()}) for e in s.events]
pd.DataFrame(rows).to_csv(f"{OUT}/results.csv", index=False)
pd.DataFrame(logs).to_csv(f"{OUT}/trades.csv", index=False)
pd.DataFrame(curves).to_csv(f"{OUT}/equity.csv", index=False)
pd.DataFrame(events).to_csv(f"{OUT}/limit_events.csv", index=False)

# v2 민감도 180개: 지정가 끔 상태 그대로 돌려 지정가 밖 사건만 분류
SV = {"base": {}, "sweep_open_only": dict(sweep="open"), "sweep_off": dict(sweep="off"), "sweep_wide": dict(sweep="wide"),
      "fill_conf_close": dict(fill="conf_close"), "sell_l1_only": dict(sell_scope="l1"), "notrade_nobuy": dict(notrade="nobuy"),
      "ha_off": dict(ha=False), "tax_zero": dict(tax=False), "slip_1tick": dict(slip=1)}
srows, sev = [], []
for t, seed, mode, (v, kw) in itertools.product(T, SEEDS, ("simple", "compound"), SV.items()):
    m, c, s = v30.run(days[t], P(seed=seed, mode=mode, **kw), T[t])
    srows.append(dict(code=t, seed=seed, mode=mode, vacuum=True, core_pct=19.0, cap=100.0, variant=v, **m, excluded_depletion=m["dep_days"] > 0, seed_short=m["unaffordable"] > 0))
    sev += [dict(code=t, seed=seed, mode=mode, variant=v, **{("order_kind" if k == "kind" else k): x for k, x in e.items()}) for e in s.events]
pd.DataFrame(srows).to_csv(f"{OUT}/sens_off.csv", index=False)
pd.DataFrame(sev).to_csv(f"{OUT}/sens_events.csv", index=False)

# 끔 = v2 확인 (v2 CSV 의 모든 열·행)
def cmp(name, new, old, drop=()):
    old = pd.read_csv(f"{V2}/{old}", dtype={"code": str, "date": str})
    new = new.reset_index(drop=True)[list(old.columns)]
    new.to_csv(f"{OUT}/_t.csv", index=False)
    same = pd.read_csv(f"{OUT}/_t.csv", dtype={"code": str, "date": str}).equals(old)
    return f"{'SAME' if same else 'DIFF'} {name} rows={len(old)} cols={len(old.columns)}"
R, L, C = pd.DataFrame(rows), pd.DataFrame(logs), pd.DataFrame(curves)
lines = [cmp("baseline.csv", R[R.variant == "off"], "baseline.csv"), cmp("baseline_trades.csv", L[L.variant == "off"], "baseline_trades.csv"),
         cmp("baseline_equity.csv", C[C.variant == "off"], "baseline_equity.csv"), cmp("sensitivity.csv", pd.DataFrame(srows), "sensitivity.csv")]
sw = []
LAD = {"v30": v30.LADDER, "flat1": (1,)*7, "x0.5": tuple(x*0.5 for x in v30.LADDER), "x1.5": tuple(x*1.5 for x in v30.LADDER),
       "x2": tuple(x*2 for x in v30.LADDER), "x3": tuple(x*3 for x in v30.LADDER)}
for t, seed, mode, ln, core, cap in itertools.product(T, SEEDS, ("simple", "compound"), LAD, (10,12,15,18,19,20,22,28), (100,80,60)):
    m, c, s = v30.run(days[t], P(seed=seed, mode=mode, core_pct=core, cap=cap, ladder=LAD[ln]), T[t])
    sw.append(dict(code=t, seed=seed, mode=mode, vacuum=True, core_pct=core, cap=cap, ladder=ln, **m, excluded_depletion=m["dep_days"] > 0, seed_short=m["unaffordable"] > 0))
lines.append(cmp("sweep.csv", pd.DataFrame(sw), "sweep.csv"))
import os; os.remove(f"{OUT}/_t.csv")
open(f"{OUT}/off_equals_v2_log.txt","w").write("\n".join(lines)+"\n")
print("\n".join(lines)); print(len(rows), len(events), len(sev))
