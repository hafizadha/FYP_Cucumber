#!/bin/sh
set -eu
cd "$(dirname "$0")"
python=python3
if [ -x .venv/bin/python ]; then python=.venv/bin/python; fi
exec "$python" -m streamlit run app.py --server.address=127.0.0.1 --server.port=5051 --server.headless=true --browser.gatherUsageStats=false --server.maxUploadSize=15 --server.fileWatcherType=none
