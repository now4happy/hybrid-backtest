"""python3 make_report.py <out>  -> REPORT.md 표 생성 + out/compare*.csv"""
import sys
import pandas as pd
OUT = sys.argv[1]
K = ["code", "seed", "mode", "vacuum"]
NM = {"000660": "하이닉스", "005930": "삼성전자", "229200": "코스닥150"}
SD = {20_000_000: "2천만", 60_000_000: "6천만", 200_000_000: "2억"}
VS = ["B-open", "B-reach", "B-through", "S-open", "S-reach", "S-through"]
def load(d):
    R = pd.read_csv(f"{d}/results.csv", dtype={"code": str})
    b = R[R.variant == "off"]
    x = R[R.variant != "off"].merge(b, on=K, suffixes=("", "_v2"))
    x["unfilled"] = x.buy_unfilled + x.sell_unfilled
    x["excluded"] = x.excluded_depletion | x.excluded_depletion_v2
    x["incomparable"] = x.seed_short | x.seed_short_v2
    return x
X, Y = load(OUT), load(f"{OUT}/posthoc_raw")
cols = ["variant", *K, "unfilled", "final_v2", "final", "mdd_close_v2", "mdd_close", "mdd_minute_v2", "mdd_minute", "excluded", "incomparable"]
X[cols].to_csv(f"{OUT}/compare.csv", index=False); Y[cols].to_csv(f"{OUT}/posthoc_raw/compare.csv", index=False)
def sg(v, f): 
    s = format(v, f)
    return s.lstrip("+-") if float(s.replace(",", "")) == 0 else s
def table(g):
    L = ["| 종목 | 시드 | 모드 | 진공 | 미체결 | 최종 v2(원) | 최종 v3(원) | 차이(원) | MDD종 v2 | v3 | 차이%p | MDD분 v2 | v3 | 차이%p |", "|" + "---|" * 14]
    for r in g.itertuples():
        L.append(f"| {NM[r.code]} | {SD[r.seed]} | {'단리' if r.mode=='simple' else '복리'} | {'켬' if r.vacuum else '끔'} | {r.unfilled} | {r.final_v2:,.0f} | {r.final:,.0f} | {sg(r.final-r.final_v2,'+,.0f')} | {r.mdd_close_v2*100:.2f} | {r.mdd_close*100:.2f} | {sg((r.mdd_close-r.mdd_close_v2)*100,'+.3f')} | {r.mdd_minute_v2*100:.2f} | {r.mdd_minute*100:.2f} | {sg((r.mdd_minute-r.mdd_minute_v2)*100,'+.3f')} |")
    return "\n".join(L)
def summary(Z):
    L = ["| 변형 | 미체결 합(36개) | 미체결 발생 설정 | 지정가(L)로 체결 합 | 고갈 제외 | 비교 불가 | 비교 가능 중 최종액이 바뀐 설정 |", "|---|---|---|---|---|---|---|"]
    for v in VS:
        g = Z[Z.variant == v]; c = g[~g.excluded & ~g.incomparable]
        L.append(f"| {v} | {g.unfilled.sum()} | {(g.unfilled>0).sum()} | {(g.buy_at_limit+g.sell_at_limit).sum()} | {g.excluded.sum()} | {g.incomparable.sum()} | {((c.final-c.final_v2).abs()>0.5).sum()}/{len(c)} |")
    return "\n".join(L)
def events(d, only_unfilled=True):
    E = pd.read_csv(f"{d}/limit_events.csv", dtype={"code": str, "date": str})
    E = E[E.fill.isna()]
    L = ["| 변형 | 종목 | 날짜 | 구분 | 봉(HHMM) | 지정가 | 확정봉 종가 | 시가 | 고가 | 저가 | 설정 수 |", "|" + "---|" * 11]
    for k, g in E.groupby(["variant", "code", "date", "side", "order_kind", "hm", "limit", "conf_close", "o", "h", "l"]):
        v, c, dt, s, kind, hm, lim, cc, o, h, l = k
        L.append(f"| {v} | {NM[c]} | {dt} | {'매수' if s=='B' else '매도'} {kind} | {hm} | {lim:,.2f} | {cc:,.0f} | {o:,.0f} | {h:,.0f} | {l:,.0f} | {len(g)} |")
    return "\n".join(L)
