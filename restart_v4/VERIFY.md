# VERIFY — restart_v4 매수·매도 지정가 동시 모형

## 1. 받은 파일 해시 대조 (저장소 now4happy/hybrid-backtest @ 7a6bf9b)
- restart_v3/REPORT.md da3ca063a502897993e205f74afafac1457976a3102d964fd6f8d055792cffe4 — 지시 값과 일치
- restart_v3/VERIFY.md 51e37667d51d44a948d8d35e2458600630466b4b5e05aa98a4dc78b5be8aeacb — 지시 값과 일치
- restart_v3 문서 잠금 6/6 OK, 저장소 restart_v3/ 의 src·docs·out 은 Claude 의 v3 작업본과 diff 없음

## 2. 실행한 것
| 항목 | 결과 |
|---|---|
| 합성시험 v30 + v31 (기존 64) + v40 (신규 22) | 86 PASS |
| off·B·S 10개 중 기존 7개 = v3 CSV (K14·내림 없음 각 4파일, 원문 줄 대조) | 8/8 SAME |
| off = v2 기준선·체결·평가 (두 식, 값 대조) | 6/6 SAME |
| v3 run_all.py 를 v4 의 v30.py 로 재실행: off = v2 (민감도 180·스윕 2,592 포함), 산출 CSV 6개 바이트 대조 | 5/5 SAME, 6/6 SAME |
| 원장 대조 verify.py: K14 360개 + 내림 없음 360개 (설정×변형) | 둘 다 FAIL 0 |
| 상호작용 수치 재계산 (results·equity.csv 에서 pivot, 종가 MDD 는 equity 에서 직접) | 일치 |
| 재실행 비교: CSV 14개, REPORT.md, regression_log | 16/16 SAME |
| 기존 draft 테스트 (복사본) 38+42+7+14 | 101 OK |

