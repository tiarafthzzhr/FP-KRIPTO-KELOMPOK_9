@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Menyiapkan lingkungan Python, hanya sekali di awal...
  py -3 -m venv .venv || python -m venv .venv || goto gagal
)
.venv\Scripts\python -c "import flask, cryptography, qrcode, PIL, pytest" 2>nul || .venv\Scripts\python -m pip install -r requirements.txt || goto gagal
echo Buka http://127.0.0.1:5000 di browser. Tekan Ctrl+C untuk berhenti.
.venv\Scripts\python app.py %*
pause
exit /b
:gagal
echo Gagal menyiapkan. Pastikan Python 3.10 atau lebih baru terpasang dan internet aktif.
pause
