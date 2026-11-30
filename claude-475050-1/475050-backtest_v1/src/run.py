"""python3 run.py <config> <toss_csv> <out> [grid table2 tenf sens]  (단계별 실행 가능)"""
import sys, itertools, hashlib
from multiprocessing import Pool
import numpy as np, pandas as pd, v30, v50
from common import *
from tenf import run10
CFG, DATA, OUT = sys.argv[1:4]
STAGES = sys.argv[4:] or ["grid", "table2", "tenf", "sens"]
ctx = Ctx(CFG, DATA)
DAYS = ctx.days()
SWEEPS = (("off", "off"), ("open_am", "sweep_open"))
KEYS = ("ret", "mdd", "mdd_minute", "mdd_peak", "mdd_trough", "trough_cash", "trough_stock", "avg_exposure", "max_exposure",
        "buys", "sells", "time_sells", "time_loss_sells", "merges", "dep_days", "dep_cash", "dep_cap", "unaffordable",
        "end_shares", "final", "div_receivable", "fills", "fill_gt_barvol", "fill_gt_10pct", "neg_cash", "sweep_sells")
save = lambda rows, n: pd.DataFrame(rows).to_csv(f"{OUT}/{n}", index=False)

def grid_job(a):
    sweep, tag, rule = a
    core0 = ctx.cfg["design"]["core_pct"]
    cores = [int(np.floor(core0 * f + 0.5)) for f in (0.5, 0.75, 1.0, 1.25)]
    out = []
    for mult, core, cap, hold, vac, seed in itertools.product((0.75, 1.0, 1.5, 2.0), cores, (40, 60, 80, 100), HOLDS, (True, False), SEEDS):
        m, _, _ = ctx.run(DAYS, ctx.design_p(seed, rule, sweep, mult, core, cap, vac), hold)
        out.append(dict(sweep=tag, mult=mult, core_pct=core, cap=cap, hold=hold, vacuum=vac, seed=seed, rule=rule, **{k: m[k] for k in KEYS}))
    return out

def design_stage():
    des, trades, equity, divlog = [], [], [], []
    for (sw, tag), hold, seed, rule in itertools.product(SWEEPS, HOLDS, SEEDS, RULES):
        m, curve, s = ctx.run(DAYS, ctx.design_p(seed, rule, sw), hold, log=True)
        key = dict(sweep=tag, hold=hold, seed=seed, rule=rule)
        des.append(dict(**key, **m))
        trades += [dict(**key, date=l[0], kind=l[1], side=l[2], qty=l[3], price=l[4], x=l[5], y=l[6]) for l in s.log]
        equity += [dict(**key, date=r[0], equity=r[1], cash=r[2], stock=r[3]) for r in curve]
        divlog += [dict(**key, date=a, qty=b, per_share=q, amount=z) for a, b, q, z in s.divlog]
    save(des, "design.csv"); save(trades, "design_trades.csv"); save(equity, "design_equity.csv"); save(divlog, "dividends.csv")
    tw, tt, te = [], [], []
    d = ctx.cfg["design"]
    for n, capm, seed, rule in itertools.product((3, 5, 10), ("design", "100"), SEEDS, RULES):
        cap = d["cap"] if capm == "design" else 100
        t = v50.Tower(seed, cap, 0.6 * d["core_pct"] / 100, n, rule, ctx.etf, divs=ctx.divs)
        curve, mmdd = t.run(DAYS)
        eq = np.array([r[1] for r in curve]); pk = np.maximum.accumulate(np.maximum(eq, seed))
        key = dict(n=n, cap_mode=capm, cap=cap, seed=seed, rule=rule)
        tw.append(dict(**key, final=eq[-1], ret=eq[-1] / seed - 1, mdd=float(np.max(1 - eq / pk)), mdd_minute=mmdd,
                       avg_exposure=float(np.mean([r[3] / r[1] for r in curve])), end_shares=t.shares, locked_shares=t.lq, **t.st))
        tt += [dict(**key, date=l[0], side=l[1], qty=l[2], price=l[3], x=l[4], tax=l[5]) for l in t.log]
        te += [dict(**key, date=r[0], equity=r[1], cash=r[2], stock=r[3]) for r in curve]
    save(tw, "tower.csv"); save(tt, "tower_trades.csv"); save(te, "tower_equity.csv")

