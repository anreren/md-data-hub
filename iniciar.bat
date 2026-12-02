@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

if not exist ".env" (
    copy ".env.example" ".env" >nul
    echo [MD Data Hub] Arquivo .env criado a partir de .env.example.
)

if not exist ".venv\Scripts\python.exe" (
    echo [MD Data Hub] Criando ambiente virtual Python (.venv)...
    where uv >nul 2>nul
    if !errorlevel!==0 (
        uv venv .venv
    ) else (
        python -m venv .venv
    )
    if !errorlevel! neq 0 (
        echo [ERRO] Falha ao criar ambiente virtual Python. Verifique se Python 3.10+ esta instalado.
        pause
        exit /b 1
    )
)

if not exist ".venv\.deps_installed_win" (
    echo [MD Data Hub] Instalando dependencias Python...
    where uv >nul 2>nul
    if !errorlevel!==0 (
        uv pip install --python .venv\Scripts\python.exe -r backend\requirements.txt
    ) else (
        .venv\Scripts\python.exe -m pip install -r backend\requirements.txt
    )
    if !errorlevel! neq 0 (
        echo [ERRO] Falha ao instalar dependencias Python.
        pause
        exit /b 1
    )
    echo ok > ".venv\.deps_installed_win"
)

set PYTHONPATH=backend
.venv\Scripts\python.exe backend\run_server.py
pause
