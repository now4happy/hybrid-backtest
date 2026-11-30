"""안전자산 = KOFR ETF(423160) 보유. v30/v50/intraday 는 수정 없음(하위 클래스). 백테스트 전용, 주문 코드 없음.
safe(원 현금) = 안전자산 몫 중 정수주로 못 산 잔여 현금. kq = KOFR 보유 주수."""
import copy, math
import numpy as np
import intraday, v50

class KSim(intraday.ISim):
    def __init__(self, p, etf, kdays, kdivs, mode="gate10", divs=None, kfee=0.0007, ktick=0.0,
                 flat=None, nozero=False, frac=False, grad_full=False):
        self.kq, self.kpx = 0, 0.0
        super().__init__(p, etf, mode, "all", 0.0, divs=divs)
        assert mode in ("intra", "gate10")
        self.kdays, self.kdivs = kdays, kdivs
        self.kfee, self.ktick, self.flat, self.nozero, self.frac, self.grad_full = kfee, ktick, flat, nozero, frac, grad_full
        self.started = self.pending = False
        self.kd = self._fj = None
        self.ktr, self.kdivlog, self.kdaily = [], [], []
        self.kst = dict(blocked_sell=0, blocked_rebal=0)

    @property
    def cash(self):
        return self.core + self.safe + self.res + self.vault + self.kq * self.kpx

    def kp(self, j, field="o"):
        return float(self.flat) if self.flat else float(getattr(self.kd, field)[j])

    def kopen(self, j):
        return not (self.nozero and self.kd.v[j] <= 0)

    def ktrade(self, side, q, j, reason, funded=0.0):
        px = self.kp(j)
        fee = q * px * self.kfee
        tick = q * self.ktick if side == "S" else 0.0
        self.ktr.append(dict(date=self.date, fill_hm=int(self.kd.hm[j]), side=side, qty=q, price=px, fee=fee, tick=tick,
                             reason=reason, funded=funded, bar_low=float(self.kd.l[j]), bar_high=float(self.kd.h[j]),
                             bar_volume=float(self.kd.v[j]), day_low=float(self.kd.l.min()), day_high=float(self.kd.h.max())))
        return fee + tick

    def rebalance(self, j, reason):
        """안전자산 몫(safe 현금 + KOFR 평가) 전부를 KOFR 목표 주수로. 차이 수량만 매매(grad_full: 전량 매도 후 재매수)"""
        if not self.kopen(j):
            self.pending = True
            self.kst["blocked_rebal"] += 1
            return False
        px = self.kp(j)
        if self.grad_full and self.kq:
            q0 = self.kq
            self.safe += q0 * px - self.ktrade("S", q0, j, reason + "_full")
            self.kq = 0
        total = self.safe + self.kq * px

        def left(n):
            d = n - self.kq
            return total - n * px - abs(d) * px * self.kfee - (-d * self.ktick if d < 0 else 0.0)

        if self.frac:
            lo, hi = 0.0, total / px
            for _ in range(80):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if left(mid) >= 0 else (lo, mid)
            n = lo
        else:
            n = int(total // px)
            while n > 0 and left(n) < -1e-9:
                n -= 1
        d = n - self.kq
        cash = left(n)
        if abs(d) > 1e-12:
            self.ktrade("B" if d > 0 else "S", abs(d), j, reason)
        self.kq, self.safe, self.pending = n, cash, False
        return True

    def graduate(self):
        j = self._fj
        px = self.kp(j)
        self.safe += self.kq * px                # 총액에 KOFR 평가액 포함
        q0 = self.kq
        self.kq = 0
        super().graduate()                       # 60/30/10 재분배 (safe = 총액의 30%)
        self.safe -= q0 * px
        self.kq = q0
        if not self.rebalance(j, "graduate") and self.safe < 0:
            self.res += self.safe
            self.safe = 0.0

    def try_buy(self, d, j, kind, pref):
        k = j + 1
        q0, s0 = self.kq, self.safe
        can = q0 > 0 and self.kopen(k)
        if q0 > 0 and not can:
            self.kst["blocked_sell"] += 1
        if can:
            net = self.kp(k) * (1 - self.kfee) - self.ktick
            pool = s0 + q0 * net
            self.safe, self.kq = pool, 0
        super().try_buy(d, j, kind, pref)        # 코어 부족 -> 예비 -> 안전(가상 환산액)
        if can:
            used = pool - self.safe
            if used <= s0 + 1e-7:
                self.safe, self.kq = s0 - used, q0
            else:
                gap = used - s0
                n = gap / net if self.frac else min(q0, math.ceil(gap / net - 1e-9))
                self.safe = s0 + n * net - used
                self.ktrade("S", n, k, "fund", funded=gap)
                self.kq = q0 - n

    def _call(self, d, view, prev_t1h, signal_bar=None):
        self._fj = view.i + 1
        return super()._call(d, view, prev_t1h, signal_bar)

    def decide(self, d, prev_t1h):
        """intraday.ISim.decide 와 같은 판정 루프 + KOFR 분배금·보류매매·분봉 평가"""
        self.kd = kd = self.kdays[d.date]
        assert len(kd.hm) == len(d.hm) and (kd.hm == d.hm).all()
        amt = self.kdivs.get(d.date, 0)
        if amt and self.kq and not self.flat:    # 전 거래일 마감 보유분
            self.recv += self.kq * amt
            self.kdivlog.append(dict(date=d.date, qty=self.kq, per_share=amt, amount=self.kq * amt))
        if not self.started:
            self.started = True
            self.rebalance(0, "start")
        n = len(d.c)
        kc = np.full(n, float(self.flat)) if self.flat else kd.c
        path, expo = np.empty(n), np.empty(n)

        def after(fi):
            base = self.core + self.safe + self.res + self.vault + self.recv
            path[fi:] = base + self.shares * d.c[fi:] + self.kq * kc[fi:]
            expo[fi:] = self.shares

        after(0)
        self.bucket = None
        open_min = intraday.minute(d.hm[0]) if n else 0
        view = copy.copy(d)
        for j in range(0, d.last + 1):
            if j + 1 >= n:
                break
            if self.pending and self.kopen(j):
                self.rebalance(j, "deferred")
                after(j)
            if self.mode == "gate10" and self.stack and d.c[j] < self.stack[0][0] * 1.01 - intraday.EPS:
                b = (intraday.minute(d.hm[j]) - open_min) // 10
                if b == self.bucket:
                    continue
                if not d.bear[j]:
                    self.bucket = b
            view.i = view.last = j
            fi, _ = self._call(d, view, prev_t1h, True)
            if fi is not None:
                after(fi)
        self.kpx = float(kc[-1])
        self.paths.append((d.date, path, expo * d.c / path))
        self.kdaily.append(dict(date=d.date, kq=self.kq, kclose=self.kpx, kvalue=self.kq * self.kpx, safe_cash=self.safe,
                                res=self.res, core=self.core, recv=self.recv, shares=self.shares))
        return None
