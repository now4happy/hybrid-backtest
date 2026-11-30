import sys, itertools, json, hashlib
from dataclasses import replace, asdict
import pandas as pd, v30
from v30 import P
DATA = sys.argv[1]; OUT = sys.argv[2]
T = {"000660": ("SK하이닉스", False), "005930": ("삼성전자", False), "229200": ("KODEX 코스닥150", True)}
SEEDS = (20_000_000, 60_000_000, 200_000_000)
LAD = {"v30": v30.LADDER, "flat1": (1,)*7, "x0.5": tuple(x*0.5 for x in v30.LADDER), "x1.5": tuple(x*1.5 for x in v30.LADDER),
       "x2": tuple(x*2 for x in v30.LADDER), "x3": tuple(x*3 for x in v30.LADDER)}
CORE = (10, 12, 15, 18, 19, 20, 22, 28); CAP = (100, 80, 60)
days = {t: v30.prepare(pd.read_csv(f"{DATA}/{t}_1m.csv", dtype={"time": str})) for t in T}
def row(t, p, extra):
    m, curve, s = v30.run(days[t], p, T[t][1])
    return dict(code=t, seed=int(p.seed), mode=p.mode, vacuum=p.vacuum, core_pct=p.core_pct, cap=p.cap, **extra, **m,
                excluded_depletion=m["dep_days"] > 0, seed_short=m["unaffordable"] > 0)
base, logs, curves = [], [], []
for t, seed, mode, vac in itertools.product(T, SEEDS, ("simple", "compound"), (True, False)):
    p = P(seed=seed, mode=mode, vacuum=vac)
    base.append(row(t, p, {}))
    m, c, s = v30.run(days[t], p, T[t][1], log=True)
    logs += [dict(code=t, seed=seed, mode=mode, vacuum=vac, date=l[0], kind=l[1], side=l[2], qty=l[3], price=l[4], x=l[5], y=l[6]) for l in s.log]
    curves += [dict(code=t, seed=seed, mode=mode, vacuum=vac, date=r[0], equity=r[1], cash=r[2], stock=r[3]) for r in c]
pd.DataFrame(base).to_csv(f"{OUT}/baseline.csv", index=False)
pd.DataFrame(logs).to_csv(f"{OUT}/baseline_trades.csv", index=False)
pd.DataFrame(curves).to_csv(f"{OUT}/baseline_equity.csv", index=False)
sw = []
for t, seed, mode, ln, core, cap in itertools.product(T, SEEDS, ("simple", "compound"), LAD, CORE, CAP):
    sw.append(row(t, P(seed=seed, mode=mode, core_pct=core, cap=cap, ladder=LAD[ln]), dict(ladder=ln)))
pd.DataFrame(sw).to_csv(f"{OUT}/sweep.csv", index=False)
VAR = {"base": {}, "sweep_open_only": dict(sweep="open"), "sweep_off": dict(sweep="off"), "sweep_wide": dict(sweep="wide"),
       "fill_conf_close": dict(fill="conf_close"), "sell_l1_only": dict(sell_scope="l1"), "notrade_nobuy": dict(notrade="nobuy"),
       "ha_off": dict(ha=False), "tax_zero": dict(tax=False), "slip_1tick": dict(slip=1)}
sens = [row(t, P(seed=s, mode=mo, **kw), dict(variant=v)) for t, s, mo, (v, kw) in itertools.product(T, SEEDS, ("simple", "compound"), VAR.items())]
pd.DataFrame(sens).to_csv(f"{OUT}/sensitivity.csv", index=False)
info = []
for t in T:
    d = days[t]
    first, last = d[0].c[-1], d[-1].c[-1]
    peak = 0; mdd = 0
    for x in d:
        peak = max(peak, x.c[-1]); mdd = max(mdd, 1 - x.c[-1]/peak)
    info.append(dict(code=t, name=T[t][0], days=len(d), start=d[0].date, end=d[-1].date, first_close=first, last_close=last,
                     price_ret=last/first-1, price_mdd_close=mdd, low=min(x.l.min() for x in d), high=max(x.h.max() for x in d),
                     sma_from=next(x.date for x in d if x.sma is not None), am_days=sum(bool(x.am) for x in d),
                     sha256=hashlib.sha256(open(f"{DATA}/{t}_1m.csv","rb").read()).hexdigest()))
pd.DataFrame(info).to_csv(f"{OUT}/data_info.csv", index=False)
print(len(base), len(sw), len(sens))
