#!/bin/bash
# Sets up Magickat Downloader on Linux:  bash "For Linux/setup.sh"
# Running it again repairs the app and gets the newest yt-dlp.

stop() {
    echo
    echo "$1"
    exit 1
}

ask() {
    local answer=""
    read -r -p "$1 [y/N] " answer
    case "$answer" in [Yy]*) return 0 ;; esac
    return 1
}

main() {
    [ "$(uname)" = Linux ] || stop "This is for Linux. On Windows, double-click setup.bat instead."
    [ "$(id -u)" -ne 0 ] || stop "Run this without sudo. It asks for your password itself if it has to."
    cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1
    APP="$(pwd -P)"
    [ -f app.py ] && [ -f manifest.json ] || stop "Some of the app's files are missing. Unzip the whole folder first."
    unset PYTHONHOME PYTHONPATH
    PYTHON=/usr/bin/python3  # the one that the system's own packages belong to
    [ -x "$PYTHON" ] || PYTHON="$(command -v python3)"

    look
    if [ ${#MISSING[@]} -gt 0 ]; then
        install_missing
        look
        [ ${#MISSING[@]} -eq 0 ] || stop "The app can't work without: ${MISSING[*]}
Install them with your package manager, then run this again."
    fi
    "$PYTHON" -c 'import sys; sys.exit(sys.version_info < (3, 11))' ||
        stop "The app needs Python 3.11 or newer, and this system has $("$PYTHON" -V 2>&1).
A newer version of your Linux has it, for example Ubuntu 24.04, Linux Mint 22 or Debian 12."

    echo "Setting up the app... If Magickat Downloader is open, close it first."
    rm -rf "App data"/update-*  # a half-finished update must not undo the files you have now
    # The window comes from the system's packages, everything else goes into this folder.
    "$PYTHON" -m venv --clear --system-site-packages "App data/venv" || stop "Something went wrong. The text above says what."
    "App data/venv/bin/python" -m pip install -U pip -r requirements.txt ||
        stop "The app's parts couldn't be downloaded. Check your internet, then run this again."
    QT_API=pyqt6 FORCE_QT_API=1 "App data/venv/bin/python" -c 'import webview.platforms.qt as qt, PyQt6; assert qt._qt6' || stop "The window can't be shown. The text above says why."
    follow_linux
    add_to_menu
    echo
    if ! ffmpeg -hide_banner -encoders 2>/dev/null | grep -q libx264; then
        echo "NOTE: this system's FFmpeg can't make H.264 videos, so some conversions and cuts won't work."
        echo "On Fedora, FFmpeg from rpmfusion.org can."
        echo
    fi
    echo "Done. Open \"Magickat Downloader\" from your app menu."
    echo "Moved this folder? Run this again."
}

follow_linux() {  # until the Linux version is released, only the linux-test branch has it, so the Update button has to look there
    "$PYTHON" - <<'END'
import json, os
try:
    with open("settings.json", encoding="utf-8") as file:
        settings = json.load(file)
except FileNotFoundError:
    settings = {}
except (OSError, ValueError):
    settings = None  # leave it alone
if isinstance(settings, dict) and settings.get("channel") != "linux":
    with open("settings.json.new", "w", encoding="utf-8") as file:
        json.dump({**settings, "channel": "linux"}, file)
    os.replace("settings.json.new", "settings.json")
END
}

look() {
    MISSING=()
    { command -v ffmpeg && command -v ffprobe; } >/dev/null 2>&1 || MISSING+=(FFmpeg)
    [ -n "$PYTHON" ] || { MISSING+=(Python "Qt WebEngine"); return; }
    "$PYTHON" -c 'import ensurepip, venv' 2>/dev/null || MISSING+=("Python's venv")
    "$PYTHON" -c 'import PyQt6.QtWebEngineWidgets, PyQt6.QtWebChannel' 2>/dev/null || MISSING+=("Qt WebEngine")
}

install_missing() {
    local command=() wanted=() part
    if command -v apt-get >/dev/null; then
        command=(apt-get install)
        for part in "${MISSING[@]}"; do case "$part" in
            FFmpeg) wanted+=(ffmpeg) ;; Python) wanted+=(python3 python3-venv) ;; *venv) wanted+=(python3-venv) ;; Qt*) wanted+=(python3-pyqt6.qtwebengine) ;;
        esac; done
    elif command -v dnf >/dev/null; then
        command=(dnf install)
        for part in "${MISSING[@]}"; do case "$part" in
            FFmpeg) wanted+=(/usr/bin/ffmpeg /usr/bin/ffprobe) ;; Python|*venv) wanted+=(python3) ;; Qt*) wanted+=(python3-pyqt6-webengine) ;;
        esac; done
    elif command -v pacman >/dev/null; then
        command=(pacman -S --needed)
        for part in "${MISSING[@]}"; do case "$part" in
            FFmpeg) wanted+=(ffmpeg) ;; Python|*venv) wanted+=(python) ;; Qt*) wanted+=(python-pyqt6-webengine) ;;
        esac; done
    elif command -v zypper >/dev/null; then
        command=(zypper install)
        for part in "${MISSING[@]}"; do case "$part" in
            FFmpeg) wanted+=(ffmpeg) ;; Python|*venv) wanted+=(python3) ;; Qt*) wanted+=(python3-PyQt6-WebEngine) ;;
        esac; done
    else
        stop "The app still needs: ${MISSING[*]}
Install them with your package manager, then run this again."
    fi
    echo "The app needs these programs, which aren't here yet: ${wanted[*]}"
    echo "They come from your system's own store. Next it runs:  sudo ${command[*]} ${wanted[*]}"
    ask "Install them?" || stop "Nothing was installed."
    if [ "${command[0]}" = apt-get ]; then sudo apt-get update; fi
    sudo "${command[@]}" "${wanted[@]}"  # what counts is whether they are there afterwards
    hash -r
    [ -n "$PYTHON" ] || PYTHON="$(command -v python3)"
}

add_to_menu() {
    local share="${XDG_DATA_HOME:-$HOME/.local/share}" python app
    mkdir -p "$share/applications" "$share/icons/hicolor/scalable/apps" || return
    cp logo.svg "$share/icons/hicolor/scalable/apps/magickat-downloader.svg"
    python="$(quoted "$APP/App data/venv/bin/python")"
    app="$(quoted "$APP/app.py")"
    cat > "$share/applications/magickat-downloader.desktop" <<END
[Desktop Entry]
Type=Application
Name=Magickat Downloader
Comment=Saves videos and music
Exec=env $python $app
Icon=magickat-downloader
Terminal=false
Categories=AudioVideo;
StartupWMClass=magickat-downloader
END
    update-desktop-database "$share/applications" 2>/dev/null
    gtk-update-icon-cache -q "$share/icons/hicolor" 2>/dev/null
}

quoted() {  # a path the way a .desktop file wants it, also with a space, a % or a $ in it
    printf '"%s"' "$(printf '%s' "$1" | sed -e 's/\\/\\\\\\\\/g' -e 's/["`$]/\\\\&/g' -e 's/%/%%/g')"
}

main
