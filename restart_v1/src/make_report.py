import pandas as pd
O="out"; N={"000660":"하이닉스","005930":"삼성전자","229200":"코스닥150"}
rd=lambda f: pd.read_csv(f"{O}/{f}",dtype={"code":str})
b,s,v,info=rd("baseline.csv"),rd("sweep.csv"),rd("sensitivity.csv"),rd("data_info.csv")
def md(h,rows): return "\n".join(["| "+" | ".join(h)+" |","|"+"---|"*len(h)]+["| "+" | ".join(map(str,r))+" |" for r in rows])
pc=lambda x:f"{x*100:.2f}"
sd=lambda x:{20000000:"2천만",60000000:"6천만",200000000:"2억"}[x]
md_mode={"simple":"단리","compound":"복리"}
s["ok"]=~s.excluded_depletion&~s.seed_short
s[s.ok].to_csv(f"{O}/sweep_valid.csv",index=False)
t1=md(["종목","시드","모드","진공","MDD%(종가)","MDD%(분봉)","수익%","고갈","1주미달","매수/매도","진공매수","병합"],
 [[N[r.code],sd(r.seed),md_mode[r["mode"]],"켬" if r.vacuum else "끔",pc(r.mdd_close),pc(r.mdd_minute),pc(r.ret),r.dep_days,
   f"{r.unaffordable}{' (비교불가)' if r.unaffordable else ''}",f"{r.buys}/{r.sells}",r.vac,r.merges] for _,r in b.iterrows()])
t2=md(["종목","시드","전체","고갈 제외","고갈0·1주미달(비교불가)","남음"],
 [[N[c],sd(se),len(g),int(g.excluded_depletion.sum()),int((~g.excluded_depletion&g.seed_short).sum()),int(g.ok.sum())] for (c,se),g in s.groupby(["code","seed"])])
def axis(col,label):
    rows=[]
    for (c,k),g in s.groupby(["code",col],sort=False):
        x=g[g.ok]
        rows.append([N[c],k,len(g),int(g.excluded_depletion.sum()),len(x),f"{pc(x.mdd_close.min())}~{pc(x.mdd_close.max())}" if len(x) else "-",f"{pc(x.ret.min())}~{pc(x.ret.max())}" if len(x) else "-"])
    return md(["종목",label,"조합","고갈 제외","남음","남은 설정 MDD% 범위","남은 설정 수익% 범위"],rows)
w=v[v.seed==200000000]; rows=[]
for var,g in w.groupby("variant",sort=False):
    rows.append([var]+[f"{pc(r.ret)} / {pc(r.mdd_close)}" for _,r in g.sort_values(["code","mode"],ascending=[True,False]).iterrows()])
t6=md(["변형"]+[f"{N[c]} {m}" for c in N for m in ("단리","복리")],rows)
t7=md(["종목","모드","진공","고점일","저점일","저점 현금","저점 주식","기말 현금(금고 포함)","금고","기말 주식","실현손익","미실현"],
 [[N[r.code],md_mode[r["mode"]],"켬" if r.vacuum else "끔",r.mdd_peak,r.mdd_trough]+[f"{x/1e4:,.0f}만" for x in (r.trough_cash,r.trough_stock,r.end_cash,r.end_vault,r.end_stock,r.realized,r.unrealized)] for _,r in b[b.seed==200000000].iterrows()])
need=md(["종목","기간 최고가(원)","1회분 19%일 때 1주 살 최소 시드","1회분 10%일 때"],
 [[N[r.code],f"{r.high:,.0f}",f"{r.high/0.114/1e4:,.0f}만",f"{r.high/0.06/1e4:,.0f}만"] for _,r in info.iterrows()])
ti=md(["종목","거래일","첫 종가→끝 종가","주가 변화%","주가 종가 MDD%","SMA120 시작","애프터 봉 있는 날"],
 [[N[r.code],r.days,f"{r.first_close:,.0f}→{r.last_close:,.0f}",pc(r.price_ret),pc(r.price_mdd_close),r.sma_from,r.am_days] for _,r in info.iterrows()])