## 3. 실행 기록
### 합성시험 (v40 부분)
```
PASS BS-open 매수 경로 = B 단독 (저가 70250)
PASS BS-open 매수 경로 = B 단독 (저가 70210)
PASS BS-open 매수 경로 = B 단독 (저가 70200)
PASS BS-open 매도 경로 = S 단독 (고가 10124)
PASS BS-open 매도 경로 = S 단독 (고가 10125)
PASS BS-open 매도 경로 = S 단독 (고가 10130)
PASS BS-reach 매수 경로 = B 단독 (저가 70250)
PASS BS-reach 매수 경로 = B 단독 (저가 70210)
PASS BS-reach 매수 경로 = B 단독 (저가 70200)
PASS BS-reach 매도 경로 = S 단독 (고가 10124)
PASS BS-reach 매도 경로 = S 단독 (고가 10125)
PASS BS-reach 매도 경로 = S 단독 (고가 10130)
PASS BS-through 매수 경로 = B 단독 (저가 70250)
PASS BS-through 매수 경로 = B 단독 (저가 70210)
PASS BS-through 매수 경로 = B 단독 (저가 70200)
PASS BS-through 매도 경로 = S 단독 (고가 10124)
PASS BS-through 매도 경로 = S 단독 (고가 10125)
PASS BS-through 매도 경로 = S 단독 (고가 10130)
PASS BS 한 실행에서 매수·매도 미체결 각 1
PASS 끔: 매수 뒤 매도
PASS S 단독: 매수 뒤 매도 미체결
PASS B·BS: 매수 미체결이면 매도 미체결도 안 생김 (합산 ≠ 동시)
ALL PASS
```
### 회귀
```
SAME v3 K14/results.csv (off,B,S) rows=252; v4 total rows=360
SAME v3 K14/trades.csv (off,B,S) rows=36769; v4 total rows=52454
SAME v3 K14/equity.csv (off,B,S) rows=66024; v4 total rows=94320
SAME v3 K14/limit_events.csv (off,B,S) rows=220; v4 total rows=344
SAME v2 baseline.csv vs K14 off rows=36 cols=45
SAME v2 baseline_trades.csv vs K14 off rows=5271 cols=11
SAME v2 baseline_equity.csv vs K14 off rows=9432 cols=8
SAME v3 posthoc_raw/results.csv (off,B,S) rows=252; v4 total rows=360
SAME v3 posthoc_raw/trades.csv (off,B,S) rows=36837; v4 total rows=52590
SAME v3 posthoc_raw/equity.csv (off,B,S) rows=66024; v4 total rows=94320
SAME v3 posthoc_raw/limit_events.csv (off,B,S) rows=170; v4 total rows=244
SAME v2 baseline.csv vs posthoc_raw off rows=36 cols=45
SAME v2 baseline_trades.csv vs posthoc_raw off rows=5271 cols=11
SAME v2 baseline_equity.csv vs posthoc_raw off rows=9432 cols=8
```
### off = v2 재확인
```
# v3 run_all.py 를 restart_v4/src/v30.py 로 재실행
SAME baseline.csv rows=36 cols=45
SAME baseline_trades.csv rows=5271 cols=11
SAME baseline_equity.csv rows=9432 cols=8
SAME sensitivity.csv rows=180 cols=46
SAME sweep.csv rows=2592 cols=46
# 산출 CSV 와 v3 저장소 CSV 바이트 대조
SAME results
SAME trades
SAME equity
SAME limit_events
SAME sens_off
SAME sens_events
```
### 원장 대조 K14
```
매수 확정봉=독립 계산 HA 해제 봉: 27246/27246
매수가=지정가 규칙(원본 봉): 27246/27246
확정봉 시간창: 27246/27246
init 은 0주: 7452/7452
P_ref 재계산: 27246/27246
수량식: 27246/27246
7층 상한: 27246/27246
눌림 조건(판정가·확정가): 38988/38988
매도 층 존재: 25208/25208
T-1h 매도가=지정가 규칙(원본 봉): 18772/18772
+4% 이상: 6436/6436
시간외 가격 도달 가능: 6436/6436
진공 ②④⑤(판정가): 300/300
진공 해제 재확인: 300/300
진공 ① 무매매 5일: 300/300
미체결 건수 일치: 360/360
병합 횟수: 360/360
현금 항등식: 360/360
금고: 360/360
수량 항등식: 360/360
최종 평가: 360/360
종가 MDD 재계산: 360/360
분봉 MDD ≥ 종가 MDD: 360/360
K12 매수는 정규장 T-1h 창에서만: 360/360
현금 음수 없음: 360/360
T-1h 하루 1판정: 47122/47122
사건 봉=HA 해제 다음 봉: 344/344
사건 OHLC=원본: 344/344
사건 체결가(원본 봉): 200/200
사건 체결이 원장에 있음: 200/200
미체결 판정(원본 봉): 144/144
미체결 날 T-1h 매매 없음: 144/144
미체결 매수 L ≤ 현재가×1.003: 96/96
룩어헤드(잘라 돌려도 앞부분 동일): 120/120
FAIL 0 []
```
### 원장 대조 내림 없음
```
매수 확정봉=독립 계산 HA 해제 봉: 27314/27314
매수가=지정가 규칙(원본 봉): 27314/27314
확정봉 시간창: 27314/27314
init 은 0주: 7536/7536
P_ref 재계산: 27314/27314
수량식: 27314/27314
7층 상한: 27314/27314
눌림 조건(판정가·확정가): 38956/38956
매도 층 존재: 25276/25276
T-1h 매도가=지정가 규칙(원본 봉): 18840/18840
+4% 이상: 6436/6436
시간외 가격 도달 가능: 6436/6436
진공 ②④⑤(판정가): 300/300
진공 해제 재확인: 300/300
진공 ① 무매매 5일: 300/300
미체결 건수 일치: 360/360
병합 횟수: 360/360
현금 항등식: 360/360
금고: 360/360
수량 항등식: 360/360
최종 평가: 360/360
종가 MDD 재계산: 360/360
분봉 MDD ≥ 종가 MDD: 360/360
K12 매수는 정규장 T-1h 창에서만: 360/360
현금 음수 없음: 360/360
T-1h 하루 1판정: 47258/47258
사건 봉=HA 해제 다음 봉: 244/244
사건 OHLC=원본: 244/244
사건 체결가(원본 봉): 168/168
사건 체결이 원장에 있음: 168/168
미체결 판정(원본 봉): 76/76
미체결 날 T-1h 매매 없음: 76/76
미체결 매수 L ≤ 현재가×1.003: 28/28
룩어헤드(잘라 돌려도 앞부분 동일): 120/120
FAIL 0 []
```
### 수치 재계산
```
out open final differ 4 / 32
out open unf differ 0 / 32
out open mdd_close differ 0 / 32
out open mdd_minute differ 0 / 32
out reach final differ 4 / 32
out reach unf differ 0 / 32
out reach mdd_close differ 0 / 32
out reach mdd_minute differ 0 / 32
out through final differ 4 / 32
out through unf differ 0 / 32
out through mdd_close differ 0 / 32
out through mdd_minute differ 0 / 32
out/posthoc_raw open final differ 4 / 32
out/posthoc_raw open unf differ 0 / 32
out/posthoc_raw open mdd_close differ 0 / 32
out/posthoc_raw open mdd_minute differ 0 / 32
out/posthoc_raw reach final differ 2 / 32
out/posthoc_raw reach unf differ 0 / 32
out/posthoc_raw reach mdd_close differ 0 / 32
out/posthoc_raw reach mdd_minute differ 0 / 32
out/posthoc_raw through final differ 2 / 32
out/posthoc_raw through unf differ 0 / 32
out/posthoc_raw through mdd_close differ 0 / 32
out/posthoc_raw through mdd_minute differ 0 / 32
NUMCHECK OK
```
### 재현성
```
SAME results.csv
SAME trades.csv
SAME equity.csv
SAME limit_events.csv
SAME interaction.csv
SAME interaction_cases.csv
SAME compare.csv
SAME posthoc_raw/results.csv
SAME posthoc_raw/trades.csv
SAME posthoc_raw/equity.csv
SAME posthoc_raw/limit_events.csv
SAME posthoc_raw/interaction.csv
SAME posthoc_raw/interaction_cases.csv
SAME posthoc_raw/compare.csv
SAME REPORT.md
SAME regression_log.txt
```
### 기존 draft 테스트
```
== test_hbt.py
----------------------------------------------------------------------
Ran 38 tests in 7.047s

OK
rc=0
== test_hbt_fix2.py
----------------------------------------------------------------------
Ran 42 tests in 4.557s

OK
rc=0
== test_kiwoom_probe.py
----------------------------------------------------------------------
Ran 7 tests in 0.000s

OK
rc=0
== test_tickround.py
----------------------------------------------------------------------
Ran 14 tests in 0.446s

OK
rc=0
```

