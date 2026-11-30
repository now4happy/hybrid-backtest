"""python3 run_safe.py <config475050> <csv475050> <config423160> <csv423160> <v1_table2.csv> <out>"""
import sys, json, hashlib
from dataclasses import replace
import pandas as pd
from common import Ctx, RULES, span_years
import intraday
from safe import KSim
import v50

CFG, DATA, KCFG, KDATA, V1, OUT = sys.argv[1:7]
ctx, kctx = Ctx(CFG, DATA), None
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
kc = json.load(open(KCFG))
assert sha(DATA) == ctx.cfg["data_sha256"] and sha(KDATA) == kc["data_sha256"]
DAYS = ctx.days()
# 423160 도 같은 변환. Ctx 가 v50 전역을 바꾸므로 475050 days 를 만든 뒤에, 같은 설정(기간)으로 준비
from convert import convert
kdf = convert(pd.read_csv(KDATA), ctx.cfg["late_days"], True)
kdf = kdf[(kdf.time.str[:8] >= ctx.cfg["start"]) & (kdf.time.str[:8] <= ctx.cfg["end"])].reset_index(drop=True)
KD = {d.date: d for d in v50.prepare(kdf, "475050", sorted(kdf.time.str[:8].unique()))[0]}
assert sorted(KD) == [d.date for d in DAYS]
P0 = float(KD[DAYS[0].date].o[0])
SEED = 1_000_000
KDIV = kc["dividends"]
SECOND = [d for d, s in kc["dividend_sources"].items() if s.startswith("secondary")]
VARIANTS = dict(base={}, fee2x=dict(kfee=0.0014), tick5=dict(ktick=5.0), flat=dict(flat=P0), nozero=dict(nozero=True),
                flat_fee0=dict(flat=P0, kfee=0.0), nodiv=dict(_div={}), nodiv2=dict(_div={d: v for d, v in KDIV.items() if d not in SECOND}),
                grad_full=dict(grad_full=True), frac=dict(frac=True))

def one(rule, safe, variant="base"):
    p = ctx.table_p(19.0, SEED, rule)
    if safe == "cash":
        s = intraday.ISim(p, ctx.etf, "gate10", divs=ctx.divs)
    else:
        kw = dict(VARIANTS[variant]); div = kw.pop("_div", KDIV)
        s = KSim(p, ctx.etf, KD, div, divs=ctx.divs, **kw)
    curve, _ = s.run(DAYS)
    m = v50.metrics(s, DAYS, curve, 0.0)
    path = np.concatenate([x[1] for x in s.paths])
    pk = np.maximum.accumulate(np.maximum(path, SEED))
    cagr = (m["final"] / SEED) ** (1 / span_years(DAYS)) - 1
    ep = {}
    for x in s.short: ep.setdefault((x["date"], x["layers"], x["why"]), x)
    row = dict(rule=rule, safe=safe, variant=variant, final=m["final"], ret=m["ret"], cagr=cagr, mdd=m["mdd"], mdd_peak=m["mdd_peak"], mdd_trough=m["mdd_trough"],
               mdd_minute=float(np.max(1 - path / pk)), avg_exposure=m["avg_exposure"],
               avg_exposure_minute=float(np.mean(np.concatenate([x[2] for x in s.paths]))),
               buys=s.st["buys"], sell_layers=s.st["sells"], grads=s.st["grads"], max_layers=s.st["max_layers"],
               ret_over_mdd=m["ret"] / m["mdd"], calmar=cagr / m["mdd"], fees_475050=sum(f["qty"] * f["price"] * p.fee for f in s.fills),
               end_shares=m["end_shares"], neg_cash=s.st["neg_cash"], core_deficit=s.st["core_deficit"],
               **{f"{w}_bars": sum(x["why"] == w for x in s.short) for w in ("cash", "cap", "lt1share")},
               **{f"{w}_episodes": sum(k[2] == w for k in ep) for w in ("cash", "cap", "lt1share")},
               **{f"{w}_amount": sum(v["intended"] for k, v in ep.items() if k[2] == w) for w in ("cash", "cap", "lt1share")})
    if safe == "kofr":
        T = s.ktr
        buy = [t for t in T if t["side"] == "B"]; sell = [t for t in T if t["side"] == "S"]
        gb, gs = sum(t["qty"] * t["price"] for t in buy), sum(t["qty"] * t["price"] for t in sell)
        dist = sum(x["amount"] for x in s.kdivlog)
        cost = sum(t["fee"] + t["tick"] for t in T)
        endv = s.kq * s.kpx
        row.update(k_buys=len(buy), k_sells=len(sell), k_buy_qty=sum(t["qty"] for t in buy), k_sell_qty=sum(t["qty"] for t in sell),
                   k_buy_amount=gb, k_sell_amount=gs, k_cost=cost, k_dist=dist, k_price_pnl=gs + endv - gb,
                   k_net=gs + endv - gb + dist - cost, k_end_qty=s.kq, k_end_value=endv,
                   k_fund_sells=sum(t["reason"] == "fund" for t in sell), k_fund_gap=sum(t["funded"] for t in sell),
                   k_fund_gross=sum(t["qty"] * t["price"] for t in sell if t["reason"] == "fund"),
                   k_blocked_sell=s.kst["blocked_sell"], k_blocked_rebal=s.kst["blocked_rebal"],
                   k_avg_value_share=float(np.mean([k["kvalue"] / c[1] for k, c in zip(s.kdaily, curve)])))
    return row, curve, s, list(ep.values())

