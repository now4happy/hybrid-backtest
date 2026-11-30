"""stock6_v1: v30.py(수정 없음) 확장. 백테스트 전용, 주문 코드 없음. 규칙: docs/CRITERIA.md"""
import math
import numpy as np
import pandas as pd
import v30
from v30 import P, Sim, Day, LADDER, ceil_tick, floor_tick, limit_fill, ha_flags

START, END = "20251104", "20261126"
ETFS = ("475050", "229200", "132030")
EXC1632 = ("042700", "039030", "010130")          # 2025-11-13 CSV 확인분
ADJ = {"475050": (0.9938, 60), "229200": (0.9988, 28)}
EXDATE = "20260429"
DIVS = {"475050": {EXDATE: 60}, "229200": {EXDATE: 28},
        "010130": {"20251229": 20000, "20260520": 5000, "20260819": 5000, "20261118": 5000}}
LS_HALT = ("20260408", "20260409", "20260410")
LS_SPLIT = "20260408"


def load(path, code, restore=True):
    df = pd.read_csv(path, dtype={"time": str})
    df = df[df.time.str[:8] <= END].reset_index(drop=True)
    if code in ADJ and restore:
        m = df.time.str[:8] < EXDATE
        for k in ("open", "high", "low", "close"):
            df[k] = df[k].astype(float)
            df.loc[m, k] = np.floor(df.loc[m, k] / ADJ[code][0] / 5 + 0.5) * 5
    if code == "010120":
        df["volume"] = np.where(df.time.str[:8] < LS_SPLIT, df.volume * 5, df.volume)
    return df


def prepare(df, code, calendar, am_from_late=1600):
    """-> (days(달력 순, START~END, 정지일 포함), auction_map 행)"""
    etf = code in ETFS
    built, prev, amap = {}, None, []
    for date, g in df.groupby(df.time.str[:8], sort=True):
        hm = g.time.str[8:12].astype(int).to_numpy()
        a = {k: g[k].to_numpy(float) for k in ("open", "high", "low", "close", "volume")}
        late = date in v30.SUNEUNG
        cont = hm < (1620 if late else 1520)
        std = 1630 if late else 1530
        auc, how = std, "standard"
        if not (hm == std).any():
            if not late and (hm == 1532).any():
                auc, how = 1532, "exception_1532"
            elif date == "20251113" and code in EXC1632 and (hm == 1632).any():
                auc, how = 1632, "exception_1632"
            else:
                auc, how = (1635 if late else 1535), "substitute_unverified"
        if how != "standard":
            amap.append(dict(code=code, date=date, bar=auc, how=how))
        r = cont | (hm == auc)
        d = Day()
        d.date, d.halt = date, False
        d.hm = hm[r]
        d.o, d.h, d.l, d.c, d.v = (a[k][r] for k in ("open", "high", "low", "close", "volume"))
        fx = hm == (1635 if late else 1535)
        d.c1535 = float(a["close"][fx][-1]) if fx.any() else None
        m = hm >= (1700 if late else am_from_late)
        d.am = [] if etf else list(zip(a["open"][m], a["high"][m]))
        d.amv = [] if etf else list(a["volume"][m])
        d.bear, d.bull, prev = ha_flags(d.o, d.h, d.l, d.c, prev)
        dec, last = (1529, 1619) if late else (1429, 1519)
        d.i = int(np.searchsorted(d.hm, dec, "right")) - 1
        d.last = int(np.searchsorted(d.hm, last, "right")) - 1
        built[date] = d
    dates = sorted(built)
    closes = np.array([built[x].c[-1] for x in dates])
    for k, x in enumerate(dates):
        built[x].sma = closes[k - 120:k].mean() if k >= 120 else None
    out, lastc = [], None
    for x in [x for x in dates if x < START]:
        lastc = built[x].c[-1]
    for x in calendar:
        if x in built:
            d = built[x]
            lastc = d.c[-1]
        else:
            d = Day()
            d.date, d.halt, d.mark = x, True, lastc
        out.append(d)
    return out, [r for r in amap if START <= r["date"]]


