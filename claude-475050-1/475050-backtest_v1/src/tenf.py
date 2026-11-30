"""10F 누적. F 규칙은 docs/CRITERIA.md F1~F7 (일부는 Claude 가정)."""
import numpy as np, pandas as pd
import v30
from v30 import floor_tick, limit_fill
from v50 import Sim50, metrics

F_SEED, MAX_F, TRANCHE = 1_000_000, 10, 0.114

class FSim(Sim50):
    def __init__(self, p, etf, divs, gate=None, hold_forever=False):
        super().__init__(p, etf, True, hold=0, divs=divs)
        self.gate, self.forever = gate, hold_forever   # gate = (앞 F L1, 낙폭비율) 첫 매수 전용
        self.qfix = None
        self.done = None                               # (date, L1, 보유수량, 원가)
        self.qfix_log = []
        self.started = None
        self.locked_skip = 0

    def locked(self):
        if not self.done:
            return False
        return self.forever or pd.Timestamp(self.date) < pd.Timestamp(self.done[0]) + pd.Timedelta(days=365)

    def sweep(self, o, h, kind="sweep"):
        if not self.locked():
            super().sweep(o, h, kind)

    def decide(self, d, prev_t1h):
        if self.done:                                  # 완성 후: 추가 매수 없음, 1년 뒤 표준 매도만
            if self.locked() or not self.stack or d.i < 0 or d.d_last_invalid:
                self.locked_skip += 1
                return None
            if d.c[d.i] < self.stack[0][0] * 1.01 - 1e-9:
                return None
            return super().decide(d, prev_t1h)
        if self.gate and self.started is None:
            ref, frac = self.gate
            trig = ref * (1 - frac)
            if d.i < 0 or d.last + 1 >= len(d.c) or d.c[d.i] > trig + 1e-9:
                return None
            self._bar_lps = None
            return self.wait_buy(d, "dip", d.c[d.i], lambda c: c <= trig + 1e-9)
        return super().decide(d, prev_t1h)

    def try_buy(self, d, j, kind, pref):
        p = self.p
        cur = d.c[j]
        if not self.stack or self.qfix is None:
            q = int(self.b_stock() // max(pref, cur))
        else:
            q = self.qfix
        if q < 1:
            self.st["unaffordable"] += 1
            return
        need = q * cur * (1 + 2 * p.fee)
        if self.core + self.res + self.safe < need - 1e-6:
            self.st["dep_cash"] += 1; self.st["dep_days"] += 1
            return
        px = d.o[j + 1]
        if p.buy_limit:
            L = floor_tick(cur * 1.003, self.etf)
            px = limit_fill("B", p.buy_limit, L, d.o[j + 1], d.h[j + 1], d.l[j + 1])
            if px is None:
                self.lim["buy_unfilled"] += 1
                return
        if not self.stack:
            self.qfix = q
            self.qfix_log.append((self.date, q))
        cost = q * px * (1 + p.fee)
        for name in ("core", "res", "safe"):
            a = min(cost, getattr(self, name))
            setattr(self, name, getattr(self, name) - a)
            cost -= a
        if cost > 1e-6:
            self.core -= cost; self.st["neg_cash"] += 1
        self.lps = None
        self.push(px, q)
        self.traded = self.bought = True
        self.started = self.started or self.date
        self.st["buys"] += 1; self.st[kind] += 1
        self.log.append((self.date, kind, "B", q, px, pref, int(d.hm[j])))
        if len(self.stack) >= 7 and not self.done:
            self.done = (self.date, self.stack[0][0], self.shares, sum(a * b for a, b in self.stack))

def run10(days, p, etf, divs, frac, hold_forever=False):
    n = len(days)
    for d in days:
        d.d_last_invalid = d.last + 1 >= len(d.c)
    total, cost = np.zeros(n), np.zeros(n)
    committed_eq, committed = np.zeros(n), np.zeros(n)
    fs, trades, curves, s0, gate = [], [], [], 0, None
    for k in range(1, MAX_F + 1):
        eq = np.full(n, float(F_SEED))
        if s0 is None or s0 >= n:
            total += eq
            continue
        s = FSim(p, etf, divs, gate, hold_forever)
        curve, _ = s.run(days[s0:])
        eq[s0:] = [r[1] for r in curve]
        stock = np.zeros(n); stock[s0:] = [r[3] for r in curve]
        total += eq; cost += stock
        started = s.started
        if started:
            i0 = next(i for i, d in enumerate(days) if d.date == started)
            committed[i0:] += F_SEED; committed_eq[i0:] += eq[i0:]
            invested_peak, held_cost = 0.0, 0.0
            for l in s.log:
                if l[2] == "B":
                    held_cost += l[3] * l[4] * 1.0007
                elif l[2] == "S":
                    held_cost -= l[3] * l[5] * 1.0007
                invested_peak = max(invested_peak, held_cost)
            fs.append(dict(f=k, start=started, qfix=" ".join(f"{a}:{b}" for a, b in s.qfix_log),
                           done=s.done[0] if s.done else "", done_shares=s.done[2] if s.done else "",
                           done_cost=s.done[3] if s.done else "", buys=s.st["buys"], sells=s.st["sells"], grads=s.st["grads"],
                           dep_cash=s.st["dep_cash"], unaffordable=s.st["unaffordable"], neg_cash=s.st["neg_cash"],
                           peak_invested=invested_peak, end_shares=s.shares, end_equity=eq[-1], ret=eq[-1] / F_SEED - 1,
                           min_cash=min(r[2] for r in curve), fills=s.st["fills"], fill_gt_barvol=s.st["fill_gt_barvol"]))
            trades += [dict(f=k, date=l[0], kind=l[1], side=l[2], qty=l[3], price=l[4]) for l in s.log]
            curves += [dict(f=k, date=r[0], equity=r[1], cash=r[2], stock=r[3]) for r in curve]
        if not s.done:
            s0 = None
        else:
            s0 = next(i for i, d in enumerate(days) if d.date == s.done[0]) + 1
            gate = (s.done[1], frac)
    base = F_SEED * MAX_F
    pk = np.maximum.accumulate(np.maximum(total, base))
    # 투입 F 기준 MDD: 신규 투입을 빼고 보는 시간가중 지수
    twr, prev_eq, prev_c, idx = [], 0.0, 0.0, 1.0
    for e, c in zip(committed_eq, committed):
        denom = prev_eq + (c - prev_c)
        idx *= e / denom if denom else 1.0
        twr.append(idx); prev_eq, prev_c = e, c
    twr = np.array(twr); tpk = np.maximum.accumulate(np.maximum(twr, 1.0))
    nf, done = len(fs), sum(1 for f in fs if f["done"])
    pnl = total[-1] - base
    summ = dict(f_started=nf, f_done=done, pnl=pnl, ret_on_10m=pnl / base,
                ret_on_committed=pnl / (nf * F_SEED) if nf else 0.0,
                mdd_10m=float(np.max(1 - total / pk)), mdd_committed_twr=float(np.max(1 - twr / tpk)),
                max_stock_value=float(cost.max()), max_cash_used=max_cash_used(trades),
                end_stock=float(cost[-1]), dep_cash=sum(f["dep_cash"] for f in fs),
                unaffordable=sum(f["unaffordable"] for f in fs),
                fills=sum(f["fills"] for f in fs), fill_gt_barvol=sum(f["fill_gt_barvol"] for f in fs))
    total_curve = [dict(date=d.date, equity_10m=a, committed=b, committed_equity=c) for d, a, b, c in zip(days, total, committed, committed_eq)]
    return summ, fs, trades, curves, total_curve

def max_cash_used(trades):
    """전체 F 합산 보유 원가(수수료 포함, 원장 가격 기준) 최고치. 매도는 같은 F 의 해당 층 원가 대신 평균원가로 차감"""
    pos, peak = {}, 0.0
    for t in sorted(trades, key=lambda r: (r["date"], r["f"])):
        q, c = pos.get(t["f"], (0, 0.0))
        if t["side"] == "B":
            pos[t["f"]] = (q + t["qty"], c + t["qty"] * t["price"] * 1.0007)
        else:
            pos[t["f"]] = (q - t["qty"], c * (q - t["qty"]) / q)
        peak = max(peak, sum(v[1] for v in pos.values()))
    return peak
