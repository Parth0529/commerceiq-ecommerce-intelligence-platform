@echo off
setlocal
cd /d "%~dp0"
title CommerceIQ - Olist analytics
echo CommerceIQ  ^|  Connecting to Neon production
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
set "COMMERCEIQ_DATABASE_URL="
set "COMMERCEIQ_OFFLINE="
set "COMMERCEIQ_TEST_WRITER="
set "DATABASE_URL="
set "DATABASE_URL_UNPOOLED="
set "AWS_ENDPOINT_URL_S3="
set "NEON_PROJECT_ID=divine-star-15179306"
where npm.cmd >nul 2>nul || goto node
call npm ci --include=dev || goto fail
".venv\Scripts\python.exe" -m pip install -r requirements-dev.txt || goto fail
set "CLI=neon.cmd"
where neon.cmd >nul 2>nul
if errorlevel 1 call npm i -g neon@latest
where neon.cmd >nul 2>nul
if errorlevel 1 set "CLI=npx.cmd -y neon@latest"
call %CLI% me >nul 2>nul
if not errorlevel 1 goto deploy
echo Finish Neon sign-in in your browser.
call %CLI% login || goto loginfailed
:deploy
call %CLI% deploy --project-id divine-star-15179306 --branch production || goto fail
call npm run build || goto fail
call npm run live || goto fail
exit /b 0
:loginfailed
echo Run neon login in PowerShell and then retry SETUP_NEON.cmd.
goto fail
:node
echo Install Node.js 22 LTS or newer.
goto fail
:missing
echo Install Python 3.11, 3.12 or 3.13.
:fail
echo Setup stopped. See docs\NEON.md for help.
pause
exit /b 1
