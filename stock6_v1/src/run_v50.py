"""python3 run_v50.py <data> <out>"""
import sys, itertools, hashlib
from multiprocessing import Pool
import numpy as np, pandas as pd, v30, v50
from v30 import P, LADDER
DATA, OUT = sys.argv[1], sys.argv[2]
EXP = ["042700", "010120", "108490", "103140", "028050", "475050"]
CTL = ["000660", "039030", "010130"]
CODES = EXP + CTL
ALL = CODES + ["005930", "229200"]
RULES = ("open", "reach", "through")
SEEDS = (20_000_000, 60_000_000, 200_000_000)
HOLDS = (0, 10, 20, 40)
CS = 0.6

def cal_of(dfs):
    return sorted({x for c in ALL for x in dfs[c].time.str[:8].unique() if v50.START <= x <= v50.END})

dfs = {c: v50.load(f"{DATA}/{c}_1m.csv", c) for c in ALL}
CAL = cal_of(dfs)
CAL258 = [x for x in CAL if all((dfs[c].time.str[:8] == x).any() for c in ALL)] if False else None
sets = {c: set(dfs[c].time.str[:8]) for c in ALL}
CAL258 = [x for x in CAL if all(x in sets[c] for c in ALL)]
DAYS, AMAP = {}, []
for c in ALL:
    DAYS[c], a = v50.prepare(dfs[c], c, CAL)
    AMAP += a

def design():
    rows = {}
    for c in ALL:
        dd = [d for d in DAYS[c][:60] if not d.halt]
        cl = np.array([d.c[-1] for d in dd])
        sd = float(np.std(np.diff(cl) / cl[:-1], ddof=1))
        rng = float(np.median([(d.h.max() - d.l.min()) / d.c[-1] for d in dd]))
        tv = float(np.median(np.concatenate([(d.c * d.v)[max(d.i, 0):d.last + 1] for d in dd])))
        rows[c] = dict(code=c, sd60=sd, range60=rng, min_value_t1h_krw=tv, px_min=min(d.c[-1] for d in DAYS[c] if not d.halt), px_max=max(d.c[-1] for d in DAYS[c] if not d.halt))
    base = rows["000660"]["sd60"]
    for c, r in rows.items():
        k = min(2.0, max(0.5, np.floor(r["sd60"] / base / 0.25 + 0.5) * 0.25))
        r["k"] = float(k)
        r["core_pct"] = int(min(28, max(10, np.floor(19 / k + 0.5))))
        r["cap"] = int(min(100, max(40, 20 * np.floor(80 / k / 20 + 0.5))))
        r["ladder"] = " ".join(f"{x * k:g}" for x in LADDER)
        r["tranche_over_min_value_20m"] = 20e6 * CS * r["core_pct"] / 100 / r["min_value_t1h_krw"]
    return rows
DS = design()

def mk(c, mult=1.0, core=None, cap=None, seed=SEEDS[0], rule="open", vac=True, **kw):
    d = DS[c]
    return P(seed=seed, mode=kw.pop("mode", "simple"), vacuum=vac, core_pct=float(core or d["core_pct"]),
             ladder=tuple(round(x * d["k"] * mult, 4) for x in LADDER), cap=float(cap or d["cap"]),
             buy_limit=rule, sell_limit=rule, **kw)

def one(c, days, p, hold, core_share=CS, divs=True, log=False):
    return v50.run(days, p, c in v50.ETFS, log=log, core_share=core_share, hold=hold, divs=v50.DIVS.get(c) if divs else None)

def grid_job(a):
    c, rule = a
    d, out = DS[c], []
    cores = [int(np.floor(d["core_pct"] * f + 0.5)) for f in (0.5, 0.75, 1.0, 1.25)]
    for mult, core, cap, hold, vac, seed in itertools.product((0.75, 1.0, 1.5, 2.0), cores, (40, 60, 80, 100), HOLDS, (True, False), SEEDS):
        m, _, _ = one(c, DAYS[c], mk(c, mult, core, cap, seed, rule, vac), hold)
        out.append(dict(code=c, mult=mult, core_pct=core, cap=cap, hold=hold, vacuum=vac, seed=seed, rule=rule,
                        **{k: m[k] for k in ("ret", "mdd", "mdd_minute", "mdd_peak", "mdd_trough", "trough_cash", "trough_stock", "avg_exposure", "max_exposure",
                                             "buys", "sells", "time_sells", "time_loss_sells", "merges", "dep_days", "dep_cash", "dep_cap", "unaffordable", "end_shares")}))
    return out

