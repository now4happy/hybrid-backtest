방: 하이브리드 백테스트

# VERIFY — 475050 장중 판정 + 코어 비중 v1

## 입력
- 지시문 ZIP sha256 d562bdb2b5b4e87708223dda2b79fadefef881d13acf596eaeaccd441e91457d : 일치 (참조 md 4개 포함)
- 저장소 now4happy/hybrid-backtest HEAD a995a31154bf1c728a689fd5415822e18c793d18 (읽기만, push 없음)
- 데이터 sha256 53fcb1b95928c0681ff26e8b4b073edcb26203a1190218ca1e00d7185aae992f : 일치, 다시 받지 않음
- 원작 v29 확인: pipiosToss_bot@23a16d5 (정적 읽기, 실행 안 함)
- 프로젝트 공통/안전 규칙·CLAUDE_EFFICIENCY 단독 페이지: 검색 1회에서 확인하지 못함

## CRITERIA_LOCK
- 잠금 2026-11-30T14:39:52Z → 본 실행 2026-11-30T14:39:55Z
- 잠금 전: 합성시험, v1 table2.csv(하루 1회 결과) 열람. 장중 실데이터 결과는 보지 않음
- CRITERIA_LOCK.sha256 파일 해시: 잠금 시 2836ae41fc41da80ded337b6f9b8dde3a781885428e8a592a9f9a9dadf870190 / 실행 후 2836ae41fc41da80ded337b6f9b8dde3a781885428e8a592a9f9a9dadf870190
- 잠금 전 해시
```
46b54d2031068112412a059b830d25711f686029b2047e262b6dff4f1c048519  docs/CRITERIA.md
0745191aeeec6f9946ee9faef8a4dc2314b43d86310a6f989c6739559a27d070  config/475050.json
9aad3e82e279ff51eaeb60fc524af377f11d849c7188392a9ae24bbceaeb9320  src/v30.py
efd04a0b1f3e6524223b618721461ba7ddba894935ec39bed9fa5c89684001dc  src/v50.py
03d61a254e46b6d9fdd6f8f597ddabe819cf709e20a1cf1286659ee1c6cb058b  src/common.py
6f3fe6fcd6469eadacb8d73790a9edc14abcf4da17f1cf643dcf105246145fed  src/convert.py
9a5ba143153b32b252c671f60397b1c4e40d37e9ad5960f05f90f09461e54850  src/intraday.py
d3e674fdf92cb814ff06474105fae7ea0fc72067a01afc581a101b7d9e74a7bd  src/test_intraday.py
ba0349b22902612d2a7c0c56329dce62a5fcc46e763fb1fc27b9835acae2ea80  src/run_intraday.py
84c6e819869924e452f8a97e5e03fcae66658305738b25df2805a88d51f21faf  src/verify_intraday.py
```
- 실행 후 대조
```
docs/CRITERIA.md: OK
config/475050.json: OK
src/v30.py: OK
src/v50.py: OK
src/common.py: OK
src/convert.py: OK
src/intraday.py: OK
src/test_intraday.py: OK
src/run_intraday.py: OK
src/verify_intraday.py: OK
```
- v30.py 9aad3e82…, v50.py efd04a0b… : v1과 바이트 동일, 지시문 해시와 일치
- 잠금 뒤 추가: src/make_report_intraday.py, out/analysis_posthoc.txt (순위표·연도별 수익률·보고서 생성. 매매 계산 코드 아님, 잠금 밖)

## 테스트 (실행)
| 시험 | PASS 줄 | 결과 |
|---|---|---|
| test_v30 | 39 | ALL PASS |
| test_v31 | 25 | ALL PASS |
| test_v40 | 22 | ALL PASS |
| test_v50 | 22 | ALL PASS |
| test_intraday | 13 | ALL PASS |
| test_pipeline (v1 원본 폴더에서) | 11 | ALL PASS |

- test_intraday 첫 실행은 11개 통과 뒤 현금 부족 시험에서 실패. 원인은 합성 가격이 6층까지만 만들어 부족이 안 생긴 것. 시험 입력만 고쳐 13개 통과(잠금 전)

## 회귀·원장 검산 (실행)
```
PASS 회귀: t1h 12행 = v1 table2 (행 12)
PASS 회귀 ret: 최대 차이 0.00e+00
PASS 회귀 mdd: 최대 차이 0.00e+00
PASS 회귀 mdd_minute: 최대 차이 0.00e+00
PASS 회귀 avg_exposure: 최대 차이 0.00e+00
PASS 회귀 매수·매도 수 일치
PASS 체결가가 체결 봉 저가~고가 안 (10476행)
PASS 체결가가 당일 저가~고가 안
PASS 체결 봉이 판정 봉 뒤
PASS 같은 분에 매수·매도 동시 없음
PASS 매도: 판정가 >= L1×1.01
PASS 매도: 판정가 >= 층 원가×1.01
PASS 눌림: 판정가 <= 단차선·데드존
PASS 원장 독립 재계산: 현금 오차 1.98e-09
PASS 원장 독립 재계산: 평가액 오차 2.10e-09
PASS 음수 현금 0
FAIL 0
```

## 재실행 (실행)
같은 코드·데이터로 새 폴더에 다시 실행, 바이트 비교. 같은 컨테이너·환경(Python 3.13.18, numpy 2.5.3, pandas 3.0.5)
```
IDENTICAL cash_short.csv
IDENTICAL divergence_ledger.csv
IDENTICAL equity.csv
IDENTICAL fills.csv
IDENTICAL first_divergence.csv
IDENTICAL sensitivity.csv
IDENTICAL table2_intraday.csv
```

## 미실행·미확인
- 다른 사람·다른 에이전트의 독립 검증: 미실행 (원장 재계산은 같은 작성자의 별도 코드)
- 이슈 #425 원문 열람: 미실행 (직접 열기 거절, 검색 1회에서 못 찾음). v29는 코드 일부 구간으로 확인
- v29 장 마감 미체결 처리 전체: 미확인
- 475050 시간외 세션: KRX 공식 문서·증권사 주문 방식 미확인, 세션 자료 없음 → 미검증
- 부분체결 모형, 호가 잔량, 실제 수수료: 미검증
- 실주문·서버·배포: 없음. 매매봇 저장소 수정·push 없음

## 재현
python3 -B src/run_intraday.py config/475050.json <토스CSV> out
python3 -B src/verify_intraday.py out <v1 table2.csv>
python3 -B src/make_report_intraday.py
