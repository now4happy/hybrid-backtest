"""python3 run_intraday.py <config> <toss_csv> <out>"""
import sys, hashlib, itertools
import pandas as pd
from common import Ctx, RULES, span_years
from intraday import run, minute, MODES

CFG, DATA, OUT = sys.argv[1:4]
ctx = Ctx(CFG, DATA)
assert hashlib.sha256(open(DATA, "rb").read()).hexdigest() == ctx.cfg["data_sha256"]
CORES, SEED, FEE = (15.0, 19.0, 25.0, 28.0), 1_000_000, 0.0007
DAYS = ctx.days()
save = lambda rows, n: pd.DataFrame(rows).to_csv(f"{OUT}/{n}", index=False)

def one(days, core, rule, mode, variant="base"):
    from dataclasses import replace
    p = ctx.table_p(core, SEED, rule)
    if variant == "fee2x": p = replace(p, fee=0.0014)
    fill = {"nozero": "nozero", "le_vol": "le_vol", "le_10pct": "le_10pct"}.get(variant, "all")
    m, curve, s = run(days, p, ctx.etf, ctx.divs, mode, fill, 5.0 if variant == "tick5" else 0.0)
    yrs = span_years(days)
    cagr = (m["final"] / SEED) ** (1 / yrs) - 1
    reentry, last_sell = 0, None
    for f in s.fills:
        t = (f["date"], minute(f["fill_hm"]))
        if f["side"] == "S": last_sell = t
        elif last_sell and last_sell[0] == t[0] and t[1] - last_sell[1] <= 10: reentry += 1
    fees = sum(f["qty"] * f["price"] * p.fee for f in s.fills)
    ep = {}
    for x in s.short: ep.setdefault((x["date"], x["layers"], x["why"]), x)
    row = dict(variant=variant, rule=rule, mode=mode, core=core, final=m["final"], ret=m["ret"], cagr=cagr, mdd=m["mdd"],
               mdd_minute=m["mdd_minute"], avg_exposure=m["avg_exposure"], avg_exposure_minute=m["avg_exposure_minute"],
               buys=m["buys"], sell_layers=m["sells"], sell_events=len({(f["date"], f["fill_hm"]) for f in s.fills if f["side"] == "S"}),
               ret_over_mdd=m["ret"] / m["mdd"], calmar=cagr / m["mdd"], ret_over_mdd_minute=m["ret"] / m["mdd_minute"],
               fees=fees, short_reentry=reentry, trade_days=len({f["date"] for f in s.fills}),
               buy_unfilled_bars=m["buy_unfilled"], sell_unfilled_bars=m["sell_unfilled"], partial_fills=0,
               volume_blocked_bars=len(s.blocked), zero_vol_fills=sum(f["bar_volume"] <= 0 for f in s.fills),
               fill_gt_barvol=m["fill_gt_barvol"], fill_gt_10pct=m["fill_gt_10pct"], merges=m["merges"], max_layers=m["max_layers"],
               grads=m["grads"], end_shares=m["end_shares"], div_receivable=m["div_receivable"], neg_cash=m["neg_cash"], core_deficit=m["core_deficit"],
               **{f"{w}_bars": sum(x["why"] == w for x in s.short) for w in ("cash", "cap", "lt1share")},
               **{f"{w}_episodes": sum(k[2] == w for k in ep) for w in ("cash", "cap", "lt1share")},
               **{f"{w}_amount": sum(v["intended"] for k, v in ep.items() if k[2] == w) for w in ("cash", "cap", "lt1share")})
    return row, curve, s, list(ep.values())

rows, fills, eqs, shorts = [], [], [], []
for rule, core, mode in itertools.product(RULES, CORES, MODES):
    r, curve, s, ep = one(DAYS, core, rule, mode)
    key = dict(rule=rule, mode=mode, core=core)
    rows.append(r); fills += [dict(**key, **f) for f in s.fills]; shorts += [dict(**key, **x) for x in ep]
    eqs += [dict(**key, date=c[0], equity=c[1], cash=c[2], stock=c[3]) for c in curve]
save(rows, "table2_intraday.csv"); save(fills, "fills.csv"); save(eqs, "equity.csv")
pd.DataFrame(shorts, columns="rule mode core date signal_hm why kind layers intended avail price".split()).to_csv(f"{OUT}/cash_short.csv", index=False)

raw = ctx.days(shift=False)
sens = [one(raw if v == "label_raw" else DAYS, core, "open", mode, v)[0]
        for v, core, mode in itertools.product(("nozero", "le_vol", "le_10pct", "tick5", "fee2x", "label_raw"), CORES, MODES)]
save(sens, "sensitivity.csv")

# v1 대비 최초 분기
F = pd.DataFrame(fills); div, led = [], []
K = ["date", "signal_hm", "side", "qty", "price"]
for core, mode in itertools.product(CORES, ("intra", "gate10")):
    a = F[(F.rule == "open") & (F.core == core) & (F["mode"] == "t1h")].reset_index(drop=True)
    b = F[(F.rule == "open") & (F.core == core) & (F["mode"] == mode)].reset_index(drop=True)
    n = next((i for i in range(min(len(a), len(b))) if tuple(a.loc[i, K]) != tuple(b.loc[i, K])), min(len(a), len(b)))
    for side, x in (("t1h", a), (mode, b)):
        div.append(dict(compare=mode, core=core, index=n, which=side, **x.loc[n].drop(["rule", "mode", "core"]).to_dict()))
    cut = max(a.loc[n, "date"], b.loc[n, "date"])
    for x in (a, b):
        led += x[x.date <= cut].to_dict("records")
save(div, "first_divergence.csv"); save(led, "divergence_ledger.csv")
print("done", len(rows), len(sens))
