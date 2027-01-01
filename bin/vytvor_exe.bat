@echo off
rem Vytvori slozku aplikace\Planovac s programem Planovac.exe, ktery Python nepotrebuje
cd /d "%~dp0.."
py -m pip install pyinstaller || goto chyba
py -m PyInstaller --noconfirm --windowed --name Planovac --icon "%CD%\bin\ikona.ico" --distpath aplikace --workpath build --specpath build src\okno.py || goto chyba
xcopy vstupy aplikace\Planovac\vstupy /E /I /Y >nul || goto chyba
copy /Y nastaveni.json aplikace\Planovac >nul || goto chyba
copy /Y napoveda.txt aplikace\Planovac >nul || goto chyba
xcopy vzhled aplikace\Planovac\vzhled /E /I /Y >nul || goto chyba
echo.
echo HOTOVO. Program je ve slozce aplikace\Planovac.
start "" "aplikace\Planovac"
pause
exit /b
:chyba
echo.
echo NEPOVEDLO SE. Posli snimek tohoto okna.
pause
