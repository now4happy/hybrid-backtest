"""python3 make_report_intraday.py  -> REPORT.md (숫자는 out/*.csv 에서만)"""
import pandas as pd
T = pd.read_csv("out/table2_intraday.csv"); S = pd.read_csv("out/sensitivity.csv"); F = pd.read_csv("out/fills.csv")
O = T[T.rule == "open"].set_index(["mode", "core"]); CORES = (15.0, 19.0, 25.0, 28.0)
NAME = {"t1h": "v1 하루 1회", "intra": "장중(기본안)", "gate10": "장중+10분게이트(비교안)"}
pc = lambda x, s=True: f"{x*100:+.2f}%" if s else f"{x*100:.2f}%"
def md(h, rows): return "\n".join(["| " + " | ".join(h) + " |", "|" + "---|" * len(h)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows])
star = O.loc["intra"].ret_over_mdd.idxmax()

def ascii_table(mode):
    h = ["코어 비중", "전체 시드", "기본 탄창", "기말 총자산", "총수익률", "CAGR", "MDD(일별)", "분봉 MDD", "투입비중", "매수/매도(층)", "총수익률/MDD", "칼마", "v1대비 수익/MDD(%p)"]
    rows = []
    for c in CORES:
        r, b = O.loc[(mode, c)], O.loc[("t1h", c)]
        rows.append([f"코어 {c:.0f}%" + (" ★" if mode == "intra" and c == star else ""), f"{c*0.6:.2f}%", f"{1/(c*0.006):.2f}회", f"{r.final:,.0f}원",
                     pc(r.ret), pc(r.cagr), pc(-r.mdd), pc(-r.mdd_minute), pc(r.avg_exposure, False), f"{int(r.buys)}/{int(r.sell_layers)}",
                     f"{r.ret_over_mdd:.3f}", f"{r.calmar:.3f}", "기준" if mode == "t1h" else f"{(r.ret-b.ret)*100:+.2f} / {(r.mdd-b.mdd)*100:+.2f}"])
    import unicodedata
    wd = lambda s: sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in s)
    w = [max(wd(x[i]) for x in [h] + rows) for i in range(len(h))]
    line = "+" + "+".join("-" * (n + 2) for n in w) + "+"
    fmt = lambda x: "|" + "|".join(" " + v + " " * (n - wd(v)) + " " for v, n in zip(x, w)) + "|"
    return "\n".join([f"[{NAME[mode]}] 시드 1,000,000원(KRW) · 60/30/10 바벨 복리 · 7층[-1~-8%] · 시간외 미발동 · 2024-01-30~2026-11-26 · open 체결", line, fmt(h), line] + [fmt(r) for r in rows] + [line])

A = pd.concat([T.assign(scn=T.rule), S.assign(scn=S.variant)])
SC = ["open", "reach", "through", "nozero", "le_vol", "le_10pct", "tick5", "fee2x", "label_raw"]
def order(m, s):
    g = A[(A["mode"] == m) & (A.scn == s)].sort_values("ret_over_mdd", ascending=False)
    return " > ".join(f"{int(c)}({v:.3f})" for c, v in zip(g.core, g.ret_over_mdd))
def pair(m, s):
    g = A[(A["mode"] == m) & (A.scn == s)].set_index("core")
    f = lambda c: f"{g.ret[c]*100:+.2f} / {g.mdd[c]*100:.2f} / {g.ret_over_mdd[c]:.3f}"
    return [NAME[m], s, f(25), f(28), "25" if g.ret_over_mdd[25] > g.ret_over_mdd[28] else "28"]

firsts = lambda m: sum(order(m, s).startswith(f"{c}(") for s in SC for c in ())
def count_first(m):
    d = {}
    for s in SC:
        k = order(m, s).split("(")[0]; d[k] = d.get(k, 0) + 1
    return ", ".join(f"{k}% {v}회" for k, v in sorted(d.items(), key=lambda x: -x[1]))

# 무결성: 결론 문장의 전제 확인
low = all(A[(A["mode"] == "intra") & (A.scn == s)].set_index("core").ret_over_mdd[c] < A[(A["mode"] == "t1h") & (A.scn == s)].set_index("core").ret_over_mdd[c]
          and A[(A["mode"] == "intra") & (A.scn == s)].set_index("core").ret[c] < A[(A["mode"] == "t1h") & (A.scn == s)].set_index("core").ret[c] for s in SC for c in CORES)
