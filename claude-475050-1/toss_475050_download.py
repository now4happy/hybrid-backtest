#!/usr/bin/env python3
"""Download full Toss 1-min history for 475050 (read-only). Shared token only.
Saves CSV + summary JSON. Never prints keys, secrets or tokens.
"""
import csv
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, "/home/gieokkim/toss_sniper")
import toss_token_share as TTS

BASE = "https://openapi.tossinvest.com"
SYMBOL = "475050"
START = "2024-01-30"
OUTDIR = "/tmp/toss_475050"
os.makedirs(OUTDIR, exist_ok=True)


def load_env(path):
    d = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            d[k.strip()] = v.strip().strip('"').strip("'")
    return d


env = load_env("/home/gieokkim/toss_sniper/.env")
cid = env.get("TOSS_CLIENT_ID") or env.get("TOSS_API_KEY") or ""
sec = env.get("TOSS_CLIENT_SECRET") or env.get("TOSS_API_SECRET") or ""
assert cid and sec


def get_token(force=False, bad=""):
    r = TTS.try_acquire(BASE, cid, sec, force=force, bad_token=bad, who="muse-dl475050")
    if r is None or r[0] != "ok":
        raise RuntimeError("token acquire failed: %s" % (r,))
    return r[1]


token = get_token()


def candles(symbol, count=200, before=None, adjusted=False):
    global token
    params = {"symbol": symbol, "interval": "1m", "count": count,
              "adjusted": str(adjusted).lower()}
    if before:
        params["before"] = before
    url = BASE + "/api/v1/candles?" + urllib.parse.urlencode(params)
    for attempt in range(2):
        req = urllib.request.Request(
            url, headers={"Authorization": "Bearer " + token,
                          "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8", "replace"))
            break
        except urllib.error.HTTPError as e:
            if e.code == 401 and attempt == 0:
                token = get_token(force=True, bad=token)
                continue
            raise
    r = data.get("result", data) if isinstance(data, dict) else {}
    items = r.get("candles") or r.get("items") or r.get("data") or []
    return items, r.get("nextBefore")


def ts_of(c):
    return str(c.get("timestamp") or c.get("dt") or c.get("dateTime") or "")


# Full walk-back, adjusted=False (raw base).
all_bars = []
cursor = None
pages = 0
while True:
    page, nxt = candles(SYMBOL, count=200, before=cursor, adjusted=False)
    pages += 1
    if not page:
        print("empty page, stop. pages=", pages)
        break
    all_bars.extend(page)
    stamps = sorted(ts_of(c) for c in page)
    if pages % 100 == 0:
        print("pages=", pages, "bars=", len(all_bars), "oldest_in_page=", stamps[0])
    if stamps[0] < START:
        print("reached start date. pages=", pages, "bars=", len(all_bars))
        break
    if not nxt or nxt == cursor:
        print("no next cursor, stop. pages=", pages)
        break
    cursor = nxt
    time.sleep(0.08)

# Deduplicate by timestamp, sort ascending, keep >= START.
seen = {}
for c in all_bars:
    t = ts_of(c)
    if t and t >= START:
        seen[t] = c
bars = [seen[t] for t in sorted(seen)]
print("unique bars >=", START, ":", len(bars))
print("first:", ts_of(bars[0]) if bars else None, "last:", ts_of(bars[-1]) if bars else None)

csv_path = os.path.join(OUTDIR, "475050_1min_2024-2026_raw.csv")
with open(csv_path, "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["timestamp", "open", "high", "low", "close", "volume"])
    for c in bars:
        w.writerow([ts_of(c), c.get("openPrice"), c.get("highPrice"),
                    c.get("lowPrice"), c.get("closePrice"), c.get("volume")])
h = hashlib.sha256()
with open(csv_path, "rb") as f:
    for chunk in iter(lambda: f.read(1 << 20), b""):
        h.update(chunk)
print("csv sha256:", h.hexdigest())
print("csv bytes:", os.path.getsize(csv_path))

# Comparison samples, adjusted=True: around distribution ex-date + listing week.
samples = {}
for label, before in (("exdate", "2026-05-01T00:00:00+09:00"),
                      ("listing", "2024-02-05T00:00:00+09:00")):
    page, _ = candles(SYMBOL, count=200, before=before, adjusted=True)
    time.sleep(0.1)
    samples[label] = [{"timestamp": ts_of(c), "open": c.get("openPrice"),
                       "high": c.get("highPrice"), "low": c.get("lowPrice"),
                       "close": c.get("closePrice"), "volume": c.get("volume")}
                      for c in sorted(page, key=ts_of)]
    print("adjusted sample", label, "bars:", len(page))

# Per-day bar counts (gap detection).
from collections import Counter
per_day = Counter(ts_of(c)[:10] for c in bars)
days = sorted(per_day)
print("trading days:", len(days), "first day:", days[0] if days else None,
      "last day:", days[-1] if days else None)
thin = [(d, n) for d, n in sorted(per_day.items()) if n < 300]
print("thin days (<300 bars):", len(thin), thin[:10])

summary = {
    "symbol": SYMBOL, "start": START, "bars": len(bars),
    "first_ts": ts_of(bars[0]) if bars else None,
    "last_ts": ts_of(bars[-1]) if bars else None,
    "trading_days": len(days),
    "csv_sha256": h.hexdigest(),
    "csv_bytes": os.path.getsize(csv_path),
    "thin_days": thin,
    "adjusted_samples": samples,
}
with open(os.path.join(OUTDIR, "summary.json"), "w", encoding="utf-8") as f:
    json.dump(summary, f, ensure_ascii=False, indent=1)
print("SUMMARY_JSON_BEGIN")
print(json.dumps({k: v for k, v in summary.items() if k != "adjusted_samples"},
                 ensure_ascii=False))
print("SUMMARY_JSON_END")
print("DONE")
