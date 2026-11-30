"""토스 1분봉 다운로드 (파이프라인 1단계). **미실행·미검증** (이 작업 환경에는 토스 API 접근·토큰이 없음).
- 토큰을 발급하지 않는다(/oauth2/token 호출 없음). 서버의 공유 토큰(toss_token_share)으로 받은 값을 TOSS_ACCESS_TOKEN 으로 넘긴다.
- 근거 파일에 있는 것: GET /api/v1/candles, before(ISO+타임존), adjusted, 1회 200봉, nextBefore, openPrice/highPrice/lowPrice/closePrice/volume.
- 종목·봉 간격·개수의 파라미터명, 응답 감싸는 구조, 시각 필드명은 근거 파일에 없음(미확인) -> 인자로 받는다.
python3 fetch_toss.py <out.csv> --param <이름>=<값> ... --time-field <이름> --from 2024-01-30T00:00:00+09:00 [--adjusted False]"""
import os, sys, json, time, argparse, urllib.request, urllib.parse
import pandas as pd
a = argparse.ArgumentParser(); a.add_argument("out"); a.add_argument("--param", action="append", required=True)
a.add_argument("--time-field", required=True); a.add_argument("--from", dest="start", required=True); a.add_argument("--adjusted", default="False")

def find(obj, key):
    if isinstance(obj, dict):
        if key in obj: yield obj
        for v in obj.values(): yield from find(v, key)
    elif isinstance(obj, list):
        for v in obj: yield from find(v, key)

if __name__ == "__main__":
    x = a.parse_args(); tok = os.environ["TOSS_ACCESS_TOKEN"]
    q = dict(p.split("=", 1) for p in x.param); q["adjusted"] = x.adjusted
    rows, before = {}, None
    while True:
        if before: q["before"] = before
        req = urllib.request.Request("https://openapi.tossinvest.com/api/v1/candles?" + urllib.parse.urlencode(q), headers={"Authorization": f"Bearer {tok}"})
        body = json.load(urllib.request.urlopen(req, timeout=30))
        got = list(find(body, "closePrice"))
        for c in got:
            rows[c[x.time_field]] = [c[x.time_field], c["openPrice"], c["highPrice"], c["lowPrice"], c["closePrice"], c["volume"]]
        nxt = next((h["nextBefore"] for h in find(body, "nextBefore")), None)
        if not got or not nxt or nxt == before or min(rows) < x.start: break
        before = nxt; time.sleep(0.3)
    pd.DataFrame([rows[k] for k in sorted(rows) if k >= x.start], columns="timestamp open high low close volume".split()).to_csv(x.out, index=False)
