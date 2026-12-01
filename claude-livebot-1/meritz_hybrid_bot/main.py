# FILE: meritz_hybrid_bot/main.py   (MERITZ_HYBRID v1.0.0)
"""475050 하루짜리 실전 봇. 기본은 DRY_RUN=1. DRY_RUN=0 일 때만 실제 주문."""
import fcntl
import json
import os
import signal
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

import config as C
from engine import HA, Engine
from meritz_client import MeritzClient, MeritzError, key_fingerprint, num

KST = ZoneInfo("Asia/Seoul")
HERE = os.path.dirname(os.path.abspath(__file__))


class Halt(Exception):
    """상태를 확신할 수 없음 → 더 주문하지 않고 끝냄"""


def read_env(path):
    out = {}
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    out[k.strip().removeprefix("export ").strip()] = v.strip().strip('"').strip("'")
    except OSError:
        pass
    return out


def telegram_sender(path):
    env = read_env(path)
    token, chat = env.get("TELEGRAM_BOT_TOKEN", ""), env.get("TELEGRAM_CHAT_ID", "")
    if not (token and chat):
        return None

    def send(text):
        data = urllib.parse.urlencode({"chat_id": chat, "text": text}).encode()
        urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data=data, timeout=5).close()
    return send


class Bot:
    def __init__(self, client, work_dir, dry, notify=None, now=None, sleep=time.sleep):
        self.client, self.dir, self.dry, self.notify_fn, self.sleep = client, work_dir, dry, notify, sleep
        self.now = now or (lambda: datetime.now(KST))
        os.makedirs(work_dir, exist_ok=True)
        tag = "dry" if dry else "live"
        day = C.TRADE_DATE
        self.state_path = os.path.join(work_dir, f"state_{tag}_{day}.json")
        self.log_path = os.path.join(work_dir, f"events_{tag}_{day}.log")
        self.summary_path = os.path.join(work_dir, f"summary_{tag}_{day}.json")
        self.stop_path = os.path.join(work_dir, "STOP")
        self.had_state = os.path.exists(self.state_path)
        s = {}
        if self.had_state:
            with open(self.state_path, encoding="utf-8") as f:
                s = json.load(f)                    # 깨진 장부면 예외로 시작 실패 (새로 만들지 않음)
        self.engine = Engine(state=s.get("engine"))
        self.core_spent = s.get("core_spent", 0.0)
        self.safe_spent = s.get("safe_spent", 0.0)
        self.safe_attempted = s.get("safe_attempted", False)
        self.safe_held = s.get("safe_held", 0)
        self.last_buy_ts = s.get("last_buy_ts")
        self.pending = s.get("pending")
        self.halted = s.get("halted")
        self.trades = s.get("trades", [])
        self.ha, self.seen_hm, self.last_flags = HA(), 0, None
        self.errors = 0

    # ---------------- 기록
    def log(self, event, **kw):
        line = json.dumps(dict(t=self.now().strftime("%Y-%m-%d %H:%M:%S KST"), ev=event, dry=self.dry, **kw), ensure_ascii=False)
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        print(line, flush=True)

    def notify(self, text):
        if not self.notify_fn:
            return
        try:
            self.notify_fn(("[모의] " if self.dry else "") + "475050봇 " + text)
        except Exception as e:                       # 알림 실패는 매매에 영향 없음. URL(토큰)은 기록 안 함
            self.log("telegram_fail", error=type(e).__name__)

    def save(self):
        d = dict(engine=self.engine.dump(), core_spent=self.core_spent, safe_spent=self.safe_spent,
                 safe_attempted=self.safe_attempted, safe_held=self.safe_held, last_buy_ts=self.last_buy_ts,
                 pending=self.pending, halted=self.halted, trades=self.trades)
        tmp = self.state_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.state_path)

    # ---------------- 가드
    def hhmm(self):
        n = self.now()
        return n.hour * 100 + n.minute

    def order_block(self):
        n = self.now()
        if n.strftime("%Y-%m-%d") != C.TRADE_DATE:
            return "date_guard"
        if not C.OPEN_HHMM <= self.hhmm() < C.ORDER_CUTOFF_HHMM:
            return "time_guard"
        if os.path.exists(self.stop_path):
            return "stop_file"
        if self.halted or self.pending:
            return "halted"
        return None

    def cap_block(self, code, qty, price):
        cost = qty * price * C.SLIP_CHECK * (1 + C.FEE)
        if self.core_spent + self.safe_spent + cost > C.TOTAL_SPEND_CAP:
            return "total_cap"
        if code == C.CORE_CODE:
            if len(self.engine.stack) >= C.MAX_CORE_LAYERS:
                return "layer_cap"
            if self.core_spent + cost > C.CORE_SPEND_CAP:
                return "core_spend_cap"
            if cost > self.engine.core:
                return "core_cash"
        elif qty != C.SAFE_QTY or qty * price * (1 + C.FEE) > C.SAFE_BUDGET:
            return "safe_budget"
        return None

    # ---------------- 주문
    def order(self, side, code, qty, price, kind):
        """-> (체결수량, 체결단가) | None(보내지 않음). 불확실하면 Halt"""
        why = self.order_block()
        if not why and side == "BUY":
            why = self.cap_block(code, qty, price)
            if not why and code == C.CORE_CODE and self.last_buy_ts is not None \
                    and self.now().timestamp() - self.last_buy_ts < C.GATE_SEC:
                why = "gate_10min"
        if not why and not self.dry:                 # 조회 실패는 주문 전이라 MeritzError 그대로 올림
            if side == "BUY" and self.client.orderable_cash_qty(code) < qty:
                why = "cash_short"
            if side == "SELL" and self.client.holding_qty(code) != self.engine.shares:
                raise Halt("매도 전 잔고와 장부 불일치")
            if not why:
                why = self.order_block()             # 조회하는 동안 시각·STOP 이 바뀔 수 있음
        if why:
            self.log("order_skip", side=side, code=code, qty=qty, reason=why, kind=kind)
            return None
        if self.dry:
            self.log("dry_order", side=side, code=code, qty=qty, ref_price=price, kind=kind)
            self.notify(f"낼 주문 {side} {code} {qty}주 @약 {price:,.0f}")
            return qty, price
        self.pending = dict(side=side, code=code, qty=qty, no=None)
        if side == "BUY" and code == C.SAFE_CODE:
            self.safe_attempted = True
        self.save()                                  # 보내기 전에 기록 → 중간에 죽어도 다시 안 보냄
        self.log("order_send", side=side, code=code, qty=qty, kind=kind)
        try:
            no = self.client.market_order(side, code, qty)
        except Exception as e:
            raise Halt(f"주문 실패 또는 접수 불명 {side} {code}: {e}")
        self.pending["no"] = no
        self.save()
        self.log("order_accepted", side=side, code=code, qty=qty, order_no=no)
        self.notify(f"주문 접수 {side} {code} {qty}주")
        return self.wait_fill(no, code, qty)

    def wait_fill(self, no, code, qty):
        waited, last = 0, "내역 없음"
        while waited <= C.FILL_TIMEOUT_SEC:
            try:
                for r in self.client.orders(self.now().strftime("%Y%m%d"), code):
                    if int(num(r.get("oder_no"))) == no:
                        got, px = int(num(r.get("total_cntg_qty"))), num(r.get("cntg_unpr"))
                        last = f"체결 {got}/{qty}"
                        if str(r.get("oder_pros_stat_cls_code")) == "3":
                            raise Halt(f"주문 거부 {no}")
                        if got == qty and px > 0:
                            return got, px
            except MeritzError as e:
                last = str(e)
            self.sleep(C.FILL_POLL_SEC)
            waited += C.FILL_POLL_SEC
        raise Halt(f"체결 확인 실패 (주문 {no}, {last}) — 앱에서 확인 필요")

    def filled(self, side, code, qty, price, kind):
        self.pending = None
        self.trades.append(dict(t=self.now().strftime("%H:%M:%S"), side=side, code=code, qty=qty, price=price, kind=kind))
        self.save()
        self.log("fill" if not self.dry else "dry_fill", side=side, code=code, qty=qty, price=price, kind=kind)
        self.notify(f"{'모의 ' if self.dry else ''}체결 {side} {code} {qty}주 @{price:,.0f}")

    # ---------------- 매매
    def preflight(self):
        if self.pending:
            raise Halt(f"확인 안 된 주문이 장부에 있음 {self.pending}")
        if self.dry or self.had_state:
            return
        for code in (C.CORE_CODE, C.SAFE_CODE):
            if self.client.holding_qty(code) != 0:
                raise Halt(f"{code} 기존 보유 있음 (장부 없음)")
            if self.client.orders(self.now().strftime("%Y%m%d"), code):
                raise Halt(f"{code} 오늘 주문 이력 있음 (장부 없음)")
        self.save()

    def buy_safe(self):
        if self.safe_attempted or self.order_block():
            return
        q = self.client.price(C.SAFE_CODE)
        if q["halted"]:
            return
        r = self.order("BUY", C.SAFE_CODE, C.SAFE_QTY, q["price"], "safe")
        self.safe_attempted = True                    # 한 번만 시도 (건너뛰어도 장중에 다시 사지 않음)
        self.save()
        if r:
            self.safe_held, self.safe_spent = r[0], r[0] * r[1] * (1 + C.FEE)
            self.filled("BUY", C.SAFE_CODE, r[0], r[1], "safe")

    def on_bar(self, hm, close, bear, bull):
        mod = hm // 100 * 60 + hm % 100
        # 하루짜리라 idle=0, SMA120·전일 T-1h 없음 → 진공은 실전에서 발동 안 함 (엔진에는 있음)
        it = self.engine.evaluate(mod, close, bear, bull)
        self.log("judge", bar=hm, close=close, ha_bear=bool(bear), ha_bull=bool(bull), layers=len(self.engine.stack),
                 intent=None if it is None else f"{it['side']}:{it['kind']}:{it['qty']}")
        if it:
            r = self.order(it["side"], C.CORE_CODE, it["qty"], close, it["kind"])
            if r:
                qty, px = r
                if it["side"] == "BUY":
                    self.engine.apply_buy(px, qty)
                    self.core_spent += qty * px * (1 + C.FEE)
                    self.last_buy_ts = self.now().timestamp()
                else:
                    self.engine.apply_sell(it["idx"], px)
                self.filled(it["side"], C.CORE_CODE, qty, px, it["kind"])
        self.save()

    def tick(self):
        hm = self.hhmm()
        if self.order_block():
            return
        self.buy_safe()
        bars = self.client.minute_bars(C.CORE_CODE, self.hhmm(), self.seen_hm + 1)
        new = [b for b in bars if b[0] > self.seen_hm]
        if not new:
            return
        flags = [(b, self.ha.add(*b[1:])) for b in new]   # HA 는 모든 봉을 순서대로
        self.seen_hm = new[-1][0]
        bar, (bear, bull) = flags[-1]                     # 판정은 가장 최근 확정봉 하나만
        age = (hm // 100 * 60 + hm % 100) - (bar[0] // 100 * 60 + bar[0] % 100)
        if age > C.MAX_BAR_AGE_MIN:
            self.log("stale_bar", bar=bar[0])
            return
        if self.client.price(C.CORE_CODE)["halted"]:
            self.log("halted_symbol", code=C.CORE_CODE)
            return
        self.on_bar(bar[0], bar[4], bear, bull)

    def summary(self, reason):
        s = dict(reason=reason, dry=self.dry, halted=self.halted, pending=self.pending, trades=self.trades,
                 core_layers=self.engine.stack, core_shares=self.engine.shares, safe_shares=self.safe_held,
                 core_spent=round(self.core_spent), safe_spent=round(self.safe_spent),
                 cash_ledger=round(C.SEED - self.core_spent - self.safe_spent
                                   + sum(t["qty"] * t["price"] * (1 - C.FEE) for t in self.trades if t["side"] == "SELL")))
        with open(self.summary_path, "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=1)
        self.log("summary", reason=reason)
        self.notify(f"종료({reason}) 체결 {len(self.trades)}건 · 475050 {s['core_shares']}주 · 357870 {s['safe_shares']}주 · 장부현금 {s['cash_ledger']:,}원"
                    + (f" · 미확인주문 {self.pending}" if self.pending else ""))

    def run(self):
        if self.now().strftime("%Y-%m-%d") != C.TRADE_DATE:
            self.log("exit", reason="date_guard")
            return 0
        if self.hhmm() >= C.CLOSE_HHMM:
            self.log("exit", reason="time_guard")
            return 0
        try:
            if self.halted:
                raise Halt(self.halted)
            while self.hhmm() < C.OPEN_HHMM:
                if os.path.exists(self.stop_path):
                    self.log("exit", reason="stop_file")
                    return 0
                self.sleep(C.LOOP_SEC)
            try:
                self.preflight()
            except MeritzError as e:                  # 주문 전 조회 실패: 장부에 중단을 남기지 않음 (다시 시작 가능)
                self.log("preflight_api_error", error=str(e))
                self.notify(f"시작 점검 조회 실패, 종료 (다시 시작 필요): {e}")
                return 1
            self.log("start", seed=C.SEED, layers=len(self.engine.stack))
            self.notify(f"시작 시드 {C.SEED:,}원 · 475050 {self.engine.shares}주 · 357870 {self.safe_held}주")
            cutoff_logged = False
            while self.hhmm() < C.CLOSE_HHMM:
                if os.path.exists(self.stop_path):
                    self.summary("stop_file")
                    return 0
                if self.hhmm() >= C.ORDER_CUTOFF_HHMM and not cutoff_logged:
                    self.log("order_cutoff")
                    cutoff_logged = True
                try:
                    self.tick()
                    self.errors = 0
                except MeritzError as e:
                    self.errors += 1
                    self.log("api_error", error=str(e), count=self.errors)
                    if self.errors in (1, 5):
                        self.notify(f"API 오류 {e}")
                    if self.errors >= C.MAX_CONSEC_ERRORS:
                        raise Halt("조회 연속 실패")
                self.sleep(C.LOOP_SEC)
            self.summary("close")
            return 0
        except Exception as e:
            self.halted = str(e) if isinstance(e, Halt) else f"{type(e).__name__}: {e}"
            self.save()
            self.log("halt", error=self.halted)
            self.notify(f"⚠️ 매매 중단: {self.halted}")
            self.summary("halt")
            return 1


def is_dry(env):
    return env.get("DRY_RUN", "1").strip() != "0"     # "0" 일 때만 실전


def build_live_client(dry):
    """6번 봇 설정을 읽기만 해서 키·토큰 캐시 경로를 그대로 씀"""
    with open(C.DCA_SETTINGS, encoding="utf-8") as f:
        s = json.load(f)
    key_file = s.get("key_file")
    expected = str(s.get("expected_key_fp") or "").strip()
    if not key_file or not expected or key_fingerprint(key_file) != expected:
        raise SystemExit("키 확인 실패: key_file / expected_key_fp (값은 출력하지 않음)")
    state_dir = s.get("state_dir") or C.DEFAULT_STATE_DIR
    token = os.path.join(state_dir, C.TOKEN_CACHE_NAME)
    owner = os.stat(token if os.path.exists(token) else state_dir).st_uid
    if owner != os.geteuid():                       # 다른 사용자로 토큰을 새로 쓰면 SGOV 봇이 못 읽게 됨
        raise SystemExit("실행 사용자가 토큰 캐시 소유자와 다름 — meritz_dca 서비스와 같은 사용자로 실행")
    return MeritzClient(key_file, token, allow_orders=not dry)


def main(argv=None):
    dry = is_dry(os.environ)
    work = os.environ.get("HYBRID_WORK_DIR") or os.path.join(HERE, "run")
    if datetime.now(KST).strftime("%Y-%m-%d") != C.TRADE_DATE:
        print("date_guard: 매매일이 아니라 종료 (API 호출 없음)")
        return 0
    os.makedirs(work, exist_ok=True)
    lock = open(os.path.join(work, "bot.lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("이미 실행 중")
        return 1
    bot = Bot(build_live_client(dry), work, dry, telegram_sender(C.TELEGRAM_ENV))

    def on_term(*_):
        bot.log("signal_stop")
        raise SystemExit(143)                       # 주문 중이면 pending 이 장부에 남아 재시작 때 중단됨
    signal.signal(signal.SIGTERM, on_term)
    return bot.run()


if __name__ == "__main__":
    sys.exit(main())
