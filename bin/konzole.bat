@echo off
rem Spusti planovac smen v prikazove radce (vyzaduje nainstalovany Python)
chcp 65001 >nul
py "%~dp0..\src\main.py"
pause
