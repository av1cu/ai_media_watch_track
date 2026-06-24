@echo off
REM Статический фронт AI Media Watch → http://localhost:8090
REM Бэкенд должен быть запущен (run-media.bat) — фронт ходит в API на http://localhost:8088
REM (адрес API можно сменить в поле вверху страницы).

cd /d "%~dp0frontend"
python -m http.server 8090
