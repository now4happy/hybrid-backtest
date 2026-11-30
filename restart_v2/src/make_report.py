"""패키지 루트에서 실행. 숫자는 out/ CSV 에서 읽음. 인자: v1 out 폴더"""
import sys, pandas as pd
rd=lambda f: pd.read_csv(f,dtype={"code":str,"date":str})
b,s,v,info,tr=[rd(f"out/{f}.csv") for f in ("baseline","sweep","sensitivity","data_info","baseline_trades")]
b1,s1=rd(sys.argv[1]+"/baseline.csv"),rd(sys.argv[1]+"/sweep.csv")
N={"000660":"하이닉스","005930":"삼성전자","229200":"코스닥150"}
md=lambda h,rows:"\n".join(["| "+" | ".join(h)+" |","|"+"---|"*len(h)]+["| "+" | ".join(map(str,r))+" |" for r in rows])
pc=lambda x:f"{x*100:.2f}"
sd={20000000:"2천만",60000000:"6천만",200000000:"2억"}; mo={"simple":"단리","compound":"복리"}; on=lambda x:"켬" if x else "끔"
def split(d):
    dep=d.dep_days>0; short=~dep&(d.unaffordable>0); return dep,short,~dep&~short
dep,short,ok=split(s); d1,sh1,ok1=split(s1)
s[ok].to_csv("out/sweep_valid.csv",index=False)
bd,bs_,bok=split(b); vd,vs,vok=split(v)
cols=["종목","시드","모드","진공","MDD%(종가)","MDD%(분봉)","고갈"]
row=lambda r:[N[r.code],sd[r.seed],mo[r["mode"]],on(r.vacuum),pc(r.mdd_close),pc(r.mdd_minute),r.dep_days]
t_base=md(cols,[row(r) for _,r in b[bok].iterrows()])
t_na=md(cols+["1주 미달"],[row(r)+[r.unaffordable] for _,r in b[bs_].iterrows()])
t_cnt=md(["종목","시드","전체","고갈 제외","비교 불가(1주 미달)","남음"],[[N[c],sd[x],len(g),int(dep[g.index].sum()),int(short[g.index].sum()),int(ok[g.index].sum())] for (c,x),g in s.groupby(["code","seed"])])
def axis(col,label):
    rows=[]
    for (c,k),g in s.groupby(["code",col],sort=False):
        x=g[ok[g.index]]
        rows.append([N[c],k,len(g),int(dep[g.index].sum()),int(short[g.index].sum()),len(x),f"{pc(x.mdd_close.min())}~{pc(x.mdd_close.max())}" if len(x) else "-"])
    return md(["종목",label,"조합","고갈 제외","비교 불가","남음","남은 설정 MDD% 범위"],rows)
rows=[]
for var,g in v[v.seed==200000000].groupby("variant",sort=False):
    g=g.sort_values(["code","mode"],ascending=[True,False]); assert not (g.dep_days>0).any() and not (g.unaffordable>0).any()
    rows.append([var]+[pc(r.mdd_close) for _,r in g.iterrows()])
