# FILE: meritz_hybrid_bot/meritz_client.py   (MERITZ_HYBRID v1.0.0)
"""메리츠 국내주식 REST. 토큰·_call 규칙은 meritz_dca_bot/meritz_api.py(판 66~69) 방식.
다른 점: 토큰 캐시 파일을 지우지 않음(지시문). POST 는 어떤 경우에도 다시 보내지 않음."""
import hashlib
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

BASE = "https://openapi.imeritz.com:9443"
OK_CODES = {"0000", "0001", "5620", "5762", "5766", "5820", "5822"}
TOKEN_FRESH_MIN_INTERVAL = 120
TOKEN_RETRY_DELAYS = (20, 40)
TOKEN_ERRORS = ("EGW00121", "EGW00123")


class MeritzError(RuntimeError):
    pass


class OrderRejected(MeritzError):
    """주문 경고·거절 (Y 재전송 안 함)"""


def _mac():
    n = uuid.getnode()
    return "".join(f"{(n >> s) & 0xFF:02X}" for s in range(40, -1, -8))


def num(v):
    try:
        x = float(str(v if v not in (None, "") else 0).replace(",", ""))
        return x if x == x and abs(x) != float("inf") else 0.0
    except (TypeError, ValueError):
        return 0.0


def key_fingerprint(path):
    k = json.loads(Path(path).read_text(encoding="utf-8"))
    return hashlib.sha256(str(k["app_key"]).strip().encode()).hexdigest()[:12]


