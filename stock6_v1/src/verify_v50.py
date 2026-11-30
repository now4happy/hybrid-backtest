"""원장 대조: v50/v30 을 import 하지 않고 원본 CSV + 거래 로그만으로 다시 계산.  python3 verify_v50.py <data> <out>"""
import sys, math
import numpy as np, pandas as pd
DATA, OUT = sys.argv[1:3]
rd = lambda f: pd.read_csv(f"{OUT}/{f}", dtype={"code": str, "date": str}, float_precision="round_trip")
ETF = ("475050", "229200")
HALT = {"20260408", "20260409", "20260410"}
DIV = {"475050": {"20260429": 60}, "010130": {"20251229": 20000, "20260520": 5000, "20260819": 5000, "20261118": 5000}}
CODES = ["042700", "010120", "108490", "103140", "028050", "475050", "000660", "039030", "010130"]
amap = rd("auction_map.csv")
close, bars, lo_hi = {}, {}, {}
for c in CODES:
    d = pd.read_csv(f"{DATA}/{c}_1m.csv", dtype={"time": str})
    d["date"], d["hm"] = d.time.str[:8], d.time.str[8:12].astype(int)
    if c == "475050":
        m = d.date < "20260429"
        for k in ("open", "high", "low", "close"):
            d.loc[m, k] = np.floor(d.loc[m, k] / 0.9938 / 5 + 0.5) * 5
    d = d[(d.date >= "20251104") & (d.date <= "20261126")]
    std = np.where(d.date.isin(["20251113", "20261119"]), 1630, 1530)
    ex = {r.date: r.bar for r in amap[amap.code == c].itertuples()}
    want = np.array([ex.get(x, s) for x, s in zip(d.date, std)])
    close[c] = d[d.hm.to_numpy() == want].set_index("date").close.to_dict()
    g = d.groupby("date"); lo_hi[c] = {x: (a, b) for x, a, b in zip(g.low.min().index, g.low.min(), g.high.max())}
CAL = sorted(set().union(*[set(close[c]) for c in CODES]))
assert len(CAL) == 261
fails, count = [], {}
def check(kind, tf, ef, keys, is_tower):
    T, E = rd(tf), rd(ef)
    tg = {k: v for k, v in T.groupby(keys)}
    for k, e in E.groupby(keys):
        key = dict(zip(keys, k)); c, seed = key["code"], key["seed"]
        t = tg.get(k, T.iloc[:0])
        byd = {x: v for x, v in t.groupby("date", sort=False)}
        cash, sh, recv, last = float(seed), 0, 0.0, None
        am_pending = []
        errs = []
        assert list(e.date) == CAL
        buys = []
        for row in e.itertuples():
            x = row.date
            for r in am_pending:                      # 전날 장후 체결
                cash += r.qty * r.price * (1 - 0.0007 - r.tax_); sh -= r.qty
            am_pending = []
            if x in DIV.get(c, {}):
                recv += sh * DIV[c][x]
            if c == "010120" and x in HALT and x in byd:
                errs.append("halt trade")
            for r in byd.get(x, t.iloc[:0]).itertuples():
                lo, hi = lo_hi[c][x]
                if not lo - 1e-6 <= r.price <= hi + 1e-6: errs.append(f"price range {x}")
                tax = (r.tax if is_tower else r.y) if r.side == "S" else 0.0
                if r.side == "S":
                    want = 0.0 if c in ETF else (0.0015 if x < "20260101" else 0.0020)
                    if abs(tax - want) > 1e-12: errs.append("tax")
                    if not is_tower and r.kind in ("sweep", "sweep_am") and r.price < r.x * 1.04 - 1e-6: errs.append("sweep below +4%")
                    if not is_tower and r.kind == "t1h" and r.price < r.x * 1.0 - 1e-6 and key.get("rule"): errs.append(f"t1h limit sell below cost {x}")
                    if is_tower and r.price < r.x * 1.10 - 1e-6: errs.append("tower tp")
                    if not is_tower and r.kind == "time":
                        N = key["hold"]
                        if not N or not any(CAL.index(x) - CAL.index(b) >= N for b in buys): errs.append("time sell age")
                    if not is_tower and r.kind == "sweep_am":
                        if c in ETF: errs.append("etf am")
                        am_pending.append(type("R", (), dict(qty=r.qty, price=r.price, tax_=tax)))
                        continue
                    cash += r.qty * r.price * (1 - 0.0007 - tax); sh -= r.qty
                else:
                    cash -= r.qty * r.price * 1.0007; sh += r.qty; buys.append(x)
                if sh < 0: errs.append("neg shares")
                if cash < -1e-3: errs.append("neg cash")
            if x in close[c]:
                last = close[c][x]
            px = last if last is not None else close[c][x]
            eq = cash + recv + sh * px
            if abs(eq - row.equity) > 1e-2: errs.append(f"equity {x} {eq - row.equity:.2f}"); break
        count[kind] = count.get(kind, 0) + 1
        if errs: fails.append((kind, k, errs[:3]))
check("sniper", "trades.csv", "equity.csv", ["code", "hold", "seed", "rule"], False)
check("tower", "tower_trades.csv", "tower_equity.csv", ["code", "n", "cap_mode", "seed", "rule"], True)
# 요약표 = 곡선
for sf, ef, keys in (("design.csv", "equity.csv", ["code", "hold", "seed", "rule"]), ("tower.csv", "tower_equity.csv", ["code", "n", "cap_mode", "seed", "rule"])):
    S, E = rd(sf).set_index(keys), rd(ef)
    for k, e in E.groupby(keys):
        q = e.equity.to_numpy(); pk = np.maximum.accumulate(np.maximum(q, k[keys.index("seed")]))
        if abs(np.max(1 - q / pk) - S.loc[k].mdd) > 1e-12: fails.append((sf, k, "mdd"))
    count[sf + " mdd"] = len(S)
G = rd("grid.csv"); D = rd("design.csv"); P_ = rd("design_params.csv").set_index("code"); S = rd("sensitivity.csv")
G1 = G[(G.mult == 1.0) & G.vacuum]
G1 = G1[(G1.core_pct == G1.code.map(P_.core_pct)) & (G1.cap == G1.code.map(P_.cap))]
K = ["code", "hold", "seed", "rule"]
M = D.merge(G1, on=K, suffixes=("", "_g")).merge(S[S.variant == "base"], on=K, suffixes=("", "_s"))
bad = sum(((M[c] != M[c + "_g"]) | (M[c] != M[c + "_s"])).sum() for c in ("ret", "mdd", "mdd_minute", "buys", "dep_days"))
count["design=grid=sens.base rows"] = len(M)
if bad or len(M) != len(D): fails.append(("consistency", bad, len(M)))
print(count); print("FAIL", len(fails)); 
for f in fails[:15]: print(f)
