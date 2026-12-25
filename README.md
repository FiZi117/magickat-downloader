# Magickat Downloader

A small Windows app that saves videos as MP4 or MP3. Paste a link, press Enter, done. It has a download queue, playlists, album covers and a pile of early-2000s themes.

It uses [yt-dlp](https://github.com/yt-dlp/yt-dlp) for the downloading and FFmpeg for the converting.

**Only download videos you made yourself or have permission to save.** YouTube's terms generally don't allow downloading without permission.

## Install

You need Windows 10 or 11 and an internet connection.

1. Click **Code > Download ZIP** and unzip the folder somewhere permanent.
2. Double-click `setup.bat` and accept the install prompts. If it asks you to run it again, do that.
3. Restart the PC once.
4. Open **Magickat Downloader** from the Desktop.

`READ ME FIRST.txt`, in the notes folder, explains what setup installs and how everything works.

## Update

Click **Update** in the app. It gets new versions from this page and reopens by itself. Your settings and downloads are left alone.

## Remove

Close the app, then double-click `uninstall.bat`. Your downloads are kept.

## Releasing a new version

1. Change the files and add an entry for the new version at the top of `Patch notes.txt`.
2. Run `python tests/run.py`. It needs Linux or a Mac, FFmpeg and Chrome, and must end with "ALL GOOD".
3. Run `python release.py 3.0` with the new version number. It checks the files and writes `manifest.json`.
4. Commit and push everything together to the default branch. That is the release.
5. Run `python release.py --verify` to check what GitHub gives out.
