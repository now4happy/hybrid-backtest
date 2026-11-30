방: 하이브리드 백테스트

# VERIFY — stock6_v1

## 0. 요약
시험 3.10·3.12 모두 통과 / 회귀 720/720 일치 / 원장 대조 FAIL 0 / 전체 재실행 CSV 15/15 동일.
이 검증은 Claude 자체 검증이다. 별도 에이전트·Muse 의 독립 검증은 미실행.

## 1. 입력
- 저장소 now4happy/hybrid-backtest, main, 6d1495b201bd10e9917fcfef154696cfb982fb5c (로컬 clone 읽기 전용. 수정·커밋·푸시 없음. 시험 중 clone 안에 생긴 __pycache__ 는 삭제, 이후 git status 변경 0)
- v30.py 와 docs/base 3개 = restart_v4 원본과 sha256 앞 16자리 일치
- 데이터 11개 sha256: out/data_sha256.csv (ZIP 에 분봉 원본은 넣지 않음)

## 2. CRITERIA_LOCK (실데이터 전략 실행 전, locked 2026-11-30T08:36:06Z)
```
eb9635b9ed13a4c5b783d4e420bf3ea4959787a2a0d334bf929831d8ec768bc0  docs/CRITERIA.md
ea5e6b9c77c7662c1b9cbf2a914e8d215e4a4c54677ed41e7372670079d86bd8  docs/base/KR_SPEC.md
43889f015ac1713c7d2a87cc04e973e46baff3b9c286f89a746af82605d1caf4  docs/base/LIMIT_SPEC.md
9e074e4e861edfe2d6216258d21c51177e191f6e034d110ae21578f015354f4b  docs/base/RULES.md
9aad3e82e279ff51eaeb60fc524af377f11d849c7188392a9ae24bbceaeb9320  src/v30.py
```
종료 후 재확인:
```
docs/CRITERIA.md: OK
docs/base/KR_SPEC.md: OK
docs/base/LIMIT_SPEC.md: OK
docs/base/RULES.md: OK
src/v30.py: OK
```
- 고정 전에 전 기간 가격 기술통계·동시호가 위치·ETF 계수를 봤다(CRITERIA 머리말).
- 첫 본 실행은 10분 제한 시간 초과(rc=124)로 중단. 그때 남은 것은 설계 파라미터 등 실행 전 산출 CSV 였고 성과 결과는 보지 않았다. 같은 코드로 백그라운드 재실행한 것이 본 실행이다. 잠금 뒤 CRITERIA·명세·엔진 규칙 변경 없음.
- 분석·보고 스크립트(analyze1·2, make_report, verify_v50)는 잠금 대상이 아니며 실행 뒤에 썼다.

## 3. 합성시험
| 환경 | 파일 | PASS 줄 | 마지막 줄 |
|---|---|---|---|
| Python 3.10.20 / numpy 2.2.6 / pandas 2.3.3 | test_v30 | 39 | ALL PASS |
| Python 3.10.20 / numpy 2.2.6 / pandas 2.3.3 | test_v31 | 25 | ALL PASS |
| Python 3.10.20 / numpy 2.2.6 / pandas 2.3.3 | test_v40 | 22 | ALL PASS |
| Python 3.10.20 / numpy 2.2.6 / pandas 2.3.3 | test_v50 | 22 | ALL PASS |
| Python 3.12.3 / numpy 2.5.5 / pandas 3.0.5 | test_v30 | 39 | ALL PASS |
| Python 3.12.3 / numpy 2.5.5 / pandas 3.0.5 | test_v31 | 25 | ALL PASS |
| Python 3.12.3 / numpy 2.5.5 / pandas 3.0.5 | test_v40 | 22 | ALL PASS |
| Python 3.12.3 / numpy 2.5.5 / pandas 3.0.5 | test_v50 | 22 | ALL PASS |
- test_v50 22건: 보유기간 만기·병합층 날짜·정지일·배당 권리·유동성 계수·코어 비율·탑 T1~T4·1주 미달. 엔진 작성 뒤 병합층 날짜 코드를 단순화하고 다시 통과시켰으며, 이는 본 실행 전이다.
- v50 의 호가·지정가 함수는 v30 것을 그대로 불러 씀(v31·v40 시험이 해당).
- 기존 draft/ 시험은 이번에 미실행(draft 코드 사용·수정 없음).

## 4. 회귀 (확장 기능 끔)
v4 대상 3종목 360설정 × 2식. 체결 로그·지정가 사건·일별 평가·최종액·종가/분봉 MDD 대조. v30.prepare 데이터 사용(새 데이터 처리 prepare 는 이 회귀 범위 밖). 실행: Python 3.12.3
```
regression v50(ext off)=v30 : 720 runs, mismatch 0
v30 rerun = restart_v4 results.csv (final, mdd_close, buys): 720 rows, mismatch 0
```

## 5. 원장 대조 (src/verify_v50.py)
v50·v30 을 import 하지 않고 원본 분봉 CSV + 거래 로그로 현금·수량·배당 미수금·일별 평가액을 다시 계산. 실행: Python 3.12.3
항목: 일별 평가액(0.01원), 체결가가 그날 저가~고가 안, 매도세율, 장후·시초 스윕 +4% 이상, t1h 지정가 매도가 원가 이상, 탑 매도 +10% 이상, 만기 매도의 나이, ETF 장후 체결 없음, 음수 현금·수량 없음, LS 정지일 체결 없음, 요약 MDD=곡선, 설계안=격자=민감도 base.
```
{'sniper': 324, 'tower': 486, 'design.csv mdd': 324, 'tower.csv mdd': 486, 'design=grid=sens.base rows': 324}
FAIL 0
```
대조 범위 밖: 격자 41,472회 중 설계안과 겹치는 324회 외의 원장, 민감도 변형의 원장(로그 미저장), 분봉 MDD 값, 매수 신호·HA·진공 판정의 독립 재구현, 만기 매도의 층별 정확한 대응(병합층은 '충분히 오래된 매수가 있었는지'만 확인). 동시호가 예외는 auction_map.csv 를 입력으로 씀.

