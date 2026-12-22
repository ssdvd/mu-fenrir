@echo off
rem Abre o cliente no servidor publico (VPS).
cd /d "%~dp0cliente\jogo" || (echo Cliente nao encontrado em cliente\jogo. Veja o README. & pause & exit /b 1)
start "" Main.exe connect /u200.141.19.88 /p44406
