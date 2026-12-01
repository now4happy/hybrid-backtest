# VERIFY-muse v2 — 475050 메리츠 실전 봇 v1 deposit-fix (Muse 검증)

방: 하이브리드 백테스트. 제출: 475050-meritz-hybrid_v1_deposit-fix.zip (27,862 bytes).
이전 ZIP(6fed9881…)은 이 ZIP으로 교체됨 (클로드 명시).

## 확인한 것
- ZIP sha256: f15a779a59a819b608b4309de0ffba193346960cba2b1de0158db07f7ac13d90. 제출값과 일치한다.
- 테스트: Python 3.10.20 (서버 파이썬)에서 35/35 통과. 클로드 주장(Python 3.13.18, 35/35)과 일치한다. 기존 32 + 신규 test_12·12b·12c.
- v30 대조: 합성 시계열 400개, 매수 3,536, 매도묶음 2,193, 최대층 5. v1과 동일하다.
- 변경 범위: meritz_client.py의 orderable_cash_qty만 바뀜. main.py·engine.py·config.py·README.md는 v1과 동일하다 (diff 확인).
- estimate 호출: 테스트가 estimate 호출 횟수 0임을 확인한다 (test_12c). 실전 코드에서 estimate를 부르지 않는다.

## 수정 내용 (코드 대조)
- orderable_cash_qty = floor(GET /accounts/v1/me/deposit 의 oder_able_cash_amt / 현재가). estimate는 호출하지 않는다.
- 실패 처리: 조회 오류, 필드 없음·빈값·숫자 아님·nan·inf → MeritzError, 주문 POST 없음. 0·음수는 0주 → cash_short.
- nan/inf 처리: float("nan")은 예외를 안 내지만 int(nan)은 ValueError, int(inf)는 OverflowError를 내서 except에 걸린다. 코드가 이를 잡는다.
- docstring에 "수수료·시장가 증거금은 반영 안 함"을 명시했다. Q13과 같다.

## U6/Q14 — 실서버 deposit 조회 확인 (Muse 직접, 주문 없음)
- 봇의 meritz_client(v2)를 실서버에서 allow_orders=False(읽기 전용)로 실행했다.
- GET /accounts/v1/me/deposit 성공. oder_able_cash_amt 필드가 있고 숫자다.
- orderable_cash_qty(475050)와 orderable_cash_qty(357870)가 정상 수량을 돌려준다. 테스트에 필요한 수량(7주·2주)보다 훨씬 많다. 현금 부족으로 안 막힌다.
- 주문은 내지 않았다 (allow_orders=False, POST 차단).
- U6 해결됐다. Q14 답은 "확인됐다"다.

## 세라핀 재제출 조건 대조
1. estimate 실패 시 검증된 예수금 필드로만 대체, 필드 이상 시 주문 차단 — 충족. deposit 필드만 쓰고, 이상 시 MeritzError로 주문을 안 낸다. 실서버에서 필드가 있음을 확인했다.
2. 수수료·가격 변동 여유를 고려해 수량 계산, 주문 직전 다시 확인 — 부분 충족. 수량은 floor(예수금/현재가)이고 수수료·증거금은 빼지 않는다 (Q13, 지시한 식 그대로). 주문 직전(order() 안)에 다시 확인하는 것은 충족한다. 가격이 오르면 주문이 거절될 수 있고, 거절되면 봇이 중단한다 (과다 지출이 아니라 거절+중단).
3. SGOV 사용액·미체결 주문 경쟁 모의 주입 — 해당 없음. SGOV 자동환전은 테스트 기간 일시중지됐다 (풀이님 결정). 경쟁이 없어졌다.
4. 현금 부족·가격 급변 시 주문 거절과 중단 기록 — 충족. cash_short는 order_skip으로 기록하고, 거절 시 중단한다. 기존 테스트가 이를 확인한다.
5. 새 ZIP 해시와 테스트 결과 다시 대조 — 충족. 해시 일치, 35/35 통과.

## 남은 주의사항
- Q13: 시장가 증거금이 현재가보다 크게 잡히면 주문이 거절될 수 있다. 거절되면 봇이 중단한다. 과다 지출은 안 된다.
- U1~U3 (분봉 확정·잔고 반영 지연·체결 평균가)는 실전 당일에 확인해야 한다. 1일 테스트에서 신호·잔고·체결을 앱과 대조한다.
- 475050 현재가 8,080원 (12월 1일 오후). 1층은 7주 (57,000/8,080=7.05 → 7주).

## 판정
- deposit-fix는 estimate 차단을 해결했다. 테스트 35/35, 실서버 deposit 조회 확인, estimate 미호출 확인.
- 실주문 테스트를 진행할 수 있다. 단, U1~U3은 당일 운영 대조가 필요하다.
- 세라핀 검토(합본)와 함께 본다.
