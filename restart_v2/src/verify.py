"""v30.py 의 매매 로직을 쓰지 않고, 원본 CSV + 체결 로그만으로 대조 (룩어헤드·재현성만 v30 호출)"""
import sys, math
import pandas as pd, numpy as np
DATA, OUT = sys.argv[1], sys.argv[2]
tr = pd.read_csv(f"{OUT}/baseline_trades.csv", dtype={"code": str, "date": str})
base = pd.read_csv(f"{OUT}/baseline.csv", dtype={"code": str})
eqc = pd.read_csv(f"{OUT}/baseline_equity.csv", dtype={"code": str, "date": str})
raw = {}
for t in ("000660", "005930", "229200"):
    d = pd.read_csv(f"{DATA}/{t}_1m.csv", dtype={"time": str}); d["d"] = d.time.str[:8]; d["hm"] = d.time.str[8:12].astype(int)
    late = d.d.isin(["20251113", "20261119"]); d["reg"] = d.hm < np.where(late, 1640, 1540)
    d = d[d.d <= "20261126"]
    raw[t] = ({k: g.reset_index(drop=True) for k, g in d.groupby("d")}, d[d.reg].groupby("d").close.last())
fail, n = [], {}
def chk(name, ok, info=""):
    n[name] = n.get(name, 0) + 1
    if not ok: fail.append((name, info))