rep=f"""# REPORT — restart_v1 (방: 하이브리드 백테스트 / hybrid-backtest)

## 결론
1. #426(v30.0) 규칙 + 한국장 이식 가정으로 3종목을 돌렸다. 기준선 36개(시드3×모드2×진공켬끔×3종목)는 고갈 0회.
2. 후보 2,592개 중 고갈 1회 이상 {int(s.excluded_depletion.sum())}개 제외, 고갈 0이나 1주 미달 {int((~s.excluded_depletion&s.seed_short).sum())}개는 비교 불가, 남음 {int(s.ok.sum())}개. 순위·추천은 하지 않는다.
3. MDD는 숫자만 적었다. 제외 판정 없음.
4. 결과는 이식 가정에 크게 의존한다(5장: 시간외 +4% 처리, T-1h 매도 대상). **원작 재현이 아니라 '한국장 이식판' 결과**다.
5. 원작 이슈는 요약 모델 추출로 읽었다. 원문 글자 대조는 못 했다.

기간 2025-11-03~2026-11-26(약 13개월, 262일) 단일 구간. 표본 내 숫자이며 실전 성과 근거가 아니다. 진공탈출은 2026-04-29부터만 작동 가능.

## 1. 규칙·명세 (실행 전 해시 고정)
ZIP의 docs/RULES.md(원작 v30·v29), docs/ENGINE_DIFF.md(기존 엔진 대조), docs/KR_SPEC.md(이식 가정, 원작 규칙 아님), docs/CRITERIA.md.
v30 핵심: 60/30/10, 1회분=시드 11.4%, T-1h 하루 1회, 단차 -1/-2/-3/-4/-5/-6/-8%, HA 필터, 진공탈출 5조건, 7층 LIFO 병합, T-1h L1 +1% 매도(HA 유예), 시간외 층별 +4%.
이식 핵심(가정): 14:29 판정 / 다음 봉 시가 체결 / +4%는 다음날 시초가+애프터(주식, 9/14~) / SGOV=이자 0 현금 / 수수료 0.07%+주식 거래세(2025 0.15, 2026 0.20), ETF 0.
v29는 규칙표만 작성, 미실행(v30이 대체, 4단 수치 미확인).
기존 엔진은 v30과 자금구조·매수시간·매도·병합이 달라 수정하지 않고 별도 파일 src/v30.py 로 구현. draft/ 변경 0건.

## 2. 종목·데이터
{ti}

## 3. 기준선 전체 (설정별 MDD)
{t1}

하이닉스 2천만 단리는 1주 미달 20회라 다른 시드와 비교하지 않는다.

### 시드 2억 — 낙폭 시점·현금·손익
{t7}

단리의 실현손익은 금고로 분리돼도 총평가에는 포함한다. 미실현에는 매수 수수료 미포함(실현 쪽에 반영).

### 종목별 필요 시드 (1주 기준, active_seed = 시작 시드로 계산)
{need}

위는 '1주라도 살 수 있는' 하한일 뿐이다. 정수 주 반올림 영향은 시드가 클수록 줄어든다.

## 4. 스나이퍼 조건 후보 (진공 켬, 사전 고정 범위)
설정별 MDD 전체: out/sweep.csv (2,592행). 고갈 0·1주 미달 0만: out/sweep_valid.csv.
{t2}

아래 범위는 **제외되지 않고 살아남은 설정만**의 값이라 축끼리 구성이 다르다. 우열 비교로 읽지 말 것.
### 눌림 단차
{axis('ladder','단차')}

### 1회분(코어 대비 %)
{axis('core_pct','1회분')}

### 총액 캡
{axis('cap','캡%')}

읽을 때 사실: 코스닥150은 flat1(전부 -1%) 144개가 모두 고갈 제외. 단차 ×0.5는 데드존(A2) 때문에 1% 미만 단차가 실효 1%다. 캡 차단은 고갈(현금 보호)로 셌으므로 캡이 낮을수록 제외가 늘어난다.
10분 게이트: v30은 장중 매수를 폐기해 해당 축이 없다. 실행하지 않았다.
금선물: 백테스트 제외. 설계만: 같은 틀을 쓰려면 거래시간(T-1h 기준 세션), 호가·승수·증거금, 롤오버, 애프터 정의를 먼저 정해야 한다(값 미확인).

## 5. 이식 민감도 (시드 2억, 수익% / 종가 MDD%, 한 번에 하나만 변경)
{t6}

- 시간외를 끄거나(sweep_off) 장중 지정가로 넓히면(sweep_wide) 방향이 종목마다 다르다. 특히 하이닉스와 코스닥150에서 폭이 크다.
- 코스닥150은 sell_l1_only, sweep_wide에서 수익·MDD가 크게 나빠진다.
- sweep_open_only 는 기본값과 18/18 동일. 기준선 +4% 체결 640건 중 시초가 아닌 체결은 1건(하이닉스 2026-10-19).
- 민감도 180개 전체(3시드): out/sensitivity.csv. 고갈 0회.

## 6. 원작 주장과의 관계
원작 +180.53% / MDD -52.67%는 SOXL 2022~2026, SGOV 4.5% 기준의 작성자 주장(미검증)이다. 종목·기간·시장 구조가 달라 위 숫자와 비교할 수 없다.

## 7. 미확인
- 이슈 원문 글자 대조(추출 경유), 작성자의 이후 수정("고치는중" 댓글), 원작 실제 코드의 v30 구현
- 원작 백테스트 체결 모형, HA 계산식, 미정의 항목(RULES.md 하단)
- 데이터의 수정주가·권리락 처리, 배당/분배금(미반영), 호가 잔량·체결 가능 수량, 애프터마켓 주문 제약
- 시간외 시장 구분: 2026-09-14 이전의 KRX 시간외 단일가와 NXT는 이번 +4% 체결에 넣지 않음(데이터에 해당 봉 없음). 9/14 이후 16:00~19:59 봉이 KRX 애프터마켓인지 데이터 출처상 확정 못 함. 따라서 9/14 이전 시간외 +4%는 사실상 다음날 시초가만 검증. (제출 직전 추가된 세라핀 '#425/#426 재검증' 의견 Q2 참고, 그 의견의 나머지 항목은 별도 대조 미실행)\n- 거래세 근거는 언론·금융사 공개 자료: https://www.segye.com/newsView/20260105516769 (2026 주식 0.20%), https://kbthink.com/etf/etf-tax.html (국내상장 ETF 매도 거래세 없음). 2025년 0.15%는 검색 결과의 연도별 표 기준, 법령 원문 미확인.
- KRX 애프터마켓(2026-09-14~, ETF 제외): https://news.bizwatch.co.kr/article/market/2026/09/09/0039
- 수수료 0.07%는 원작값이며 국내 계좌 실제 요율 아님

## 8. Muse에게 묻는 질문
- Q1: 미정의 항목 확정 기준. 이슈 원문 붙여넣기 또는 v30을 구현한 원작 코드 커밋(Muse가 적은 d6e7bda, pipiosToss_bot)을 기준으로 대조할까? (이번엔 지시대로 두 이슈만 기준, 해당 코드는 대조 안 함)
- Q2: 시간외 +4%의 이식(K5)을 '시초가+애프터'로 확정할까?
- Q3: T-1h 매도 대상은 '+1% 넘는 층 전부'와 'L1만' 중 어느 해석?
- Q4: 10분 게이트는 재설계 축에서 뺄까, v30 밖의 별도 설정(기본 끔)으로 만들까?
- Q5: 1주 미달은 고갈과 분리해 '비교 불가'로 둔 처리를 유지할까?
- Q6: SGOV 30% 대용을 이자 0 현금으로 둘까?
- Q7: 2022년부터의 일봉 근사가 필요한가? (분봉은 약 1년뿐, v30의 T-1h·HA는 일봉으로 재현 불가)

## 9. 후속 제안
Q1~Q3을 먼저 확정한 뒤 재설계를 이어간다. 그 전에는 설정을 고르지 않는 것이 안전하다.
"""
ver="""# VERIFY — restart_v1

## 실행함
| 항목 | 결과 |
|---|---|
| 문서 4개 해시 고정(실데이터 실행 전, 2026-11-29T23:55:39Z) | 실행 뒤 재확인 4/4 OK |
| 합성 경로 시험 src/test_v30.py | 28/28 PASS |
| 재현성: 전체 재실행 CSV 6개 바이트 비교 | 6/6 동일 |
| 기존 draft 테스트(복사본에서 실행) | 38+42+7+14 = 101개 OK |
| 기존 저장소 변경 | 0건 (now4happy/hybrid-backtest a906750, push 없음) |
| 원본 CSV·체결 로그 대조 src/verify.py (기준선 36개) | 아래 로그, FAIL 0 |

```
"""+open("out/verify_log.txt").read()+"""```

## 검증 중 있었던 일
첫 대조에서 불일치 20건. 원인은 verify.py에 7층 병합 처리가 없던 것(기준선 5개 설정에서 병합 발생). verify.py에 명세대로 병합을 따로 구현한 뒤 FAIL 0. 이때 v30.py는 바꾸지 않았다(바이트 비교 확인).

## 검증의 한계
- 해석 세부(사전 문서에 안 적은 것): 같은 봉에서 +4%가 여러 층 체결되면 직전 부분매도가(lps)는 그중 낮은 값(src/v30.py). verify.py는 마지막 체결가를 썼고 눌림 조건 대조는 통과했으나, 이 차이를 따로 시험하지 않음.
- verify.py 는 같은 작성자(Claude)가 같은 해석으로 썼다. 해석 오류는 못 잡는다. 별도 에이전트·사람 검토 미실행.
- 대조 범위는 기준선 36개. 후보 2,592개와 민감도 180개는 개별 원장 대조 미실행(재현성만 확인).
- 룩어헤드 시험은 복리·6천만·3종목 × 절단일 4개(12건).
- HA 유예·만료, '무매매일'은 합성시험/해석 수준. HA 값의 외부 기준 대조 미실행.
- 진공 조건 대조는 ②④⑤만(①③ 미대조, 합성시험으로 ①만 확인).

## 미실행
- 이슈 원문 글자 대조(GitHub 커넥터 HTTP 400, 셸 API 403, Chrome 미연결 → WebFetch 추출만. #426 3회, #425 2회)
- v29 백테스트, 10분 게이트, 금선물, 2022~ 장기 구간, 원작 SOXL 수치 재현
- 실거래·주문·서버 적용·저장소 푸시: 없음

## 입력 데이터 sha256 (data/kiwoom_minute/, 저장소 a906750)
"""+"\n".join(f"- {r.code}_1m.csv {r.sha256}" for _,r in info.iterrows())+"\n"
open("REPORT.md","w").write(rep); open("VERIFY.md","w").write(ver)
