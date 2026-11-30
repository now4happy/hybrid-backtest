"""토스 1분봉 CSV -> 엔진 입력(time,open,high,low,close,volume).  python3 convert.py <config> <toss_csv> <out_csv> [--label raw]"""
import sys, json, hashlib
import pandas as pd

def convert(df, late_days, shift=True):
    t = pd.to_datetime(df.timestamp.str[:19], format="%Y-%m-%dT%H:%M:%S")
    date, hm = t.dt.strftime("%Y%m%d"), t.dt.hour * 100 + t.dt.minute
    auction = hm == date.isin(late_days).map({True: 1630, False: 1530})
    if shift:                                   # 연속매매 봉: 종료 시각 라벨 -> 시작 시각 라벨
        t = t.where(auction, t - pd.Timedelta(minutes=1))
    out = df[["open", "high", "low", "close", "volume"]].copy()
    out.insert(0, "time", t.dt.strftime("%Y%m%d%H%M%S"))
    assert not out.time.duplicated().any(), "라벨 중복"
    return out

if __name__ == "__main__":
    cfg = json.load(open(sys.argv[1]))
    h = hashlib.sha256(open(sys.argv[2], "rb").read()).hexdigest()
    assert h == cfg["data_sha256"], f"sha256 불일치 {h}"
    convert(pd.read_csv(sys.argv[2]), cfg["late_days"], shift="raw" not in sys.argv[4:]).to_csv(sys.argv[3], index=False)
    print("ok", h)
