restart_v3 hybrid-backtest (limit-order fill sensitivity)
test:    cd src && python3 test_v30.py && python3 test_v31.py
run:     python3 src/run_all.py <hybrid-backtest>/data/kiwoom_minute <hybrid-backtest>/restart_v2/out out
verify:  PYTHONPATH=src python3 src/verify.py <data dir> out
posthoc: python3 src/run_posthoc.py <data dir> out/posthoc_raw
         PYTHONPATH=src python3 src/verify.py <data dir> out/posthoc_raw raw
report:  python3 src/make_report.py out
lock:    cd docs && sha256sum -c <(head -6 ../CRITERIA_LOCK.sha256)
data not included; see VERIFY.md sha256
