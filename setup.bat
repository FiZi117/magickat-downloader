@echo off
cd /d "%~dp0"
echo The setup window opens in a moment. This black window closes by itself.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup.ps1"
if errorlevel 10 if not errorlevel 12 exit /b

rem The popup couldn't open on this PC, so do it here.
echo Installing Python, FFmpeg, Deno and WebView2 (skipped if already installed)...
rem winget also says no when it has nothing left to do, so then it is asked if the program is there.
set "MISSING="
rem yt-dlp needs Python 3.11 or newer.
py -3 -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul || winget install --id Python.Python.3.13 -e || winget list --id Python.Python.3.13 -e >nul 2>nul || set "MISSING= Python 3.13"
where ffmpeg >nul 2>nul || winget install --id yt-dlp.FFmpeg -e || winget list --id yt-dlp.FFmpeg -e >nul 2>nul || set "MISSING=%MISSING% FFmpeg"
where deno >nul 2>nul || winget install --id DenoLand.Deno -e || winget list --id DenoLand.Deno -e >nul 2>nul || set "MISSING=%MISSING% Deno"
rem WebView2 draws the window. It comes with Edge, but a few editions of Windows don't have it.
set "WEBVIEW=Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
set "THERE="
for %%k in ("HKLM\SOFTWARE\WOW6432Node" "HKLM\SOFTWARE" "HKCU\Software") do reg query "%%~k\%WEBVIEW%" /v pv 2>nul | findstr /r /c:"REG_SZ *[1-9]" >nul && set "THERE=1"
if not defined THERE winget install --id Microsoft.EdgeWebView2Runtime -e || winget list --id Microsoft.EdgeWebView2Runtime -e >nul 2>nul || set "MISSING=%MISSING% WebView2"
where py >nul 2>nul || goto nopython

echo Setting up the app... If Magickat Downloader is open, close it first.
rem Forget a half-finished update, so it can't undo the files you have now.
for /d %%d in ("%LOCALAPPDATA%\MagickatDownloader\update-*") do rmdir /s /q "%%d"
rem --clear starts from an empty folder, so running setup again also repairs broken packages.
py -3 -m venv --clear "%LOCALAPPDATA%\MagickatDownloader\venv" || goto failed
"%LOCALAPPDATA%\MagickatDownloader\venv\Scripts\python.exe" -m pip install -U pip -r requirements.txt || goto failed

rem One shortcut for the Desktop and a spare in this folder, to copy from if the first one is lost.
"%LOCALAPPDATA%\MagickatDownloader\venv\Scripts\python.exe" shortcut.py || goto failed
rem The app used to be called YouTube Downloader, so take its old shortcut away.
powershell -NoProfile -Command "$o=[Environment]::GetFolderPath('Desktop')+'\YouTube Downloader.lnk'; if((Test-Path $o) -and ((New-Object -ComObject WScript.Shell).CreateShortcut($o).TargetPath -like '*\YouTubeDownloader\venv\*')){Remove-Item -LiteralPath $o}"
rem Before 2.8 the private folder was called YouTubeDownloader. It goes to the Recycle Bin.
powershell -NoProfile -Command "$ErrorActionPreference='Stop'; $old=$env:LOCALAPPDATA+'\YouTubeDownloader'; if(Test-Path -LiteralPath ($old+'\venv\Scripts\pythonw.exe')){ try { Add-Type -AssemblyName Microsoft.VisualBasic; [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory($old+'\venv','OnlyErrorDialogs','SendToRecycleBin'); if(-not (Get-ChildItem -LiteralPath $old -Force)){ Remove-Item -LiteralPath $old }; Write-Host 'Moved the old YouTubeDownloader files to the Recycle Bin.' } catch { Write-Host 'The old YouTubeDownloader folder is still there. Close the old app and run setup.bat again.' } }"
echo.
if defined MISSING goto missing
echo Done. Now open "Magickat Downloader" from your Desktop.
pause
exit /b

:missing
echo The app is set up, but this couldn't be installed:%MISSING%
echo The app needs it. Run setup.bat again and accept the prompts.
echo If that doesn't help, install it yourself. Python: python.org   FFmpeg: ffmpeg.org   Deno: deno.com
echo WebView2: search for "WebView2 Runtime" on microsoft.com
pause
exit /b

:nopython
winget list --id Python.Python.3.13 -e >nul 2>nul && goto rerun
echo.
echo Python couldn't be installed. Get it from python.org, then run setup.bat again.
pause
exit /b

:rerun
echo.
echo Python was just installed. Close this window and run setup.bat again.
pause
exit /b

:failed
echo.
echo Something went wrong. Copy the text above and send it to whoever gave you the app.
pause
