"""python3 interaction.py <data> <out> : I = BS-B-S+off. out/interaction.csv, out/interaction_cases.csv
다름 사례는 매도 지정가 사건의 직접 효과(수량 x 가격차)로 d(S), d(BS)-d(B) 가 재구성되는지 확인"""
import sys
import pandas as pd
DATA, OUT = sys.argv[1:3]
K = ["code", "seed", "mode", "vacuum"]
rd = lambda n: pd.read_csv(f"{OUT}/{n}.csv", dtype={"code": str, "date": str})
R, E, T = rd("results"), rd("limit_events"), rd("trades")
RI = R.set_index(["variant", *K])
FEE = 0.0007
last_close = {}
for t in R.code.unique():
    d = pd.read_csv(f"{DATA}/{t}_1m.csv", dtype={"time": str}); d = d[(d.time.str[:8] == "20261126") & (d.time.str[8:12].astype(int) < 1540)]
    last_close[t] = d.close.iloc[-1]
def pick(df, v, ix):
    m = df.variant == v
    for k, x in zip(K, ix): m &= df[k] == x
    return df[m]
def direct(v, ix):
    """매도 지정가 사건 하나하나의 직접 효과 (229200 은 매도세 0)"""
    out = []
    for e in pick(E, v, ix).itertuples():
        if e.side != "S": continue
        if pd.isna(e.fill):
            val = e.qty * (last_close[e.code] - e.o * (1 - FEE)) if e.date == "20261126" else float("nan")
        else:
            val = e.qty * (e.fill - e.o) * (1 - FEE)
        out.append((e.date, e.hm, "unfilled" if pd.isna(e.fill) else "at_limit", e.qty, e.limit, e.o, e.fill, val))
    return out
rows, cases = [], []
for r in ("open", "reach", "through"):
    vs = ["off", f"B-{r}", f"S-{r}", f"BS-{r}"]
    for ix in RI.loc["off"].index:
        o, b, s, bs = (RI.loc[(v, *ix)] for v in vs)
        row = dict(rule=r, **dict(zip(K, ix)), excluded=bool(any(x.dep_days > 0 for x in (o, b, s, bs))),
                   incomparable=bool(any(x.unaffordable > 0 for x in (o, b, s, bs))))
        for col, name in (("buy_unfilled", "buy_unf"), ("sell_unfilled", "sell_unf"), (None, "unf"), ("final", "final"), ("mdd_close", "mdd_close"), ("mdd_minute", "mdd_minute")):
            g = (lambda x: x.buy_unfilled + x.sell_unfilled) if col is None else (lambda x: x[col])
            dB, dS, dBS = g(b) - g(o), g(s) - g(o), g(bs) - g(o)
            row.update({f"{name}_off": g(o), f"{name}_B": g(b), f"{name}_S": g(s), f"{name}_BS": g(bs), f"{name}_I": dBS - dB - dS})
        rows.append(row)
        if abs(row["final_I"]) > 0.5:
            es, ebs = direct(f"S-{r}", ix), direct(f"BS-{r}", ix)
            dS, dBSB = s.final - o.final, bs.final - b.final
            first = {}
            for other in (f"B-{r}", f"S-{r}"):
                cols = ["date", "kind", "side", "qty", "price"]
                x, y = pick(T, f"BS-{r}", ix)[cols].values.tolist(), pick(T, other, ix)[cols].values.tolist()
                i = next((i for i, (p, q) in enumerate(zip(x, y)) if p != q), None if len(x) == len(y) else min(len(x), len(y)))
                first[other[:1]] = "same" if i is None else f"{x[i] if i < len(x) else '-'} vs {y[i] if i < len(y) else '-'}"
            cases.append(dict(rule=r, **dict(zip(K, ix)), final_I=row["final_I"], incomparable=row["incomparable"],
                dS=dS, dS_events=sum(v[-1] for v in es), dBS_minus_dB=dBSB, dBS_events=sum(v[-1] for v in ebs),
                S_events=";".join(f"{v[0]} {v[2]} qty={v[3]}" for v in es), BS_events=";".join(f"{v[0]} {v[2]} qty={v[3]}" for v in ebs),
                resid=(dBSB - sum(v[-1] for v in ebs)) - (dS - sum(v[-1] for v in es)),
                first_diff_vs_B=first["B"], first_diff_vs_S=first["S"]))
pd.DataFrame(rows).to_csv(f"{OUT}/interaction.csv", index=False)
pd.DataFrame(cases).to_csv(f"{OUT}/interaction_cases.csv", index=False)
print(len(rows), "rows;", len(cases), "cases")
for c in cases:
    print(c["rule"], c["seed"], c["vacuum"], "I=%.1f dS=%.1f ev=%.1f | dBS-dB=%.1f ev=%.1f resid=%.3f" % (c["final_I"], c["dS"], c["dS_events"], c["dBS_minus_dB"], c["dBS_events"], c["resid"]))
    if c["vacuum"]: print("   S :", c["S_events"], "\n   BS:", c["BS_events"], "\n   vsB:", c["first_diff_vs_B"], "\n   vsS:", c["first_diff_vs_S"])
