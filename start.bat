@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Запуск бота «Автомеханик у Михалыча»...
python run.py
echo.
echo Бот остановлен. Нажмите любую клавишу, чтобы закрыть окно.
pause >nul
