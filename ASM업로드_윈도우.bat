@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist .venv (
  echo 처음 실행: 필요한 프로그램을 설치합니다...
  python -m venv .venv || (echo Python이 필요합니다: https://www.python.org/downloads/ & pause & exit /b 1)
  .venv\Scripts\pip install -q -r requirements.txt
)
.venv\Scripts\streamlit run app.py --browser.gatherUsageStats false