## 6. 재실행
본 실행 Python 3.13.18 → 전체를 Python 3.12.3 으로 다시 실행.
```
rerun(py3.12) vs primary(py3.13): 15/15 SAME
calendar 261 simultaneous 258
done 41472 324 486 3384
rc=0
```
본 실행 시각: run_start 2026-11-30T08:48:27Z / run_end 2026-11-30T08:58:13Z
(전체 백테스트의 3.10 재실행은 미실행. 3.10 은 시험만.)

## 7. 실행 명령 (ZIP 루트에서)
```
cd src && python3 test_v30.py && python3 test_v31.py && python3 test_v40.py && python3 test_v50.py
python3 src/run_v50.py <data> out
python3 src/verify_v50.py <data> out
python3 src/regress.py <data> <repo>/restart_v4/out
python3 src/analyze1.py out && python3 src/analyze2.py out
python3 src/make_report.py out REPORT.md
```

## 8. 산출물 sha256
```
4bbe6508c54d7f628da6d7bec4822f559d5280df2af335297dbedc025b0fd924  REPORT.md
1ff8f68c2300bb93f4cb7c7c20f65b53cd8af08d07e19088297b6556325b92c8  out/auction_map.csv
23f5e8eb60abc1efe90cd11a5e6ff8f1d5417d01930b9f5acd38d3c6861fc98a  out/buyhold.csv
bf2b55bd8276445a8fb2e9a7decc90454618936f2c6b7addf0ef95a3157dbf80  out/combined.csv
67e2d9ba05778d3eb5c5b4f38461af5fcabc18f3cf164f640505472ee1618d64  out/data_quality.csv
bedc4f94d9d52bc2ed515bb8057a6bff3c0db68c3b62e18b346a0b91b2f544a4  out/data_sha256.csv
87d3ec3178f932566ce117c26dfafdd5079f09e6d827599a46c221aab3a03a7a  out/design.csv
cf747a30753753f79e4b6b332d060cdef7af81a018c0da8ba536d57aaa80fac7  out/design_params.csv
bd62bcbe881710396f5d0f1f52b7d60da994943ec397ddbe2b6030e2b5349e59  out/dividends.csv
5b7b5cba2faeb5ed40ccc4394b57d520b4d6baee543ae220df813e5ca83c444c  out/equity.csv
ecef79053981a004a6f7b74390ed99d69ce8782cdee02f6b6ef0719e9051f368  out/grid.csv
dfc72700d1eeab1a974fa13d59fa1d20e38d18ecacf65e8267705fd9e6a7fedf  out/grid_selection.csv
7e743c634fa76e19ddf3c24c8e50fb6db2cac9f3fa40436331b548abe894bd2f  out/grid_top10_min_mdd.csv
ef125f4a1754a2cf65d58fecd3f1b9ea351e2a68ee4f05e2a93079c4cbd690c2  out/liquidity.csv
1552a2eef3e8aea6eacbb05d9d1640fca7dc0425f9f9f806d4ce0b3b143cd998  out/liquidity_by_seed.csv
2de6aab8fbe06c97e5bac4aa2ac36da95317fac5fe4d0fd44089b90f88559219  out/sensitivity.csv
1a461c3f9f73bef66072e2585d252cda6829672543c028054ce136c6cc389b51  out/sensitivity_summary.csv
2e0d710c2b9e9f454e83275b8d14c4b748340a58ea9a555a2e7b74221c4ddd5f  out/tower.csv
a633f3e9bbe2a3fd1104e875af2c304f6697ab5270306a4bb7ac70b16dc68270  out/tower_equity.csv
59a36d5ad9e0c2e61530cd1fc8cea0def5e26a4d33ac7d0f93aa56064e0edd0d  out/tower_trades.csv
7085e3a93314febbf504411e91001f638f79cdd6f16126e787f0d9dc2b46ba47  out/trades.csv
2f9839cbeb7af637ee868edbc108c8b830c0c260c73b736f88e5b295f282ba36  src/analyze1.py
eed9d598da28566b712eef9d761428777a8f232ea2c1cedb2afe9539e7a7cba1  src/analyze2.py
542b1b4b275b68c8cf746e227322d7b3d8570bb15b1966acf7560a5693e107e4  src/make_report.py
8c5428c824e64542492cf3cba11c58333e2508e3edd594991f0becd336986b94  src/regress.py
e6dc0b880ce03ea07e23ad4274f2654fd9e403656b1144755f128e91cb3259d3  src/run_v50.py
9c5c3a2e470279ba0c84f7f3019230c7399be372fec946ebabe4a93f05e8997d  src/test_v50.py
9aad3e82e279ff51eaeb60fc524af377f11d849c7188392a9ae24bbceaeb9320  src/v30.py
efd04a0b1f3e6524223b618721461ba7ddba894935ec39bed9fa5c89684001dc  src/v50.py
6e28c43b7756d1d53375e5d70ef2b352e71176b8ce1efb6bb4e3294aad73098c  src/verify_v50.py
9bc8b51801fb1895b8582efe26b5de24c816ce47f8b2426a0d1e9a619797709b  src/test_v30.py
562e024ff87083306454ab2ad720037eeef94326c8f0251d50b7c27af5658f53  src/test_v31.py
d785c541b17e7f7bceb348258a584205e257cf695d0ecc188f55f3386ac91a3c  src/test_v40.py
```
