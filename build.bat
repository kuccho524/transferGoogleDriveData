@echo off
echo ========================================
echo Google Drive Transfer Tool - Build Script
echo ========================================
echo.

REM Change to script directory
cd /d "%~dp0"

REM Check if PyInstaller is installed
python -c "import PyInstaller" 2>nul
if errorlevel 1 (
    echo [INFO] Installing PyInstaller...
    pip install pyinstaller>=6.0.0
    if errorlevel 1 (
        echo [ERROR] Failed to install PyInstaller
        pause
        exit /b 1
    )
)

REM Create distribution config directory
if not exist "config_dist" mkdir config_dist

REM Remove old build artifacts
echo [INFO] Removing old build artifacts...
if exist "build" rmdir /s /q build
if exist "dist" rmdir /s /q dist

REM Run build
echo.
echo [INFO] Starting build...
echo.
pyinstaller TransferDriveTool.spec --noconfirm

if errorlevel 1 (
    echo.
    echo [ERROR] Build failed
    pause
    exit /b 1
)

REM Create logs folder in distribution folder
echo.
echo [INFO] Organizing distribution folder...
if not exist "dist\GoogleDriveTransferTool\logs" mkdir "dist\GoogleDriveTransferTool\logs"

REM Completion message
echo.
echo ========================================
echo Build Complete!
echo ========================================
echo.
echo Distribution files are located at:
echo   dist\GoogleDriveTransferTool\
echo.
echo How to distribute:
echo   1. ZIP the dist\GoogleDriveTransferTool folder
echo   2. Extract and run GoogleDriveTransferTool.exe
echo.
pause
