방: 하이브리드 백테스트

# VERIFY-muse — stock6_v1 (Muse 독립 검증)

## 0. 요약
- ZIP 해시 = 페이지 표기 일치. REPORT.md·VERIFY.md 최상위본 = ZIP 내본 일치.
- v30.py = restart_v4 것과 바이트 동일. VERIFY §8 해시 37개 전부 일치. CRITERIA_LOCK 5개 OK (잠금 08:36:06Z, 본 실행 08:48:27Z 이후).
- 데이터 11개 파일 = data_sha256.csv 일치.
- 시험 3.10.20·3.12.3 둘 다 39/25/22/22 전부 통과.
- 회귀 720/720 일치 (확장 끔). 원장 대조 FAIL 0 (스나이퍼 324·탑 486).
- 전체 재실행 (Python 3.10.20, 29분 5초): 달력 261/258, done 41472 324 486 3384. run_v50.py 출력 15개 CSV 전부 바이트 동일.
- 분석 출력 4개 동일 (grid_selection·grid_top10_min_mdd·liquidity·sensitivity_summary). liquidity_by_seed.csv는 ZIP 내 생성 스크립트가 없으나 design.csv에서 27행 전부 재계산 일치.
- REPORT.md를 재실행 출력에서 재생성 → 제출본과 바이트 동일.
- 핵심 숫자 재계산 일치: 비교 대상 8,421 / MDD ≤20% 8,131 / 수익 ≥60% 0. 종목별 A·Am·고갈·비교불가 전부 일치. 통과 설정 평균 투입비중 중앙값 12.2%. 유동성 진단 비율 일치. 동시호가 예외 30건(15:32)+3건(16:32)+229200 15:35 대체 1건.
- 판정: **PASS (주의사항 있음)** — 아래 4·5절 참조. 세라핀 검증은 별도 (공동 검증 규칙 §201).

## 1. 입력
- Notion 설계 페이지 [AI] 제출 구역에서 브라우저로 받은 3개 파일 (2026-11-30 17:41).
  - REPORT.md 26,372 bytes, sha256 4bbe6508c54d7f628da6d7bec4822f559d5280df2af335297dbedc025b0fd924
  - VERIFY.md 7,982 bytes, sha256 6dba3e8bb5165890625bacf516d043a696c97a9c19a0ebbd09bb4110a05f7206
  - stock6_v1_hybrid-backtest.zip 3,675,287 bytes, sha256 ec1c74bb43137cbe1aca2973beef3cf8a6ad0697fc9903d625ba47b59e675198 (= 페이지 표기)
- 작업 디렉토리: ~/workspace/backtest-hybrid-domestic/claude-stock6-1/ (REPORT.md·VERIFY.md·ZIP 원본 + extracted/ + rerun-3.10/)
- 데이터: github-public/data/kiwoom_minute/ 11개 파일 (6d1495b).
- 환경: Python 3.10.20 / numpy 2.2.6 / pandas 2.3.3 (Claude 표기 3.10 환경과 동일), 시스템 Python 3.12.3 / numpy 1.26.4 / pandas 2.1.4 (Claude 표기 3.12 환경 numpy 2.5.5 / pandas 3.0.5와 다름 — 시험은 통과, 해당 환경 자체는 재현 안 됨).

