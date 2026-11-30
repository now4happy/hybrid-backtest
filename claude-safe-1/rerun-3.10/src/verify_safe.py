"""python3 verify_safe.py <out> <config423160> — 원장 검산 (엔진을 import 하지 않음)"""
import sys, json
import pandas as pd
OUT, KCFG = sys.argv[1:3]
rd = lambda n: pd.read_csv(f"{OUT}/{n}")
F, K, E, D, T = rd("fills_475050.csv"), rd("trades_423160.csv"), rd("equity.csv"), rd("safe_daily.csv"), rd("table2.csv")
KDIV = {int(k): v for k, v in json.load(open(KCFG))["dividends"].items()}
bad = 0
def ok(n, c):
    global bad; bad += not c; print("PASS" if c else "FAIL", n)
e = 1e-6
real = K[~K.variant.isin(["flat", "flat_fee0"])]   # 고정가(가상 가격) 변형은 범위 검사 대상 아님 (잠금 뒤 수정)
for name, X in (("475050", F), ("423160", real)):
    ok(f"{name} 체결가가 체결 봉 저가~고가 안 ({len(X)}행)", bool(((X.price >= X.bar_low - e) & (X.price <= X.bar_high + e)).all()))
    ok(f"{name} 체결가가 당일 저가~고가 안", bool(((X.price >= X.day_low - e) & (X.price <= X.day_high + e)).all()))
ok("475050 체결 봉이 판정 봉 뒤", bool((F.fill_hm > F.signal_hm).all()))
fb = F[F.side == "B"][["rule", "safe", "variant", "date", "fill_hm"]]
fund = K[K.reason == "fund"]
ok("KOFR 자금 매도는 475050 매수 체결과 같은 분", len(fund.merge(fb, on=list(fb.columns))) == len(fund))
ok("KOFR 정수주 (frac 제외)", bool((K[K.variant != "frac"].qty % 1 == 0).all()))
ok("nozero: 거래량 0 봉 KOFR 체결 없음", bool((K[K.variant == "nozero"].bar_volume > 0).all()))
wc = we = 0.0
mins = []
for key, c in E.groupby(["rule", "safe", "variant"], sort=False):
    sel = lambda X: X[(X.rule == key[0]) & (X.safe == key[1]) & (X.variant == key[2])]
    f, k, dd = sel(F), sel(K), sel(D).set_index("date")
    flat = key[2] in ("flat", "flat_fee0")
    kdiv = {} if (flat or key[2] == "nodiv" or key[1] == "cash") else dict(KDIV)
    if key[2] == "nodiv2": kdiv.pop(20250828); kdiv.pop(20260828)
    kfee = {"fee2x": 0.0014, "flat_fee0": 0.0}.get(key[2], 0.0007); ktick = 5.0 if key[2] == "tick5" else 0.0
    cash, sh, q, recv = 1_000_000.0, 0, 0.0, 0.0
    for r in c.itertuples():
        recv += sh * (60 if r.date == 20260429 else 0) + q * kdiv.get(r.date, 0)
        for t in f[f.date == r.date].itertuples():
            s = 1 if t.side == "B" else -1
            cash -= s * t.qty * t.price + t.qty * t.price * 0.0007; sh += s * t.qty
        for t in k[k.date == r.date].itertuples():
            s = 1 if t.side == "B" else -1
            cost = t.qty * t.price * kfee + (t.qty * ktick if s < 0 else 0)
            assert abs(cost - t.fee - t.tick) < 1e-6
            cash -= s * t.qty * t.price + cost; q += s * t.qty
        assert sh >= 0 and q >= -1e-9
        kval = q * dd.loc[r.date].kclose if key[1] == "kofr" else 0.0
        close = r.stock / sh if sh else 0
        wc = max(wc, abs(cash + kval - r.cash)); we = max(we, abs(r.equity - (cash + kval + recv + sh * close)))
        if key[1] == "kofr":
            x = dd.loc[r.date]
            wc = max(wc, abs(x.safe_cash + x.res + x.core - cash))
            mins.append(min(x.safe_cash, x.res, x.core))
ok(f"원장 독립 재계산: 현금 오차 {wc:.2e}", wc < 1e-5)
ok(f"원장 독립 재계산: 평가액 오차 {we:.2e}", we < 1e-5)
ok(f"일마감 코어·예비·안전현금 음수 없음 (최소 {min(mins):.4f})", min(mins) >= -1e-6)
ok("음수 현금 계수 0", int(T.neg_cash.sum()) == 0)
g = E.groupby(["rule", "safe", "variant"], sort=False)
mdd = g.equity.apply(lambda s: float((1 - s / s.cummax().clip(lower=1_000_000)).max())).reset_index(name="m")
x = T.merge(mdd, on=["rule", "safe", "variant"])
ok("table2 MDD = equity.csv 재계산", bool(((x.m - x.mdd).abs() < 1e-12).all()))
ok("table2 기말 = equity.csv 마지막 행", bool(((g.equity.last().values - T.set_index(["rule","safe","variant"]).loc[list(g.groups)].final.values).__abs__() < 1e-6).all()))
print("FAIL", bad); sys.exit(bad > 0)
