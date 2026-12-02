@echo off
setlocal
cd /d "%~dp0"

if not exist ".env" (
    copy ".env.example" ".env" >nul
    echo [MD Data Hub] Arquivo .env criado a partir de .env.example.
)

if exist ".venv\Scripts\python.exe" goto check_deps

echo [MD Data Hub] Criando ambiente virtual Python em .venv...
where uv >nul 2>nul
if %errorlevel%==0 (
    uv venv .venv
) else (
    python -m venv .venv
)
if errorlevel 1 (
    echo [ERRO] Falha ao criar ambiente virtual Python. Verifique se Python 3.10+ esta instalado.
    pause
    exit /b 1
)

:check_deps
if exist ".venv\.deps_installed_win" goto run_server

echo [MD Data Hub] Instalando dependencias Python...
where uv >nul 2>nul
if %errorlevel%==0 (
    uv pip install --python .venv\Scripts\python.exe -r backend\requirements.txt
) else (
    .venv\Scripts\python.exe -m pip install -r backend\requirements.txt
)
if errorlevel 1 (
    echo [ERRO] Falha ao instalar dependencias Python.
    pause
    exit /b 1
)
echo ok > ".venv\.deps_installed_win"

:run_server
set PYTHONPATH=backend
.venv\Scripts\python.exe backend\run_server.py
pause
