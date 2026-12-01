# FILE: meritz_hybrid_bot/engine.py   (MERITZ_HYBRID v1.0.0)
"""v30.py(sha256 9aad3e82...) decide/try_buy/push/sell 이식. 장중 판정은 intraday.py gate10 처럼
'확정 1분봉 하나'에서 v30 규칙을 평가한다. 통신·파일 없음 (순수 계산)."""
import math

import config as C

EPS = 1e-9


class HA:
    """v30.ha_flags 를 봉 하나씩"""
    def __init__(self):
        self.prev = None

    def add(self, o, h, l, c):
        """-> (bear: 음봉·무머리, bull: 양봉·무아랫꼬리)"""
        hc = (o + h + l + c) / 4
        ho = (o + c) / 2 if self.prev is None else (self.prev[0] + self.prev[1]) / 2
        hh, hl = max(h, ho, hc), min(l, ho, hc)
        rc, ro, rh, rl = (math.floor(x + 0.5) for x in (hc, ho, hh, hl))
        self.prev = (ho, hc)
        return rc < ro and rh <= ro, rc > ro and rl >= ro


class Engine:
    def __init__(self, sell_fee=C.FEE, state=None):
        self.sell_fee = sell_fee                # 층 원가에 넣는 수수료율 (v30 대조 때만 0)
        s = state or {}
        self.stack = [list(x) for x in s.get("stack", [])]   # [매수가, 수량], [0] = L1
        self.lps = s.get("lps")
        self.active = s.get("active", C.SEED)
        self.core = s.get("core", C.SEED * C.CORE_RATIO)
        self.bucket = s.get("bucket")

    def dump(self):
        return dict(stack=self.stack, lps=self.lps, active=self.active, core=self.core, bucket=self.bucket)

    @property
    def shares(self):
        return sum(q for _, q in self.stack)

    def budget(self):
        return self.active * C.CORE_RATIO * C.CORE_PCT / 100

    def sell_line(self, price):
        return price * (1 + self.sell_fee) * (1 + C.SELL_PROFIT)

    def evaluate(self, minute_of_day, c, bear, bull, idle=0, sma=None, prev_t1h=None):
        """확정봉 1개 판정. -> None | dict(side, kind, qty, [idx], [pref])"""
        if self.stack and c < self.stack[0][0] * 1.01 - EPS:       # gate10: 매수 쪽은 10분 구간당 1번
            b = (minute_of_day - 9 * 60) // C.BUCKET_MIN
            if b == self.bucket:
                return None
            if not bear:
                self.bucket = b
        if not self.stack:
            return None if bear else self._buy("init", c, c)
        l1 = self.stack[0][0]
        if c >= l1 * 1.01 - EPS:                                    # 매도 구역 (이때는 사지 않음)
            if bull:
                return None
            if c < self.sell_line(l1) - EPS:
                return None
            idx = [k for k, (p, _) in enumerate(self.stack) if c >= self.sell_line(p) - EPS]
            return dict(side="SELL", kind="sweep", idx=idx, qty=sum(self.stack[k][1] for k in idx))
        ref = l1 if self.lps is None else min(l1, self.lps)
        trig = ref * (1 - C.LADDER[min(len(self.stack), 7) - 1] / 100)
        dead = l1 * C.DEADZONE
        if c <= trig + EPS and c <= dead + EPS:
            return None if bear else self._buy("dip", ref, c)
        r_t = l1 if prev_t1h is None else prev_t1h                  # 진공
        if (idle >= C.VAC_IDLE_DAYS and sma is not None and c > sma
                and c / r_t - 1 <= -C.VAC_DROP + 1e-12 and c <= l1 * C.DEADZONE + EPS):
            if self.core >= self.budget() * (1 + 2 * C.FEE) - 1e-6:
                return None if bear else self._buy("vac", min(r_t, l1), c)
        return None

    def _buy(self, kind, pref, c):
        q = int(self.budget() // max(pref, c))
        return None if q < 1 else dict(side="BUY", kind=kind, qty=q, pref=pref)

    def apply_buy(self, price, qty):
        self.core -= qty * price * (1 + C.FEE)
        self.lps = None
        self.stack.insert(0, [price, qty])
        if len(self.stack) == 8:                # v30.push 그대로 (5층 상한이라 실전에서는 닿지 않음)
            new, l1, l2, mid, l7 = self.stack[0], self.stack[1], self.stack[2], self.stack[3:7], self.stack[7]
            mq = l2[1] + l7[1]
            merged = [(l2[0] * l2[1] + l7[0] * l7[1]) / mq, mq]
            self.stack = [new, l1] + sorted(mid + [merged], key=lambda s: s[0])

    def apply_sell(self, idx, price):
        """한 번의 스윕(같은 체결가). 부분 매도 뒤 기억 저점 = 매도가"""
        for k in sorted(idx, reverse=True):
            _, q = self.stack.pop(k)
            self.core += q * price * (1 - C.FEE)
        if self.stack:
            self.lps = price
        else:                                   # 졸업 (단리: 초과분은 분리)
            rest = C.SEED * (C.SAFE_RATIO + C.RESERVE_RATIO)
            self.active = min(C.SEED, self.core + rest)
            self.core = self.active * C.CORE_RATIO
            self.lps = None