class Lot(list):
    born = 0


class Sim50(Sim):
    def __init__(self, p, etf, log=False, core_share=0.6, hold=0, divs=None):
        self.cs, self.hold, self.divs = core_share, hold, divs or {}
        super().__init__(p, etf, log)
        self.recv = 0.0
        self.k = 0
        self.vol = None
        self.st.update(time_sells=0, time_loss_sells=0, halt_days=0, fills=0, fill_gt_barvol=0, fill_gt_10pct=0, am_sell_qty=0)
        self.divlog = []

    def split(self, total):
        if self.cs == 0.6:
            return super().split(total)
        self.core, self.safe, self.res = total * self.cs, total * (1 - self.cs) * 0.75, total * (1 - self.cs) * 0.25

    def b_stock(self):
        if self.cs == 0.6:
            return super().b_stock()
        return self.active * self.cs * self.p.core_pct / 100

    def push(self, price, q):
        olds = list(self.stack)
        super().push(price, q)
        new = []
        for s in self.stack:
            if isinstance(s, Lot):
                new.append(s)
                continue
            n = Lot(s)
            n.born = self.k if s is self.stack[0] else min(olds[1].born, olds[-1].born)   # 새 층 / 병합층(구L2·구L7 중 오래된 날짜, H2)
            new.append(n)
        self.stack = new

    def _track(self, n0):
        """새 체결 로그의 수량과 체결 봉 거래량 대조 (진단용)"""
        if self.log is None or self.vol is None:
            return
        for r in self.log[n0:]:
            if r[2] in ("B", "S"):
                self.st["fills"] += 1
                self.st["fill_gt_barvol"] += int(r[3] > self.vol)
                self.st["fill_gt_10pct"] += int(r[3] > 0.1 * self.vol)
                if r[1] == "sweep_am":
                    self.st["am_sell_qty"] += r[3]

    def decide(self, d, prev_t1h):
        if self.hold and self.stack and d.i >= 0 and d.i + 1 < len(d.c) and d.i <= d.last:
            idx = [n for n, s in enumerate(self.stack) if self.k - s.born >= self.hold]
            if idx:                                # H3, H4
                self._bar_lps = None
                fp = d.o[d.i + 1]
                if self.p.slip:
                    fp -= self.p.slip * v30.tick(fp, self.etf)
                for n in idx:
                    self.st["time_sells"] += 1
                    self.st["time_loss_sells"] += int(fp < self.stack[n][0])
                self.sell(idx, fp, "time")
                return d.i + 1
        return super().decide(d, prev_t1h)

    def run(self, days):
        p = self.p
        self.curve, self.rows = [], []
        mpeak, mmdd = p.seed, 0.0
        prev_t1h, carry = None, False

        def mark(prices):
            nonlocal mpeak, mmdd
            if len(prices) == 0:
                return
            eq = self.cash + self.recv + self.shares * prices
            pk = np.maximum.accumulate(np.maximum(eq, mpeak))
            mmdd = max(mmdd, float(np.max(1 - eq / pk)))
            mpeak = float(pk[-1])

        for k, d in enumerate(days):
            self.k, self.date = k, d.date
            if d.date in self.divs and self.shares:      # 전 거래일 마감 보유분 권리
                amt = self.shares * self.divs[d.date]
                self.recv += amt
                self.divlog.append((d.date, self.shares, self.divs[d.date], amt))
            if d.halt:
                self.st["halt_days"] += 1
                close = d.mark
                mark(np.array([close]))
                self.curve.append((d.date, self.cash + self.recv + self.shares * close, self.cash, self.shares * close, False))
                self.rows.append(dict(halt=1, recv=self.recv, shares=self.shares, c1535=None))
                continue
            self.traded, carry = carry, False
            self.bought = False
            n_day = self.st["sells"] + self.st["buys"]
            if p.sweep != "off" and self.stack:
                n0, self.vol = len(self.log or []), d.v[0]
                self.sweep(d.o[0], None)
                self._track(n0)
            before = (self.cash + self.recv, self.shares)
            n0 = len(self.log or [])
            fi = self.decide(d, prev_t1h)
            if fi is None:
                mark(d.c)
            else:
                self.vol = d.v[fi]
                self._track(n0)
                eq = before[0] + before[1] * d.c[:fi]
                if len(eq):
                    pk = np.maximum.accumulate(np.maximum(eq, mpeak))
                    mmdd = max(mmdd, float(np.max(1 - eq / pk)))
                    mpeak = float(pk[-1])
                mark(d.c[fi:])
            if d.i >= 0:
                prev_t1h = d.c[d.i]
            close = d.c[-1]
            self.curve.append((d.date, self.cash + self.recv + self.shares * close, self.cash, self.shares * close))
            invested_val = self.shares * close
            quiet = not (self.traded if p.notrade == "any" else self.bought)
            self.idle = self.idle + 1 if quiet else 0
            if p.sweep in ("open_am", "wide"):
                self.traded = False
                for (o, h), v in zip(d.am, d.amv):
                    if self.stack:
                        n0, self.vol = len(self.log or []), v
                        self.sweep(o, h, "sweep_am")
                        self._track(n0)
                carry = self.traded
            self.curve[-1] += (self.st["sells"] + self.st["buys"] > n_day,)
            self.rows.append(dict(halt=0, recv=self.recv, shares=self.shares, c1535=d.c1535))
        return self.curve, mmdd


