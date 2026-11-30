# 규칙 대조표 — 기존 엔진(now4happy/hybrid-backtest a906750 draft/) vs 원작 v30.0
판정만 적음. 고칠지는 정하지 않음.
| 항목 | 원작 v30 | 기존 엔진 | 위치(draft/) | 판정 |
|---|---|---|---|---|
| 자금 구조 | 60/30/10 바벨 | share_amount 2천만×3몫, F 개념 | hbt_engine.py Params 45-47 | 불일치 |
| 1회분 | 코어 19%(시드 11.4%) | portion_pct 10% (몫 기준) | Params 48 | 불일치 |
| 수량 캡 | min(ref, exec 수량) | int(amount//px) | buy() 344~ | 불일치 |
| 현금 부족 | B_req 미달 스킵 | no_cash + protect_ratio 0.2 | Params 61, buy() | 불일치 |
| 매수 시간 | T-1h 하루 1회 | 장중 + gate_min 10 | Params 65, evaluate() | 불일치 |
| 단차 | −1..−6, −8 (7층) | −1×4, −2×4, −3.5×2, −5.5 | Params 49-50 | 불일치 |
| 데드존 | ±1% | 별도 항목 없음(눌림 조건만) | evaluate() | 미확인 |
| buy_ref | min(L1, 직전 부분매도가) | min(마지막 매수가 anchor, 최저 F 평단) | buy_ref() 229 | 불일치 |
| HA 필터 | 완결 1분봉 | first_buy_filter(첫 매수 필터) | Params 64 | 불일치/세부 미확인 |
| 진공탈출 | COND_SMA120 | 없음 | - | 불일치 |
| 7층 병합 | LIFO, L2+L7 | 층 태그 방식, F 단위 | hbt_rules.py tag_on_buy | 불일치 |
| 정규장 매도 | T-1h L1+1%, HA 유예 | 트레일 점화 +1% + 래칫, 2층·3층↑ 졸업 | sniper_sell_signals() 406 | 불일치(v29 래칫 수치와는 같음) |
| 시간외 | 층별 +4% | 당일 지정가만(resting) | evaluate() | 불일치 |
| 탑·F | 없음 | F 완성·탑매도 10%/50% | Params 57-58 | 불일치(원작에 없음) |
| 모드 | 단리 금고/복리 | 없음 | - | 불일치 |
| 비용 | 편도 0.07% | 0.015% + 거래세 | Params 69-70 | 불일치 |
