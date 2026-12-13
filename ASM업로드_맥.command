#!/bin/bash
# 더블클릭으로 실행 (처음 한 번은 설치 때문에 1~2분 걸립니다)
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  echo "처음 실행: 필요한 프로그램을 설치합니다..."
  python3 -m venv .venv || { echo "python3가 필요합니다. 터미널에서 xcode-select --install 을 실행하세요."; read; exit 1; }
  .venv/bin/pip install -q --upgrade pip
  .venv/bin/pip install -q -r requirements.txt
fi
.venv/bin/streamlit run app.py --server.headless false --browser.gatherUsageStats false
