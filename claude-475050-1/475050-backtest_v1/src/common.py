"""종목 설정 읽기 + 엔진(v30/v50, 수정 없음) 연결. 백테스트 전용, 주문 코드 없음."""
import json, math
import numpy as np, pandas as pd
import v30, v50
from v30 import P, LADDER
from convert import convert

RULES = ("open", "reach", "through")
SEEDS = (20_000_000, 60_000_000, 200_000_000)
HOLDS = (0, 10, 20, 40)
CORES = (12.50, 15.00, 16.67, 18.00, 19.00, 20.00, 22.00, 25.00, 28.00)

class Ctx:
    def __init__(self, cfg_path, data):
        self.cfg = c = json.load(open(cfg_path))
        self.code, self.etf = c["code"], c["etf"]
        v30.SUNEUNG = tuple(c["late_days"])
        v50.START, v50.END = c["start"], c["end"]
        v50.ETFS = (self.code,) if self.etf else ()
        self.divs = dict(c["dividends"])
        self.raw = pd.read_csv(data)

    def days(self, shift=True, drop_zero=False):
        df = convert(self.raw, self.cfg["late_days"], shift)
        df = df[(df.time.str[:8] >= self.cfg["start"]) & (df.time.str[:8] <= self.cfg["end"])]
        if drop_zero:
            hm = df.time.str[8:12].astype(int)
            late = df.time.str[:8].isin(self.cfg["late_days"])
            cont = hm < np.where(late, 1620, 1520)
            df = df[~(cont & (df.volume == 0))]
        cal = sorted(df.time.str[:8].unique())
        return v50.prepare(df.reset_index(drop=True), self.code, cal)[0]

    def design_p(self, seed, rule, sweep="off", mult=1.0, core=None, cap=None, vac=True, mode="simple"):
        d = self.cfg["design"]
        return P(seed=seed, mode=mode, vacuum=vac, core_pct=float(core or d["core_pct"]),
                 ladder=tuple(round(x * d["k"] * mult, 4) for x in LADDER), cap=float(cap or d["cap"]),
                 buy_limit=rule, sell_limit=rule, sweep=sweep)

    def table_p(self, core, seed, rule, sweep="off"):
        return P(seed=seed, mode="compound", vacuum=False, core_pct=core, cap=100.0,
                 buy_limit=rule, sell_limit=rule, sweep=sweep)

    def run(self, days, p, hold=0, divs=None, log=False):
        return v50.run(days, p, self.etf, log=log, hold=hold, divs=self.divs if divs is None else divs)

def span_years(days):
    return (pd.Timestamp(days[-1].date) - pd.Timestamp(days[0].date)).days / 365.25

def buyhold(days, seed, divs, fee=0.0007):
    cl = np.array([d.c[-1] for d in days])
    q = int(seed // (cl[0] * (1 + fee))); cash = seed - q * cl[0] * (1 + fee)
    first = days[0].date
    recv = np.array([sum(q * v for x, v in divs.items() if first < x <= d.date) for d in days], float)
    eq = cash + q * cl + recv
    pk = np.maximum.accumulate(np.maximum(eq, seed))
    return dict(seed=seed, qty=q, entry=cl[0], final=eq[-1], ret=eq[-1] / seed - 1,
                cagr=(eq[-1] / seed) ** (1 / span_years(days)) - 1, mdd=float(np.max(1 - eq / pk)))
