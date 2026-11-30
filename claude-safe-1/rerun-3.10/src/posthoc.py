"""사후 진단(잠금 밖, 결과를 본 뒤 추가). 결론의 크기를 해석하기 위한 것.
A 겹치기: 기준선 일별 평가액 + KOFR 보유분 직접손익(매매경로 불변)  B 시드를 ±1% 흔든 0% 현금 vs KOFR 짝 비교
python3 posthoc.py <config475050> <csv475050> <config423160> <csv423160> <out>"""
import sys, json
import numpy as np, pandas as pd
from common import Ctx, span_years
from convert import convert
import intraday, v50
from safe import KSim
CFG, DATA, KCFG, KDATA, OUT = sys.argv[1:6]
ctx = Ctx(CFG, DATA); DAYS = ctx.days(); kc = json.load(open(KCFG))
k = convert(pd.read_csv(KDATA), ctx.cfg["late_days"], True)
k = k[(k.time.str[:8] >= ctx.cfg["start"]) & (k.time.str[:8] <= ctx.cfg["end"])].reset_index(drop=True)
KD = {d.date: d for d in v50.prepare(k, "475050", sorted(k.time.str[:8].unique()))[0]}
E = pd.read_csv(f"{OUT}/equity.csv"); S = pd.read_csv(f"{OUT}/safe_daily.csv"); T = pd.read_csv(f"{OUT}/trades_423160.csv"); V = pd.read_csv(f"{OUT}/div_423160.csv")
pick = lambda X: X[(X.rule == "open") & (X.variant == "base")]
b = E[(E.rule == "open") & (E.safe == "cash")].reset_index(drop=True)
flow = pd.Series(0.0, index=b.date)
for t in pick(T).itertuples():
    flow[t.date] += (-1 if t.side == "B" else 1) * t.qty * t.price - t.fee - t.tick
for t in pick(V).itertuples():
    flow[t.date] += t.amount
pnl = flow.cumsum().values + pick(S).kvalue.values
eq = b.equity.values + pnl
pk = np.maximum.accumulate(np.maximum(eq, 1e6)); mdd = float(np.max(1 - eq / pk)); ret = eq[-1] / 1e6 - 1
print(f"A 겹치기: ret={ret:.6f} mdd={mdd:.6f} ratio={ret/mdd:.4f} 직접손익={pnl[-1]:.1f}")
rows = []
for seed in range(990_000, 1_010_001, 2_000):
    p = ctx.table_p(19.0, seed, "open")
    for safe in ("cash", "kofr"):
        s = intraday.ISim(p, ctx.etf, "gate10", divs=ctx.divs) if safe == "cash" else KSim(p, ctx.etf, KD, kc["dividends"], divs=ctx.divs)
        c, _ = s.run(DAYS); m = v50.metrics(s, DAYS, c, 0.0)
        rows.append(dict(seed=seed, safe=safe, ret=m["ret"], mdd=m["mdd"], ratio=m["ret"] / m["mdd"], k_fund=sum(t["reason"] == "fund" for t in getattr(s, "ktr", []))))
R = pd.DataFrame(rows); R.to_csv(f"{OUT}/posthoc_seed.csv", index=False)
print(R.to_string())
W = R.pivot(index="seed", columns="safe", values=["ret", "mdd", "ratio"])
for c in ("ret", "mdd", "ratio"):
    d = W[c]["kofr"] - W[c]["cash"]
    print(f"B {c}: cash {W[c]['cash'].min():.5f}~{W[c]['cash'].max():.5f} / kofr {W[c]['kofr'].min():.5f}~{W[c]['kofr'].max():.5f} / 차이 min {d.min():.5f} med {d.median():.5f} max {d.max():.5f} / kofr>cash {(d>0).sum()}/{len(d)}")