def metrics(sim, days, curve, mmdd):
    seed = sim.p.seed
    eq = np.array([r[1] for r in curve])
    pk = np.maximum.accumulate(np.maximum(eq, seed))
    dd = 1 - eq / pk
    j = int(np.argmax(dd))
    ip = int(np.argmax(eq[:j + 1])) if eq[:j + 1].max() > seed else -1
    lastc = days[-1].mark if days[-1].halt else days[-1].c[-1]
    final = sim.cash + sim.recv + sim.shares * lastc
    expo = float(np.mean([r[3] / r[1] for r in curve]))
    return dict(final=final, ret=final / seed - 1, mdd=float(dd[j]), mdd_minute=mmdd,
                mdd_peak=curve[ip][0] if ip >= 0 else "start", mdd_trough=curve[j][0],
                trough_cash=curve[j][2], trough_stock=curve[j][3], avg_exposure=expo,
                max_exposure=float(max(r[3] / r[1] for r in curve)),
                end_shares=sim.shares, end_stock=sim.shares * lastc, div_receivable=sim.recv)


def run(days, p, etf, log=False, **kw):
    s = Sim50(p, etf, log, **kw)
    curve, mmdd = s.run(days)
    m = metrics(s, days, curve, mmdd)
    m.update(s.st)
    m.update(s.lim)
    return m, curve, s