## 4. 순서와 있었던 일
- docs/CRITERIA_V4.md 작성·해시 고정 → 합성시험 → 실데이터 실행. 잠금 01:58:03Z, 첫 실데이터 실행 01:58:21Z(화면 기록), 비교 코드 수정 뒤 최종 실행 시각은 out/run_time.txt. 재실행으로 run_time.txt 의 원본은 덮어쓰지 않음(재실행은 별도 폴더).
- 고정 전에 v2·v3 결과를 알고 있었음.
- 첫 합성시험에서 test_v40 이 test_v31 을 import 해 v31 이 두 번 실행됨(PASS 111 로 표시). import 를 없애고 86 으로 확인.
- 첫 실행의 회귀 비교에서 일부 DIFF 표시. 파일을 직접 읽어 대조하면 results·equity 값이 모두 같았음. 비교 코드가 CSV 를 한 번 더 읽고 쓰던 것을 원문 줄 대조(v3)·round_trip 값 대조(v2)로 바꿔 전체 재실행. run_time.txt 는 이 재실행의 시각. 매매 코드·판정 기준은 바꾸지 않음.
- interaction.py 의 원인 확인(사건 직접 효과 재계산)은 '다름' 사례를 본 뒤 추가한 분석임. '다름' 기준 자체는 실행 전 고정.
- numcheck(재계산) 스크립트는 ZIP 의 src/numcheck.py.