for _, b in base.iterrows():
    t = b.code; days, closes = raw[t]
    x = tr[(tr.code == t) & (tr.seed == b.seed) & (tr["mode"] == b["mode"]) & (tr.vacuum == b.vacuum)]
    cash, stack, lps, active, vault, core_total = float(b.seed), [], None, float(b.seed), 0.0, float(b.seed)
    dates = list(closes.index)
    def dec_px(day_):
        g2 = days[day_]; lim = 1529 if day_ in ("20251113", "20261119") else 1429
        return g2[g2.reg & (g2.hm <= lim)].close.iloc[-1]
    am_dates = set(x[x.kind == "sweep_am"].date)
    own = set(x[(x.side != "DEP") & (x.kind != "sweep_am")].date)
    counted = [d_ in own or (i_ > 0 and dates[i_ - 1] in am_dates) for i_, d_ in enumerate(dates)]
    n_merge = 0
    for _, r in x.iterrows():
        g = days[r.date]; reg = g[g.reg]; late = r.date in ("20251113", "20261119")
        if r.side == "B":
            hm = int(r.y); k = reg.index[reg.hm == hm][0]
            chk("매수가=확정봉 다음 봉 시가", reg.open.loc[k + 1] == r.price, (t, r.date))
            chk("확정봉 시간창", (1529 if late else 1429) - 1 <= hm <= (1619 if late else 1519), (t, r.date, hm))
            cur = reg.close.loc[k]; px0 = dec_px(r.date); i_ = dates.index(r.date)
            l1 = stack[0][0] if stack else None
            prev = dec_px(dates[i_ - 1]) if i_ > 0 else l1
            if r.kind == "init":
                chk("init 은 0주", not stack, (t, r.date)); pref = px0
            elif r.kind == "dip":
                pref = l1 if lps is None else min(l1, lps)
                drop = (1, 2, 3, 4, 5, 6, 8)[min(len(stack), 7) - 1] / 100
                for v_ in (px0, cur):
                    chk("눌림 조건(판정가·확정가)", v_ <= pref * (1 - drop) + 1e-6 and v_ <= l1 * .99 + 1e-6, (t, r.date, v_, pref, drop))
            else:
                prior = closes[closes.index < r.date]
                pref = min(prev, l1)
                chk("진공 ②④⑤(판정가)", len(prior) >= 120 and px0 > prior.iloc[-120:].mean() and px0 / prev - 1 <= -0.01 + 1e-9 and px0 <= l1 * .99 + 1e-6, (t, r.date))
                chk("진공 해제 재확인", cur <= prev * .99 + 1e-6 and cur <= l1 * .99 + 1e-6, (t, r.date))
                chk("진공 ① 무매매 5일", i_ >= 5 and not any(counted[i_ - 5:i_]), (t, r.date))
            chk("P_ref 재계산", abs(pref - r.x) < 1e-6, (t, r.date, r.kind, pref, r.x))
            bs = active * 0.6 * 0.19
            chk("수량식", r.qty == int(bs // max(pref, cur)), (t, r.date, r.qty, bs))
            lps = None
            cash -= r.qty * r.price * 1.0007
            stack.insert(0, [r.price, r.qty])
            if len(stack) == 8:   # 명세 L1: 구L2(index 2) + 구L7(index 7) 병합, 나머지 가격순
                a, c7 = stack[2], stack[7]; q = a[1] + c7[1]
                stack = stack[:2] + sorted(stack[3:7] + [[(a[0]*a[1] + c7[0]*c7[1]) / q, q]]); n_merge += 1
            chk("7층 상한", len(stack) <= 7, (t, r.date))
        elif r.side == "S":
            k = [i for i, s in enumerate(stack) if abs(s[0] - r.x) < 1e-6 and s[1] == r.qty]
            chk("매도 층 존재", bool(k), (t, r.date)); stack.pop(k[0])
            if r.kind in ("sweep", "sweep_am"):
                chk("+4% 이상", r.price >= r.x * 1.04 - 1e-6, (t, r.date))
                am = g[~g.reg]; first = reg.open.iloc[0]
                chk("시간외 가격 도달 가능", r.price == first if r.kind == "sweep" else ((am.high >= r.price) & (am.hm >= 1600)).any(), (t, r.date, r.price))
            else:
                chk("T-1h 매도가가 당일 판정창 다음 봉 시가", ((reg.open == r.price) & (reg.hm > (1529 if late else 1429))).any(), (t, r.date))
            tax = 0 if t == "229200" else (0.0015 if r.date < "20260101" else 0.002)
            cash += r.qty * r.price * (1 - 0.0007 - tax)
            if stack: lps = r.price
            else:
                lps = None
                held = cash - vault
                if b["mode"] == "simple":
                    if held > b.seed: vault += held - b.seed; held = b.seed
                active = held
    chk("병합 횟수", n_merge == b.merges, (t, n_merge, b.merges))
    chk("현금 항등식", abs(cash - (b.end_cash)) < 0.01, (t, b.seed, b["mode"], b.vacuum, cash, b.end_cash))
    chk("금고", abs(vault - b.end_vault) < 0.01, (t, vault, b.end_vault))
    chk("수량 항등식", sum(q for _, q in stack) == b.end_shares, t)
    last = closes.iloc[-1]
    chk("최종 평가", abs(cash + b.end_shares * last - b.final) < 0.01, t)
    e = eqc[(eqc.code == t) & (eqc.seed == b.seed) & (eqc["mode"] == b["mode"]) & (eqc.vacuum == b.vacuum)]
    pk = np.maximum.accumulate(np.maximum(e.equity.values, b.seed))
    chk("종가 MDD 재계산", abs((1 - e.equity.values / pk).max() - b.mdd_close) < 1e-9, t)
    chk("분봉 MDD ≥ 종가 MDD", b.mdd_minute >= b.mdd_close - 1e-9, t)
    chk("K12 매수는 정규장 T-1h 창에서만", all((1428 <= int(h_) <= 1619) for h_ in x[x.side == "B"].y), t)
    chk("현금 음수 없음", b.neg_cash == 0, t)
    for dt, gg in x[x.side != "DEP"].groupby("date"):
        chk("T-1h 하루 1판정", (gg.side == "B").sum() <= 1 and not ((gg.side == "B").any() and (gg.kind == "t1h").any()), (t, dt))
# 룩어헤드 / 재현성
import v30
from v30 import P
for t in raw:
    df = pd.read_csv(f"{DATA}/{t}_1m.csv", dtype={"time": str})
    full = v30.run(v30.prepare(df), P(mode="compound", seed=60_000_000), t == "229200", log=True)[2].log
    for cut in ("20260130", "20260529", "20260915", "20261030"):
        part = v30.run(v30.prepare(df[df.time.str[:8] <= cut]), P(mode="compound", seed=60_000_000), t == "229200", log=True)[2].log
        chk("룩어헤드(잘라 돌려도 앞부분 동일)", part == [l for l in full if l[0] <= cut], (t, cut))
for k, v in n.items(): print(f"{k}: {v - sum(f[0]==k for f in fail)}/{v}")
print("FAIL", len(fail), fail[:12])
