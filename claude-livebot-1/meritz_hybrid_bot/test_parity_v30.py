"""engine.py 판정 = v30.Sim.decide (intraday.py gate10 방식) 대조.
V30_DIR=<hybrid-backtest>/claude-475050-1/475050-backtest_v1/src 필요 (numpy, pandas). 없으면 건너뜀.
조건: 원가 수수료 0 (v30 은 매도선에 수수료를 안 넣음), 상한·10분 간격 가드는 main.py 쪽이라 대조 대상 아님."""
import copy, hashlib, os, random, sys, unittest
from pathlib import Path

from engine import HA, Engine

V30_DIR = os.environ.get("V30_DIR")
SHA = "9aad3e82e279ff51eaeb60fc524af377f11d849c7188392a9ae24bbceaeb9320"


@unittest.skipUnless(V30_DIR, "V30_DIR 없음")
class Parity(unittest.TestCase):
    def test_random_series(self):
        import numpy as np
        sys.path.append(V30_DIR)
        import v30
        self.assertEqual(hashlib.sha256((Path(V30_DIR) / "v30.py").read_bytes()).hexdigest(), SHA)
        total = {"B": 0, "S": 0}
        deepest = 0
        for seed in range(400):
            rnd = random.Random(seed)
            n, px = 380, 8595.0
            drift = rnd.choice((-0.0012, -0.0004, 0, 0.0004))
            o, h, l, c = [], [], [], []
            for _ in range(n):
                a = px; px = max(1000, px * (1 + drift + rnd.gauss(0, 0.004)))
                o.append(round(a / 5) * 5); c.append(round(px / 5) * 5)
                h.append(max(o[-1], c[-1]) + 5 * rnd.randint(0, 3)); l.append(min(o[-1], c[-1]) - 5 * rnd.randint(0, 3))
            d = v30.Day(); d.date = "20261202"
            d.hm = np.array([(540 + i) // 60 * 100 + (540 + i) % 60 for i in range(n)])
            d.o, d.h, d.l, d.c = (np.array(x, float) for x in (o, h, l, c))
            d.bear, d.bull, _ = v30.ha_flags(d.o, d.h, d.l, d.c, None)
            d.sma = None
            ref = v30.Sim(v30.P(seed=500_000, sweep="off"), True, log=True)
            eng, ha, bucket = Engine(sell_fee=0), HA(), None
            flags = [ha.add(o[i], h[i], l[i], c[i]) for i in range(n)]
            self.assertEqual([f[0] for f in flags], list(map(bool, d.bear)))
            self.assertEqual([f[1] for f in flags], list(map(bool, d.bull)))
            view = copy.copy(d)
            for j in range(n - 1):
                before = len(ref.log)
                skip = False                                    # intraday.py gate10 과 같은 건너뜀
                if ref.stack and d.c[j] < ref.stack[0][0] * 1.01 - 1e-9:
                    b = j // 10
                    if b == bucket:
                        skip = True
                    elif not d.bear[j]:
                        bucket = b
                if not skip:
                    view.i = view.last = j
                    ref.decide(view, None)
                it = eng.evaluate(540 + j, float(c[j]), *flags[j])
                if it:
                    fp = float(o[j + 1])
                    eng.apply_buy(fp, it["qty"]) if it["side"] == "BUY" else eng.apply_sell(it["idx"], fp)
                new = [r for r in ref.log[before:] if r[2] in ("B", "S")]
                want = (new[0][2], sum(r[3] for r in new)) if new else None
                got = (it["side"][0], it["qty"]) if it else None
                self.assertEqual(got, want, f"seed={seed} bar={j}")
                self.assertEqual(eng.stack, ref.stack, f"seed={seed} bar={j}")
                self.assertEqual(eng.lps, ref.lps, f"seed={seed} bar={j}")
                if new:
                    total[new[0][2]] += 1
                deepest = max(deepest, len(eng.stack))
                if len(eng.stack) >= 5:                         # 실전 상한. 그 위는 v30 의 예비현금 수혈 영역
                    break
        print(f"\n대조 400개 시계열: 매수 {total['B']} 매도묶음 {total['S']} 최대층 {deepest}")


if __name__ == "__main__":
    unittest.main()