def cls(e):
    s = 1 if e.side == "B" else -1
    if s * (e.o - e.limit) <= 1e-6: return "d"
    gap = s * (e.limit - (e.l if e.side == "B" else e.h))
    return "a" if gap < -1e-6 else ("b" if abs(gap) <= 1e-6 else "c")
def classify():
    L = ["| 대상 | 방향 | 합 | (a) 미도달 | (b) 동가 | (c) 관통 | (d) 슬리피지 가정만 | 고유 사건 |", "|" + "---|" * 8]
    for name, path, off in (("기준선 36, K14 지정가(주)", f"{OUT}/limit_events.csv", True), ("기준선 36, 내림 없음(사후, v2 계수 식)", f"{OUT}/posthoc_raw/limit_events.csv", True), ("v2 민감도 180, K14 지정가", f"{OUT}/sens_events.csv", False)):
        E = pd.read_csv(path, dtype={"code": str, "date": str})
        if off: E = E[E.variant == "off"]
        E = E.assign(cls=E.apply(cls, axis=1))
        for s in "BS":
            g = E[E.side == s]; n = g.cls.value_counts()
            L.append(f"| {name} | {'매수' if s=='B' else '매도'} | {len(g)} | " + " | ".join(str(n.get(c, 0)) for c in "abcd") + f" | {len(g.drop_duplicates(['code','date','hm','limit']))} |")
    return "\n".join(L)
def rng(Z):
    L = ["| 변형 | 최종액 차이(시드 대비 %p) 최소 ~ 최대 | 종가 MDD 차이 %p | 분봉 MDD 차이 %p |", "|---|---|---|---|"]
    for v in VS:
        c = Z[(Z.variant == v) & ~Z.excluded & ~Z.incomparable]
        f = lambda a: f"{sg(a.min(),'+.3f')} ~ {sg(a.max(),'+.3f')}"
        L.append(f"| {v} | {f((c.final-c.final_v2)/c.seed*100)} | {f((c.mdd_close-c.mdd_close_v2)*100)} | {f((c.mdd_minute-c.mdd_minute_v2)*100)} |")
    return "\n".join(L)

full = []
for v in VS:
    g = X[(X.variant == v) & ~X.excluded]
    full.append(f"### {v} — 비교 가능 {len(g[~g.incomparable])}개 (고갈 제외 {X[(X.variant==v)&X.excluded].shape[0]}개)\n" + table(g[~g.incomparable]) + f"\n\n#### {v} 비교 불가 (1주 미달) {g.incomparable.sum()}개. 위 표와 비교하지 않음\n" + table(g[g.incomparable]))
ych = Y[~Y.excluded & ~Y.incomparable & ((Y.final - Y.final_v2).abs() > 0.5)]
post = "\n\n".join(f"#### {v} (최종액이 바뀐 비교 가능 설정 {len(ych[ych.variant==v])}개만. 전체는 compare.csv)\n" + table(ych[ych.variant == v]) for v in VS)

