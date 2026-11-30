"""convert / F 규칙 / 가짜 종목 파라미터화 합성 시험"""
import json, subprocess, sys, tempfile, hashlib, os
import numpy as np, pandas as pd, v30
from v30 import P
from convert import convert
import tenf
def ok(n, c):
    assert c, n; print("PASS", n)
ts = lambda *a: [f"2030-01-02T{x}:00.000+09:00" for x in a]
df = pd.DataFrame(dict(timestamp=ts("09:01","14:30","15:20","15:30"), open=1, high=1, low=1, close=1, volume=1))
ok("라벨 -1분, 동시호가 유지", list(convert(df, []).time.str[8:12]) == ["0900","1429","1519","1530"])
ok("label raw", list(convert(df, [], False).time.str[8:12]) == ["0901","1430","1520","1530"])
df2 = pd.DataFrame(dict(timestamp=ts("15:30","16:30"), open=1, high=1, low=1, close=1, volume=1))
ok("수능일: 15:30 은 연속매매(-1분), 16:30 유지", list(convert(df2, ["20300102"]).time.str[8:12]) == ["1529","1630"])
def day(k, px):
    d = v30.Day(); d.date = (pd.Timestamp("2030-01-01") + pd.Timedelta(days=k)).strftime("%Y%m%d"); d.halt = False
    d.o = d.h = d.l = d.c = np.full(4, float(px)); d.v = np.full(4, 1e9); d.hm = np.arange(4)
    d.bear = d.bull = np.zeros(4, bool); d.i = 0; d.last = 2; d.am = []; d.amv = []; d.sma = None; d.c1535 = None; d.d_last_invalid = False
    return d
p = P(seed=1_000_000, mode="compound", vacuum=False, sweep="off")
pxs = [10000]; 
for r in (.99,.98,.97,.96,.95,.94): pxs.append(int(pxs[-1]*r//5*5)-5)
s = tenf.FSim(p, True, {}); s.run([day(k, x) for k, x in enumerate(pxs)])
q = [l[3] for l in s.log]
ok("Q_fixed: 7층 모두 11주", q == [11]*7 and s.done and s.done[2] == 77)
days = [day(k, x) for k, x in enumerate(pxs)] + [day(10, 20000), day(300, 20000), day(6+365, 20000)]
s = tenf.FSim(p, True, {}); s.run(days)
ok("완성 후 364일까지 매도 없음, 365일째 매도", [l[0] for l in s.log if l[2]=="S"] and min(l[0] for l in s.log if l[2]=="S") == days[-1].date)
s = tenf.FSim(p, True, {}, hold_forever=True); s.run(days)
ok("hold_forever 매도 없음", not any(l[2]=="S" for l in s.log))
s = tenf.FSim(p, True, {}, gate=(10000, .01)); s.run([day(0, 9950), day(1, 9900)])
ok("gate: -0.5% 는 대기, -1% 에 첫 매수", len(s.log) == 1 and s.started == day(1, 0).date)
# 가짜 종목으로 파이프라인 전체 실행
src = os.path.dirname(os.path.abspath(__file__)); tmp = tempfile.mkdtemp()
rng = np.random.default_rng(1); rows = []; price = 20000
for dt in pd.bdate_range("2030-01-02", periods=140):
    for m in list(range(541, 921, 5)) + [930]:
        price = max(5000, int((price * (1 + rng.normal(0, .004))) // 5 * 5))
        rows.append((f"{dt:%Y-%m-%d}T{m//60:02d}:{m%60:02d}:00.000+09:00", price, price+10, price-10, price, 1000))
pd.DataFrame(rows, columns="timestamp open high low close volume".split()).to_csv(f"{tmp}/x.csv", index=False)
cfg = dict(code="TEST01", etf=False, start="20300102", end="20301231", late_days=[], dividends={}, dividends_sensitivity_extra={},
           data_sha256=hashlib.sha256(open(f"{tmp}/x.csv","rb").read()).hexdigest(), design=dict(k=1.0, core_pct=19, cap=100))
json.dump(cfg, open(f"{tmp}/c.json","w"))
for script, extra in (("validate.py", []), ("run.py", []), ("tenf_posthoc.py", []), ("verify.py", [])):
    r = subprocess.run([sys.executable, f"{src}/{script}", f"{tmp}/c.json", f"{tmp}/x.csv", tmp, *extra], capture_output=True, text=True)
    if r.returncode: print(r.stdout[-1500:], r.stderr[-1500:], flush=True)
    ok(f"가짜 종목 TEST01 {script}", r.returncode == 0)
print("ALL PASS")