assert low
assert all(order("intra", s).split(" > ")[-1].startswith("28(") for s in SC)

def ledger(mode, n=8):
    x = F[(F.rule == "open") & (F.core == 25) & (F["mode"] == mode)].head(n)
    return md(["날짜", "판정봉", "판정가", "체결봉", "체결가", "매매", "수량", "직전 층수", "직전 L1", "단차선 / 데드존", "L1 매도선"],
        [[r.date, f"{r.signal_hm:04d}", f"{r.signal_close:,.0f}", f"{r.fill_hm:04d}", f"{r.price:,.0f}", f"{r.side}({r.kind})", r.qty, r.layers_before,
          "-" if pd.isna(r.l1_before) else f"{r.l1_before:,.0f}", "-" if pd.isna(r.buy_trigger) else f"{r.buy_trigger:,.1f} / {r.deadzone:,.1f}",
          "-" if pd.isna(r.sell_trigger) else f"{r.sell_trigger:,.1f}"] for r in x.itertuples()])

E = pd.read_csv("out/equity.csv"); E = E[E.rule == "open"].assign(y=lambda e: e.date // 10000)
years = []
for m in NAME:
    for c in CORES:
        end = E[(E["mode"] == m) & (E.core == c)].groupby("y").equity.last(); r = end / end.shift().fillna(1_000_000) - 1
        years.append([NAME[m], f"{c:.0f}%"] + [pc(v) for v in r])
CS = pd.read_csv("out/cash_short.csv"); cs = CS[(CS.rule == "open")]

ops = [[NAME[m], f"{c:.0f}%", int(r.buys), f"{int(r.sell_layers)} ({int(r.sell_events)})", f"{r.fees:,.0f}", int(r.short_reentry), f"{int(r.buy_unfilled_bars)}/{int(r.sell_unfilled_bars)}",
        0, int(r.zero_vol_fills), f"{int(r.fill_gt_barvol)} / {int(r.fill_gt_10pct)}", pc(r.avg_exposure_minute, False), f"{r.ret_over_mdd_minute:.3f}"] for m in NAME for c in CORES for r in [O.loc[(m, c)]]]
diag = [[NAME[m], f"{c:.0f}%", int(r.cash_bars), int(r.cash_episodes), f"{r.cash_amount:,.0f}", int(r.cap_bars), int(r.lt1share_bars)] for m in NAME for c in CORES for r in [O.loc[(m, c)]]]
fillrows = [[NAME[r["mode"]], f"{r.core:.0f}%", r.rule, pc(r.ret), pc(r.mdd, False), f"{r.ret_over_mdd:.3f}"] for _, r in T[(T.rule != "open") & (T["mode"] != "t1h")].iterrows()]

NL = "\n"
rep = f"""방: 하이브리드 백테스트

# 475050 장중 판정 + 코어 비중 v1 — REPORT

## 1. 결론
- **장중 판정은 이 표본에서 4개 코어 모두 하루 1회보다 나빴습니다.** 총수익률이 낮아지고 MDD가 커졌습니다. 총수익률과 총수익률/MDD는 9개 시나리오(체결 3종 + 민감도 6종) × 4코어 모두에서 장중(기본안)이 낮았습니다.
- **★ 코어 {star:.0f}%** (총수익률/MDD {O.loc[('intra',star)].ret_over_mdd:.3f}, 표시만, 추천 아님). 2·3위 19%({O.loc[('intra',19)].ret_over_mdd:.3f})·15%({O.loc[('intra',15)].ret_over_mdd:.3f})와 차이가 매우 작고, 1위는 시나리오에 따라 바뀝니다({count_first('intra')}). **이 지표만으로는 15/19/25% 중 하나를 확정할 근거가 부족합니다.**
- 장중(기본안)에서 28%는 9개 시나리오 모두 4위였고, open 기준 현금 부족 에피소드가 {int(O.loc[('intra',28)].cash_episodes)}건 있었습니다.
- 10분 게이트 비교안은 open 기준 순위가 {order('gate10','open')} 로, 기본안과 다릅니다. 어느 쪽을 'v29 방식' 표준으로 할지에 따라 순위가 달라집니다(Q1).
- 매매 동작: 합성시험과 원장 검산(체결가 범위, 판정→다음 봉 체결, 매수·매도 조건, 현금 재계산)을 통과했습니다. t1h 모드는 v1 표 2 12행과 차이 0입니다. 실거래 체결 가능성을 확인한 것은 아닙니다.
- 단일 종목·단일 구간이고, 코어 후보는 같은 구간의 v1 결과를 보고 골랐습니다. 표본 밖 성과가 아닙니다.

## 2. 표 2
```
{ascii_table('intra')}

{ascii_table('t1h')}

{ascii_table('gate10')}
```
- v1대비 칸은 '총수익률 차이 / MDD 크기 차이'(%p)입니다. MDD 차이 +는 낙폭이 커진 것입니다.
- 총수익률/MDD(손익비)는 칼마(CAGR/MDD)와 다릅니다. 분모는 일별 MDD이고, 분봉 MDD 분모 값은 §5에 있습니다.
- 거래별 손익비(평균수익/평균손실)는 이번에 계산하지 않았습니다.

### 순위 (장중 기본안, open)
{md(['순위(총수익률/MDD)','코어','총수익률/MDD','MDD','MDD 작은 순'], [[i+1, f'{c:.0f}%', f"{v:.3f}", pc(O.loc[('intra',c)].mdd, False), int(O.loc['intra'].mdd.rank()[c])] for i,(c,v) in enumerate(O.loc['intra'].ret_over_mdd.sort_values(ascending=False).items())])}

MDD 합격선은 두지 않았습니다. 판단은 풀이님 몫입니다.

### 연도별 수익률 (open, 2024·2026은 부분 연도)
{md(['모드','코어','2024','2025','2026'], years)}

### 체결 규칙 reach / through (open과 값이 다름)
{md(['모드','코어','규칙','총수익률','MDD','총수익률/MDD'], fillrows)}

## 3. v29 반복 판정 정의 (세라핀 요청 1)
원작 확인: pipiosToss_bot@23a16d5 (Case 114 직전 커밋, 2026-11-24) 정적 읽기. 파일: sniper_plugin.py, quant_indicators_plugin.py, sniper_plugin_core.py, sniper_exit_plugin.py, toss_api_core.py, quant_engine_core.py. 일부 구간만 읽었고 실행하지 않았습니다. 이슈 #425 원문은 이번에 열지 못했습니다(미확인). RULES.md의 v29 줄은 이전 라운드의 '추출 확인' 등급입니다.

{md(['항목','v29 원작 (확인 범위)','이번 장중 기본안'], [
['같은 층 재진입·간격','1층 보유 중 추매는 10분 게이트(LOCKED_BUY_INTERVAL_MIN=10, 04:07 EST 기점). 1층 공석 재장전은 60초 주기. 매수↔매도 60초 쉴드','v30 단차·buy_ref·데드존 그대로. 시간 간격 제한 없음(매 1분봉)'],
['같은 봉 매수·매도','60초 쉴드 상수 확인. 1분봉 단위 처리 순서는 원작에 해당 개념 없음','봉당 하나. 매도 분기면 그 봉 매수 없음. 다음 판정은 체결 봉 마감부터'],
['대기(미체결) 주문','매수 대기 한도 60초, 경과 시 취소 경로 확인. 부분체결 잔량 보충 분기(B-0) 있음','다음 봉에서만 체결. 미체결은 버리고 다음 봉에서 새로 판정. 부분체결 없음'],
['하루 종료','장 마감 미체결 처리 전체는 **미확인**','대기·주문을 다음 날로 넘기지 않음. 마지막 판정 15:19(수능일 16:19)'],
['체결 시점','실시간 지정가 (1분봉 대응 없음)','v1과 같음: 확정봉 다음 봉, open/reach/through'],
['옮기지 않은 것','0주 진입 개장 7분 쉴드(09:30~09:36), NEW_CYCLE_BUY_CUTOFF_HM=1500 이후 0주 신규 차단, 트레일링 래칫 매도, 4단 단차, RSI·VWAP 조건 등','매매 규칙은 v30 고정(판정 빈도만 변경)']])}

10분 게이트는 v29에 **있습니다**. 기본안은 지시 문구 '조건 충족 시 매번'에 따라 게이트를 뺐고, 게이트 비교안(그날 첫 봉 기점 10분 버킷, 눌림 쪽 판정만)은 Claude의 **이식 가정**입니다. 두 안 모두 결과를 보기 전에 잠갔습니다.

HA 대기·'1회 재확인'은 장중 모드에서 '막힌 봉은 건너뛰고 다음 봉에서 그 시점 조건을 다시 확인'이 됩니다. 구현은 v30.decide에 봉 하나짜리 하루 사본(i=last=j)을 넘기는 방식이라 v30.py·v50.py는 바이트 그대로입니다.

## 4. v1 대비 최초 분기 (코어 25%, open)
4개 코어와 두 장중 모드 모두 **첫 거래부터** 갈립니다. 2024-01-30에 v1은 14:37 확정봉(14:29 판정 뒤 HA 대기) 8,440원 → 14:38 8,435원 매수, 장중은 09:00 확정봉 8,535원 → 09:01 8,540원 매수입니다(수량은 같음: 15%=10, 19%=13, 25%=17, 28%=19주). 조건은 '0주 + HA 음봉 아님'입니다.

v1 첫 8건
{ledger('t1h')}

장중 기본안 첫 8건 (첫 매도: 2024-02-02 09:27 판정 → 09:28 8,370원)
{ledger('intra')}

신호·체결 전체 원장은 out/fills.csv, 코어별 분기 행은 out/first_divergence.csv입니다. 미체결 신호는 행 단위 원장이 아니라 횟수만 냈습니다. out/divergence_ledger.csv는 첫 분기일까지입니다.

## 5. 매매 횟수·비용·체결
{md(['모드','코어','매수','매도 층(체결 건)','수수료(원)','짧은 재진입','미체결 판정봉 매수/매도','부분체결','거래량0 봉 체결','수량>봉 거래량 / >10% (매도는 층별)','분봉 평균 투입비중','총수익률/분봉MDD'], ops)}

- 짧은 재진입 = 같은 날 매도 뒤 10분 이내 매수. 부분체결 0은 모형에 없어서이지 실제로 안 생긴다는 뜻이 아닙니다.
- **기본 결과는 거래량 0인 봉에서도 체결합니다**(v1과 같음). 아래 민감도에서 분리했습니다.
- 수수료는 편도 0.07%(원작값)이고 실제 증권사 요율이 아닙니다. 장중의 성과 하락 전체가 수수료 때문은 아닙니다. 수수료 합 차이는 수익률 차이보다 작습니다. 나머지 원인은 분해하지 않았습니다.

## 6. 체결 현실성 — 25% vs 28% (세라핀 요청 3)
값은 '총수익률% / MDD% / 총수익률÷MDD'. 한 번에 하나만 바꿨습니다.

{md(['모드','시나리오','25%','28%','비율 우위'], [pair(m, s) for m in NAME for s in ['open','nozero','le_vol','le_10pct','tick5','fee2x','label_raw']])}

- 장중 기본안: 25>28(비율)이 모든 시나리오에서 유지됩니다.
- v1: nozero·tick5·fee2x·label_raw에서 28>25로 **뒤집힙니다**. v1의 25% 1위는 견고하지 않습니다.
- 10분 게이트: open에서는 28>25이고, le_vol·le_10pct·tick5·fee2x에서는 25>28입니다.
- 장중 두 모드의 label_raw 값은 기본과 같습니다. 라벨만 옮겨서는 판정 봉 순서가 바뀌지 않았습니다.
- nozero = 거래량 0 봉 미체결 / le_vol = 주문수량>봉 거래량이면 전량 미체결 / le_10pct = 10% 초과면 전량 미체결 / tick5 = 체결 1주당 5원 추가 / fee2x = 편도 0.14%. 정의는 Claude 가정입니다. 부분체결 모형은 아닙니다.
- le_10pct는 경로가 크게 달라집니다(v1 25%: 총수익률/MDD 1.503 → 0.665).

### 시나리오별 전체 순위 (총수익률/MDD)
{md(['모드','시나리오','순위'], [[NAME[m], s, order(m,s)] for m in NAME for s in SC])}

## 7. 현금 부족 진단 (표 2 밖, open)
{md(['모드','코어','현금부족 판정봉','에피소드(날짜×층)','1회분 합(원, 에피소드당 1번)','캡 차단','1주 미달'], diag)}

- 장중 28%: 모두 6층 보유 중 눌림 신호입니다. 1회분 216,910원 > 가용 87,929원(2025-11-11~12-15의 날들) 또는 145,460원(2026-06-24~29). 날짜 목록은 out/cash_short.csv.
- 20건은 서로 독립인 20번의 기회가 아닙니다. 두 구간에서 같은 신호가 날마다 반복됐습니다. 금액 합도 필요한 추가 자금이 아닙니다.
- 캡은 100%(없음)이라 캡 차단 0은 설계상 결과입니다. 고갈 제외 규칙은 쓰지 않았습니다.
- 민감도에서는 v1 28%에도 현금 부족이 생겼습니다(nozero 1건, le_10pct {int(S[(S.variant=='le_10pct')&(S['mode']=='t1h')&(S.core==28)].cash_episodes.iloc[0])}건).

## 8. 자금 흐름 (세라핀 요청 4, v30 코드 그대로 · 실행 전 고정)
- 안전자산→코어 이동 시점: 매수할 때 코어 현금 < 1회분×1.0014이면 예비현금 먼저, 그다음 안전자산 순서로 자동 이동. 매수 직후 코어가 부족하면 남은 예비→코어. 0주 졸업 때 총액을 60/30/10으로 다시 나눔(복리).
- 매도대금은 코어로. 안전자산은 원화 현금, 이자 0, 매매비용 0 (가정. 실제 KOFR ETF 비용 아님).
- 코어+예비+안전 합이 부족하면 주문을 건너뜁니다. 이월 없음. 장중 모드는 다음 봉에서 조건을 다시 봅니다. 자투리 매수 없음.

## 9. 475050 시간외 매도 가능 여부 (세라핀 요청 2) — 결과 미검증
- 2차 자료(언론·블로그) 기준: 2026-09-14부터 시간외 단일가(16~18시)가 없어졌고 KRX 애프터마켓(16~20시)은 ETF·ETN 제외입니다. https://www.wikitree.co.kr/articles/1159273 , https://infodamoat.com/krx-aftermarket-orders-trading-hours/
- ETF에 남는 시간외는 종가 고정가 거래(장후 15:40~16:00, 장전 08:30~08:40)라는 설명이 있습니다(블로그 1곳: https://do2story.com/%EC%A3%BC%EC%8B%9D-%EC%8B%9C%EA%B0%84%EC%99%B8%EA%B1%B0%EB%9E%98 ). NXT에서의 ETF 제외도 같은 글 기준입니다.
- KRX 공식 문서와 증권사 주문 방식은 확인하지 못했습니다. 해당 세션의 475050 가격·거래량 자료가 없어 **미검증**입니다. 이번 실행은 시간외 미발동이며, #118 시간외 매도 규칙은 설계 기록만 유지합니다.

## 10. 한계
- 1분봉에는 호가 잔량이 없습니다. 전량 체결 가정이 약하고, 장중 모드는 거래가 늘어 이 가정에 더 의존합니다.
- 토스 라벨 -1분 해석은 추정입니다. 분배금은 60원만 반영했습니다(2025년 5원 미반영, v1과 같음). 5원 단위에 안 맞는 가격의 원인은 미확인입니다.
- 평균 투입비중이 장중에서 더 높습니다. MDD 차이에는 투입 크기 차이가 섞여 있습니다.
- k=0.75 등 stock6에서 가져온 설계값의 미래정보 문제는 표 2에는 쓰이지 않지만(표 2는 원 단차, k 미적용) v1 설계안·격자에는 남아 있습니다. 이번에 정리하지 않았습니다.
- 이번 범위 밖: 10F, 격자, 탑쌓기, 안전자산 교체, 암살자 비교, 단순보유 재계산(v1 값: 분배금 포함 -2.55% / MDD -53.55%).

## 11. Muse에게 묻는 질문
- **Q1.** 'v29 방식'의 표준은 매 1분봉(기본안)입니까, 10분 게이트 포함입니까? 이번에는 둘 다 냈습니다. 결과를 본 뒤이므로 지금 고르면 사후 선택이 됩니다.
- **Q2.** v29의 개장 7분 쉴드와 마감 전 0주 신규 차단을 한국장에 옮깁니까? 옮기면 별도 라운드로 하나씩 시험하는 것이 맞습니까?
- **Q3.** 코어를 지금 확정하지 않고 하루 1회/장중 중 판정 방식을 먼저 정합니까? 순위가 판정 방식과 체결 가정에 따라 바뀝니다. 확정 규칙(예: 어느 시나리오들에서 1위 유지)은 새 구간을 보기 전에 정해야 합니다.
- **Q4.** 다음 라운드(안전자산 교체)의 기준선은 v1(하루 1회)과 장중 중 어느 것입니까?
"""
open("REPORT.md", "w").write(rep)
