"""python3 run_v4.py <data> <v2 out> <v3 out> <out>  : 10개 변형 x 36, K14(out/) 와 내림 없음(out/posthoc_raw/)"""
import sys, itertools, datetime
import pandas as pd, v30
from v30 import P
DATA, V2, V3, OUT = sys.argv[1:5]
stamp = lambda: datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
open(f"{OUT}/run_time.txt", "w").write(f"run_start {stamp()}\n")
T = {"000660": False, "005930": False, "229200": True}
days = {t: v30.prepare(pd.read_csv(f"{DATA}/{t}_1m.csv", dtype={"time": str})) for t in T}
OLD = ["off"] + [f"{a}-{r}" for a in "BS" for r in ("open", "reach", "through")]
VARS = OLD + [f"BS-{r}" for r in ("open", "reach", "through")]
def kw_of(v):
    if v == "off": return {}
    side, r = v.split("-")
    return {k: r for ch, k in (("B", "buy_limit"), ("S", "sell_limit")) if ch in side}
NAMES = ("results", "trades", "equity", "limit_events")
lines = []
for sub, tick in (("", True), ("posthoc_raw", False)):
    acc = {n: [] for n in NAMES}
    for v, t, seed, mode, vac in itertools.product(VARS, T, (20_000_000, 60_000_000, 200_000_000), ("simple", "compound"), (True, False)):
        key = dict(variant=v, code=t, seed=seed, mode=mode, vacuum=vac)
        m, c, s = v30.run(days[t], P(seed=seed, mode=mode, vacuum=vac, limit_tick=tick, **kw_of(v)), T[t], log=True)
        acc["results"].append(dict(**key, core_pct=19.0, cap=100.0, **m, excluded_depletion=m["dep_days"] > 0, seed_short=m["unaffordable"] > 0))
        acc["trades"] += [dict(**key, date=l[0], kind=l[1], side=l[2], qty=l[3], price=l[4], x=l[5], y=l[6]) for l in s.log]
        acc["equity"] += [dict(**key, date=r[0], equity=r[1], cash=r[2], stock=r[3]) for r in c]
        acc["limit_events"] += [dict(**key, **{("order_kind" if k == "kind" else k): x for k, x in e.items()}) for e in s.events]
    d = f"{OUT}/{sub}".rstrip("/")
    for n in NAMES:
        df = pd.DataFrame(acc[n]); df.to_csv(f"{d}/{n}.csv", index=False)
        # 회귀: off/B/S = v3 (CSV 원문 줄 대조. variant 는 첫 열)
        txt = lambda f: open(f).read().splitlines()
        new, old = txt(f"{d}/{n}.csv"), txt(f"{V3}/{sub + '/' if sub else ''}{n}.csv")
        part = [new[0]] + [l for l in new[1:] if l.split(",", 1)[0] in OLD]
        lines.append(f"{'SAME' if part == old else 'DIFF'} v3 {sub or 'K14'}/{n}.csv (off,B,S) rows={len(old)-1}; v4 total rows={len(new)-1}")
    # off = v2: v3 에서 off 가 v2 와 같음을 확인한 열을 값 그대로 대조
    for n, vf in (("results", "baseline"), ("trades", "baseline_trades"), ("equity", "baseline_equity")):
        rd = lambda f: pd.read_csv(f, dtype={"code": str, "date": str}, float_precision="round_trip")
        old, new = rd(f"{V2}/{vf}.csv"), rd(f"{d}/{n}.csv")
        new = new[new.variant == "off"].reset_index(drop=True)[list(old.columns)]
        bad = [c for c in old.columns if not ((new[c] == old[c]) | (new[c].isna() & old[c].isna())).all()]
        lines.append(f"{'SAME' if len(new) == len(old) and not bad else 'DIFF ' + str(bad)} v2 {vf}.csv vs {sub or 'K14'} off rows={len(old)} cols={len(old.columns)}")
open(f"{OUT}/regression_log.txt", "w").write("\n".join(lines) + "\n")
open(f"{OUT}/run_time.txt", "a").write(f"run_end {stamp()}\n")
print("\n".join(lines))
