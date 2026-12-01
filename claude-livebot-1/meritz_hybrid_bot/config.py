# FILE: meritz_hybrid_bot/config.py   (MERITZ_HYBRID v1.0.0)
"""숫자는 전부 여기. '지시문' = 2026-12-01 지시문 값, '미확인' = 지시문에 없어 보수적으로 정한 값."""
VERSION = "v1.0.0"

# --- 지시문 2장
TRADE_DATE = "2026-12-02"
CORE_CODE = "475050"
SAFE_CODE = "357870"
SAFE_QTY = 2
SEED = 500_000
CORE_RATIO, SAFE_RATIO, RESERVE_RATIO = 0.60, 0.30, 0.10
CORE_PCT = 19.0                 # 1층 = SEED * 0.6 * 0.19 = 57,000
MAX_CORE_LAYERS = 5
CORE_SPEND_CAP = 300_000        # 하루 누적 매수액 (매도해도 되돌리지 않음, VERIFY Q1)
SAFE_BUDGET = 150_000
TOTAL_SPEND_CAP = 500_000
FEE = 0.0007
SELL_PROFIT = 0.01              # 층 원가(매수가 + 수수료) 대비
GATE_SEC = 600                  # 직전 매수 후 최소 간격
BUCKET_MIN = 10                 # intraday.py gate10 구간

# --- v30.py
LADDER = (1, 2, 3, 4, 5, 6, 8)
DEADZONE = 0.99
VAC_IDLE_DAYS = 5
VAC_DROP = 0.01

# --- 시각 (KST)
OPEN_HHMM = 900
ORDER_CUTOFF_HHMM = 1520        # 이 시각부터 새 주문 없음 (백테스트 판정 끝 15:19, VERIFY Q4)
CLOSE_HHMM = 1530

# --- 미확인 (지시문에 없음)
SLIP_CHECK = 1.003              # 상한 검사용 예상 체결가 (v30 의 1.003)
FILL_TIMEOUT_SEC = 30           # 체결 확인 대기. 넘으면 매매 중단
FILL_POLL_SEC = 2
LOOP_SEC = 5
MAX_BAR_AGE_MIN = 2             # 이보다 오래된 봉으로는 판정하지 않음
MAX_CONSEC_ERRORS = 10          # 조회 연속 실패 상한

# --- 경로 (기존 6번 봇 설정은 읽기만 함)
DCA_SETTINGS = "/etc/meritz-accum/settings.json"
DEFAULT_STATE_DIR = "/var/lib/meritz-dca"
TOKEN_CACHE_NAME = "meritz_token.json"
TELEGRAM_ENV = "/home/gieokkim/toss_sniper/.env"