t_sens=md(["변형"]+[f"{N[c]} {m}" for c in N for m in ("단리","복리")],rows)
k=["code","seed","mode","vacuum"]; m=b.merge(b1,on=k,suffixes=("","_1"))
dm=(m.mdd_close-m.mdd_close_1)*100
t_cmp=md(["종목","모드","진공","v1 MDD%","v2 MDD%"],[[N[r.code],mo[r["mode"]],on(r.vacuum),pc(r.mdd_close_1),pc(r.mdd_close)] for _,r in m[m.seed==200000000].iterrows()])
tot=lambda d,c:int(d[c].sum())
am=int((tr.kind=="sweep_am").sum()); op=int((tr.kind=="sweep").sum())
ti=md(["종목","거래일","기간","SMA120 시작","애프터 봉 있는 날"],[[N[r.code],r.days,f"{r.start}~{r.end}",r.sma_from,r.am_days] for _,r in info.iterrows()])
rules=open("docs/RULES.md",encoding="utf-8").read().split("## v2 코드 대조")[1]
rep=f"""# REPORT — restart_v2 (방: 하이브리드 백테스트)

## 결론
1. A1~A10 대조 완료: 확정(코드 일치) 3개 A3·A7·A10 / 코드 동작으로 변경 5개 A1·A4·A5·A6·A8 / 매수는 코드로 변경·매도는 일치 1개 A9 / 일부 미확인·이슈 우선 1개 A2.
2. 기준선 36개: 고갈 {int(bd.sum())}개, 1주 미달 비교 불가 {int(bs_.sum())}개, 비교 가능 {int(bok.sum())}개.
3. 스윕 {len(s):,}개: 고갈 제외 {int(dep.sum())} / 비교 불가 {int(short.sum())} / 남음 {int(ok.sum())} (v1: {int(d1.sum())} / {int(sh1.sum())} / {int(ok1.sum())}).
4. 민감도 {len(v)}개: 고갈 {int(vd.sum())}, 비교 불가 {int(vs.sum())}.
5. MDD 는 숫자만. 순위·추천 없음. 한국장 이식판 결과이며 원작 재현이 아니다.

약 13개월 분봉 단일 구간의 표본 내 숫자이며 실전 성과 근거가 아니다. #426 은 요약 모델 추출로 읽었다(원문 글자 대조 못 함). 따라서 '이슈에 없음' 판정은 추출 기준이다.

## 1. A1~A10 및 추가 대조
## v2 코드 대조{rules}
Q1·Q9 적용: 이슈 명시 규칙과 코드의 충돌로 기록한 것은 A2(데드존)와 X2(자투리 매수)이며 이슈를 따랐다. X3(시간외 매수 가능 경로)는 사용자 결정 K12 로 막은 의도된 이탈이다.
명세·판정식은 docs/ 4개 파일로 v2 실행 전에 해시 고정(CRITERIA_LOCK.sha256). Q2~Q7 반영: K5 시초가+애프터 / T-1h 대상 전 층 / 10분 게이트 축 제외 / 1주 미달 분리 / SGOV=이자 0 현금 / 분봉만.

## 2. 데이터
{ti}

## 3. 기준선 — 비교 가능 {int(bok.sum())}개
{t_base}

### 비교 불가 (1주 미달) {int(bs_.sum())}개. 위 표와 비교하지 않음
{t_na}

## 4. 스윕 (진공 켬, 사전 고정 격자)
설정별 MDD: out/sweep.csv(전체), out/sweep_valid.csv(남은 설정).
{t_cnt}

아래 범위는 남은 설정만의 값이라 칸마다 구성이 다르다. 우열 비교용이 아니다.
### 눌림 단차
{axis('ladder','단차')}
### 1회분(코어 대비 %)
{axis('core_pct','1회분')}
### 총액 캡
{axis('cap','캡%')}

단차 x0.5 의 첫 단(0.5%)은 A2 데드존 때문에 실효 1%. 총액 캡 차단은 고갈(현금 보호)로 셈.

## 5. 이식 민감도 (시드 2억, 종가 MDD%, 한 번에 하나만 변경)
{t_sens}

전체 {len(v)}개: out/sensitivity.csv. 비교 불가 {int(vs.sum())}개는 unaffordable>0 행. sweep_wide 도 매도만이며, notrade_nobuy 는 '매수 없던 날' 기준이다.

## 6. v1 대비 (참고)
기준선 36개 중 최종 평가액이 바뀐 것 {int(((m.final-m.final_1).abs()>1).sum())}개, 종가 MDD 변화 {dm.min():.2f}~{dm.max():.2f}%p. 스윕에서 남음→제외·비교불가 31개, 반대 45개. 여러 규칙(A1·A4·A5·A6·A8·A9·X1)을 함께 바꾼 결과라 **항목별 영향은 미측정**.
{t_cmp}
(위 표는 시드 2억)

## 7. 참고 계수 (제외 판정 아님)
| 항목 | 기준선 합 | 민감도 합 |
|---|---|---|
""" + "\n".join(f"| {n} | {tot(b,c)} | {tot(v,c)} |" for n,c in (("매수 체결","buys"),("층 매도 체결","sells"),("매수가가 원작식 지정가 위(X4)","buy_over_limit"),("T-1h 매도가가 원작식 지정가 아래, 주문 단위(X4)","sell_under_limit"),("매수 대기 해제 취소","buy_cancel"),("매도 유예 후 취소·만료","sell_cancel"),("진공 매수","vac"),("현금 음수","neg_cash"))) + f"""

- 지정가 계수는 K4(다음 봉 시가 무조건 체결)가 원작 지정가라면 체결되지 않았을 수 있는 건수다. 성과 영향 미측정.
- 기준선 +4% 층 체결: 시초가 경로 {op}건, 애프터 봉 경로 {am}건. 시간외 매수 0건(verify K12).
- 9/14 이후 16:00~19:59 봉이 KRX 애프터마켓인지는 데이터 출처상 미확인. 수수료 0.07%는 원작값(국내 실제 요율 아님). 거래세 값은 v1 가정 유지(2026 0.20% 는 Muse §190 확인 기록). 수정주가·배당 미반영.

## 8. 미확인
- 이슈 #426 원문 글자 대조, #425 재확인(v2 에서는 안 읽음)
- A2 즉시 판정 경로의 데드존 기준가
- d6e7bda 의 다른 모듈이 SOXL 을 함께 매매하는지, 실제 배포·런타임 설정, X3 실제 발생 여부
- 원작 백테스트 체결 모형

## 9. Muse에게 묻는 질문
- Q10: A2 는 데드존 하단을 L1 기준으로 유지했다(해제 경로 코드 근거). 이대로 둘까?
- Q11: 원작식 지정가를 체결 모형에 넣는 것을 다음 판의 별도 민감도로 할까? (7장 계수 참고)

## 10. 후속 제안
설정 선택 전에 Q11 체결 민감도와 규칙 변경의 항목별 영향 측정을 먼저 하는 안.
"""
log=open("out/verify_log.txt",encoding="utf-8").read(); rp=open("out/repro_log.txt").read(); nt=sum(l.startswith("PASS") for l in open("out/test_log.txt",encoding="utf-8"))
lock=open("CRITERIA_LOCK.sha256").read(); rt=open("out/run_time.txt").read().strip()
ver=f"""# VERIFY — restart_v2

## 받은 파일 대조 (now4happy/hybrid-backtest restart_v1/, 커밋 159e13e, HEAD 80a6622)
- REPORT.md a98aec060bb9c9b5ad3fbc50063eb8eeab5bfa752e4b78e69077e63e85ebbc96 일치
- VERIFY.md b9ef472732babe74c3f37e3bab586871d9ea26942d8731b03252e74372a1ef33 일치
- v1 CRITERIA_LOCK 4/4 OK (docs/ 에서 실행)
- v1 코드 재실행: CSV 6/6 바이트 동일, 합성시험 ALL PASS

## v2 실행함
| 항목 | 결과 |
|---|---|
| 명세 고정 뒤 실행 | 고정 시각은 아래, {rt}. 실행 전 4/4 OK |
| 합성시험 src/test_v30.py | {nt}개 PASS (신규 A1·A4·A5·A6·A8·A9·X1·K12 포함) |
| 기준선 36 / 스윕 2,592 / 민감도 180 | 실행 |
| 원본 CSV·체결 로그 대조 src/verify.py (기준선 36) | FAIL 0 |
| 재현성(같은 환경 2회 실행) | CSV 6/6 동일 |
| 기존 draft 테스트(복사본) | 38+42+7+14 = 101개 OK |

```
{lock}```
```
{log}```
```
{rp}```

## 실행 중 있었던 일
- 명세 고정 → 코드 수정 → 합성시험 → 실데이터 순서. 고정 뒤 docs 변경 없음.
- 합성시험 1건(연속 10% 하락 고갈 횟수)이 실패. A8 로 눌림 수량이 B//buy_ref 가 되어 매수 9회·고갈 3회가 됨. 별도 손계산(잔액 6,487,563)과 일치 확인 후 시험 기대값만 수정(실데이터 실행 전).
- 고정 전에 v1 코드를 실데이터로 1회 재현 실행했고 v1 결과는 이미 공개 상태였다. v2 는 결과를 보기 전 값 조정을 하지 않았다.

## 변경
- 새 코드·문서는 ZIP 안에만 있음. 기존 저장소·매매봇 코드 변경 0건, commit·push 없음, 주문·배포 없음.
- v1 대비 코드: src/v30.py, test_v30.py, verify.py 수정, make_report.py 재작성. run_all.py 동일.

## 한계·미실행
- 별도 검토자·에이전트 검증 미실행. verify.py 는 같은 작성자라 해석 오류를 못 잡음.
- 개별 원장 대조는 기준선 36개만. 스윕·민감도는 재현성만.
- verify.py 는 HA 대기·해제 봉 선택, 진공 ③(코어현금), A6 선제 재충전 시점을 독립 대조하지 않음(합성시험만). A4 는 진공 매수 30건의 무매매 조건 대조에 포함.
- 룩어헤드 시험은 복리·6천만·3종목×4절단일.
- #426 원문 글자 대조 미실행. 원작 코드 실행 미실행(정적 읽기).

## 입력 데이터 sha256
""" + "\n".join(f"- {r.code}_1m.csv {r.sha256}" for _,r in info.iterrows())+"\n"
open("REPORT.md","w",encoding="utf-8").write(rep); open("VERIFY.md","w",encoding="utf-8").write(ver)
