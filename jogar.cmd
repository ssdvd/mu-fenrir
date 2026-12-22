@echo off
rem Liga o servidor (se estiver parado) e abre o cliente. O Docker Desktop precisa estar aberto.
cd /d "%~dp0"
docker compose up -d --wait || (echo Nao consegui ligar o servidor. O Docker Desktop esta aberto? & pause & exit /b 1)
if not exist "cliente\jogo\Main.exe" (echo Cliente nao encontrado em cliente\jogo. Veja o README. & pause & exit /b 1)
cd cliente\jogo
start "" Main.exe connect /u127.127.127.127 /p44406
