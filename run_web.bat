@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [HonorTech] Создаю виртуальное окружение...
    python -m venv .venv
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
)

if not exist ".env" (
    echo [HonorTech] Файл .env не найден — копирую шаблон.
    copy /Y ".env.example" ".env" >nul
    echo Заполни BOT_TOKEN и WEB_ADMIN_PASSWORD в .env и запусти снова.
    pause
    exit /b 1
)

echo [HonorTech] Сайт и мини-приложение: http://127.0.0.1:8000
echo [HonorTech] Админка: http://127.0.0.1:8000/#/admin
".venv\Scripts\python.exe" -m uvicorn web:app --host 0.0.0.0 --port 8000
pause
