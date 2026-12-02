@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Preparo l'ambiente Python, solo la prima volta...
  python -m venv .venv || goto errore
  .venv\Scripts\python.exe -m pip install -r requirements.txt || goto errore
)
.venv\Scripts\python.exe app.py
pause
exit /b
:errore
echo Non riesco a preparare l'ambiente: controlla che Python sia installato e nel PATH.
pause
