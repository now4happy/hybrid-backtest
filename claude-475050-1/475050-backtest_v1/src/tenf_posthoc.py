"""사후 추가(잠근 기준 밖, 결과를 본 뒤): F 완성 전에는 매도하지 않고 눌림 매수만 쌓는 해석. 나머지는 tenf.py 와 같음.
python3 tenf_posthoc.py <config> <toss_csv> <out>"""
import sys, itertools
import pandas as pd
import tenf
from common import *

class NoSellBeforeDone(tenf.FSim):
    def sweep(self, o, h, kind="sweep"):
        if self.done:
            super().sweep(o, h, kind)
    def decide(self, d, prev_t1h):
        if not self.done and self.stack and d.i >= 0 and d.c[d.i] >= self.stack[0][0] * 1.01 - 1e-9:
            return None
        return super().decide(d, prev_t1h)

if __name__ == "__main__":
    ctx = Ctx(sys.argv[1], sys.argv[2]); days = ctx.days(); out = sys.argv[3]
    tenf.FSim = NoSellBeforeDone
    S, F, T, TC = [], [], [], []
    for rule, (g, frac), forever in itertools.product(RULES, (("r1", .01), ("r7", .08)), (False, True)):
        s, fs, tr, _, tc = tenf.run10(days, ctx.table_p(19.0, 1_000_000, rule, "off"), ctx.etf, ctx.divs, frac, forever)
        k = dict(rule=rule, gate=g, after_1y="hold_forever" if forever else "sell_after_1y")
        S.append(dict(**k, **s)); F += [dict(**k, **r) for r in fs]; T += [dict(**k, **r) for r in tr]; TC += [dict(**k, **r) for r in tc]
    for rows, n in ((S, "summary"), (F, "f"), (T, "trades"), (TC, "equity")):
        pd.DataFrame(rows).to_csv(f"{out}/posthoc_tenf_{n}.csv", index=False)
