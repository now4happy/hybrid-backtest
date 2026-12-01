"""python3 -m unittest -v  (모의 클라이언트만. 네트워크 차단)"""
import hashlib, io, json, os, socket, tempfile, unittest
from pathlib import Path
from datetime import datetime, timedelta

import config as C
import main as M
from engine import HA, Engine
from meritz_client import MeritzClient, MeritzError


def _no_net(*a, **k):
    raise AssertionError("실제 네트워크 호출 시도")


socket.socket.connect = _no_net
socket.create_connection = _no_net


class Clock:
    def __init__(self, s="2026-12-02 09:01:05"):
        self.t = datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=M.KST)
    def __call__(self): return self.t
    def sleep(self, s): self.t += timedelta(seconds=s)
    def set(self, hms):
        h, m, s = map(int, hms.split(":")); self.t = self.t.replace(hour=h, minute=m, second=s)


class Fake:
    def __init__(self):
        self.sent, self.hist, self.hold = [], [], {C.CORE_CODE: 0, C.SAFE_CODE: 0}
        self.px = {C.CORE_CODE: 8595, C.SAFE_CODE: 58245}
        self.bars, self.cash_qty, self.mode, self.calls = [], 10**6, "fill", 0
    def price(self, c): self.calls += 1; return {"price": self.px[c], "halted": False}
    def minute_bars(self, c, now, since): return [b for b in self.bars if since <= b[0] < now]
    def holding_qty(self, c): return self.hold[c]
    def orderable_cash_qty(self, c): return self.cash_qty
    def orders(self, d, c): return [r for r in self.hist if r["iscd"] == "A" + c]
    def market_order(self, side, code, qty):
        self.sent.append((side, code, qty))
        if self.mode == "raise": raise MeritzError("통신 실패")
        no = len(self.sent)
        got = qty if self.mode == "fill" else qty - 1
        self.hold[code] += got if side == "BUY" else -got
        self.hist.append(dict(iscd="A" + code, oder_no=float(no), total_cntg_qty=got, cntg_unpr=self.px[code], oder_pros_stat_cls_code="2"))
        return no


class Base(unittest.TestCase):
    def bot(self, dry=False, when="2026-12-02 09:01:05", fake=None, d=None):
        self.clock, self.fake = Clock(when), fake or Fake()
        self.dir = d or tempfile.mkdtemp()
        self.msgs = []
        return M.Bot(self.fake, self.dir, dry, self.msgs.append, self.clock, self.clock.sleep)

    def feed(self, bot, hms, close, bear=False, bull=False):
        self.clock.set(hms); self.fake.px[C.CORE_CODE] = close
        t = self.clock.t - timedelta(minutes=1)
        bot.on_bar(t.hour * 100 + t.minute, close, bear, bull)