class Tower:
    """탑쌓기 별도 실험 T1~T6"""
    def __init__(self, seed, cap, bs_frac, n_pct, rule, etf, divs=None, tax=True, fee=0.0007):
        self.seed, self.cap, self.bs, self.n, self.rule, self.etf = seed, cap, seed * bs_frac, n_pct, rule, etf
        self.divs, self.tax, self.fee = divs or {}, tax, fee
        self.cash, self.recv = seed, 0.0
        self.aq = self.lq = 0
        self.acost = self.lcost = 0.0
        self.ref = None
        self.log, self.divlog = [], []
        self.st = dict(buys=0, sells=0, dep_cash=0, dep_cap=0, dep_days=0, unaffordable=0, buy_unfilled=0, sell_unfilled=0, ha_expired=0, cancel=0, halt_days=0)

    @property
    def shares(self):
        return self.aq + self.lq

    def rate(self, date):
        if self.etf or not self.tax:
            return 0.0
        return 0.0015 if date < "20260101" else 0.0020

    def decide(self, d):
        i, last = d.i, d.last
        if i < 0 or last + 1 >= len(d.c):
            return None
        px = d.c[i]
        avg = self.acost / self.aq if self.aq else None
        if avg and px >= avg * 1.10 - 1e-9 and int(math.floor(self.aq * 0.5 + 0.5)) >= 1 and self.aq >= 2:
            for j in range(i, last + 1):
                if d.bull[j]:
                    continue
                c = d.c[j]
                if c < avg * 1.10 - 1e-9:
                    break
                L = ceil_tick(max(ceil_tick(avg * 1.10, self.etf), c * 0.9975), self.etf)
                fp = limit_fill("S", self.rule, L, d.o[j + 1], d.h[j + 1], d.l[j + 1])
                if fp is None:
                    self.st["sell_unfilled"] += 1
                    return None
                q = min(int(math.floor(self.aq * 0.5 + 0.5)), self.aq - 1)
                self.cash += q * fp * (1 - self.fee - self.rate(d.date))
                self.log.append((d.date, "S", q, fp, avg, self.rate(d.date)))
                self.lq += self.aq - q                      # 잔량 잠금
                self.lcost += avg * (self.aq - q)
                self.aq, self.acost, self.ref = 0, 0.0, fp
                self.st["sells"] += 1
                return j + 1
            self.st["cancel"] += 1
            return None
        thr = None if self.ref is None else self.ref * (1 + self.n / 100)
        if thr is not None and px < thr - 1e-9:
            return None
        for j in range(i, last + 1):
            if d.bear[j]:
                continue
            c = d.c[j]
            if thr is not None and j > i and c < thr - 1e-9:
                self.st["cancel"] += 1
                return None
            short = self.cash < self.bs * 1.0014 - 1e-6
            capped = self.cap < 100 and self.acost + self.lcost + self.bs > self.seed * self.cap / 100 + 1e-6
            if short or capped:
                self.st["dep_cash"] += int(short)
                self.st["dep_cap"] += int(capped)
                self.st["dep_days"] += 1
                return None
            pref = px if thr is None else thr
            q = int(self.bs // max(pref, c))
            if q < 1:
                self.st["unaffordable"] += 1
                return None
            L = floor_tick(min(c * 1.003, self.bs / q), self.etf)
            fp = limit_fill("B", self.rule, L, d.o[j + 1], d.h[j + 1], d.l[j + 1])
            if fp is None:
                self.st["buy_unfilled"] += 1
                return None
            self.cash -= q * fp * (1 + self.fee)
            self.aq += q
            self.acost += q * fp
            self.ref = fp
            self.log.append((d.date, "B", q, fp, pref, 0.0))
            self.st["buys"] += 1
            return j + 1
        self.st["ha_expired"] += 1
        return None

    def run(self, days):
        curve = []
        mpeak, mmdd = self.seed, 0.0
        for d in days:
            if d.date in self.divs and self.shares:
                amt = self.shares * self.divs[d.date]
                self.recv += amt
                self.divlog.append((d.date, self.shares, self.divs[d.date], amt))
            if d.halt:
                self.st["halt_days"] += 1
                path = np.array([self.cash + self.recv + self.shares * d.mark])
                close = d.mark
            else:
                b = (self.cash + self.recv, self.shares)
                fi = self.decide(d)
                close = d.c[-1]
                if fi is None:
                    path = b[0] + b[1] * d.c
                else:
                    path = np.concatenate([b[0] + b[1] * d.c[:fi], self.cash + self.recv + self.shares * d.c[fi:]])
            pk = np.maximum.accumulate(np.maximum(path, mpeak))
            mmdd = max(mmdd, float(np.max(1 - path / pk)))
            mpeak = float(pk[-1])
            curve.append((d.date, self.cash + self.recv + self.shares * close, self.cash, self.shares * close))
        return curve, mmdd
