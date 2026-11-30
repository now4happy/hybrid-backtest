# VERIFY — 475050-safe-kofr v1

방: 하이브리드 백테스트

## 결론: 자체 검증 통과 (잠금 뒤 검산기 1곳 수정, 아래 공개)
- 기준선 회귀 3/3, 고정가+비용0 회귀 1/1, 테스트 6파일 전부 ALL PASS, 원장 검산 FAIL 0, 재실행 CSV·JSON 8/8 바이트 동일.
- 한계: **KOFR 자금 매도는 실데이터에서 0회**라 이 경로는 합성시험으로만 확인했습니다. 아래 검증은 모두 Claude 자체 검증이며 같은 환경에서의 재실행입니다.

## 입력 해시 (실행 전 확인)
- 475050 CSV 53fcb1b95928c0681ff26e8b4b073edcb26203a1190218ca1e00d7185aae992f = 지시문
- 423160 CSV 76b9f1572638e3f89d7446c6ff34231d55f478e23ee1110a9ca8229c928f1094 = 지시문
- 지시문 ZIP c4f482e038945c51db6ce305b0d5e5bfd8a2ca24c9f6269203b93b26b55e3bcc = 지시문. 내용은 md 4개이며 레포의 4개와 바이트 동일. 코드는 없음.
- 레포 main 62343957475203c2e7cd4482a22881a9b7922939 (읽기만, 쓰기·푸시 없음)
- 코드 출처: claude-intraday-1/extracted/src
  - 9aad3e82e279ff51eaeb60fc524af377f11d849c7188392a9ae24bbceaeb9320  v30.py
  - efd04a0b1f3e6524223b618721461ba7ddba894935ec39bed9fa5c89684001dc  v50.py
  - 9a5ba143153b32b252c671f60397b1c4e40d37e9ad5960f05f90f09461e54850  intraday.py
  - 03d61a254e46b6d9fdd6f8f597ddabe819cf709e20a1cf1286659ee1c6cb058b  common.py
  - 6f3fe6fcd6469eadacb8d73790a9edc14abcf4da17f1cf643dcf105246145fed  convert.py
- v30.py·v50.py 해시 = 지시문 값(9aad3e82…, efd04a0b…). intraday.py = 장중 v1 잠금값(9a5ba143…). 엔진 변경은 새 파일 src/safe.py(하위 클래스)뿐.

## CRITERIA_LOCK
- 잠금 2026-11-30T21:42:29Z → 본 실행 2026-11-30T21:42:30Z
- 잠금 파일 해시, 잠금 직후: 0b1fbb3583ed4857539d4798b3ee2505572ffa63f163f4626d117027f4f25404
- 본 실행·재실행 뒤 같은 파일들로 다시 계산: 0b1fbb3583ed4857539d4798b3ee2505572ffa63f163f4626d117027f4f25404 (동일, 16/16 OK)
- **잠금 뒤 수정 1건**: src/verify_safe.py. 첫 검산에서 423160 범위 검사 2항목이 FAIL. 원인은 flat·flat_fee0(가격을 첫 시가 105,660으로 고정한 가상 변형)의 졸업 매매 각 1건이 당일 범위 밖인 것. 두 변형만 범위 검사에서 제외 (112행 → 108행). 엔진·설정·CSV는 변경 없음.
- 따라서 지금 sha256sum -c 를 하면 아래 1개만 불일치:
  - src/verify_safe.py: FAILED
- diff:
```diff
--- /tmp/verify_safe.locked.py	2026-12-01 05:43:43.495883553 +0800
+++ src/verify_safe.py	2026-12-01 05:43:43.509965828 +0800
@@ -9,7 +9,8 @@
 def ok(n, c):
     global bad; bad += not c; print("PASS" if c else "FAIL", n)
 e = 1e-6
-for name, X in (("475050", F), ("423160", K)):
+real = K[~K.variant.isin(["flat", "flat_fee0"])]   # 고정가(가상 가격) 변형은 범위 검사 대상 아님 (잠금 뒤 수정)
+for name, X in (("475050", F), ("423160", real)):
     ok(f"{name} 체결가가 체결 봉 저가~고가 안 ({len(X)}행)", bool(((X.price >= X.bar_low - e) & (X.price <= X.bar_high + e)).all()))
     ok(f"{name} 체결가가 당일 저가~고가 안", bool(((X.price >= X.day_low - e) & (X.price <= X.day_high + e)).all()))
 ok("475050 체결 봉이 판정 봉 뒤", bool((F.fill_hm > F.signal_hm).all()))
```
- 잠금 밖 파일: src/make_report.py(보고서), src/posthoc.py(결과를 본 뒤 추가한 사후 진단).
- 잠금 전에 본 것은 docs/CRITERIA.md 첫 절에 기록. KOFR을 넣은 실데이터 매매 결과는 잠금 전에 실행하지 않음.
- 잠금 전 시험 수정: test_safe.py 초안에 항상 통과하는 검사 2개가 있어 실제 값 검사로 교체. 졸업 시험은 졸업 직후 재매수를 막도록 입력 수정.

