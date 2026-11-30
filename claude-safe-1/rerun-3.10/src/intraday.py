"""장중 반복 판정. v30.py/v50.py 는 수정 없음: 매 봉마다 d.i=d.last=j 인 하루 사본을 v30 decide 에 넘겨
같은 매매 규칙을 그 봉 하나에서 평가한다. 백테스트 전용, 주문 코드 없음."""
import copy
import numpy as np
import v30, v50

MODES = ("t1h", "intra", "gate10")
EPS = 1e-9


def minute(hm):
    return int(hm) // 100 * 60 + int(hm) % 100


class ISim(v50.Sim50):
    def __init__(self, p, etf, mode="intra", fill="all", tick_cost=0.0, divs=None):
        assert mode in MODES and fill in ("all", "nozero", "le_vol", "le_10pct")
        super().__init__(p, etf, True, divs=divs)
        self.mode, self.fillrule, self.tick_cost = mode, fill, tick_cost
        self.fills, self.short, self.blocked, self.paths = [], [], [], []
        self.bucket = None
        self.cur = None

    # 현금 부족/1주 미달 진단 (규칙은 바꾸지 않음)
    def try_buy(self, d, j, kind, pref):
        s0 = dict(self.st)
        bs, avail = self.b_stock(), self.core + self.res + self.safe
        layers = len(self.stack)
        super().try_buy(d, j, kind, pref)
        for key, why in (("dep_cash", "cash"), ("dep_cap", "cap"), ("unaffordable", "lt1share")):
            if self.st[key] > s0[key]:
                self.short.append(dict(date=self.date, signal_hm=int(d.hm[j]), why=why, kind=kind, layers=layers,
                                       intended=bs, avail=avail, price=float(d.c[j])))

    def _snap(self):
        return (self.core, self.safe, self.res, self.vault, self.active, [copy.copy(x) for x in self.stack], self.lps,
                self._bar_lps if hasattr(self, "_bar_lps") else None, dict(self.st), dict(self.lim), len(self.log),
                len(self.events), len(self.short), self.traded, self.bought)

    def _restore(self, s):
        (self.core, self.safe, self.res, self.vault, self.active, self.stack, self.lps, self._bar_lps, st, lim, nl, ne, ns,
         self.traded, self.bought) = s
        self.st, self.lim = st, lim
        del self.log[nl:], self.events[ne:], self.short[ns:]

    def _call(self, d, view, prev_t1h, signal_bar=None):
        """v30 decide 한 번. 체결이 생기면 기록하고 체결 봉 인덱스를 돌려줌 (없으면 None)"""
        n0 = len(self.log)
        l1 = self.stack[0][0] if self.stack else None
        lps, layers = self.lps, len(self.stack)
        snap = self._snap() if self.fillrule != "all" else None
        fi = v30.Sim.decide(self, view, prev_t1h)
        new = [r for r in self.log[n0:] if r[2] in ("B", "S")]
        if not new:
            return None, fi
        qty, vol = sum(r[3] for r in new), float(d.v[fi])
        if ((self.fillrule == "nozero" and vol <= 0) or (self.fillrule == "le_vol" and qty > vol)
                or (self.fillrule == "le_10pct" and qty > 0.1 * vol)):
            self._restore(snap)
            self.blocked.append(dict(date=d.date, fill_hm=int(d.hm[fi]), side=new[0][2], qty=qty, bar_volume=vol))
            return None, fi
        self.vol = vol
        self._track(n0)
        if self.tick_cost:                      # 비용 민감도: 체결 1주당 정액 추가 차감
            self.core -= qty * self.tick_cost
        j = fi - 1
        side = new[0][2]
        trig = dead = None
        if l1 is not None:
            ref = l1 if lps is None else min(l1, lps)
            trig, dead = ref * (1 - self.p.ladder[min(layers, 7) - 1] / 100), l1 * 0.99
        for r in new:
            self.fills.append(dict(date=d.date, signal_hm=int(d.hm[j]) if self.mode != "t1h" or signal_bar else int(d.hm[j]),
                                   signal_close=float(d.c[j]), fill_hm=int(d.hm[fi]), kind=r[1], side=side, qty=r[3], price=float(r[4]),
                                   layer_cost=float(r[5]) if side == "S" else None, layers_before=layers, l1_before=l1,
                                   lps_before=lps, buy_trigger=trig, deadzone=dead, sell_trigger=None if l1 is None else l1 * 1.01,
                                   bar_low=float(d.l[fi]), bar_high=float(d.h[fi]), bar_volume=vol,
                                   day_low=float(d.l.min()), day_high=float(d.h.max()), layers_after=len(self.stack)))
        return fi, fi

    def decide(self, d, prev_t1h):
        n = len(d.c)
        path = np.empty(n)
        start = [0]
        c0, s0 = self.cash + self.recv, self.shares
        path[:] = c0 + s0 * d.c
        expo = np.zeros(n) + s0

        def after(fi):
            path[fi:] = self.cash + self.recv + self.shares * d.c[fi:]
            expo[fi:] = self.shares

        if self.mode == "t1h":
            fi, _ = self._call(d, d, prev_t1h)
            if fi is not None:
                after(fi)
        else:
            self.bucket = None
            open_min = minute(d.hm[0]) if len(d.hm) else 0
            view = copy.copy(d)
            for j in range(0, d.last + 1):
                if j + 1 >= n:
                    break
                if self.mode == "gate10" and self.stack and d.c[j] < self.stack[0][0] * 1.01 - EPS:
                    b = (minute(d.hm[j]) - open_min) // 10
                    if b == self.bucket:
                        continue
                    if not d.bear[j]:
                        self.bucket = b
                view.i = view.last = j
                fi, _ = self._call(d, view, prev_t1h, True)
                if fi is not None:
                    after(fi)
        self.paths.append((d.date, path, expo * d.c / path))
        return None            # v50.run 의 자체 분봉 MDD 는 쓰지 않고 paths 로 다시 계산


def run(days, p, etf, divs, mode, fill="all", tick_cost=0.0):
    s = ISim(p, etf, mode, fill, tick_cost, divs=divs)
    curve, _ = s.run(days)
    assert not any(d.halt for d in days)
    m = v50.metrics(s, days, curve, 0.0)
    path = np.concatenate([x[1] for x in s.paths])
    pk = np.maximum.accumulate(np.maximum(path, p.seed))
    m["mdd_minute"] = float(np.max(1 - path / pk))
    m["avg_exposure_minute"] = float(np.mean(np.concatenate([x[2] for x in s.paths])))
    m.update(s.st)
    m.update(s.lim)
    return m, curve, s