import numpy as np
rows, fills, kt, kdv, eqs, daily, shorts = [], [], [], [], [], [], []
jobs = [(r, "cash", "base") for r in RULES] + [(r, "kofr", "base") for r in RULES] + [("open", "kofr", v) for v in VARIANTS if v != "base"]
for rule, safe, v in jobs:
    row, curve, s, ep = one(rule, safe, v)
    rows.append(row); key = dict(rule=rule, safe=safe, variant=v)
    fills += [dict(**key, **f) for f in s.fills]; shorts += [dict(**key, **x) for x in ep]
    eqs += [dict(**key, date=c[0], equity=c[1], cash=c[2], stock=c[3]) for c in curve]
    if safe == "kofr":
        kt += [dict(**key, **t) for t in s.ktr]; kdv += [dict(**key, **t) for t in s.kdivlog]; daily += [dict(**key, **t) for t in s.kdaily]
T = pd.DataFrame(rows)
for n, x in (("table2.csv", T), ("fills_475050.csv", pd.DataFrame(fills)), ("trades_423160.csv", pd.DataFrame(kt)),
             ("div_423160.csv", pd.DataFrame(kdv)), ("equity.csv", pd.DataFrame(eqs)), ("safe_daily.csv", pd.DataFrame(daily)),
             ("cash_short.csv", pd.DataFrame(shorts, columns="rule safe variant date signal_hm why kind layers intended avail price".split()))):
    x.to_csv(f"{OUT}/{n}", index=False)

# KOFR 데이터 검증
raw = pd.read_csv(KDATA); raw2 = pd.read_csv(DATA)
def stats(x, end=None):
    if end: x = x[x.timestamp.str[:10] <= end]
    g = x.groupby(x.timestamp.str[:10]); cl = g.close.last(); r = cl.pct_change().dropna()
    y = (pd.Timestamp(cl.index[-1]) - pd.Timestamp(cl.index[0])).days / 365.25
    return dict(bars=len(x), days=len(cl), first=x.timestamp.iloc[0], last=x.timestamp.iloc[-1], zero_vol_bars=int((x.volume == 0).sum()),
                first_close=int(cl.iloc[0]), last_close=int(cl.iloc[-1]), price_cagr=(cl.iloc[-1] / cl.iloc[0]) ** (1 / y) - 1,
                price_mdd=float((1 - cl / cl.cummax()).max()), daily_min=r.min(), daily_max=r.max(), daily_std=r.std())
end = "2026-11-26"
cl = raw[raw.timestamp.str[:10] <= end]; cl = cl.groupby(cl.timestamp.str[:10]).close.last()
tr, peak, series = 1.0, 1.0, [1.0]
for i in range(1, len(cl)):
    tr *= (cl.iloc[i] + KDIV.get(cl.index[i].replace("-", ""), 0)) / cl.iloc[i - 1]; series.append(tr)
series = pd.Series(series)
y = (pd.Timestamp(cl.index[-1]) - pd.Timestamp(cl.index[0])).days / 365.25
drops = [k.replace("-", "") for k, v in cl.diff().items() if v < -50]
info = dict(kofr_full=stats(raw), kofr_period=stats(raw, end), stock_period=stats(raw2, end),
            same_timestamps=bool(len(raw) == len(raw2) and (raw.timestamp.values == raw2.timestamp.values).all()),
            tr_cagr=series.iloc[-1] ** (1 / y) - 1, tr_mdd=float((1 - series / series.cummax()).max()),
            drops_over_50won=drops, drops_match_exdates=drops == sorted(KDIV), p0_open=P0)
json.dump(info, open(f"{OUT}/kofr_data.json", "w"), indent=1, default=float)

v1 = pd.read_csv(V1); v1 = v1[(v1.variant == "base") & (v1["mode"] == "gate10") & (v1.core == 19.0)].set_index("rule")
bad = 0
for r in RULES:
    a = T[(T.rule == r) & (T.safe == "cash")].iloc[0]; b = v1.loc[r]
    diff = max(abs(a[k] - b[k]) for k in ("ret", "mdd", "mdd_minute"))
    good = diff <= 1e-9 and a.buys == b.buys and a.sell_layers == b.sell_layers
    bad += not good
    print("PASS" if good else "FAIL", "기준선 회귀", r, f"diff={diff:.2e}", a.buys, a.sell_layers)
a = T[(T.rule == "open") & (T.safe == "cash")].iloc[0]; z = T[T.variant == "flat_fee0"].iloc[0]
diff = max(abs(a[k] - z[k]) for k in ("final", "mdd", "mdd_minute"))
good = diff <= 1e-6 and a.buys == z.buys; bad += not good
print("PASS" if good else "FAIL", "flat_fee0 = 기준선", f"diff={diff:.2e}")
print("done", len(T), "regression_fail", bad); sys.exit(bad > 0)
