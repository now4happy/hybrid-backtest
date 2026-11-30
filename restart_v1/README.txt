restart_v1 hybrid-backtest
run:   python3 src/run_all.py <hybrid-backtest>/data/kiwoom_minute out
test:  cd src && python3 test_v30.py
check: python3 src/verify.py <data dir> out   (run from src or with src on path)
report: python3 src/make_report.py   (from package root)
data not included; see VERIFY.md sha256