if __name__ == "__main__":
    save = lambda rows, n: pd.DataFrame(rows).to_csv(f"{OUT}/{n}", index=False)
    save(list(DS.values()), "design_params.csv")
    save(AMAP, "auction_map.csv")
    save([dict(file=f"{c}_1m.csv", sha256=hashlib.sha256(open(f"{DATA}/{c}_1m.csv", "rb").read()).hexdigest()) for c in ALL], "data_sha256.csv")
    dq = []
    for c in ALL:
        ds = DAYS[c]
        am = [d.date for d in ds if not d.halt and d.am]
        dq.append(dict(code=c, calendar=len(ds), trade_days=sum(not d.halt for d in ds), halt_days=sum(d.halt for d in ds),
                       am_days=len(am), am_first=am[0] if am else "", am_last=am[-1] if am else "",
                       am_status="평가 불가" if c in v50.ETFS else "관측"))
    save(dq, "data_quality.csv")
    print("calendar", len(CAL), "simultaneous", len(CAL258))

    with Pool(2) as pool:
        g = [r for part in pool.map(grid_job, list(itertools.product(CODES, RULES)), chunksize=1) for r in part]
    save(g, "grid.csv")

    des, trades, equity, divlog = [], [], [], []
    for c, hold, seed, rule in itertools.product(CODES, HOLDS, SEEDS, RULES):
        m, curve, s = one(c, DAYS[c], mk(c, seed=seed, rule=rule), hold, log=True)
        key = dict(code=c, hold=hold, seed=seed, rule=rule)
        des.append(dict(**key, **m))
        trades += [dict(**key, date=l[0], kind=l[1], side=l[2], qty=l[3], price=l[4], x=l[5], y=l[6]) for l in s.log]
        equity += [dict(**key, date=r[0], equity=r[1], cash=r[2], stock=r[3], **x) for r, x in zip(curve, s.rows)]
        divlog += [dict(**key, strategy="sniper", date=a, qty=b, per_share=q, amount=z) for a, b, q, z in s.divlog]
    save(des, "design.csv"); save(trades, "trades.csv"); save(equity, "equity.csv")

    tw, tt, te = [], [], []
    for c, n, capm, seed, rule in itertools.product(CODES, (3, 5, 10), ("design", "100"), SEEDS, RULES):
        cap = DS[c]["cap"] if capm == "design" else 100
        t = v50.Tower(seed, cap, CS * DS[c]["core_pct"] / 100, n, rule, c in v50.ETFS, divs=v50.DIVS.get(c))
        curve, mmdd = t.run(DAYS[c])
        eq = np.array([r[1] for r in curve]); pk = np.maximum.accumulate(np.maximum(eq, seed))
        key = dict(code=c, n=n, cap_mode=capm, cap=cap, seed=seed, rule=rule)
        tw.append(dict(**key, final=eq[-1], ret=eq[-1] / seed - 1, mdd=float(np.max(1 - eq / pk)), mdd_minute=mmdd,
                       avg_exposure=float(np.mean([r[3] / r[1] for r in curve])), end_shares=t.shares, locked_shares=t.lq, div_receivable=t.recv, **t.st))
        tt += [dict(**key, date=l[0], side=l[1], qty=l[2], price=l[3], x=l[4], tax=l[5]) for l in t.log]
        te += [dict(**key, date=r[0], equity=r[1], cash=r[2], stock=r[3]) for r in curve]
        divlog += [dict(code=c, hold=None, seed=seed, rule=rule, strategy=f"tower_n{n}_{capm}", date=a, qty=b, per_share=q, amount=z) for a, b, q, z in t.divlog]
    save(tw, "tower.csv"); save(tt, "tower_trades.csv"); save(te, "tower_equity.csv"); save(divlog, "dividends.csv")

    sens = []
    d258 = {c: v50.prepare(dfs[c], c, CAL258)[0] for c in CODES}
    d1630 = {c: v50.prepare(dfs[c], c, CAL, am_from_late=1630)[0] for c in CODES}
    adjd = v50.prepare(v50.load(f"{DATA}/475050_1m.csv", "475050", restore=False), "475050", CAL)[0]
    am0 = CAL.index("20260914")
    for c, hold, seed, rule in itertools.product(CODES, HOLDS, SEEDS, RULES):
        def add(name, days, p=None, **kw):
            m, _, _ = one(c, days, p or mk(c, seed=seed, rule=rule), hold, **kw)
            sens.append(dict(variant=name, code=c, hold=hold, seed=seed, rule=rule, **m))
        add("base", DAYS[c])
        add("cal258", d258[c])
        add("post_design_fresh", DAYS[c][60:])
        add("am_window_open_only", DAYS[c][am0:], mk(c, seed=seed, rule=rule, sweep="open"))
        add("am_window_with_am", DAYS[c][am0:])
        add("am_from_1630", d1630[c])
        add("compound", DAYS[c], mk(c, seed=seed, rule=rule, mode="compound"))
        add("core40", DAYS[c], core_share=0.4)
        add("core80", DAYS[c], core_share=0.8)
        add("raw_limit_no_tick", DAYS[c], mk(c, seed=seed, rule=rule, limit_tick=False))
        if rule == "open":
            add("no_limit_K4", DAYS[c], mk(c, seed=seed, rule=""))
        if c == "475050":
            add("adjusted_ref_no_div", adjd, divs=False)
    save(sens, "sensitivity.csv")

    bench = []
    for c in ALL:
        ds = DAYS[c]
        cl = np.array([d.mark if d.halt else d.c[-1] for d in ds])
        for seed in SEEDS:
            q = int(seed // (cl[0] * 1.0007)); cash = seed - q * cl[0] * 1.0007
            recv = np.array([sum(q * v for x, v in v50.DIVS.get(c, {}).items() if CAL[0] < x <= d.date) for d in ds], float)
            for lab, r in (("price_only", recv * 0), ("with_div", recv)):
                eq = cash + q * cl + r; pk = np.maximum.accumulate(np.maximum(eq, seed))
                bench.append(dict(code=c, seed=seed, basis=lab, qty=q, ret=eq[-1] / seed - 1, mdd=float(np.max(1 - eq / pk))))
    save(bench, "buyhold.csv")

    E = pd.DataFrame(equity); comb = []
    for (hold, seed, rule), g_ in E.groupby(["hold", "seed", "rule"]):
        for name, codes in (("exp6", EXP), ("all9", CODES)):
            s = g_[g_.code.isin(codes)].groupby("date").equity.sum()
            base = seed * len(codes); pk = np.maximum.accumulate(np.maximum(s.to_numpy(), base))
            comb.append(dict(group=name, hold=hold, seed=seed, rule=rule, ret=s.iloc[-1] / base - 1, mdd=float(np.max(1 - s.to_numpy() / pk))))
    save(comb, "combined.csv")
    print("done", len(g), len(des), len(tw), len(sens))
