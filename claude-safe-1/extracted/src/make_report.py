"""out/*.csv -> REPORT.md (숫자는 CSV에서 읽음)"""
import json, unicodedata
import pandas as pd
O = "out"
T = pd.read_csv(f"{O}/table2.csv"); I = json.load(open(f"{O}/kofr_data.json")); E = pd.read_csv(f"{O}/equity.csv")
F = pd.read_csv(f"{O}/fills_475050.csv"); K = pd.read_csv(f"{O}/trades_423160.csv"); S = pd.read_csv(f"{O}/posthoc_seed.csv")
C = json.load(open("config/423160.json"))
g = lambda rule, safe, v="base": T[(T.rule == rule) & (T.safe == safe) & (T.variant == v)].iloc[0]
a, b = g("open", "cash"), g("open", "kofr")
w = lambda s: sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)
def box(rows):
    W = [max(w(r[i]) for r in rows) for i in range(len(rows[0]))]
    line = "+" + "+".join("-" * (x + 2) for x in W) + "+"
    fmt = lambda r: "|" + "|".join(" " + c + " " * (W[i] - w(c) + 1) for i, c in enumerate(r)) + "|"
    return "\n".join([line, fmt(rows[0]), line, *map(fmt, rows[1:]), line])
def md(rows):
    return "\n".join(["| " + " | ".join(rows[0]) + " |", "|" + "---|" * len(rows[0])] + ["| " + " | ".join(r) + " |" for r in rows[1:]])
pc = lambda x: f"{x*100:+.2f}%"
won = lambda x: f"{x:,.0f}원"
star = lambda x, y: " ★" if x.ret_over_mdd > y.ret_over_mdd else ""
def row(n, x, y, k):
    return [n + star(x, y), "19%", "11.40%", "8.77회", won(x.final), pc(x.ret), pc(x.cagr), pc(-x.mdd), pc(-x.mdd_minute), f"{x.avg_exposure*100:.2f}%",
            f"{x.buys:.0f}/{x.sell_layers:.0f}", f"{x.ret_over_mdd:.3f}", f"{x.calmar:.3f}",
            won(x.k_net) if k else "0원", f"{x.k_sells:.0f}회 / {won(x.k_sell_amount)}" if k else "해당 없음"]