def table2_stage():
    rows, tr, eqs = [], [], []
    yrs = span_years(DAYS)
    for (sw, tag), seed, rule, core in itertools.product(SWEEPS, (1_000_000, 20_000_000), RULES, CORES):
        m, curve, s = ctx.run(DAYS, ctx.table_p(core, seed, rule, sw), 0, log=True)
        key = dict(sweep=tag, seed=seed, rule=rule, core=core)
        rows.append(dict(**key, seed_pct=core * 0.6, mag=1 / (core * 0.6 / 100), cagr=(m["final"] / seed) ** (1 / yrs) - 1,
                         block=m["dep_cash"] + m["dep_cap"], **{k: m[k] for k in KEYS}))
        tr += [dict(**key, date=l[0], kind=l[1], side=l[2], qty=l[3], price=l[4], x=l[5], y=l[6]) for l in s.log]
        eqs += [dict(**key, date=r[0], equity=r[1], cash=r[2], stock=r[3]) for r in curve]
    save(rows, "table2.csv"); save(tr, "table2_trades.csv"); save(eqs, "table2_equity.csv")
    save([dict(basis=b, **buyhold(DAYS, seed, dv)) for seed in (1_000_000, 20_000_000, 60_000_000, 200_000_000)
          for b, dv in (("with_div", ctx.divs), ("price_only", {}))], "buyhold.csv")

def tenf_variants(days, divs, tag):
    S, F, T, C, TC = [], [], [], [], []
    for (sw, st), rule, (gname, frac), forever in itertools.product(SWEEPS, RULES, (("r1", 0.01), ("r7", 0.08)), (False, True)):
        p = ctx.table_p(19.0, 1_000_000, rule, sw)
        summ, fs, tr, cu, tc = run10(days, p, ctx.etf, divs, frac, forever)
        key = dict(variant=tag, sweep=st, rule=rule, gate=gname, after_1y="hold_forever" if forever else "sell_after_1y")
        S.append(dict(**key, **summ))
        F += [dict(**key, **r) for r in fs]; T += [dict(**key, **r) for r in tr]
        C += [dict(**key, **r) for r in cu]; TC += [dict(**key, **r) for r in tc]
    return S, F, T, C, TC

def tenf_stage():
    for rows, n in zip(tenf_variants(DAYS, ctx.divs, "base"), ("tenf_summary", "tenf_f", "tenf_trades", "tenf_f_equity", "tenf_equity")):
        save(rows, n + ".csv")

def sens_stage():
    div5 = {**ctx.divs, **ctx.cfg["dividends_sensitivity_extra"]}
    variants = [("base", DAYS, ctx.divs, "off"), ("sweep_open", DAYS, ctx.divs, "open_am"),
                ("label_raw", ctx.days(shift=False), ctx.divs, "off"), ("drop_zero_vol", ctx.days(drop_zero=True), ctx.divs, "off"),
                ("div_add_2025", DAYS, div5, "off"), ("div_none", DAYS, {}, "off")]
    rows, f10 = [], []
    for name, days, dv, sw in variants:
        for hold, seed, rule in itertools.product(HOLDS, SEEDS, RULES):
            m, _, _ = ctx.run(days, ctx.design_p(seed, rule, sw), hold, divs=dv)
            rows.append(dict(variant=name, set="design", hold=hold, seed=seed, rule=rule, core=ctx.cfg["design"]["core_pct"], **{k: m[k] for k in KEYS}))
        for core, rule in itertools.product(CORES, RULES):
            m, _, _ = ctx.run(days, ctx.table_p(core, 1_000_000, rule, sw), 0, divs=dv)
            rows.append(dict(variant=name, set="table2", hold=0, seed=1_000_000, rule=rule, core=core, **{k: m[k] for k in KEYS}))
        for rule, (g, frac) in itertools.product(RULES, (("r1", .01), ("r7", .08))):
            summ = run10(days, ctx.table_p(19.0, 1_000_000, rule, sw), ctx.etf, dv, frac)[0]
            f10.append(dict(variant=name, rule=rule, gate=g, **summ))
    save(rows, "sensitivity.csv"); save(f10, "sensitivity_10f.csv")

if __name__ == "__main__":
    print("days", len(DAYS), DAYS[0].date, DAYS[-1].date)
    if "grid" in STAGES:
        with Pool() as pool:
            parts = pool.map(grid_job, [(sw, tag, r) for (sw, tag) in SWEEPS for r in RULES], chunksize=1)
        save([r for p_ in parts for r in p_], "grid.csv")
        design_stage()
    if "table2" in STAGES: table2_stage()
    if "tenf" in STAGES: tenf_stage()
    if "sens" in STAGES: sens_stage()
    print("done", STAGES)
