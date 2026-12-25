@echo off
cd /d "%~dp0"
echo Installing Python, FFmpeg and Deno (skipped if already installed)...
rem yt-dlp needs Python 3.11 or newer.
py -3 -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul || winget install --id Python.Python.3.13 -e
where ffmpeg >nul 2>nul || winget install --id yt-dlp.FFmpeg -e
where deno >nul 2>nul || winget install --id DenoLand.Deno -e
where py >nul 2>nul || goto rerun

echo Setting up the app... If Magickat Downloader is open, close it first.
rem Forget a half-finished update, so it can't undo the files you have now.
for /d %%d in ("%LOCALAPPDATA%\MagickatDownloader\update-*") do rmdir /s /q "%%d"
rem --clear starts from an empty folder, so running setup again also repairs broken packages.
py -3 -m venv --clear "%LOCALAPPDATA%\MagickatDownloader\venv" || goto failed
"%LOCALAPPDATA%\MagickatDownloader\venv\Scripts\python.exe" -m pip install -U pip -r requirements.txt || goto failed

set "APPDIR=%~dp0"
rem One shortcut for the Desktop and a spare in this folder, to copy from if the first one is lost.
powershell -NoProfile -Command "$ErrorActionPreference='Stop'; $w=New-Object -ComObject WScript.Shell; foreach($d in [Environment]::GetFolderPath('Desktop'),$env:APPDIR){ $s=$w.CreateShortcut((Join-Path $d 'Magickat Downloader.lnk')); $s.TargetPath=$env:LOCALAPPDATA+'\MagickatDownloader\venv\Scripts\pythonw.exe'; $s.Arguments='app.py'; $s.WorkingDirectory=$env:APPDIR; $s.IconLocation=$env:APPDIR+'logo.ico'; $s.Save() }" || goto failed
rem The app used to be called YouTube Downloader, so take its old shortcut away.
powershell -NoProfile -Command "$o=[Environment]::GetFolderPath('Desktop')+'\YouTube Downloader.lnk'; if((Test-Path $o) -and ((New-Object -ComObject WScript.Shell).CreateShortcut($o).TargetPath -like '*\YouTubeDownloader\venv\*')){Remove-Item -LiteralPath $o}"
rem Before 2.8 the private folder was called YouTubeDownloader. It goes to the Recycle Bin.
powershell -NoProfile -Command "$ErrorActionPreference='Stop'; $old=$env:LOCALAPPDATA+'\YouTubeDownloader'; if(Test-Path -LiteralPath ($old+'\venv\Scripts\pythonw.exe')){ try { Add-Type -AssemblyName Microsoft.VisualBasic; [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory($old+'\venv','OnlyErrorDialogs','SendToRecycleBin'); if(-not (Get-ChildItem -LiteralPath $old -Force)){ Remove-Item -LiteralPath $old }; Write-Host 'Moved the old YouTubeDownloader files to the Recycle Bin.' } catch { Write-Host 'The old YouTubeDownloader folder is still there. Close the old app and run setup.bat again.' } }"
echo.
echo Done. Restart the PC once, then open "Magickat Downloader" from your Desktop.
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
