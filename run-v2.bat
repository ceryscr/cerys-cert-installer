@echo off
REM Launcher do Cerys Cert Installer v2 no Windows.
REM Pre-requisitos: Python 3.10+ no PATH. PySide6 sera instalado via pip se faltar.

setlocal enabledelayedexpansion
set "SCRIPT_DIR=%~dp0"
set "SCRIPT_DIR=%SCRIPT_DIR:~0,-1%"

where python >nul 2>nul
if errorlevel 1 (
    echo Python nao encontrado no PATH.
    echo Instale Python 3.10+ de https://www.python.org/downloads/windows/
    pause
    exit /b 1
)

python -c "import PySide6" >nul 2>nul
if errorlevel 1 (
    echo Instalando PySide6...
    python -m pip install --user --upgrade "PySide6>=6.6"
    if errorlevel 1 (
        echo Falha ao instalar PySide6.
        pause
        exit /b 1
    )
)

set "PYTHONPATH=%SCRIPT_DIR%"
cd /d "%SCRIPT_DIR%"
python -m cert_installer_v2.app %*
endlocal
