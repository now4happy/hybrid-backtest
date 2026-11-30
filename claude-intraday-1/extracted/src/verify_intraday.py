"""python3 verify_intraday.py <out> <v1_table2.csv> — 회귀·원장 검산"""
import sys
import numpy as np, pandas as pd
OUT, V1 = sys.argv[1:3]
T = pd.read_csv(f"{OUT}/table2_intraday.csv"); F = pd.read_csv(f"{OUT}/fills.csv"); E = pd.read_csv(f"{OUT}/equity.csv")
bad = 0
def ok(n, c):
    global bad; bad += not c; print("PASS" if c else "FAIL", n)
v = pd.read_csv(V1); v = v[(v.sweep == "off") & (v.seed == 1_000_000)]
m = T[T["mode"] == "t1h"].merge(v, on=["rule", "core"], suffixes=("", "_v1"))
ok(f"회귀: t1h 12행 = v1 table2 (행 {len(m)})", len(m) == 12)
for a, b in (("ret", "ret_v1"), ("mdd", "mdd_v1"), ("mdd_minute", "mdd_minute_v1"), ("avg_exposure", "avg_exposure_v1")):
    ok(f"회귀 {a}: 최대 차이 {np.abs(m[a]-m[b]).max():.2e}", np.abs(m[a] - m[b]).max() <= 1e-9)
ok("회귀 매수·매도 수 일치", bool(((m.buys == m.buys_v1) & (m.sell_layers == m.sells)).all()))
e = 1e-6
ok(f"체결가가 체결 봉 저가~고가 안 ({len(F)}행)", bool(((F.price >= F.bar_low - e) & (F.price <= F.bar_high + e)).all()))
ok("체결가가 당일 저가~고가 안", bool(((F.price >= F.day_low - e) & (F.price <= F.day_high + e)).all()))
ok("체결 봉이 판정 봉 뒤", bool((F.fill_hm > F.signal_hm).all()))
ok("같은 분에 매수·매도 동시 없음", bool((F.groupby(["rule", "mode", "core", "date", "fill_hm"]).side.nunique() == 1).all()))
s = F[F.side == "S"]
ok("매도: 판정가 >= L1×1.01", bool((s.signal_close >= s.l1_before * 1.01 - e).all()))
ok("매도: 판정가 >= 층 원가×1.01", bool((s.signal_close >= s.layer_cost * 1.01 - e).all()))
d = F[F.kind == "dip"]
ok("눌림: 판정가 <= 단차선·데드존", bool(((d.signal_close <= d.buy_trigger + e) & (d.signal_close <= d.deadzone + e)).all()))
worst_cash = worst_sh = 0.0
cfgdiv = {20260429: 60}
for key, g in F.groupby(["rule", "mode", "core"], sort=False):
    cash, sh, recv = 1_000_000.0, 0, 0.0
    byday = {dt: x for dt, x in g.groupby("date")}
    eq = E[(E.rule == key[0]) & (E["mode"] == key[1]) & (E.core == key[2])]
    for r in eq.itertuples():
        recv += sh * cfgdiv.get(r.date, 0)
        for t in byday.get(r.date, g.iloc[:0]).itertuples():
            sign = 1 if t.side == "B" else -1
            cash -= sign * t.qty * t.price + t.qty * t.price * 0.0007; sh += sign * t.qty
        worst_cash = max(worst_cash, abs(cash - r.cash))
        px = r.stock / sh if sh else 0
        worst_sh = max(worst_sh, abs(r.equity - (cash + recv + sh * px)))
        assert sh >= 0
ok(f"원장 독립 재계산: 현금 오차 {worst_cash:.2e}", worst_cash < 1e-5)
ok(f"원장 독립 재계산: 평가액 오차 {worst_sh:.2e}", worst_sh < 1e-5)
ok("음수 현금 0", int(T.neg_cash.sum()) == 0 and bool((E.cash >= -1e-6).all()))
print("FAIL", bad); sys.exit(bad > 0)
