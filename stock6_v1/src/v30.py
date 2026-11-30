"""restart_v2: v30.0(#426) + d6e7bda 대조(RULES A1~A10) + KR_SPEC 이식 백테스트. 기존 draft/ 엔진과 별개. 실주문 코드 없음."""
import math
from dataclasses import dataclass
import numpy as np
import pandas as pd

LADDER = (1, 2, 3, 4, 5, 6, 8)
SUNEUNG = ("20251113", "20261119")
END = "20261126"


@dataclass(frozen=True)
class P:
    seed: float = 20_000_000
    mode: str = "simple"            # simple | compound
    vacuum: bool = True
    core_pct: float = 19.0
    ladder: tuple = LADDER
    cap: float = 100.0              # 총액 캡 %, 100 = 없음
    sweep: str = "open_am"          # open_am | open | off | wide
    fill: str = "next_open"         # next_open | conf_close
    sell_scope: str = "all"         # all | l1
    notrade: str = "any"            # any | nobuy
    ha: bool = True
    tax: bool = True
    slip: int = 0                   # 호가 수
    fee: float = 0.0007
    buy_limit: str = ""             # restart_v3: "" = 끔(v2) | open | reach | through
    sell_limit: str = ""
    limit_tick: bool = True         # False = 사후 보조(지정가 호가 내림·올림 없음)


def tick(px, etf):
    if etf:
        return 1 if px < 2000 else 5
    for lim, t in ((2000, 1), (5000, 5), (20000, 10), (50000, 50), (200000, 100), (500000, 500)):
        if px < lim:
            return t
    return 1000


def ceil_tick(px, etf):
    t = tick(px, etf)
    return math.ceil(px / t - 1e-9) * t


def floor_tick(px, etf):
    t = tick(px, etf)
    return math.floor(px / t + 1e-9) * t


def limit_fill(side, rule, limit, o, h, l):
    """-> 체결가 또는 None (LIMIT_SPEC K16)"""
    s = 1 if side == "B" else -1
    if s * (o - limit) <= 1e-6:
        return o
    ext = l if side == "B" else h
    gap = s * (limit - ext)          # >0 관통, 0 동가, <0 미도달
    if (rule == "reach" and gap >= -1e-6) or (rule == "through" and gap > 1e-6):
        return limit
    return None


class Day:
    pass


def ha_flags(o, h, l, c, prev):
    """-> (음봉·무머리, 양봉·무아랫꼬리, 다음 prev)"""
    bear, bull = np.zeros(len(o), bool), np.zeros(len(o), bool)
    for i in range(len(o)):
        hc = (o[i] + h[i] + l[i] + c[i]) / 4
        ho = (o[i] + c[i]) / 2 if prev is None else (prev[0] + prev[1]) / 2
        hh, hl = max(h[i], ho, hc), min(l[i], ho, hc)
        rc, ro, rh, rl = (math.floor(x + 0.5) for x in (hc, ho, hh, hl))
        bear[i] = rc < ro and rh <= ro
        bull[i] = rc > ro and rl >= ro
        prev = (ho, hc)
    return bear, bull, prev


def prepare(df):
    """df: time(str), open, high, low, close"""
    df = df[df.time.str[:8] <= END]
    days, prev = [], None
    for date, g in df.groupby(df.time.str[:8], sort=True):
        hm = g.time.str[8:12].astype(int).to_numpy()
        a = {k: g[k].to_numpy(float) for k in ("open", "high", "low", "close")}
        late = date in SUNEUNG
        reg_end = 1640 if late else 1540            # 정규장 봉: hm < reg_end
        am_from = 1700 if late else 1600
        r = hm < reg_end
        d = Day()
        d.date = date
        d.hm = hm[r]
        d.o, d.h, d.l, d.c = (a[k][r] for k in ("open", "high", "low", "close"))
        m = hm >= am_from
        d.am = list(zip(a["open"][m], a["high"][m]))
        d.bear, d.bull, prev = ha_flags(d.o, d.h, d.l, d.c, prev)
        dec, last = (1529, 1619) if late else (1429, 1519)
        d.i = int(np.searchsorted(d.hm, dec, "right")) - 1
        d.last = int(np.searchsorted(d.hm, last, "right")) - 1
        days.append(d)
    closes = np.array([d.c[-1] for d in days])
    for k, d in enumerate(days):
        d.sma = closes[k - 120:k].mean() if k >= 120 else None
    return days