## 2. 해시 대조
- ZIP sha256 = 페이지 표기 ec1c74bb…와 일치.
- REPORT.md·VERIFY.md: 최상위 다운로드본 = ZIP 내본, 해시 동일.
- src/v30.py sha256 9aad3e82e279ff51eaeb60fc524af377f11d849c7188392a9ae24bbceaeb9320 — restart_v4/src/v30.py와 바이트 동일 (cmp 일치).
- VERIFY.md §8 표기 해시 37개 (REPORT.md + out/*.csv 20개 + src/*.py 16개): 전부 일치, 불일치·누락 0.
- CRITERIA_LOCK.sha256: docs/CRITERIA.md·docs/base/KR_SPEC.md·docs/base/LIMIT_SPEC.md·docs/base/RULES.md·src/v30.py 5개 전부 OK. lock_time.txt: locked 2026-11-30T08:36:06Z. 본 실행 run_start 08:48:27Z — 잠금 뒤 실행.
- out/data_sha256.csv 11행: 실제 분봉 CSV 11개 전부 sha256 일치.

## 3. 시험·회귀·원장 (직접 실행)
- 시험 (3.10.20 + 3.12.3, 각 4개 파일): test_v30 39 / test_v31 25 / test_v40 22 / test_v50 22 — 전부 ALL PASS. 3.10 환경은 Claude 표기와 버전까지 동일.
- 회귀 (3.12.3, regress.py): `regression v50(ext off)=v30 : 720 runs, mismatch 0` / `v30 rerun = restart_v4 results.csv (final, mdd_close, buys): 720 rows, mismatch 0`.
- 원장 (3.12.3, verify_v50.py): `{'sniper': 324, 'tower': 486, 'design.csv mdd': 324, 'tower.csv mdd': 486, 'design=grid=sens.base rows': 324}` / `FAIL 0`.

## 4. 전체 재실행 (Python 3.10.20, 독립)
- 명령: `src/run_v50.py ../../github-public/data/kiwoom_minute rerun-3.10/out` (extracted/ 기준).
- 시작 2026-11-30T09:47:38Z, 종료 10:16:43Z, 29분 5초.
- `calendar 261 simultaneous 258` / `done 41472 324 486 3384` — 제출본 run_log와 동일.
- run_v50.py 출력 15개 CSV 전부 바이트 동일 (sha256): auction_map·buyhold·combined·data_quality·data_sha256·design·design_params·dividends·equity·grid·sensitivity·tower·tower_equity·tower_trades·trades. (15개는 run_v50.py save() 호출이 쓰는 파일 전부 — 소스 확인.)
- 분석 출력 재생성 (analyze1.py·analyze2.py, 재실행 출력 기준): grid_selection.csv·grid_top10_min_mdd.csv·liquidity.csv·sensitivity_summary.csv 4개 바이트 동일.
- liquidity_by_seed.csv: ZIP 내 어떤 스크립트도 이 파일을 쓰지 않음 (make_report.py는 읽기만 함). design.csv에서 (종목,시드)별 fills·fill_gt_10pct·fill_gt_barvol 합산 + 비율 재계산 — 27행 전부 일치, 불일치 0. 내용은 검증됨, 생성 경로만 미기록.
- REPORT.md 재생성 (make_report.py, 재실행 출력 + liquidity_by_seed.csv 입력): 제출본 REPORT.md와 바이트 동일.

## 5. 숫자 재계산 (제출본 CSV 기준)
- grid.csv 41,472행 (종목당 4,608행 × 9). grid_selection.csv 8,421행.
- A(MDD ≤20%) = 8,131. B(수익 ≥60%) = 0. A와 mdd≤0.20, B와 ret≥0.60의 불일치 0건. 최악 규칙 기준 최대 수익 42.5% (<60%).
- 종목별 (비교 대상 / A / A 중 분봉도 ≤20% / B): 042700 1322/1322/1318/0, 010120 1158/1122/1093/0, 108490 1436/1436/1436/0, 103140 504/290/248/0, 028050 587/587/587/0, 475050 726/714/708/0, 000660 696/686/681/0, 039030 1062/1062/1050/0, 010130 930/912/900/0 — REPORT §4와 전부 일치.
- 고갈·비교불가 (grid.csv에서 설정 단위 재계산): 042700 214/0, 010120 378/0, 108490 100/0, 103140 1032/0, 028050 949/0, 475050 810/0, 000660 424/416, 039030 474/0, 010130 121/485 — REPORT §4와 전부 일치. (000660은 고갈·비교불가 겹침 96건, 010130은 27건 — 비교 대상 수는 고갈 먼저 제외한 뒤 계산과 일치.)
- 통과 설정 평균 투입비중 중앙값 12.2% (REPORT 결론 3과 일치).
- 설계안 표본 대조 (design.csv): 042700 무제한 수익 7.2~8.4 / MDD 10.9~11.8, 010120 무제한 유효 0·고갈 9, 103140 10일 -16.4~-14.2 / 21.8~23.8, 028050 무제한 40.9~47.3 / 11.1~14.0, 475050 무제한 0.9 / 17.8, 000660 무제한 고갈 6·비교불가 3, 010130 무제한 유효 6·비교불가 3·수익 -4.9~-4.6 / MDD 16.0~17.6, 039030 무제한 13.0~15.4 / 14.3~15.6 — REPORT §3과 전부 일치. design neg_cash 합 0, core_deficit 합 0.
- 유동성 진단 (design.csv 재계산): 475050 80.2/40.6, 92.1/61.9, 98.5/80.2 / 풍산 43.9/2.7, 77.3/12.8, 94.1/45.4 / 한미 0.4/0.0, 3.4/0.3, 21.2/0.4 — REPORT §9와 전부 일치.
- 동시호가 예외 (auction_map.csv 34행): 15:32 예외 30건 + 2025-11-13 16:32 3건 + 229200 2026-11-18 15:35 대체 1건 ('substitute_unverified' 표기).
- data_quality.csv: 달력 261일, LS 258 거래일 + 정지 3일, 주식 시간외 50일(2026-09-14~11-26), ETF 평가 불가 — 지시문 전제와 일치.

## 6. 주의사항 (PASS 유지, 다음 단계에서 결정할 것)
1. liquidity_by_seed.csv 생성 스크립트가 ZIP에 없음. 내용은 design.csv에서 전부 재계산해 확인했으니 숫자 문제는 아니고, 생성 경로 미기록이다.
2. 3.12 환경이 Claude 표기(numpy 2.5.5 / pandas 3.0.5)와 다름 (이 환경은 numpy 1.26.4 / pandas 2.1.4). 시험·회귀·원장은 통과했으나, Claude의 3.12 환경 자체는 재현하지 못했다. 3.10 환경은 버전까지 동일하고, 3.10 전체 재실행 15/15 동일로 교차 버전 확인은 됐다.
3. 지시문과 다른 점 (REPORT에 이미 기록, 승인 대기 — Muse에게 묻는 질문 1~9): 15:30 봉 없는 평일 30건을 15:32 예외 매핑으로 처리, 229200 2026-11-18 15:35 대체(미확인), 132030·안전자산·가상화폐·미국주식 설계 문서 미작성, 캡 차단을 고갈로 세는 v2 정의 유지 시 캡 방어 효과 평가 불가, '최대 MDD 제외 / X2' 뜻 미확정, 시간외 시작 16:00 vs 16:30.
4. 미실행 (사용자 지시 2026-11-30 16:28, 조건으로만 기록): 010130 가격 연결 검증, LS 04-13 동시호가 민감도. 고려아연 '검증 조건부 확정' 유지.
5. Claude 자체 검증 기록: 첫 본 실행이 10분 제한 초과(rc=124)로 중단됐고, 같은 코드로 백그라운드 재실행한 것이 본 실행이다. CRITERIA·명세·엔진 규칙은 잠금 뒤 변경 없음(§2 해시 OK로 확인).
6. 이 검증은 Muse 독립 검증이다. 공동 검증 규칙(§201)에 따라 세라핀 검증도 받아야 한다. 세라핀은 v4 검증기 대조 진행 중이며, stock6_v1 검토는 아직 요청하지 않았다.
