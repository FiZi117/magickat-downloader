# Magickat Downloader

A small app for Windows and Linux that saves videos as MP4 or MKV, or just the sound as MP3, M4A or WAV. Paste a link or type a name, press Enter, done. It can save just a part of a video, or turn a few seconds into a GIF. It can play your songs, and it has a history with a few achievements, a download queue, playlists, album covers and a pile of early-2000s themes.

<p align="center">
  <img src="Docs/screenshot.png" width="520" alt="The Magickat Downloader window: two downloads are done, one is running and one is waiting">
</p>

It uses [yt-dlp](https://github.com/yt-dlp/yt-dlp) for the downloading and FFmpeg for the converting.

**Only download videos you made yourself or have permission to save.** YouTube's terms generally don't allow downloading without permission.

If you are interested in a Mac version, you can check out [the Mac port](https://github.com/penicius-code/magickat-downloader).

## Install

You need Windows 10 or 11 and an internet connection.

1. Click **Code > Download ZIP** and unzip the folder somewhere permanent.
2. Double-click `setup.bat`. It shows what it will add, and starts when you click **Install**.
3. Open **Magickat Downloader** from the Desktop.

Setup installs Python, FFmpeg, Deno and WebView2 if they are missing. The same steps are in `READ ME FIRST.txt`, in the `Docs` folder.

### On Linux

You need a system with Python 3.11 or newer, such as Ubuntu 24.04, Linux Mint 22, Debian 12, Fedora or Arch.

1. Click **Code > Download ZIP** and unzip the folder somewhere permanent.
2. Open a terminal in that folder and run `bash "For Linux/setup.sh"`. It says what it will add, and asks first.
3. Open **Magickat Downloader** from your app menu.

## Update

Click **Update** in the app. It gets new versions from this page and reopens by itself. Your settings, your downloads, the history and the list in the queue are left alone.

## Remove

Close the app, then double-click `uninstall.bat` (on Linux: run `bash "For Linux/uninstall.sh"`) and choose what to remove. Your downloads are always kept.
