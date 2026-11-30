"""토스 데이터 <-> stock6(키움) 원장 대조 + stock6 설정 재실행.  python3 crosscheck_stock6.py <config> <toss_csv> <out> <stock6_out_dir>"""
import sys
import numpy as np, pandas as pd, v50
from common import *
from convert import convert
cfgp, data, out, S6 = sys.argv[1:5]
ctx = Ctx(cfgp, data); code = ctx.code
rd = lambda f: pd.read_csv(f"{S6}/{f}", dtype={"code": str, "date": str}, float_precision="round_trip")
raw = ctx.raw.copy(); raw["date"] = raw.timestamp.str[:10].str.replace("-", ""); raw["hm"] = (raw.timestamp.str[11:13] + raw.timestamp.str[14:16]).astype(int)
R = raw.set_index(["date", "hm"])
T = rd("trades.csv"); B = T[(T.code == code) & (T.side == "B") & (T.rule == "open")].drop_duplicates(["date", "price", "y"])
for k in range(4):
    n = hit = 0
    for r in B.itertuples():
        t = int(r.y) // 100 * 60 + int(r.y) % 100 + k; key = (r.date, t // 60 * 100 + t % 60)
        if key in R.index:
            n += 1; hit += abs(R.loc[key].open - r.price) < 1e-6
    print(f"label: kiwoom decision +{k}m : exact {hit}/{n}")
E_ = rd("equity.csv"); E_ = E_[(E_.code == code) & (E_.shares > 0)]
k = (E_.stock / E_.shares).groupby(E_.date).first()
t = raw[raw.hm.isin([1530, 1630])].groupby("date").close.last()
m = pd.concat([k, t], axis=1, join="inner"); print(f"daily close: compared {len(m)}, exact {int(((m.iloc[:,0]-m.iloc[:,1]).abs()<1e-6).sum())}")
ref = rd("design.csv"); ref = ref[ref.code == code]
x = raw.date.between("20251103", "20261126")
df = convert(ctx.raw[x.values], ctx.cfg["late_days"])
v50.START = "20251104"
days = v50.prepare(df.reset_index(drop=True), code, sorted(d for d in df.time.str[:8].unique() if d >= "20251104"))[0]
rows = []
for r in ref.itertuples():
    mm, _, _ = ctx.run(days, ctx.design_p(r.seed, r.rule, "open_am"), r.hold)
    rows.append(dict(hold=r.hold, seed=r.seed, rule=r.rule, kiwoom_ret=r.ret, toss_ret=mm["ret"], kiwoom_mdd=r.mdd, toss_mdd=mm["mdd"], kiwoom_buys=r.buys, toss_buys=mm["buys"]))
pd.DataFrame(rows).to_csv(f"{out}/crosscheck_stock6.csv", index=False); print("rerun settings", len(rows), "days", len(days))