class SpecCases(Base):
    def test_01_date_guard(self):
        for day in ("2026-12-01", "2026-12-03"):
            b = self.bot(when=day + " 10:00:00")
            self.assertEqual(b.run(), 0)
            self.assertEqual((self.fake.sent, self.fake.calls), ([], 0))
            self.assertIsNone(b.order("BUY", C.CORE_CODE, 6, 8595, "x"))

    def test_02_time_guard(self):
        for t in ("08:59:59", "15:20:00", "15:30:00", "16:00:00"):
            b = self.bot(when="2026-12-02 " + t)
            self.assertIsNone(b.order("BUY", C.CORE_CODE, 6, 8595, "x"), t)
            self.assertEqual(self.fake.sent, [])
        b = self.bot(when="2026-12-02 15:30:00"); b.run(); self.assertEqual(self.fake.sent, [])

    def test_03_core_cap_sixth_layer(self):
        b = self.bot()
        px = 8595
        for i in range(6):
            self.feed(b, f"{9+i//3:02d}:{(i%3)*20+1:02d}:05", px)
            px = int(px * 0.91)
        self.assertEqual(len(b.engine.stack), 5)
        self.assertEqual(len([s for s in self.fake.sent if s[0] == "BUY"]), 5)
        self.assertLessEqual(b.core_spent, 300_000)
        self.assertIn("layer_cap", Path(b.log_path).read_text())

    def test_03b_cumulative_core_cap_after_sell(self):
        b = self.bot(); b.core_spent = 260_000
        self.feed(b, "10:00:05", 8595)
        self.assertEqual(self.fake.sent, [])

    def test_04_safe_once_never_sold(self):
        b = self.bot()
        for _ in range(3): b.buy_safe()
        self.assertEqual(self.fake.sent, [("BUY", C.SAFE_CODE, 2)])
        b2 = M.Bot(self.fake, self.dir, False, None, self.clock, self.clock.sleep); b2.buy_safe()
        self.assertEqual(len(self.fake.sent), 1)
        with self.assertRaises(MeritzError):
            MeritzClient.market_order(self.fake, "SELL", C.SAFE_CODE, 2)

    def test_04b_safe_over_budget(self):
        b = self.bot(); self.fake.px[C.SAFE_CODE] = 76_000; b.buy_safe()
        self.assertEqual(self.fake.sent, [])

    def test_05_gate_10min(self):
        b = self.bot()
        self.feed(b, "09:09:05", 8595)
        self.feed(b, "09:14:05", 8400)               # 새 구간이지만 직전 매수 5분 뒤
        self.assertEqual(len(self.fake.sent), 1)
        self.assertIn("gate_10min", Path(b.log_path).read_text())
        self.feed(b, "09:21:05", 8400)
        self.assertEqual(len(self.fake.sent), 2)

    def test_06_sweep(self):
        b = self.bot()
        b.engine.stack = [[10000, 5], [10060, 5]]; self.fake.hold[C.CORE_CODE] = 10
        self.feed(b, "10:00:05", 10125)              # 10000층 +1.25%, 10060층 +0.65%
        self.assertEqual(self.fake.sent, [("SELL", C.CORE_CODE, 5)])
        self.assertEqual(b.engine.stack, [[10060, 5]]); self.assertEqual(b.engine.lps, 10125)

    def test_06b_fee_in_cost_and_ha_wait(self):
        e = Engine(); e.stack = [[10000, 5]]
        self.assertIsNone(e.evaluate(600, 10105, False, False))     # 가격 +1.05% < 원가(수수료 포함) +1%
        self.assertIsNone(e.evaluate(601, 10200, False, True))      # HA 강세 지속
        self.assertEqual(e.evaluate(602, 10108, False, False)["side"], "SELL")

    def test_07_kill_switch(self):
        b = self.bot(); open(b.stop_path, "w").close()
        self.feed(b, "10:00:05", 8595); b.buy_safe()
        self.assertEqual(self.fake.sent, [])
        self.assertEqual(b.run(), 0); self.assertEqual(self.fake.sent, [])

    def test_09_total_cap(self):
        b = self.bot(); b.core_spent, b.safe_spent = 290_000, 180_000
        self.assertIsNone(b.order("BUY", C.CORE_CODE, 6, 8595, "x"))
        self.assertEqual(self.fake.sent, [])

    def test_10_dry_run_never_orders(self):
        b = self.bot(dry=True); b.buy_safe(); self.feed(b, "10:00:05", 8595); self.feed(b, "10:20:05", 8400)
        self.assertEqual(self.fake.sent, []); self.assertIn("dry_order", Path(b.log_path).read_text())

    def test_10b_default_dry(self):
        for env, want in (({}, True), ({"DRY_RUN": ""}, True), ({"DRY_RUN": "false"}, True), ({"DRY_RUN": "1"}, True), ({"DRY_RUN": "0"}, False)):
            self.assertEqual(M.is_dry(env), want, env)