class Sim:
    def __init__(self, p, etf, log=False):
        self.p, self.etf = p, etf
        self.stack = []                       # [가격, 수량]  [0] = L1
        self.vault = 0.0
        self.active = p.seed
        self.split(p.seed)
        self.lps = None
        self.log = [] if log else None
        self.st = dict(buys=0, sells=0, init=0, dip=0, vac=0, merges=0, grads=0, dep_cash=0, dep_cap=0, dep_days=0,
                       unaffordable=0, ha_expired=0, sell_cancel=0, buy_cancel=0, buy_over_limit=0, sell_under_limit=0, core_deficit=0, neg_cash=0, vac_core_short=0, sweep_sells=0, max_layers=0)
        self.date = None
        self.lim = dict(buy_unfilled=0, sell_unfilled=0, buy_at_limit=0, sell_at_limit=0, sell_nonprefix=0)
        self.events = []                      # v2 지정가 밖 체결 + v3 미체결/지정가 체결
        self.traded = self.bought = False
        self.idle = 0

    def split(self, total):
        self.core, self.safe, self.res = total * 0.6, total * 0.3, total * 0.1

    @property
    def cash(self):
        return self.core + self.safe + self.res + self.vault

    @property
    def shares(self):
        return sum(q for _, q in self.stack)

    def b_stock(self):
        return self.active * 0.6 * self.p.core_pct / 100

    def tax_rate(self):
        if self.etf or not self.p.tax:
            return 0.0
        return 0.0015 if self.date < "20260101" else 0.0020

    def sell(self, idxs, price, kind):
        """idxs 층을 price 에 매도. 층별 로그"""
        for i in sorted(idxs, reverse=True):
            p0, q = self.stack.pop(i)
            self.core += q * price * (1 - self.p.fee - self.tax_rate())
            self.st["sells"] += 1
            if self.log is not None:
                self.log.append((self.date, kind, "S", q, price, p0, self.tax_rate()))
        self.traded = True
        if self.stack:
            self.lps = price if self._bar_lps is None else min(self._bar_lps, price)
            self._bar_lps = self.lps
        else:
            self.graduate()

    def graduate(self):
        self.st["grads"] += 1
        total = self.core + self.safe + self.res
        if self.p.mode == "simple":
            if total > self.p.seed:
                self.vault += total - self.p.seed
                total = self.p.seed
            self.active = total
        else:
            self.active = total
        self.split(total)
        self.lps = None

    def sweep(self, o, h, kind="sweep"):
        """층별 +4% 지정가. o: 봉 시가, h: 고가(None 이면 시가만)"""
        self._bar_lps = None
        hit = []
        for i, (p0, _) in enumerate(self.stack):
            t = ceil_tick(p0 * 1.04, self.etf)
            if o >= t:
                hit.append((o, i, p0))
            elif h is not None and h >= t:
                hit.append((t, i, p0))
        if not hit:
            return
        # 같은 가격은 한 번에, 낮은 가격부터. 인덱스는 객체로 다시 찾음
        objs = [(px, self.stack[i]) for px, i, _ in sorted(hit, key=lambda x: x[0])]
        for px, obj in objs:
            i = next(k for k, s in enumerate(self.stack) if s is obj)
            self.st["sweep_sells"] += 1
            self.sell([i], px, kind)

    def push(self, price, q):
        self.stack.insert(0, [price, q])
        if len(self.stack) == 8:
            new, l1, l2, mid, l7 = self.stack[0], self.stack[1], self.stack[2], self.stack[3:7], self.stack[7]
            # 새 매수 뒤: new=L1, 구L1=L2, 구L2=stack[2], 구L7=stack[7]
            mq = l2[1] + l7[1]
            merged = [(l2[0] * l2[1] + l7[0] * l7[1]) / mq, mq]
            self.stack = [new, l1] + sorted(mid + [merged], key=lambda s: s[0])
            self.st["merges"] += 1
        self.st["max_layers"] = max(self.st["max_layers"], len(self.stack))

    def try_buy(self, d, j, kind, pref):
        p = self.p
        bs = self.b_stock()
        need = bs * (1 + 2 * p.fee)
        avail = self.core + self.res + self.safe
        short = avail < need - 1e-6
        invested = sum(a * q for a, q in self.stack)
        capped = p.cap < 100 and invested + bs > self.active * p.cap / 100 + 1e-6
        if short or capped:
            self.st["dep_cash"] += int(short)
            self.st["dep_cap"] += int(capped)
            self.st["dep_days"] += 1
            if self.log is not None:
                self.log.append((self.date, kind, "DEP", 0, d.c[j], int(short), int(capped)))
            return
        cur = d.c[j]                          # A8: P_exec = 주문 시점 현재가(확정봉 종가)
        if p.fill == "next_open":
            px = d.o[j + 1]
        else:
            px = cur
        if p.slip:
            px += p.slip * tick(px, self.etf)
        q = int(bs // max(pref, cur))
        if q < 1:
            self.st["unaffordable"] += 1
            return
        if p.buy_limit:                           # K14~K17: 미체결이면 상태 불변
            L = min(cur * 1.003, bs / q)
            if p.limit_tick:
                L = floor_tick(L, self.etf)
            fp = limit_fill("B", p.buy_limit, L, d.o[j + 1], d.h[j + 1], d.l[j + 1])
            if fp != d.o[j + 1]:
                self.event("B", kind, d, j, L, fp, q)
            if fp is None:
                self.lim["buy_unfilled"] += 1
                return
            self.lim["buy_at_limit"] += int(fp != d.o[j + 1])
            px = fp
        if self.core < need:                       # 예비현금 -> SGOV(현금) 순서
            gap = need - self.core
            a = min(gap, self.res)
            b = gap - a
            self.res -= a
            self.safe -= b
            self.core += a + b
        if px > min(cur * 1.003, bs / q) + 1e-6:
            self.st["buy_over_limit"] += 1    # 참고 계수 (X4)
            if not p.buy_limit:
                L = min(cur * 1.003, bs / q)
                self.event("B", kind, d, j, floor_tick(L, self.etf) if p.limit_tick else L, px, q)
        self.core -= q * px * (1 + p.fee)
        if self.core < -1e-6:                 # 체결가 갭 초과분은 예비 -> SGOV(현금)
            self.st["core_deficit"] += 1
            for name in ("res", "safe"):
                a = min(-self.core, getattr(self, name))
                setattr(self, name, getattr(self, name) - a)
                self.core += a
            if self.core < -1e-6:
                self.st["neg_cash"] += 1
        if self.core < need and self.res > 0:  # A6: 선제 재충전
            a = min(need - self.core, self.res)
            self.res -= a
            self.core += a
        self.lps = None                        # A1: 새 매수 때 초기화
        self.push(px, q)
        self.traded = self.bought = True
        self.st["buys"] += 1
        self.st[kind] += 1
        if self.log is not None:
            self.log.append((self.date, kind, "B", q, px, pref, int(d.hm[j])))

    def event(self, side, kind, d, j, L, fp, q):
        k = j + 1
        self.events.append(dict(side=side, kind=kind, date=self.date, hm=int(d.hm[k]), limit=L, conf_close=d.c[j],
                                o=d.o[k], h=d.h[k], l=d.l[k], c=d.c[k], fill=fp, qty=q))

    def sell_under_limit_inc(self):
        self.st["sell_under_limit"] += 1

    def decide(self, d, prev_t1h):
        """T-1h 판정 -> 체결 봉 인덱스(없으면 None)"""
        p, i, L = self.p, d.i, d.last
        if i < 0 or L + 1 >= len(d.c):
            return None
        px = d.c[i]
        self._bar_lps = None
        if not self.stack:
            for j in range(i, L + 1):
                if not (p.ha and d.bear[j]):
                    self.try_buy(d, j, "init", px)
                    return j + 1
            self.st["ha_expired"] += 1
            return None
        l1 = self.stack[0][0]
        if px >= l1 * 1.01 - 1e-9:
            for j in range(i, L + 1):
                if p.ha and d.bull[j]:
                    continue
                c = d.c[j]
                if c >= l1 * 1.01 - 1e-9:
                    idx = [0] if p.sell_scope == "l1" else [k for k, (a, _) in enumerate(self.stack) if c >= a * 1.01 - 1e-9]
                    fp = d.o[j + 1] if p.fill == "next_open" else c
                    if p.slip:
                        fp -= p.slip * tick(fp, self.etf)
                    if idx:
                        top = max(self.stack[k][0] for k in idx)
                        raw = max(ceil_tick(top * 1.01, self.etf), c * 0.9975)
                        L = ceil_tick(raw, self.etf) if p.limit_tick else raw
                        qs = sum(self.stack[k][1] for k in idx)
                        if p.sell_limit:
                            fp = limit_fill("S", p.sell_limit, L, d.o[j + 1], d.h[j + 1], d.l[j + 1])
                            if fp != d.o[j + 1]:
                                self.event("S", "t1h", d, j, L, fp, qs)
                            if fp is None:
                                self.lim["sell_unfilled"] += 1
                                return None
                            self.lim["sell_at_limit"] += int(fp != d.o[j + 1])
                        elif fp < raw - 1e-6:
                            self.sell_under_limit_inc()
                            self.event("S", "t1h", d, j, L, fp, qs)
                        if idx != list(range(len(idx))):
                            self.lim["sell_nonprefix"] += 1   # 관찰용: 대상이 원장 앞쪽 연속이 아님
                    self.sell(idx, fp, "t1h")
                    return j + 1
                break
            self.st["sell_cancel"] += 1
            return None
        ref = l1 if self.lps is None else min(l1, self.lps)
        drop = p.ladder[min(len(self.stack), 7) - 1] / 100
        trig = ref * (1 - drop)
        dead = l1 * 0.99                       # 데드존 하단 (A2)
        if px <= trig + 1e-9 and px <= dead + 1e-9:
            return self.wait_buy(d, "dip", ref, lambda c: c <= trig + 1e-9 and c <= dead + 1e-9)
        r_t = l1 if prev_t1h is None else prev_t1h                 # X1
        if (p.vacuum and self.idle >= 5 and d.sma is not None and px > d.sma
                and px / r_t - 1 <= -0.01 + 1e-12 and px <= l1 * 0.99 + 1e-9):
            if self.core >= self.b_stock() * (1 + 2 * p.fee) - 1e-6:
                return self.wait_buy(d, "vac", min(r_t, l1),       # A5
                                     lambda c: c <= r_t * 0.99 + 1e-9 and c <= l1 * 0.99 + 1e-9)
            self.st["vac_core_short"] += 1
        return None

    def wait_buy(self, d, kind, pref, still_ok):
        """A9: HA 음봉이면 대기, 해제 첫 봉에서 1회 재확인"""
        for j in range(d.i, d.last + 1):
            if self.p.ha and d.bear[j]:
                continue
            if j > d.i and not still_ok(d.c[j]):
                self.st["buy_cancel"] += 1
                return None
            self.try_buy(d, j, kind, pref)
            return j + 1
        self.st["ha_expired"] += 1
        return None

    def run(self, days):
        p = self.p
        curve = []
        mpeak, mmdd = p.seed, 0.0
        prev_t1h = None
        carry = False                          # A4: 애프터 체결은 다음 거래일 몫

        def mark(prices):
            nonlocal mpeak, mmdd
            if len(prices) == 0:
                return
            eq = self.cash + self.shares * prices
            pk = np.maximum.accumulate(np.maximum(eq, mpeak))
            mmdd = max(mmdd, float(np.max(1 - eq / pk)))
            mpeak = float(pk[-1])

        for d in days:
            self.date = d.date
            self.traded, carry = carry, False
            self.bought = False
            day_sells = self.st["sells"] + self.st["buys"]
            if p.sweep != "off" and self.stack:
                self.sweep(d.o[0], None)
            start = 0
            if p.sweep == "wide":
                for k in range(0, max(d.i, 0) + 1):
                    if self.stack and d.h[k] >= min(a for a, _ in self.stack) * 1.04:
                        mark(d.c[start:k])
                        start = k
                        self.sweep(d.o[k], d.h[k])
            # 판정 전 보유 상태로 체결 봉 앞까지 평가
            before = (self.core, self.safe, self.res, self.vault, [s[:] for s in self.stack])
            n_state = (self.cash, self.shares)
            fi = self.decide(d, prev_t1h)
            if fi is None:
                mark(d.c[start:])
            else:
                after_cash, after_sh = self.cash, self.shares
                eq = n_state[0] + n_state[1] * d.c[start:fi]
                if len(eq):
                    pk = np.maximum.accumulate(np.maximum(eq, mpeak))
                    mmdd = max(mmdd, float(np.max(1 - eq / pk)))
                    mpeak = float(pk[-1])
                mark(d.c[fi:])
            if d.i >= 0:
                prev_t1h = d.c[d.i]
            close = d.c[-1]
            curve.append((d.date, self.cash + self.shares * close, self.cash, self.shares * close))
            quiet = not (self.traded if p.notrade == "any" else self.bought)
            self.idle = self.idle + 1 if quiet else 0
            if p.sweep in ("open_am", "wide"):
                self.traded = False
                for o, h in d.am:
                    if self.stack:
                        self.sweep(o, h, "sweep_am")
                carry = self.traded
            curve[-1] += (self.st["sells"] + self.st["buys"] > day_sells,)
        return curve, mmdd


def run(days, p, etf, log=False):
    s = Sim(p, etf, log)
    curve, mmdd = s.run(days)
    peak, mdd, pk_d, best = p.seed, 0.0, "start", ("-", "-", None)
    quiet = longest = 0
    for row in curve:
        date, eq, cash, stock, traded = row
        if eq > peak:
            peak, pk_d = eq, date
        dd = 1 - eq / peak
        if dd > mdd:
            mdd, best = dd, (pk_d, date, (cash, stock))
        quiet = 0 if traded else quiet + 1
        longest = max(longest, quiet)
    last = days[-1].c[-1]
    # 마지막 날 애프터 체결까지 반영한 최종 평가
    final = s.cash + s.shares * last
    cost = sum(a * q for a, q in s.stack)
    unreal = s.shares * last - cost
    m = dict(final=final, ret=final / p.seed - 1, mdd_close=mdd, mdd_minute=mmdd, mdd_peak=best[0], mdd_trough=best[1],
             trough_cash=best[2][0] if best[2] else None, trough_stock=best[2][1] if best[2] else None,
             end_cash=s.cash, end_vault=s.vault, end_shares=s.shares, end_layers=len(s.stack),
             end_stock=s.shares * last, unrealized=unreal, realized=final - p.seed - unreal,
             longest_no_trade=longest, **s.st, **s.lim)
    return m, curve, s