class MeritzClient:
    def __init__(self, key_file, token_cache, allow_orders=False, opener=None, sleep=time.sleep, clock=time.time):
        k = json.loads(Path(key_file).read_text(encoding="utf-8"))
        self.key, self.secret = k["app_key"].strip(), k["app_secret"].strip()
        self.token_cache = Path(token_cache)
        self.allow_orders = allow_orders
        self.opener, self.sleep, self.clock = opener or urllib.request.urlopen, sleep, clock

    # ---------------- 토큰
    def _cache(self):
        try:
            c = json.loads(self.token_cache.read_text())
        except (OSError, ValueError):
            return None
        kfp = hashlib.sha256(self.key.encode()).hexdigest()[:12]
        return c if isinstance(c, dict) and c.get("key") == kfp and c.get("token") else None

    def _age(self, c):
        at = c.get("issued_at")
        if at is None:
            at = self.token_cache.stat().st_mtime
        return self.clock() - float(at)

    def token(self, fresh=False):
        c = self._cache()
        if c:
            if not fresh and c.get("exp", 0) > self.clock() + 120:
                return c["token"]
            if fresh and self._age(c) < TOKEN_FRESH_MIN_INTERVAL:
                return c["token"]
        body = urllib.parse.urlencode({"grant_type": "client_credentials", "client_id": self.key,
                                       "client_secret": self.secret, "scope": "login"}).encode()
        req = urllib.request.Request(BASE + "/oauth2/token", data=body, method="POST",
                                     headers={"content-type": "application/x-www-form-urlencoded"})
        try:
            with self.opener(req, timeout=15) as r:
                d = json.load(r)
            tok, ttl = d["access_token"], int(d.get("expires_in", 43200))
        except urllib.error.HTTPError as e:
            raise MeritzError(f"토큰 발급 실패 HTTP {e.code}")
        except (OSError, ValueError, KeyError) as e:
            raise MeritzError(f"토큰 발급 실패 {type(e).__name__}")
        now = self.clock()
        tmp = self.token_cache.with_name(self.token_cache.name + ".hybrid.tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump({"token": tok, "exp": now + ttl - 60, "issued_at": now, "key": hashlib.sha256(self.key.encode()).hexdigest()[:12]}, f)
        os.replace(tmp, self.token_cache)
        return tok

    def _call(self, method, path, query=None, body=None, _retry=True):
        if method == "POST" and not self.allow_orders:
            raise MeritzError("주문 차단: DRY_RUN")
        url = BASE + path + ("?" + urllib.parse.urlencode(query) if query else "")
        h = {"authorization": "Bearer " + self.token(), "mac_address": _mac(),
             "content-type": "application/json; charset=utf-8"}
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, headers=h, method=method)
        try:
            try:
                with self.opener(req, timeout=20) as r:
                    d = json.load(r)
            except urllib.error.HTTPError as e:          # 메리츠 오류는 HTTP 500 + 본문
                try:
                    d = json.loads(e.read())
                except ValueError:
                    raise MeritzError(f"HTTP {e.code} {path}")
        except (OSError, ValueError) as e:
            raise MeritzError(f"통신 실패 {type(e).__name__} {path}")
        code = str(d.get("rsp_cd", ""))
        if code in TOKEN_ERRORS and method == "GET" and _retry:
            self.token(fresh=True)
            last = None
            for delay in TOKEN_RETRY_DELAYS:
                self.sleep(delay)
                try:
                    return self._call(method, path, query, body, _retry=False)
                except MeritzError as e:
                    if not any(x in str(e) for x in TOKEN_ERRORS):
                        raise
                    last = e
            raise last
        if code == "EGW00200" and method == "GET" and _retry:
            self.sleep(1.2)
            return self._call(method, path, query, body, _retry=False)
        if code in TOKEN_ERRORS and method == "POST":    # 판 69: 120초 지난 토큰만 새로 발급. 재전송 없음
            try:
                self.token(fresh=True)
            except (MeritzError, OSError):
                pass
        if code not in OK_CODES:
            raise MeritzError(f"API {code} {d.get('rsp_msg') or ''}".strip())
        return d

    def _pages(self, path, query):
        q = dict(query)
        for _ in range(20):
            d = self._call("GET", path, q or None)
            yield d.get("data") or []
            if d.get("tr_cont") != "1" or not d.get("tr_cont_key"):
                return
            q = dict(query, tr_cont="1", tr_cont_key=d["tr_cont_key"])
        raise MeritzError(f"연속조회가 끝나지 않음 {path}")

    # ---------------- 조회
    def price(self, code):
        d = self._call("GET", "/market/v1/prices", {"mrkt_div_code": "J", "iscd": "A" + code}).get("data") or {}
        px = num(d.get("stck_prpr"))
        if px <= 0:
            raise MeritzError(f"{code} 시세 없음")
        return {"price": px, "halted": str(d.get("tmpr_susp_yn", "")).upper() == "Y"}

    def minute_bars(self, code, now_hhmm, since_hhmm):
        """오늘의 확정 1분봉 [(hhmm,o,h,l,c)] 오름차순 (since 이후, now 미만). 응답에 날짜가 없어서:
        현재 시각보다 뒤이거나 순서가 거꾸로 가는 행이 나오면 전일 자료로 보고 거기서 멈춤"""
        out, last = {}, None
        for rows in self._pages("/market/v1/candles/minutes",
                                {"mrkt_div_code": "J", "iscd": "A" + code, "hour_cls_code": "60"}):
            if not rows:
                break
            for r in rows:
                t = str(r.get("cntg_hour", ""))
                if len(t) != 6 or not t.isdigit():
                    raise MeritzError("분봉 시각 형식 확인 필요")
                hm = int(t[:4])
                if hm > now_hhmm or (last is not None and hm > last):
                    return sorted(out.values())
                last = hm
                if hm < max(900, since_hhmm):
                    return sorted(out.values())
                bar = (hm, num(r.get("oprc")), num(r.get("hprc")), num(r.get("lprc")), num(r.get("stck_prpr")))
                if hm < now_hhmm and min(bar[1:]) > 0:
                    out.setdefault(hm, bar)
        return sorted(out.values())

    def holding_qty(self, code):
        total = 0
        for rows in self._pages("/accounts/v1/me/holdings", {}):
            for r in rows:
                if str(r.get("iscd", "")).strip() == "A" + code and str(r.get("pros_trgt_cls_code")) == "1" \
                        and r.get("mksc_cls_name") == "주식일반":
                    total += int(num(r.get("rmnd_qty")))
        return total

    def orderable_cash_qty(self, code):
        """floor(예수금 oder_able_cash_amt / 현재가). 수수료·시장가 증거금은 반영 안 함.
        estimate 는 이 계좌에서 IGW50006 이라 쓰지 않음. 조회 실패·필드 이상은 MeritzError (주문 안 나감)"""
        d = self._call("GET", "/accounts/v1/me/deposit").get("data") or {}
        try:
            cash = float(str(d["oder_able_cash_amt"]).replace(",", ""))
            return max(0, int(cash // self.price(code)["price"]))
        except (TypeError, KeyError, ValueError, OverflowError):
            raise MeritzError("예수금 oder_able_cash_amt 없음 또는 형식 오류")

    def orders(self, date8, code):
        out = []
        for rows in self._pages("/trading/v1/orders/history",
                                {"oder_date": date8, "deal_cls_code": "0", "cntg_cls_code": "0", "iscd": "A" + code}):
            out += rows
        return out

    # ---------------- 주문 (실제 돈)
    def market_order(self, side, code, qty):
        if side not in ("BUY", "SELL") or code not in ("475050", "357870") or int(qty) != qty or qty < 1:
            raise MeritzError(f"주문 인자 오류 {side} {code} {qty}")
        if side == "SELL" and code != "475050":
            raise MeritzError("안전자산 매도 금지")
        body = {"iscd": "A" + code, "oder_unpr": 0, "odqt": int(qty), "oder_cls_code": "05",
                "oder_cond_cls_code": "0", "orgl_oder_no": 0, "whol_rctf_cncl_yn": "N",
                "warn_cnfr_yn": "N", "exch_kind_code": "01"}
        data = self._call("POST", f"/trading/v1/orders/{side.lower()}", body=body).get("data") or {}
        warn = str(data.get("warn_cls_code", "0")).strip()
        if warn not in ("", "0"):
            raise OrderRejected(f"경고코드 {warn} {data.get('warn_msg') or ''}")
        no = int(num(data.get("oder_no")))
        if no <= 0:
            raise MeritzError("주문번호 없음 — 접수 여부 확인 필요")
        return no
