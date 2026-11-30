restart_v4 hybrid-backtest (buy limit + T-1h sell limit both on)
test:    cd src && python3 test_v30.py && python3 test_v31.py && python3 test_v40.py
run:     python3 src/run_v4.py <repo>/data/kiwoom_minute <repo>/restart_v2/out <repo>/restart_v3/out out
verify:  PYTHONPATH=src python3 src/verify.py <data dir> out
         PYTHONPATH=src python3 src/verify.py <data dir> out/posthoc_raw raw
interaction: python3 src/interaction.py <data dir> out ; python3 src/interaction.py <data dir> out/posthoc_raw
report:  python3 src/make_report.py <data dir> out
numcheck: python3 src/numcheck.py   (from package root)
lock:    cd docs && sha256sum -c <(head -8 ../CRITERIA_LOCK.sha256)
data not included; see VERIFY.md sha256