## 테스트 (실행)
| 파일 | PASS 수 | 결과 |
|---|---|---|
| test_v30 | 39 | ALL PASS |
| test_v31 | 25 | ALL PASS |
| test_v40 | 22 | ALL PASS |
| test_v50 | 22 | ALL PASS |
| test_intraday | 13 | ALL PASS |
| test_safe | 16 | ALL PASS |
- test_pipeline(v1 원본 폴더용 11개): **미실행**.

## 회귀
```
PASS 기준선 회귀 open diff=8.33e-17 165 161
PASS 기준선 회귀 reach diff=8.33e-17 165 161
PASS 기준선 회귀 through diff=8.33e-17 165 161
PASS flat_fee0 = 기준선 diff=0.00e+00
done 15 regression_fail 0
```
대상: 장중 v1 out/table2_intraday.csv 의 gate10·19% (ret, mdd, mdd_minute 차이 ≤1e-9, 매수·매도 수 일치).

## 원장 검산 (verify_safe.py, 엔진 import 없음, 수정 후)
```
PASS 475050 체결가가 체결 봉 저가~고가 안 (4890행)
PASS 475050 체결가가 당일 저가~고가 안
PASS 423160 체결가가 체결 봉 저가~고가 안 (108행)
PASS 423160 체결가가 당일 저가~고가 안
PASS 475050 체결 봉이 판정 봉 뒤
PASS KOFR 자금 매도는 475050 매수 체결과 같은 분
PASS KOFR 정수주 (frac 제외)
PASS nozero: 거래량 0 봉 KOFR 체결 없음
PASS 원장 독립 재계산: 현금 오차 1.63e-09
PASS 원장 독립 재계산: 평가액 오차 1.86e-09
PASS 일마감 코어·예비·안전현금 음수 없음 (최소 0.0000)
PASS 음수 현금 계수 0
PASS table2 MDD = equity.csv 재계산
PASS table2 기말 = equity.csv 마지막 행
FAIL 0
```

## 재실행 비교 (같은 코드·데이터·환경, 별도 출력 폴더)
```
SAME cash_short.csv
SAME div_423160.csv
SAME equity.csv
SAME fills_475050.csv
SAME kofr_data.json
SAME safe_daily.csv
SAME table2.csv
SAME trades_423160.csv
```
- posthoc.py 의 재실행 비교: 미실행.
- Python 3.13.18 numpy 2.5.3 pandas 3.0.5

## 재현 명령 (패키지 최상위에서, DATA=레포 data/toss_minute, V1=장중 v1 table2_intraday.csv)
- python3 -B src/run_safe.py config/475050.json $DATA/475050_1min_2024-2026_raw.csv config/423160.json $DATA/423160_1min_2024-2026_raw.csv $V1 out
- python3 -B src/verify_safe.py out config/423160.json
- python3 -B src/posthoc.py (위 앞 4개 인자) out
- python3 -B src/make_report.py

## 미실행·미확인
- 다른 Python 버전 재실행, 실거래 체결 가능성, KOFR 호가 스프레드·세금: 미실행/미확인.
- 분배금 2025-08-28, 2026-08-28: 공식 공지 미확인(2차 출처). 분배금 확인은 검색 결과 본문 기준이며 FunETF 페이지 직접 열람은 실패.
- 프로젝트 공통 안전 규칙·CLAUDE_EFFICIENCY 단독 페이지: 이번 검색 1회에서 찾지 못함. 지시문과 사용자 작업 규칙을 적용. 백테스트 전용, 주문 코드·서버 적용 없음.
