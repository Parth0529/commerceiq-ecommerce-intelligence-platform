@echo off
setlocal
cd /d "%~dp0"
title CommerceIQ - Olist analytics
echo CommerceIQ  ^|  Starting the local Streamlit dashboard
if exist ".venv\Scripts\python.exe" goto dependencies
where py >nul 2>nul
if errorlevel 1 goto try_python
for %%V in (3.13 3.12 3.11) do (
    py -%%V -c "import sys" >nul 2>nul
    if not errorlevel 1 (
        py -%%V -m venv .venv
        if errorlevel 1 goto fail
        goto dependencies
    )
)
:try_python
python -c "import sys; assert (3,11) <= sys.version_info[:2] <= (3,13)" >nul 2>nul
if errorlevel 1 goto missing
python -m venv .venv
if errorlevel 1 goto fail
:dependencies
set "PY=.venv\Scripts\python.exe"
if exist ".venv\installed.txt" (
    fc /b "requirements.txt" ".venv\installed.txt" >nul 2>nul
    if not errorlevel 1 goto launch
)
echo Installing packages in this folder. First run requires Internet.
"%PY%" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto fail
copy /Y "requirements.txt" ".venv\installed.txt" >nul
:launch
echo Open http://localhost:8501 if the browser does not open automatically.
"%PY%" -m streamlit run app.py --server.address localhost --server.port 8501
if errorlevel 1 goto fail
exit /b 0
:missing
echo Install 64-bit Python 3.11, 3.12 or 3.13, or open OPEN_DASHBOARD.html instead.
:fail
echo Startup stopped. Check the message above and the README troubleshooting section.
pause
exit /b 1