class Safety(Base):
    def test_order_exception_halts_no_resend(self):
        b = self.bot(); self.fake.mode = "raise"
        with self.assertRaises(M.Halt): self.feed(b, "10:00:05", 8595)
        b2 = M.Bot(self.fake, self.dir, False, None, self.clock, self.clock.sleep)
        self.assertEqual(b2.run(), 1); self.assertEqual(len(self.fake.sent), 1)

    def test_partial_fill_halts(self):
        b = self.bot(); self.fake.mode = "partial"
        with self.assertRaises(M.Halt): self.feed(b, "10:00:05", 8595)
        self.assertIsNotNone(b.pending); self.assertIsNone(b.order("BUY", C.CORE_CODE, 6, 8595, "x"))

    def test_preflight_refuses_existing_position(self):
        b = self.bot(); self.fake.hold[C.CORE_CODE] = 3
        self.assertEqual(b.run(), 1); self.assertEqual(self.fake.sent, [])

    def test_cash_short_and_mismatch(self):
        b = self.bot(); self.fake.cash_qty = 5; self.feed(b, "10:00:05", 8595)
        self.assertEqual(self.fake.sent, [])
        b.engine.stack = [[8000, 6]]
        with self.assertRaises(M.Halt): self.feed(b, "10:11:05", 8595)
        self.assertEqual(self.fake.sent, [])

    def test_full_day_loop(self):
        b = self.bot(when="2026-12-02 08:59:00")
        self.fake.bars = [(900, 8595, 8600, 8590, 8598)]
        self.assertEqual(b.run(), 0)
        self.assertTrue(os.path.exists(b.summary_path))
        self.assertEqual(self.fake.sent[0], ("BUY", C.SAFE_CODE, 2))
        self.assertTrue(any("시작" in m for m in self.msgs) and any("종료(close)" in m for m in self.msgs))

    def test_preflight_api_error_not_latched(self):
        b = self.bot()
        def boom(*a): raise MeritzError("x")
        self.fake.holding_qty = boom
        self.assertEqual(b.run(), 1)
        self.assertIsNone(b.halted); self.assertFalse(os.path.exists(b.state_path)); self.assertEqual(self.fake.sent, [])

    def test_safe_skip_not_retried(self):
        b = self.bot(); self.fake.cash_qty = 1; b.buy_safe(); self.fake.cash_qty = 100; b.buy_safe()
        self.assertEqual(self.fake.sent, [])

    def test_repeated_api_error_halts(self):
        b = self.bot()
        def boom(*a): raise MeritzError("x")
        self.fake.minute_bars = boom
        self.assertEqual(b.run(), 1)

    def test_vacuum_rule(self):
        e = Engine(); e.stack = [[10000, 5]]; e.lps = 9500   # 눌림선은 안 닿고 진공만
        self.assertEqual(e.evaluate(600, 9890, False, False, idle=5, sma=9000)["kind"], "vac")
        e.bucket = None
        self.assertIsNone(e.evaluate(600, 9890, False, False, idle=4, sma=9000))

    def test_ladder(self):
        for n, drop in enumerate((1, 2, 3, 4, 5, 6, 8), 1):
            e = Engine(); e.stack = [[10000, 1]] * n
            self.assertIsNone(e.evaluate(600, 10000 * (1 - drop / 100) + 1, False, False))
            e.bucket = None
            self.assertEqual(e.evaluate(600, 10000 * (1 - drop / 100), False, False)["side"], "BUY")


class Resp(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): pass


