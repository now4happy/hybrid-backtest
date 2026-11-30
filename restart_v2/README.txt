restart_v2 hybrid-backtest
test:   cd src && python3 test_v30.py
run:    python3 src/run_all.py <hybrid-backtest>/data/kiwoom_minute out
verify: PYTHONPATH=src python3 src/verify.py <data dir> out
report: python3 src/make_report.py <restart_v1/out>
lock:   cd docs && sha256sum -c ../CRITERIA_LOCK.sha256
data not included; see VERIFY.md sha256
