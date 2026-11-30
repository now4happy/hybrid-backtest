"""Part 1 데이터 검증. python3 validate.py <config> <toss_csv> <out> [summary.json]"""
import sys, json, hashlib
import numpy as np, pandas as pd
cfg = json.load(open(sys.argv[1])); path, out = sys.argv[2], sys.argv[3]
d = pd.read_csv(path); d["date"] = d.timestamp.str[:10].str.replace("-", ""); d["hm"] = (d.timestamp.str[11:13] + d.timestamp.str[14:16]).astype(int)
R = {}
R["sha256"] = hashlib.sha256(open(path, "rb").read()).hexdigest(); R["sha256_match"] = R["sha256"] == cfg["data_sha256"]
R.update(rows=len(d), days=d.date.nunique(), first=d.timestamp.iloc[0], last=d.timestamp.iloc[-1], dup=int(d.timestamp.duplicated().sum()), sorted=bool(d.timestamp.is_monotonic_increasing))
px = d[["open", "high", "low", "close"]]
R["ohlc_invalid"] = int(((d.high < px.max(axis=1)) | (d.low > px.min(axis=1)) | (px <= 0).any(axis=1)).sum())
R["off_5won_rows"] = int((px % 5 != 0).any(axis=1).sum()); off = d[(px % 5 != 0).any(axis=1)]
R["off_5won_first_date"] = off.date.min() if len(off) else None
R["zero_volume_rows"] = int((d.volume == 0).sum())
R["off_5won_close_at_auction"] = int((d[d.hm.isin([1530, 1630])].close % 5 != 0).sum())
g = d.groupby("date"); n = g.size()
R["bars_per_day"] = {int(k): int(v) for k, v in n.value_counts().items()}
R["short_days"] = {k: int(v) for k, v in n[n != n.mode()[0]].items()}
R["first_bar"] = {int(k): int(v) for k, v in g.hm.first().value_counts().items()}
R["last_bar"] = {int(k): int(v) for k, v in g.hm.last().value_counts().items()}
late = d.date.isin(cfg["late_days"])
auc = d[d.hm == np.where(late, 1630, 1530)]
R["auction_bar_days"] = int(auc.date.nunique()); R["auction_zero_volume_days"] = auc[auc.volume == 0].date.tolist()
R["bar_1535_regular_days"] = int(((d.hm == 1535) & ~late).sum()); R["bar_1535_late_days_continuous"] = int(((d.hm == 1535) & late).sum())
f = d[~late & d.hm.between(1521, 1529)]
R["rows_1521_1529_regular"] = len(f); R["nonzero_volume_1521_1529"] = int((f.volume > 0).sum())
R["in_period_days"] = int(d[(d.date >= cfg["start"]) & (d.date <= cfg["end"])].date.nunique()); R["excluded_days"] = sorted(d[d.date > cfg["end"]].date.unique().tolist())
if len(sys.argv) > 4:
    S = json.load(open(sys.argv[4])); raw = d.set_index("timestamp")
    for name, rows in S["adjusted_samples"].items():
        a = pd.DataFrame(rows).set_index("timestamp").astype(float); m = a.join(raw, rsuffix="_raw", how="inner")
        ratio = m.close / m.close_raw
        R["adjusted_" + name] = dict(n=len(a), matched=len(m), first=a.index.min(), last=a.index.max(), ratio_min=float(ratio.min()), ratio_max=float(ratio.max()),
            price_diff_rows=int((m[["open","high","low","close"]].values != m[["open_raw","high_raw","low_raw","close_raw"]].values).any(axis=1).sum()),
            volume_diff_rows=int((m.volume != m.volume_raw).sum()))
c = auc.set_index("date").close
R["closes_around_ex"] = {k: int(c[k]) for k in ["20250425","20250428","20250429","20260427","20260428","20260429","20260430"] if k in c}
json.dump(R, open(f"{out}/data_validation.json", "w"), ensure_ascii=False, indent=1)
auc.groupby("date").close.last().to_csv(f"{out}/daily_close_from_1m.csv")
print(json.dumps(R, ensure_ascii=False))