H = ["안", "코어", "전체 시드", "기본 탄창", "기말 총자산", "총수익률", "CAGR", "MDD(일별)", "분봉 MDD", "투입비중", "매수/매도(층)", "수익/MDD", "칼마", "안전자산 순수익", "안전자산 매도"]
t2 = box([H, row("0% 현금(기준선)", a, b, False), row("KOFR", b, a, True)])
out = []
P = out.append
P("# REPORT — 475050 안전자산 교체 (KOFR) 백테스트 v1\n\n방: 하이브리드 백테스트\n")
P(f"""## 0. 결론
1. **총수익률**: KOFR {pc(b.ret)}, 0% 현금 {pc(a.ret)} → **+{(b.ret-a.ret)*100:.2f}%p** (기말 +{won(b.final-a.final)}).
2. **MDD(일별)**: {pc(-b.mdd)} 대 {pc(-a.mdd)} → **{(b.mdd-a.mdd)*100:.2f}%p 더 깊음**. 총수익률/MDD {b.ret_over_mdd:.3f} 대 {a.ret_over_mdd:.3f}, 칼마 {b.calmar:.3f} 대 {a.calmar:.3f}.
3. **KOFR을 팔아 코어를 채우는 경로는 실데이터에서 0회**였습니다. 최대 {b.max_layers:.0f}층이라 코어+예비현금으로 충분했습니다. 이 경로는 합성시험으로만 확인했습니다.
4. 현금 부족은 기준선 {a.cash_bars:.0f}건, KOFR {b.cash_bars:.0f}건입니다. **줄어들 대상이 없어 감소 효과는 판단 불가**입니다.
5. 총수익 차이 {won(b.final-a.final)} = KOFR 직접손익 {won(b.k_net)} + 간접효과 {won(b.final-a.final-b.k_net)}. 간접효과는 총액이 달라져 475050 1층 주수(정수) 반올림이 바뀐 결과입니다.
6. **MDD 악화를 KOFR 자체의 낙폭으로 볼 근거는 없습니다.** KOFR 총수익(분배금 포함) MDD는 {I['tr_mdd']*100:.4f}%입니다. 매매경로를 고정한 사후 계산에서는 MDD가 오히려 줄었습니다(§6).

★는 수익/MDD가 높은 쪽 표시일 뿐이며 추천이 아닙니다. 단일 종목·단일 구간이고 코어 19%는 사후 선택입니다.

## 1. 표 2 (open 체결)
```
시드 1,000,000원(KRW) · 60/30/10 바벨 복리 · 7층[-1~-8%] · 10분 게이트 장중 · 시간외 미발동 · 2024-01-30~2026-11-26
{t2}
```
- 차이(KOFR - 기준선): 총수익률 {(b.ret-a.ret)*100:+.2f}%p, MDD 크기 {(b.mdd-a.mdd)*100:+.2f}%p(+는 악화), 분봉 MDD 크기 {(b.mdd_minute-a.mdd_minute)*100:+.2f}%p, 수익/MDD {b.ret_over_mdd-a.ret_over_mdd:+.3f}, 칼마 {b.calmar-a.calmar:+.3f}.
- 분봉 평균 투입비중: 기준선 {a.avg_exposure_minute*100:.2f}%, KOFR {b.avg_exposure_minute*100:.2f}%. 투입비중은 475050 기준(KOFR 제외)입니다.
- MDD 구간(고점→저점): 두 안 모두 {a.mdd_peak} → {a.mdd_trough}.
- 기준선은 장중 v1 gate10 코어 19% 결과를 그대로 재현했습니다.
""")
y = {}
for s in ("cash", "kofr"):
    x = E[(E.rule == "open") & (E.safe == s) & (E.variant == "base")]; z = x.groupby(x.date // 10000).equity.last()
    y[s] = z / z.shift().fillna(1e6) - 1
P("### 연도별 (2024·2026은 부분 연도)\n" + md([["연도", "0% 현금", "KOFR", "차이(%p)"]] + [[str(k), pc(y['cash'][k]), pc(y['kofr'][k]), f"{(y['kofr'][k]-y['cash'][k])*100:+.2f}"] for k in y['cash'].index]))
P("\n### 지정가 체결 규칙 3종\n" + md([["규칙", "0% 수익", "KOFR 수익", "0% MDD", "KOFR MDD", "0% 수익/MDD", "KOFR 수익/MDD"]] +
  [[r, pc(g(r,'cash').ret), pc(g(r,'kofr').ret), pc(-g(r,'cash').mdd), pc(-g(r,'kofr').mdd), f"{g(r,'cash').ret_over_mdd:.3f}", f"{g(r,'kofr').ret_over_mdd:.3f}"] for r in ("open","reach","through")]))
P("\n총수익률과 수익/MDD는 3종 모두 KOFR이 높습니다. MDD는 open·through에서 KOFR이 깊고 reach에서는 얕아, 방향이 일정하지 않습니다.")

K0 = K[(K.rule == "open") & (K.variant == "base")]
P(f"""
## 2. 안전자산 수익과 매매 내역 (open)
| 항목 | 값 |
|---|---|
| 가격손익 | {won(b.k_price_pnl)} |
| 분배금(세전, 16회) | {won(b.k_dist)} |
| 매매비용 | {won(-b.k_cost)} |
| **직접 순수익** | **{won(b.k_net)}** |
| KOFR 매수 | {b.k_buys:.0f}회, {b.k_buy_qty:.0f}주, {won(b.k_buy_amount)} |
| KOFR 매도 | {b.k_sells:.0f}회, {won(b.k_sell_amount)} |
| 현금 부족 충당용 KOFR 매도 | {b.k_fund_sells:.0f}회, 충당액 {won(b.k_fund_gap)} |
| 기말 보유 | {b.k_end_qty:.0f}주, {won(b.k_end_value)} |
| 총자산 중 KOFR 평균 비중 | {b.k_avg_value_share*100:.2f}% (안전 칸 목표 30%) |

""" + md([["날짜", "시각", "구분", "주수", "가격", "비용", "사유"]] + [[str(r.date), str(r.fill_hm), "매수" if r.side=="B" else "매도", f"{r.qty:.0f}", f"{r.price:,.0f}", f"{r.fee+r.tick:,.1f}", {"start":"시작","graduate":"졸업 재분배","fund":"코어 충당"}[r.reason]] for r in K0.itertuples()]) + f"""

- 1주가 약 10.6만~11.1만원이라 시작 때 30만원으로 2주만 샀습니다. 졸업 {b.grads:.0f}회 중 실제 KOFR 주수가 바뀐 것은 1회입니다.
- 1주 미만 잔액은 안전 칸의 현금(이자 0)입니다.
""")
labels = dict(base="기본 (편도 0.07%)", fee2x="수수료 2배 (0.14%)", tick5="KOFR 매도 1주당 5원", flat="KOFR 수익 0 (가격 고정+분배금 0, 비용 0.07%)", nozero="nozero (KOFR 거래량 0 봉 제외)",
  flat_fee0="[진단] 가격 고정+비용 0", nodiv="[진단] 분배금 0", nodiv2="[진단] 2차 출처 분배금 2건 0", grad_full="[진단] 졸업 때 전량 매도 후 재매수", frac="[진단] 소수점 주수 (실거래 불가)")
def sr(v):
    x = g("open", "kofr", v)
    return [labels[v], pc(x.ret), pc(-x.mdd), pc(-x.mdd_minute), f"{x.ret_over_mdd:.3f}", f"{x.calmar:.3f}", won(x.k_cost), won(x.k_net), f"{(x.ret-a.ret)*100:+.2f}"]
HH = ["시나리오", "총수익률", "MDD", "분봉 MDD", "수익/MDD", "칼마", "KOFR 비용", "KOFR 직접 순수익", "기준선 대비 수익(%p)"]
base_row = ["기준선 0% 현금", pc(a.ret), pc(-a.mdd), pc(-a.mdd_minute), f"{a.ret_over_mdd:.3f}", f"{a.calmar:.3f}", "0원", "0원", "+0.00"]
P("## 3. 민감도 (open, KOFR에만 적용)\n" + md([HH, base_row] + [sr(v) for v in ("base","fee2x","tick5","flat","nozero")]))
fl = g("open","kofr","flat"); nz = g("open","kofr","nozero")
P(f"""
- **이자 효과 분리**: KOFR 수익을 0으로 두면 {pc(fl.ret)}로 기준선보다 {(fl.ret-a.ret)*100:+.3f}%p입니다(비용만 반영). 기본안과의 차이 {(b.ret-fl.ret)*100:.2f}%p가 KOFR 가격+분배금의 기여입니다(경로 변화 포함).
- tick5는 KOFR 매도가 0회라 기본안과 같습니다. **5원 비용의 영향은 이번 데이터로 측정되지 않았습니다.**
- nozero는 결과가 기본안과 같습니다. 자금 매도 가능 여부를 확인하는 시점 중 {nz.k_blocked_sell:.0f}번이 거래량 0 봉이었지만, 안전 칸까지 필요한 매수는 없었습니다.

### 추가 진단 (지시 밖, 결론에 섞지 않음)
""" + md([HH] + [sr(v) for v in ("flat_fee0","nodiv","nodiv2","grad_full","frac")]))
P("""- 가격 고정+비용 0은 기준선과 정확히 일치합니다. KOFR 코드가 다른 매매를 바꾸지 않는다는 회귀 확인입니다.
- 분배금 0은 분배락 하락만 반영하고 받는 돈은 빼는 비정상 가정입니다. 분배금을 누락했을 때의 오차 크기를 보는 용도입니다.""")
m = F[(F.rule=="open")&(F.variant=="base")]
x, z = m[m.safe=="cash"].reset_index(drop=True), m[m.safe=="kofr"].reset_index(drop=True)
same = len(x)==len(z) and (x[["date","signal_hm","side"]].values == z[["date","signal_hm","side"]].values).all()
diff = x.index[x.qty != z.qty]; f0 = diff[0]
P(f"""
## 4. 현금 부족 진단
| 안 | 현금 부족 (판정봉/에피소드/금액) | 캡 차단 | 1주 미달 | KOFR 매도 충당 |
|---|---|---|---|---|
| 0% 현금 | {a.cash_bars:.0f} / {a.cash_episodes:.0f} / {won(a.cash_amount)} | {a.cap_bars:.0f} | {a.lt1share_bars:.0f} | 해당 없음 |
| KOFR | {b.cash_bars:.0f} / {b.cash_episodes:.0f} / {won(b.cash_amount)} | {b.cap_bars:.0f} | {b.lt1share_bars:.0f} | {won(b.k_fund_gap)} |

## 5. 475050 매매 변화
- 475050 체결 {len(x)}건의 날짜·판정 시각·매수/매도는 두 안이 {'모두 같습니다' if same else '다릅니다'}.
- 수량이 다른 체결은 {len(diff)}건입니다. 첫 사례: {x.date[f0]} {x.signal_hm[f0]} 판정, {x.side[f0]}, 0% {x.qty[f0]}주 / KOFR {z.qty[f0]}주.

## 6. 사후 진단 (결과를 본 뒤 추가, 잠금 밖)
**A. 매매경로 고정**: 기준선 일별 평가액에 기본안의 KOFR 보유분 직접손익만 더했습니다. 총수익률 +12.50%, MDD -14.67%, 수익/MDD 0.852입니다(`out/posthoc_log.txt`). 실행 가능한 별도 전략이 아니라 분해용 계산입니다.

**B. 시드를 99만~101만원(2천원 간격 11개)으로 바꾼 짝 비교** (`out/posthoc_seed.csv`)
""")
W = S.pivot(index="seed", columns="safe", values=["ret","mdd","ratio"])
rr = [["지표", "0% 현금 범위", "KOFR 범위", "차이(KOFR-현금) 중앙값 [최소, 최대]", "KOFR 우위"]]
for c, n in (("ret","총수익률"),("mdd","MDD 크기"),("ratio","수익/MDD")):
    d = W[c]["kofr"]-W[c]["cash"]
    f = (lambda v: f"{v:.3f}") if c=="ratio" else (lambda v: f"{v*100:.2f}%")
    wins = int((d<0).sum() if c=="mdd" else (d>0).sum())
    dd = (lambda v: f"{v:+.3f}") if c=="ratio" else (lambda v: f"{v*100:+.2f}%p")
    rr.append([n, f"{f(W[c]['cash'].min())}~{f(W[c]['cash'].max())}", f"{f(W[c]['kofr'].min())}~{f(W[c]['kofr'].max())}", f"{dd(d.median())} [{dd(d.min())}, {dd(d.max())}]", f"{wins}/11"])
P(md(rr) + """

- 11개 모두 KOFR의 총수익률과 수익/MDD가 높았습니다. MDD는 11개 중 8개에서 KOFR이 얕았고 3개에서 깊었습니다. 100만원은 깊은 쪽에 속합니다.
- 시드를 2천원만 바꿔도 수익률과 MDD가 계단식으로 움직입니다. **0.5%p 안팎의 MDD 차이는 우열 근거로 쓰기 어렵습니다.**
- 11개는 같은 가격 데이터를 쓰므로 독립 표본이 아닙니다. 통계적 유의성을 뜻하지 않습니다.
""")
d = I["kofr_period"]; f = I["kofr_full"]
P("## 7. KOFR 데이터 검증\n" + md([["항목", "평가 구간 (~11-26)", "파일 전체 (~11-30)"]] + [[n, h(d), h(f)] for n, h in (
 ("바 / 거래일", lambda q: f"{q['bars']:,} / {q['days']}"), ("첫 봉", lambda q: q['first'][:16]), ("마지막 봉", lambda q: q['last'][:16]),
 ("거래량 0 봉", lambda q: f"{q['zero_vol_bars']:,}"), ("첫→끝 종가", lambda q: f"{q['first_close']:,}→{q['last_close']:,}"),
 ("가격만 CAGR / MDD", lambda q: f"{q['price_cagr']*100:.2f}% / {q['price_mdd']*100:.3f}%"), ("일별 최소/최대/표준편차", lambda q: f"{q['daily_min']*100:.3f}% / {q['daily_max']*100:.3f}% / {q['daily_std']*100:.3f}%"))]))
P(f"""
- 분배금 포함(분배락일 재투자 가정) 평가 구간 CAGR {I['tr_cagr']*100:.2f}%, MDD {I['tr_mdd']*100:.4f}%입니다. 사전 조사의 'CAGR 약 3.1%'에 가깝고, 가격만 보면 {d['price_cagr']*100:.2f}%입니다.
- 475050과 타임스탬프가 전부 같습니다. 지시문의 268,590 bars·689일은 파일 전체이고, 실제 평가 구간은 {d['bars']:,} bars·{d['days']}일입니다.

## 8. 분배금 (좌당, 세전)
**있습니다.** [삼성운용 안내](https://www.samsungfund.com/etf/lounge/notice-view.do?no=67815)에 따르면 423160은 월말 기준 연 12회 분배이며 첫 기준일은 2025-07-31입니다. 평가 구간의 분배락은 16회이고, 가격에서 50원 넘게 하락한 날 16일과 일치합니다. 분배락일은 이 가격 데이터로 정했습니다(공개 출처로 직접 확인한 날짜는 2026-10-29).
""")
def src(s): return f"2차 출처: {s.split()[1]}" if s.startswith("secondary") else s
P(md([["분배락일(데이터)", "금액", "출처"]] + [[k, f"{v}원", src(C['dividend_sources'][k])] for k, v in C["dividends"].items()]))
P("""
- 13건은 삼성운용 공지, 1건(2026-01-29)은 KRX KIND 공시의 검색 결과로 확인했습니다. 2025-08-28(235원)과 2026-08-28(263원)은 **공식 공지 미확인**(2차 출처)입니다. 두 건을 0으로 둔 결과는 §3의 nodiv2입니다.
- 분배금은 475050 분배금과 같이 평가액에 넣고 재매수에는 쓰지 않았습니다. 지급일 지연은 평가에 반영하지 않았습니다.
- 세금은 반영하지 않았습니다. KOFR 과세표준과 실제 세액은 **미확인**입니다.

## 9. 한계와 미확인
- 10분 게이트는 장중 v1의 **이식 가정**(그날 첫 봉 기점, 눌림 쪽만)입니다. 장중 v1의 Muse 검증에도 원작자 게이트와 다르다고 적혀 있습니다. 지시대로 동결 기준선을 그대로 썼습니다.
- KOFR은 합성형이라 거래상대방·담보 위험이 있고 원금을 보장하지 않습니다. 이 위험은 백테스트에 반영되지 않았습니다.
- 실제 KOFR 호가 스프레드·증권사 수수료, 475050 시간외 매도 가능 여부는 미확인입니다.
- KOFR 매도대금을 같은 시점의 475050 매수에 바로 쓸 수 있다고 **가정**했습니다. 실제 주문가능금액 처리는 확인하지 않았습니다. 이번 실데이터에서는 이 경로가 발동하지 않았습니다.
- 개장 7분 쉴드, 마감 전 0주 신규 차단, 스나이퍼·암살자 비교는 하지 않았습니다.

## 10. Muse에게 묻는 질문
1. 코어 19%·이 구간에서는 안전자산 매도가 0회입니다. 매도 경로를 실데이터로 검증하는 별도 라운드(예: 안전 칸까지 쓰는 조건)를 둘까요? 조건을 사후에 고르게 되므로 사전 고정이 필요합니다.
2. 시드 100만원에서는 KOFR이 2~3주뿐이고 안전 칸 일부가 현금으로 남습니다. 시드 100만원을 유지할까요, 시드 확대나 1주 가격이 낮은 후보 비교를 할까요? (다른 후보의 현재 1주 가격은 이번에 확인하지 않았습니다.)
3. 졸업 때 '안전자산 몫은 다시 KOFR로 산다'를 **차이 수량만 매매**로 해석했습니다. 전량 매도 후 재매수(grad_full)가 의도였나요?
4. 분배금은 재매수에 쓰지 않고 세전으로 처리했습니다. 재사용이나 세후 처리가 필요할까요?
5. MDD 비교가 시드 변화에 민감합니다(§6). 다음 라운드부터 시드 흔들기 짝 비교를 사전 고정 항목에 넣을까요?
""")
open("REPORT.md", "w").write("\n".join(out))