rep = f"""# REPORT — restart_v3 지정가 체결 민감도 (방: 하이브리드 백테스트)

## 결론
1. v2 지정가 밖 체결(기준선 매수 12 / 매도 12)은 고유 사건 5건이다 (매수 4, 매도 1).
2. v2 계수 식 그대로의 지정가로 보면 24건 중 '봉에서 지정가에 닿지 않음'은 0건이다. 매수 12건은 관통, 매도 12건은 동가다. 다만 이 관통 중 삼성전자 4건(20260105·20260602)은 호가 사이 지정가 때문이며 실제 호가로는 동가다. 고정 명세 K14(호가 내림)로 보면 매수는 미도달 4 / 동가 4 / 관통 4, 매도는 동가 12다.
3. 실제로 체결됐을지는 판정하지 못했다. 원작 주문은 25초 뒤 취소를 시도하는데 1분봉은 그 안의 가격 순서·호가·수량을 보여 주지 않는다. 시가가 지정가 밖이었던 것까지만 확정이다.
4. 비교 가능 32개 설정의 영향은 아래 5장 표에 있다. 7개 모형(끔 포함) 모두 고갈 0, 1주 미달 비교 불가는 같은 4개다.
5. 주 결과의 매수 미체결 일부는 K14 호가 내림과 격자 밖 분봉 가격이 겹친 효과다 (3장). 결과를 본 뒤 발견해 사후 보조 실행을 따로 붙였다.
6. 매도 미체결은 고유 1건이고 데이터 마지막 날(20261126, 코스닥150)이다. 이후 경로가 없어, 이 데이터로는 매도 지정가의 후속 영향을 알 수 없다.
7. MDD 는 숫자만. 순위·추천 없음. 한국장 이식판의 약 13개월 표본 내 숫자이며 원작 재현·실전 성과 근거가 아니다.

## 1. 원작 코드의 지정가 처리 (d6e7bda, 정적 읽기)
- T-1h 매수·매도 모두 LIMIT/DAY. 25초 경과를 확인하면 취소하고 체결분만 정산한다 (2085~2118행). 55초가 지나면 종료로 취급한다.
- 체결 0이면 매수·매도 원장 정산이 없다. 판정 때 이미 대기상태가 DONE 이라 그날 다시 주문하지 않는 흐름이다 (코드 흐름 추론). SOXL 주문의 0체결 재시도 분기는 찾지 못했다.
- 지정가 식: 매수 2715~2723행, T-1h 매도 726~754·2578행. 전체 대응은 docs/LIMIT_SPEC.md O1~O6.
- 추가 관찰: 원작 실계좌 매도 정산(commit_broker_sell_fill)은 체결 수량을 원장 앞쪽 층부터 차감한다. v2 는 대상 층을 차감한다. 이번 7개 모형×36 설정에서 둘이 갈리는 경우(대상이 앞쪽 연속이 아님)는 0건이었다.

## 2. 설계
- 지정가 끔 = v2. 확인: v2 의 baseline / trades / equity / sensitivity 180 / sweep 2,592 가 모든 기존 열·행에서 같다.
- 변형 6개는 한 번에 하나만 바꾼다: 매수(B) 또는 T-1h 매도(S) 한쪽 × 체결 규칙 하나. 매수·매도 동시 모형은 돌리지 않았다.
- open: 다음 봉 시가가 지정가 이내면 시가 체결, 아니면 미체결.
- reach: open + 봉 저가(매도는 고가)가 지정가에 닿으면 지정가 체결.
- through: open + 지정가를 넘어선 가격이 있어야 지정가 체결.
- 미체결이면 원장·현금·직전 매도가·무매매 플래그 불변, 그날 재주문 없음. 부분체결은 모형에 없다. 시간외 +4% 스윕은 v2 그대로.
- reach 는 1분 전체를 쓰므로 원작의 약 25~55초보다 넓다. 세 규칙을 실제 값의 상·하한이라고 부르지 않는다 (경로 의존, 호가·스프레드 없음). open 의 시가 체결도 실제 체결 보장이 아니다.

## 3. 데이터 격자 문제 (결과를 본 뒤 발견)
- 현행 호가표(K8)로 O·H·L·C 중 하나라도 격자 밖인 봉: 하이닉스 19,093/111,592, 삼성전자 39,759/111,626, 코스닥150 46,209/99,608 (11-26까지).
- 코스닥150 은 2025-11-03~2026-04-28 의 여러 구간에서 종가의 과반이 격자 밖인 날이 이어진다. 원인은 미확인이다 (저장소 프로브 스크립트는 upd_stkpc_tp "1" 로 요청한다. 실제 수집 설정과 수정주가가 원인인지는 확인하지 않았다).
- K14 영향: 예) 20251103 확정봉 종가 15,686, 지정가 15,685. 내림 때문에 지정가가 현재가보다 낮아진다.
- 사후 보조(내림 없음)의 한계: 격자에 맞는 가격에서는 호가 사이 가격(예 삼성전자 137,782)을 지정가·체결가로 쓰게 된다. 실제로는 137,700 동가인 경우가 '관통'으로 분류된다. 두 방식 모두 한계가 있다.
- 매수 사건 4건은 모두 최초 매수이며, B_stock/Q 상한이 현재가×1.003 보다 낮아 상한이 지정가를 정했다.
- v2 의 +4% 목표(호가 올림)도 같은 데이터를 쓴다. 그 영향은 미측정이다.

## 4. v2 지정가 밖 체결의 분류
(a) 다음 봉 저가가 지정가보다 위(매도는 고가가 아래) / (b) 저가=지정가 / (c) 지정가를 지나감 / (d) 시가는 이내인데 슬리피지 1호가 가정으로 밖
{classify()}

- 고유 사건 열은 (종목, 날짜, 봉, 지정가) 기준이다. 내림 없음의 매수 5는 같은 날 설정별 지정가가 달라서이며, 날짜 기준 매수 사건은 4건이다.\n- 민감도의 (d)는 slip_1tick 변형에서 나온다. REPORT v2 의 118 / 143 에는 시가 기준으로는 지정가 안이었던 건이 섞여 있다.
- (a)는 '그 봉의 거래 가격 기준으로 닿지 않음'이다. (b)(c)는 체결 가능 가격이 있었다는 뜻일 뿐 체결 확인이 아니다.
- 민감도 분류는 K14 식만 했다. 매수 쪽에는 3장의 내림 효과가 섞일 수 있다. 민감도에 대한 성과 영향은 재지 않았다 (기준은 기준선 36개).

## 5. 주 결과 (K14) 요약
{summary(X)}

비교 가능 32개 범위 (우열 비교용 아님):
{rng(X)}

- 미체결 건수는 v2 계수와 다를 수 있다. 한 번 미체결되면 보유 상태가 달라지고, 최초 매수는 다음 날 다시 판정돼 또 미체결될 수 있다.

### 미체결 사건 전체 (설정 중복은 '설정 수')
{events(OUT)}

## 6. 사후 보조 (호가 내림·올림 없음, 주 결과를 대체하지 않음)
{summary(Y)}

{rng(Y)}

### 미체결 사건
{events(OUT + '/posthoc_raw')}

- 주 결과의 B-reach 6건·B-through 8건 미체결은 이 보조 식에서는 0건이다. 이 중 삼성전자 20260105(B-through, 2개 설정)는 격자에 맞는 동가라서 K14 해석이 호가 현실에 맞고, 보조 식의 '체결'은 호가 사이 가격 때문이다.

## 7. 설정별 나란히 표 — 주 결과 (K14)
MDD 단위 %. 차이 = v3 - v2.

{chr(10).join(f + chr(10) for f in full)}
## 8. 설정별 표 — 사후 보조
{post}

## 9. 미확인
- 25~55초 안의 실제 체결 여부, 호가·스프레드·대기 순번·체결 가능 수량·부분체결. 틱/초 자료는 이번에 쓰지 않았다.
- 분봉 격자 이탈의 원인.
- 원작의 SGOV 선매도는 SOXL 매수가 미체결이어도 현금 버킷을 다시 나눈다. 한국장 모형(SGOV=현금)에는 넣지 않았고 영향은 미측정이다.
- 원작의 발주 예외 재시도, 원작 코드 실행, #426 원문 글자 대조, A2 즉시 경로 기준가.
- 매수·매도 동시 적용, 스윕 2,592에 대한 지정가 영향.

## 10. Muse에게 묻는 질문
- Q12: 격자 밖 가격에서 지정가 기준을 무엇으로 할까? (가) K14 유지 (나) 사후 보조 식 (다) 분봉의 수정주가 여부를 확인하고 원주가로 다시 받은 뒤 판정. 제안은 (다)의 확인부터다. 확인 전에는 어느 쪽도 확정값으로 쓰지 않는 안.
- Q13: 매수·매도 지정가를 동시에 켠 모형을 별도 판으로 돌릴까? 이번에는 '한 번에 하나' 지시에 따라 뺐다.
- Q14: 25초 안 체결을 판별하려면 틱 또는 초 단위 자료가 필요하다. 확보를 조사할까, 미확인으로 남길까?

## 11. 후속 제안
설정 선택 전에 Q12 데이터 확인을 먼저 한다. 규칙 변경의 항목별 영향 측정은 여전히 미결이다.
"""
open(f"{OUT}/../REPORT.md", "w").write(rep)