class ClientCases(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.kf = os.path.join(self.d, "k.json")
        Path(self.kf).write_text(json.dumps({"app_key": "AK", "app_secret": "SK"}))
        self.tc = os.path.join(self.d, "meritz_token.json")
        self.t = 1000.0; self.reqs = []; self.reply = {"rsp_cd": "0000", "data": {}}

    def opener(self, req, timeout):
        self.reqs.append((req.get_method(), req.full_url.split(":9443")[1].split("?")[0], req.data))
        if "oauth2" in req.full_url:
            return Resp(json.dumps({"access_token": f"T{len(self.reqs)}", "expires_in": 43200}).encode())
        return Resp(json.dumps(self.reply).encode())

    def client(self, allow=True):
        return MeritzClient(self.kf, self.tc, allow, self.opener, lambda s: setattr(self, "t", self.t + s), lambda: self.t)

    def n(self, path): return sum(1 for r in self.reqs if r[1] == path)

    def test_08_token_interval_and_no_post_resend(self):
        c = self.client(); c.token(); c.token(); c.token(fresh=True); self.t += 119; c.token(fresh=True)
        self.assertEqual(self.n("/oauth2/token"), 1)
        self.t += 2; c.token(fresh=True); self.assertEqual(self.n("/oauth2/token"), 2)
        for code in ("EGW00121", "EGW00123", "EGW00200"):
            self.reqs.clear(); self.reply = {"rsp_cd": code}
            with self.assertRaises(MeritzError): c.market_order("BUY", "475050", 6)
            self.assertEqual(self.n("/trading/v1/orders/buy"), 1, code)
            self.assertTrue(os.path.exists(self.tc))

    def test_08b_get_retry_keeps_interval(self):
        c = self.client(); c.token(); self.reqs.clear(); self.reply = {"rsp_cd": "EGW00123"}
        with self.assertRaises(MeritzError): c.price("475050")
        self.assertEqual((self.n("/market/v1/prices"), self.n("/oauth2/token")), (3, 0))

    def test_10c_client_blocks_post_in_dry(self):
        with self.assertRaises(MeritzError): self.client(False).market_order("BUY", "475050", 6)
        self.assertEqual(self.n("/trading/v1/orders/buy"), 0)

    def test_order_body(self):
        self.reply = {"rsp_cd": "0001", "data": {"oder_no": 77.0, "warn_cls_code": "0"}}
        self.assertEqual(self.client().market_order("BUY", "475050", 6), 77)
        b = json.loads([r for r in self.reqs if r[1].endswith("/buy")][0][2])
        self.assertEqual((b["iscd"], b["oder_cls_code"], b["oder_unpr"], b["oder_cond_cls_code"], b["exch_kind_code"]), ("A475050", "05", 0, "0", "01"))

    def test_warning_not_confirmed(self):
        self.reply = {"rsp_cd": "0001", "data": {"oder_no": 1, "warn_cls_code": "1"}}
        with self.assertRaises(MeritzError): self.client().market_order("BUY", "475050", 6)
        self.assertEqual(self.n("/trading/v1/orders/buy"), 1)

    def test_minute_bars_rejects_previous_day(self):
        row = lambda t: dict(cntg_hour=t, oprc=1, hprc=1, lprc=1, stck_prpr=1)
        self.reply = {"rsp_cd": "0000", "data": [row("153000"), row("090000")]}
        self.assertEqual(self.client().minute_bars("475050", 901, 0), [])
        self.reply = {"rsp_cd": "0000", "data": [row("090200"), row("090100"), row("090000"), row("153000")]}
        self.assertEqual([b[0] for b in self.client().minute_bars("475050", 902, 0)], [900, 901])

    def routes(self, deposit):
        """실제 MeritzClient 로 경로별 응답. estimate 는 실서버처럼 IGW50006"""
        replies = {"/accounts/v1/me/deposit": deposit,
                   "/market/v1/prices": {"rsp_cd": "0000", "data": {"stck_prpr": 58245}},
                   "/trading/v1/orders/estimate": {"rsp_cd": "IGW50006"}}

        def opener(req, timeout):
            path = req.full_url.split(":9443")[1].split("?")[0]
            self.reqs.append((req.get_method(), path, req.data))
            if "oauth2" in path:
                return Resp(b'{"access_token":"T","expires_in":43200}')
            return Resp(json.dumps(replies.get(path, {"rsp_cd": "0000", "data": []})).encode())
        return MeritzClient(self.kf, self.tc, True, opener, lambda s: None, lambda: self.t)

    def test_12_cash_qty_from_deposit(self):
        for cash, want in ((500000, 8), (116490, 2), ("116,489", 1), (0, 0), (-1, 0)):
            c = self.routes({"rsp_cd": "5766", "data": {"oder_able_cash_amt": cash}})
            self.assertEqual(c.orderable_cash_qty("357870"), want, cash)
        self.assertEqual(self.n("/trading/v1/orders/estimate"), 0)

    def test_12b_bad_deposit_raises_no_order(self):
        for reply in ({"rsp_cd": "IGW50006"}, {"rsp_cd": "5766"}, {"rsp_cd": "5766", "data": {}},
                      *({"rsp_cd": "5766", "data": {"oder_able_cash_amt": v}} for v in (None, "", "x", "nan", "inf"))):
            self.reqs.clear()
            clock = Clock()
            b = M.Bot(self.routes(reply), tempfile.mkdtemp(), False, None, clock, clock.sleep)
            with self.assertRaises(MeritzError, msg=reply): b.buy_safe()
            self.assertEqual(self.n("/trading/v1/orders/buy"), 0, reply)
            self.assertEqual((b.safe_attempted, b.pending), (False, None), reply)

    def test_12c_live_safe_buy_checks_deposit_before_post(self):
        for cash, posts in ((500000, 1), (100000, 0)):
            self.reqs.clear()
            clock = Clock()
            c = self.routes({"rsp_cd": "5766", "data": {"oder_able_cash_amt": cash}})
            b = M.Bot(c, tempfile.mkdtemp(), False, None, clock, clock.sleep)
            sent = []                                   # 체결 확인은 대상이 아니라 주문 POST 직전까지만
            c.market_order = lambda *a: sent.append(a) or 1
            b.wait_fill = lambda no, code, qty: (qty, 58245)
            b.buy_safe()
            self.assertEqual(len(sent), posts, cash)
            self.assertEqual(self.n("/accounts/v1/me/deposit"), 1)
            self.assertEqual(self.n("/trading/v1/orders/estimate"), 0)

    def test_11_sgov_files_untouched(self):
        cfg = os.path.join(self.d, "dca_config.json"); os.mkdir(os.path.join(self.d, "bridge"))
        br = os.path.join(self.d, "bridge", "snapshot.json")
        open(cfg, "w").write('{"sgov":{"x":1}}'); open(br, "w").write("{}")
        json.dump({"token": "OLD", "exp": 10**9, "issued_at": self.t, "key": hashlib.sha256(b"AK").hexdigest()[:12]}, open(self.tc, "w"))
        snap = lambda: {p: (open(p, "rb").read(), os.stat(p).st_mtime_ns) for p in (cfg, br, self.tc)}
        before = snap()
        clock = Clock("2026-12-02 08:59:00"); fake = Fake()
        M.Bot(fake, tempfile.mkdtemp(), False, None, clock, clock.sleep).run()
        self.reply = {"rsp_cd": "0000", "data": {"stck_prpr": 8595}}
        self.client().price("475050")
        self.assertEqual(snap(), before)
        self.assertEqual(self.n("/oauth2/token"), 0)

    def test_11b_live_loader_reads_only(self):
        st = os.path.join(self.d, "accum.json")
        Path(st).write_text(json.dumps({"key_file": self.kf, "state_dir": self.d, "expected_key_fp": hashlib.sha256(b"AK").hexdigest()[:12]}))
        Path(self.tc).write_text("{}")
        snap = lambda: {p: (Path(p).read_bytes(), os.stat(p).st_mtime_ns) for p in (st, self.kf, self.tc)}
        before, old = snap(), C.DCA_SETTINGS
        try:
            C.DCA_SETTINGS = st
            self.assertFalse(M.build_live_client(True).allow_orders)
            self.assertEqual(snap(), before)
            Path(st).write_text(json.dumps({"key_file": self.kf, "expected_key_fp": "wrong"}))
            with self.assertRaises(SystemExit): M.build_live_client(False)
        finally:
            C.DCA_SETTINGS = old


if __name__ == "__main__":
    unittest.main()
