방: 하이브리드 백테스트

# VERIFY — 475050 실전 봇 v1 (MERITZ_HYBRID v1.0.0, 업데이터 버전 vNEXT)

## 기준
- now4happy/4bot main@176e3d09 · v30.py sha256 9aad3e82…9320 (지시문과 일치)
- openapi.json sha256 0a55729d…4ceef (지시문과 일치). 사용 경로: orders/buy·sell·history, market/v1/prices·candles/minutes, accounts/v1/me/holdings·deposit (estimate·취소·정정 미사용)

## 수정 2026-12-01: estimate 고장 → 예수금 대체
- 고장 (Muse 실서버 확인 전달분, Claude 는 로그를 보지 못함): GET /trading/v1/orders/estimate 가 이 계좌에서 IGW50006 (475050 시장가·475050 지정가·357870 시장가 3번). 미수발생주문가능금액 필드의 소수점 형식 오류이며 권한 거절 아님
- 영향: DRY_RUN=0 은 매수 전 orderable_cash_qty 가 MeritzError → 첫 매수(안전자산 2주)부터 주문 안 나감. 모의 클라이언트 테스트는 못 잡음
- 대체: meritz_client.orderable_cash_qty = floor(GET /accounts/v1/me/deposit 의 oder_able_cash_amt / 현재가). estimate 는 호출하지 않음 (필드명·성공코드 5766 은 openapi.json 에서 확인)
- 실패 처리: 조회 오류, 필드 없음·빈값·숫자 아님·nan·inf → MeritzError, 주문 POST 없음. 조회 연속 실패 10번이면 기존 규칙대로 중단. 0·음수는 0주 → cash_short (안전자산은 기존대로 재시도 없음, Q8)
- main.py·engine.py·config.py 변경 없음. 코드 버전 v1.0.0 유지

## 검증 (실행)
- Python 3.13.18, `cd meritz_hybrid_bot && python3 -m unittest -v` (표준 라이브러리, 네트워크 연결 차단 상태)
- v30 대조: `V30_DIR=<hybrid-backtest>/claude-475050-1/475050-backtest_v1/src python3 -m unittest -v` (numpy·pandas 필요) → 35/35 통과 (기존 32 + test_12·12b·12c)
- 지시문 8장 1~11 항목 포함 (test_01 ~ test_11b)
- 수정 전 원본: 기존 32/32 통과 재현. 수정 후에도 기존 32개 테스트 코드는 변경 없음(추가만)
- 새 테스트를 수정 전 코드에 돌림(V30_DIR 없이): test_12·12c 실패, 12b 는 통과(옛 코드도 실패 시 주문은 안 냄)
- test_12c 는 실제 클라이언트의 조회 경로 + 가짜 통신. market_order·wait_fill 은 대체함

## 모의 모드 검증 방법
- 통신 없음: 위 테스트 (test_10, test_10c, test_full_day_loop)
- 서버 모의(2026-12-02 당일만 동작): `DRY_RUN=1 python3 main.py` — 실제 조회·토큰·텔레그램 사용, 주문 POST 는 클라이언트에서도 차단. 장부·로그는 dry 파일로 분리

## 검증 (미실행)
- 실제 메리츠 API 호출·실주문, 서버 설치·실행, 실제 텔레그램 전송, 별도 검토자 검토
- 475050 실데이터 재생 대조 (대조는 합성 시계열만)

## 미확인 (서버 모의에서 확인 필요)
- U1 분봉 cntg_hour 가 봉 시작/끝 중 무엇인지, 전일 봉 포함 여부, 직전 분 봉의 확정 지연
- U2 holdings rmnd_qty 가 당일 체결을 바로 반영하는지. 반영이 늦으면 첫 매도에서 '잔고 불일치'로 중단됨
- U3 history 의 cntg_unpr 가 여러 번 체결 때 평균가인지, 체결 반영 지연
- U4 국내주식 매수·매도 실전 확인은 사용자 전달 사항이며 Claude 는 로그를 보지 못함
- U6 deposit 조회가 이 계좌에서 성공하는지, oder_able_cash_amt 실제 값·형식 (실서버 확인 전달받지 않음). DRY_RUN=1 은 이 조회를 부르지 않아 서버 모의로도 확인 안 됨 → 실전 전 조회만 따로 확인 필요
- U5 서버 auto_fx 설정, meritz_dca 서비스 User, 계좌 원화 잔액
- 별도 CLAUDE_EFFICIENCY 페이지는 검색에서 찾지 못함 (AI 작업 보드 공통 규칙, 4bot CLAUDE.md 는 읽음)

