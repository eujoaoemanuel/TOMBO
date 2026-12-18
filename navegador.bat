@echo off
setlocal enabledelayedexpansion
title TOMBO - no navegador
cd /d "%~dp0"

echo ============================================
echo    TOMBO no navegador - inicializador
echo ============================================
echo.

REM --- 1. localizar o Python ---
set "PY="
python --version >nul 2>&1 && set "PY=python"
if not defined PY (
    py --version >nul 2>&1 && set "PY=py"
)
if not defined PY (
    echo [ERRO] Python nao encontrado no sistema.
    echo.
    echo Instale o Python 3.10 ou superior em:
    echo    https://www.python.org/downloads/
    echo IMPORTANTE: marque "Add Python to PATH" durante a instalacao.
    echo.
    pause
    exit /b 1
)
echo [OK] Python encontrado:
%PY% --version
echo.

REM --- 2. criar o ambiente virtual na primeira vez ---
if not exist ".venv\Scripts\python.exe" (
    echo [..] Criando ambiente virtual ^(.venv^)...
    %PY% -m venv .venv
    if errorlevel 1 (
        echo [ERRO] Falha ao criar o ambiente virtual.
        pause
        exit /b 1
    )
)
set "VENV_PY=.venv\Scripts\python.exe"

REM --- 3. instalar dependencias (so quando o requirements.txt mudar) ---
fc /b requirements.txt .venv\requirements.lock >nul 2>&1
if errorlevel 1 (
    echo [..] Instalando dependencias...
    "%VENV_PY%" -m pip install --upgrade pip >nul 2>&1
    "%VENV_PY%" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [ERRO] Falha ao instalar as dependencias.
        pause
        exit /b 1
    )
    copy /y requirements.txt .venv\requirements.lock >nul
)
echo [OK] Dependencias prontas.
echo.

REM --- 4. abrir no navegador ---
echo [..] Abrindo o TOMBO no navegador... ^(feche esta janela ou Ctrl+C para parar^)
echo.
"%VENV_PY%" navegador.py

echo.
echo TOMBO encerrado.
pause