## 5. 변경
- v30.py: v3 와 바이트 동일.
- verify.py: BS 변형 이름 처리 + 룩어헤드 대상 추가 (verify_v3_to_v4.diff).
- 신규: test_v40.py, run_v4.py, interaction.py, make_report.py(v4 용), numcheck.py, docs/CRITERIA_V4.md.
- 저장소·매매봇 코드 변경 0건, commit·push 없음. 실주문 코드 없음.

## 6. 미실행·한계
- 별도 검토자 검증: 미실행.
- verify.py·interaction.py·numcheck.py 는 같은 작성자·같은 해석. 해석 오류는 못 잡음. verify.py 는 룩어헤드 항목만 v30 을 호출.
- 룩어헤드는 시드 6천만·복리·진공 켬의 종목 3 × 변형 10 × 절단 4 (식마다 120). 설정 36개 전부는 아님.
- 교차 규칙 조합 6개, 민감도 180·스윕 2,592 의 지정가 적용: 미실행.
- 원작 코드 실행, #426 원문 글자 대조: 미실행.
- 25초·55초 행 번호는 v3 에서 읽은 기록을 사용 (이번에 다시 읽지 않음).
- Muse 의 data-check-q12-q14.md: 읽지 않음. 격자 이탈 비율 3개는 Notion 의 Muse 기록 인용 (000660 은 v3 계수 19,093/111,592 와 같은 비율).

## 7. 입력 데이터 sha256
- data/kiwoom_minute/000660_1m.csv 284babd197497374dddc4be143e88ae425e7d52f113c83f5cac487d74e1d7d94
- data/kiwoom_minute/005930_1m.csv d7ed4229f56379f102c0d8c02c1d4992336a1fe53c71c0f548c52faf054608f5
- data/kiwoom_minute/229200_1m.csv af01cd490e4177e72ad4e3143ae47eec64497a2485d957f04994104c2c7eefe4

## 8. 명세 고정
```
b692a95b5daacc4e65abcdb246e3ab2b158786dd22f4d8d1b52cbf40604cf21e  CRITERIA_V4.md
0e0f9617bfb5441db0132244fa6abc1a60175621024c81ee41dec9cb4d161ad8  CRITERIA_V3.md
43889f015ac1713c7d2a87cc04e973e46baff3b9c286f89a746af82605d1caf4  LIMIT_SPEC.md
e6345bf0ded082a52c24c0fa262cecccde211907b54b3dec7a1d23eb0e74799c  POSTHOC_NOTE.md
cfb5242795adbdf2fbac3acaa831dd0b04fec8a2b3f5612fe86d788844abbe36  CRITERIA.md
615d5bd1b6fd77690dcd90fa5cedab58847e54e5863814f7417658d82c361595  ENGINE_DIFF.md
ea5e6b9c77c7662c1b9cbf2a914e8d215e4a4c54677ed41e7372670079d86bd8  KR_SPEC.md
9e074e4e861edfe2d6216258d21c51177e191f6e034d110ae21578f015354f4b  RULES.md
locked_utc 2026-11-30T01:58:03Z
```
대조:
```
CRITERIA_V4.md: OK
CRITERIA_V3.md: OK
LIMIT_SPEC.md: OK
POSTHOC_NOTE.md: OK
CRITERIA.md: OK
ENGINE_DIFF.md: OK
KR_SPEC.md: OK
RULES.md: OK
```