## Muse에게 묻는 질문 (괄호 = 현재 적용한 보수 해석)
- Q1 '코어 매수 ≤ 300,000'이 하루 누적인지 보유 원가인지 (누적. 매도해도 한도가 안 돌아와 하루 코어 매수는 최대 5번 수준)
- Q2 지시문 '직전 매수 후 10분'과 intraday.py gate10(10분 구간당 판정 1번)이 다름 (둘 다 적용 → 백테스트보다 덜 살 수 있음)
- Q3 v30 은 매도선에 수수료가 없고 L1 +1% 가 발동 조건, HA 강세 중에는 대기 (발동·HA 유지, 원가는 지시문대로 수수료 포함)
- Q4 백테스트 판정은 15:19 까지 (15:20 부터 새 주문 없음. 동시호가 주문 안 냄)
- Q5 지시문 'L1을 L2에 합침'과 v30 코드(새 매수 뒤 구 L2+구 L7 병합)가 다름 (코드 유지, 5층 상한이라 미도달)
- Q6 진공: 하루 새 장부라 무거래일 0. SMA120·전일 T-1h 는 실전에 공급하지 않음. 여러 날로 늘리면 구현 필요
- Q7 HA 시작값: 백테스트는 전일에서 이어짐, 실전은 당일 첫 봉부터 (초반 판정이 다를 수 있음)
- Q8 안전자산은 1번만 시도. 늦게 시작하면 그 시각에 삼. 건너뛰면 재시도 없이 코어 매매는 계속 — 맞는지
- Q9 판 69 방식은 토큰 캐시를 지우지만 지시문은 삭제 금지 (삭제 없이, 120초 지난 경우만 새로 발급해 같은 파일을 원자적 교체. 임시파일 meritz_token.json.hybrid.tmp)
- Q10 체결 확인 30초(미확인 값), 자동 취소 없음. 시장가가 거절되면 지정가로 바꾸지 않고 중단 — 지시문의 지정가 대체는 가격·미체결 처리 규칙이 없어 구현하지 않음
- Q11 ⚠️ SGOV 자동환전이 같은 계좌 원화를 평일 09:00~15:30 에 씀. 설정은 안 건드림. 시작 전 원화 여유 확인 필요 (README)
- Q12 지시문 페이지에 별도 [AI] 제목 블록이 없어 11장 아래에 제출함
- Q13 지시한 식은 수수료·시장가 증거금을 빼지 않음. 시장가 증거금이 현재가보다 크게 잡히면 계산상 가능해도 주문이 거절될 수 있음(이 계좌의 증거금 방식 미확인). 거절이면 기존대로 매매 중단 (지시한 식 그대로 적용)
- Q14 실전 시작 전에 deposit 조회 1회(GET, 주문 없음)를 Muse 가 실서버에서 확인할 수 있는지 (U6)

## 파일 sha256
2ffd1aa79c8433c154f5ef70e73b0ded504d9bf51b8b096e12b0673ff99cf4b6  REPORT.md
c88d590d0c61ab46e9b6245f031fca4a15de7be169d63aab8a7ee8df14750cc1  meritz_hybrid_bot/README.md
c612b30d88f5dec10b752cdb6a040c3629d4b887f3cd3fd208f9e21015d72587  meritz_hybrid_bot/config.py
16d47f03204f29c2b8aaa648f85b0646218aa5c1702a88ad1b9de0560dcc3647  meritz_hybrid_bot/engine.py
35cf21f35cba4939e06f45c40097331dd820f0622e0b322ae5e345f79f318716  meritz_hybrid_bot/main.py
be62a09f57b101383d4e9a8ac4b63f5e0f6be994d0781763cd54a0babe88cd2e  meritz_hybrid_bot/meritz_client.py
1a888767a27b31d9cce14b6aa61c2894c18ecb39cbb4cbfa013b4c3907b4b11e  meritz_hybrid_bot/meritz_hybrid_bot.service
dfcfe748d8630fd9cec8277e711611d9a3f9cf8bcbcaefc4b1f17893bbe3c866  meritz_hybrid_bot/requirements.txt
aff945784609a27897de65d532bccb7dd9e45eb667f64df06776a7087342c71d  meritz_hybrid_bot/test_bot.py
9d86ce2b99c56d6d673a91e05d82cfc134d9774beadac0e85dee5032a1b32635  meritz_hybrid_bot/test_parity_v30.py
