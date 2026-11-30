"""원장 대조: 엔진(v30/v50/tenf)을 import 하지 않고 원본 CSV + 거래 로그로 다시 계산. python3 verify.py <config> <toss_csv> <out>"""
import sys, json
import numpy as np, pandas as pd
cfg = json.load(open(sys.argv[1])); D, O = sys.argv[2], sys.argv[3]
raw = pd.read_csv(D); raw["date"] = raw.timestamp.str[:10].str.replace("-", ""); raw["hm"] = (raw.timestamp.str[11:13] + raw.timestamp.str[14:16]).astype(int)
raw = raw[(raw.date >= cfg["start"]) & (raw.date <= cfg["end"])]
late = raw.date.isin(cfg["late_days"])
close = raw[raw.hm == np.where(late, 1630, 1530)].set_index("date").close.to_dict()
G = raw.groupby("date"); lo, hi = G.low.min().to_dict(), G.high.max().to_dict()
CAL = sorted(close); DIV = cfg["dividends"]
rd = lambda f: pd.read_csv(f"{O}/{f}", dtype={"date": str}, float_precision="round_trip")
fails, counts = [], {}
def ledger(name, t, e, keys, seedf, eqcol="equity"):
    tg = {k: v for k, v in t.groupby(keys)} if len(t) else {}
    for k, ev in e.groupby(keys):
        seed = seedf(dict(zip(keys, k))); tr = tg.get(k, t.iloc[:0]); by = {x: v for x, v in tr.groupby("date", sort=False)}
        cash, sh, recv, err = float(seed), 0, 0.0, []
        full = list(ev.date)
        if full != CAL[len(CAL) - len(full):]: err.append("calendar")
        for row in ev.itertuples():
            x = row.date
            if x in DIV: recv += sh * DIV[x]
            for r in by.get(x, tr.iloc[:0]).itertuples():
                if not lo[x] - 1e-6 <= r.price <= hi[x] + 1e-6: err.append(f"price {x} {r.price}")
                tax = 0.0 if cfg["etf"] else (0.0015 if x < "20260101" else 0.0020)
                if r.side == "S": cash += r.qty * r.price * (0.9993 - tax); sh -= r.qty
                else: cash -= r.qty * r.price * 1.0007; sh += r.qty
                if sh < 0 or cash < -1e-3: err.append(f"neg {x}")
            if abs(cash + recv + sh * close[x] - getattr(row, eqcol)) > 1e-2: err.append(f"equity {x}"); break
        counts[name] = counts.get(name, 0) + 1
        if err: fails.append((name, k, err[:3]))
K = ["sweep", "hold", "seed", "rule"]
ledger("design", rd("design_trades.csv"), rd("design_equity.csv"), K, lambda k: k["seed"])
K2 = ["sweep", "seed", "rule", "core"]
ledger("table2", rd("table2_trades.csv"), rd("table2_equity.csv"), K2, lambda k: k["seed"])
ledger("tower", rd("tower_trades.csv"), rd("tower_equity.csv"), ["n", "cap_mode", "seed", "rule"], lambda k: k["seed"])
KT = ["variant", "sweep", "rule", "gate", "after_1y", "f"]
ledger("tenf_F", rd("tenf_trades.csv"), rd("tenf_f_equity.csv"), KT, lambda k: 1_000_000)
# 요약표 = 곡선
for sf, ef, keys in (("design.csv", "design_equity.csv", K), ("table2.csv", "table2_equity.csv", K2)):
    S = rd(sf).set_index(keys)
    for k, e in rd(ef).groupby(keys):
        seed = k[keys.index("seed")]; q = e.equity.to_numpy(); pk = np.maximum.accumulate(np.maximum(q, seed))
        if abs(np.max(1 - q / pk) - S.loc[k].mdd) > 1e-12 or abs(q[-1] / seed - 1 - S.loc[k].ret) > 1e-9: fails.append((sf, k, "summary"))
    counts[sf] = len(S)
# 설계안 = 격자
g, ds = rd("grid.csv"), rd("design.csv"); d = cfg["design"]
g1 = g[(g.mult == 1.0) & (g.core_pct == d["core_pct"]) & (g.cap == d["cap"]) & g.vacuum]
M = ds.merge(g1, on=K, suffixes=("", "_g"))
bad = int(sum((M[c] != M[c + "_g"]).sum() for c in ("ret", "mdd", "buys", "dep_days")))
counts["design=grid"] = len(M)
if bad or len(M) != len(ds): fails.append(("design=grid", bad, len(M)))
# 매수보유 독립 계산
bh = rd("buyhold.csv")
for r in bh[bh.basis == "with_div"].itertuples():
    q = int(r.seed // (close[CAL[0]] * 1.0007)); cash = r.seed - q * close[CAL[0]] * 1.0007; recv = 0.0; pk = r.seed; m = 0.0
    for x in CAL:
        if x in DIV and x > CAL[0]: recv += q * DIV[x]
        v = cash + q * close[x] + recv; pk = max(pk, v); m = max(m, 1 - v / pk)
    if abs(v / r.seed - 1 - r.ret) > 1e-9 or abs(m - r.mdd) > 1e-9: fails.append(("buyhold", r.seed))
    counts["buyhold"] = counts.get("buyhold", 0) + 1
# 사후안: 완성 전 매도 0, 완성 후 추가 매수 0, 1년 내 매도 0
try:
    F, T = rd("posthoc_tenf_f.csv"), rd("posthoc_tenf_trades.csv")
    for r in F.itertuples():
        t = T[(T.rule == r.rule) & (T.gate == r.gate) & (T.after_1y == r.after_1y) & (T.f == r.f)]
        done = None if pd.isna(r.done) else str(int(r.done))
        s = t[t.side == "S"]
        if done is None and len(s): fails.append(("posthoc sell before done", r.f))
        if done:
            un = (pd.Timestamp(done) + pd.Timedelta(days=365)).strftime("%Y%m%d")
            if (t[t.side == "B"].date > done).any() or (s.date < un).any() or (r.after_1y == "hold_forever" and len(s)): fails.append(("posthoc lock", r.f))
        counts["posthoc_F_rules"] = counts.get("posthoc_F_rules", 0) + 1
except FileNotFoundError:
    pass
print(counts); print("FAIL", len(fails))
for f in fails[:15]: print(f)
sys.exit(1 if fails else 0)
