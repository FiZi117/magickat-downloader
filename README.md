# Magickat Downloader

A small Windows app that saves videos as MP4 or MKV, or just the sound as MP3, M4A or WAV. Paste a link, press Enter, done. It can save just a part of a video, or turn a few seconds into a GIF. It has a history with a few achievements, a download queue, playlists, album covers and a pile of early-2000s themes.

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

## Update

Click **Update** in the app. It gets new versions from this page and reopens by itself. Your settings, your downloads, the history and the list in the queue are left alone.

## Remove

Close the app, then double-click `uninstall.bat` and choose what to remove. Your downloads are always kept.

## Releasing a new version

New work goes to the `test` branch first. Everyone's **Update** button follows `main`, except in copies with `"channel": "test"` in their `settings.json`. `test-old` is a leftover from before 1.0, and nothing uses it.

1. On `test`, change the files and add an entry for the new version at the top of `Docs/Patch notes.txt`.
2. Run `python tests/run.py`. It needs FFmpeg and must end with "ALL GOOD". On Linux or a Mac it also needs Chrome, for the page. On Windows it opens the real app instead, on a desktop that nobody sees, so nothing pops up. Run it on both if you can.
3. Run `python release.py 1.1` with the new version number. It checks the files and writes `manifest.json`. More test builds can keep the same number. (`manifest.json` also has a number that is 2 higher, for copies from before 1.0. `updater.py` explains it.)
4. Commit and push `test`, then `python release.py --verify test`. Test copies can update now.
5. To release it, bring `main` up to the same commit and push it, then `python release.py --verify`.
