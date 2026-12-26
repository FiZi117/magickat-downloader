# Magickat Downloader

A small app for Windows and Mac that saves videos as MP4 or MP3. Paste a link, press Enter, done. It has a download queue, playlists, album covers and a pile of early-2000s themes.

It uses [yt-dlp](https://github.com/yt-dlp/yt-dlp) for the downloading and FFmpeg for the converting.

**Only download videos you made yourself or have permission to save.** YouTube's terms generally don't allow downloading without permission.

## Install

You need an internet connection, and Windows 10 or 11 or a Mac with macOS 12 or newer.

### Windows

1. Click **Code > Download ZIP** and unzip the folder somewhere permanent.
2. Double-click `setup.bat` and accept the install prompts. If it asks you to run it again, do that.
3. Restart the PC once.
4. Open **Magickat Downloader** from the Desktop.

### Mac

1. Click **Code > Download ZIP** and unzip the folder.
2. Double-click `setup.command`. macOS will probably refuse, because the file comes from the internet. If you trust where you got it, go to **System Settings > Privacy & Security** and click **Open Anyway**. Or open Terminal, type `bash `, drag `setup.command` into the window and press Enter.
3. If it asks to install [Homebrew](https://brew.sh), type Y. Python, FFmpeg and Deno come from there.
4. Open **Magickat Downloader** from Applications. You can delete the unzipped folder.

`READ ME FIRST.txt`, in the `Docs` folder, explains what setup installs and how everything works.

## Update

Click **Update** in the app. It gets new versions from this page and reopens by itself. Your settings and downloads are left alone.

## Remove

Close the app, then double-click `uninstall.bat`. On a Mac, choose **Go > Go to Folder** in Finder, paste `~/Library/Application Support/MagickatDownloader/app` and double-click `uninstall.command` there. Your downloads are kept.

## Releasing a new version

New work goes to the `test` branch first. Everyone's **Update** button follows `main`, except in copies with `"channel": "test"` in their `settings.json`.

1. On `test`, change the files and add an entry for the new version at the top of `Docs/Patch notes.txt`.
2. Run `python tests/run.py`. It needs Linux or a Mac, FFmpeg and Chrome, and must end with "ALL GOOD".
3. Run `python release.py 3.0` with the new version number. It checks the files and writes `manifest.json`. More test builds can keep the same number.
4. Commit and push `test`, then `python release.py --verify test`. Test copies can update now.
5. To release it, bring `main` up to the same commit and push it, then `python release.py --verify`.
