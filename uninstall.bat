@echo off
cd /d "%~dp0"
echo The uninstall window opens in a moment. This black window closes by itself.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup.ps1" -Remove
if errorlevel 11 if not errorlevel 12 exit /b
if errorlevel 10 if not errorlevel 11 goto finish

rem The popup couldn't open on this PC, so ask here.
echo This removes Magickat Downloader from this PC:
echo   - the shortcuts
echo   - the app's files and private Python packages
echo Your downloaded videos and music are NOT touched.
echo Python, FFmpeg, Deno and WebView2 stay installed.
echo.
echo Close the Magickat Downloader window before you continue.
set "ANSWER="
set /p "ANSWER=Type Y and press Enter to remove it: "
if /i not "%ANSWER%"=="Y" goto cancel

if exist "App data" rmdir /s /q "App data"
if exist "App data" goto locked

rem The Desktop shortcut stays if it belongs to another copy of the app.
powershell -NoProfile -Command "$l=[Environment]::GetFolderPath('Desktop')+'\Magickat Downloader.lnk'; if((Test-Path -LiteralPath $l) -and ((New-Object -ComObject WScript.Shell).CreateShortcut($l).WorkingDirectory.TrimEnd('\') -eq (Get-Location).Path.TrimEnd('\'))){Remove-Item -LiteralPath $l}"

rem Only the app's own files are deleted. Anything else you put here is kept.
rem manifest.json lists them; the names below are for versions that had no list yet.
powershell -NoProfile -Command "if(Test-Path manifest.json){ foreach($f in (Get-Content manifest.json -Raw | ConvertFrom-Json).files.PSObject.Properties.Name){ if($f -ne 'uninstall.bat' -and $f -notmatch '\.\.' -and $f -notmatch ':'){ $p=Join-Path (Get-Location).Path $f; Remove-Item -LiteralPath $p -ErrorAction SilentlyContinue; $d=Split-Path $p; while($d -ne (Get-Location).Path -and (Test-Path -LiteralPath $d) -and -not (Get-ChildItem -LiteralPath $d -Force)){ Remove-Item -LiteralPath $d; $d=Split-Path $d } } } }"
if exist "Magickat Downloader.lnk" del /q "Magickat Downloader.lnk"
for %%f in (app.py downloader.py linux.py taskbar.py shortcut.py history.py ui.html logo.svg logo.ico settings.json queue.json history.json setup.bat setup.ps1 window.py recovery.py updater.py requirements.txt manifest.json) do if exist "%%f" del /q "%%f"
for %%f in (aqua chrome lime bubblegum xp plain cone nightamp deck silverblue messenger portal cleargreen console scene terminal phosphor) do if exist "themes\%%f.css" del /q "themes\%%f.css"
for %%f in (ding uhoh purr mrrp mrp mrrow meh kssh laugh whisper psst knock faraway streets alley valley) do if exist "sounds\%%f.wav" del /q "sounds\%%f.wav"
for %%f in (de pt ru sr sr-latn ar meow) do if exist "languages\%%f.json" del /q "languages\%%f.json"
if exist "For Linux\setup.sh" del /q "For Linux\setup.sh"
if exist "For Linux\uninstall.sh" del /q "For Linux\uninstall.sh"
if exist "For Linux\uninstall.py" del /q "For Linux\uninstall.py"
if exist "Docs\READ ME FIRST.txt" del /q "Docs\READ ME FIRST.txt"
if exist "Docs\Patch notes.txt" del /q "Docs\Patch notes.txt"
rem Until 0.20 that folder had another name.
if exist "Notes - READ ME FIRST\READ ME FIRST.txt" del /q "Notes - READ ME FIRST\READ ME FIRST.txt"
if exist "Notes - READ ME FIRST\Patch notes.txt" del /q "Notes - READ ME FIRST\Patch notes.txt"
if exist "Notes - READ ME FIRST\Patches.txt" del /q "Notes - READ ME FIRST\Patches.txt"
rmdir themes 2>nul
rmdir sounds 2>nul
rmdir languages 2>nul
rmdir Docs 2>nul
rmdir "For Linux" 2>nul
rmdir "Notes - READ ME FIRST" 2>nul

echo.
echo Magickat Downloader has been removed.
if exist "%LOCALAPPDATA%\MagickatDownloader" echo Older versions also used the folder "%LOCALAPPDATA%\MagickatDownloader". Delete it if you have no other copy.
pause
goto finish

:finish
cd /d "%TEMP%"
(goto) 2>nul & del /q "%~f0" & rmdir "%~dp0." 2>nul

:locked
echo.
echo Some files are still in use. Close the app and run uninstall.bat again.
pause
exit /b

:cancel
echo Nothing was removed.
pause
