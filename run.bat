@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist .venv (
    echo Создаю виртуальное окружение...
    python -m venv .venv
)
call .venv\Scripts\activate.bat
pip install -q -r requirements.txt

if not exist .env (
    echo.
    echo Нет файла .env. Скопируй .env.example в .env и вставь токен бота.
    pause
    exit /b 1
)

echo Бот запущен. Чтобы остановить, закрой это окно или нажми Ctrl+C.
python bot.py
pause
