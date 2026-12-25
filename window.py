"""The window: it shows ui.html and answers its buttons. The queue is downloader.py."""
import ctypes
import json
import os
import subprocess
import sys
import threading
from pathlib import Path

# Without a console (pythonw), helpers such as FFmpeg would flash black windows.
if os.name == "nt":
    _popen_init = subprocess.Popen.__init__

    def _hidden_popen(self, *args, **kwargs):
        kwargs["creationflags"] = kwargs.get("creationflags", 0) | subprocess.CREATE_NO_WINDOW
        _popen_init(self, *args, **kwargs)

    subprocess.Popen.__init__ = _hidden_popen

import webview

import recovery
import taskbar
import updater
from downloader import QUALITIES, DownloadQueue

THEMES = ("aqua", "chrome", "lime", "bubblegum", "xp",
          "plain", "cone", "nightamp", "deck", "silverblue", "messenger")
SETTINGS = Path(__file__).with_name("settings.json")
HERE = Path(__file__).resolve().parent
ICON = HERE / "logo.ico"
NAME = "Magickat Downloader"


class Api:
    """Everything the window can call. Names starting with "_" are hidden from it."""

    def __init__(self):
        self._window = None
        self._folder = str(Path.home() / "Downloads")
        self._queue = DownloadQueue()
        self._lock = threading.Lock()  # so nothing can join the queue while an update begins
        self._updating = False
        self._step = ""        # what the update is doing
        self._reopen = False   # start the app again once the window is gone
        self._greeted = False
        self._version = updater.installed()["version"]

    # ---- queue ----

    def add(self, links, kind, quality, cover=True):
        """links is a list of [url, whole_playlist] pairs. Returns True if anything was accepted."""
        good = [(url.strip(), bool(whole)) for url, whole in links
                if url.strip().lower().startswith(("http://", "https://"))]
        if not good or kind not in ("mp4", "mp3") or quality not in QUALITIES:
            self._queue.say("Paste a full link that starts with https://")
            return False
        with self._lock:
            if self._updating:
                self._queue.say("Wait for the update to finish.")
                return False
            self._queue.add(good, kind, quality, self._folder, bool(cover))
        if len(good) < len(links):
            self._queue.say("Some of that wasn't a link, so I skipped it.")
        return True

    def remove(self, item_id):
        self._queue.remove(item_id)

    def retry(self, item_id):
        with self._lock:
            if not self._updating:
                self._queue.retry(item_id)

    def clear_done(self):
        self._queue.clear_done()

    def stop_all(self):
        self._queue.stop_all()

    def get_state(self):
        if not self._greeted:  # the page asks for this first, so the window works
            self._greeted = True
            news = recovery.arrived()
            if news:
                self._queue.say(news, sticky=True)
        return {**self._queue.snapshot(), "updating": self._updating, "step": self._step, "version": self._version}

    # ---- folder, theme, window ----

    def get_folder(self):
        return self._folder

    def choose_folder(self):
        kind = webview.FileDialog.FOLDER if hasattr(webview, "FileDialog") else webview.FOLDER_DIALOG
        picked = self._window.create_file_dialog(kind, directory=self._folder)
        if picked:
            self._folder = picked[0]
        return self._folder

    def open_folder(self):
        if os.name == "nt":
            os.startfile(self._folder)

    def _settings(self):
        try:
            data = json.loads(SETTINGS.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def _remember(self, **changes):
        SETTINGS.write_text(json.dumps({**self._settings(), **changes}), encoding="utf-8")

    def get_theme(self):
        theme = self._settings().get("theme")
        return theme if theme in THEMES else "aqua"

    def set_theme(self, theme):
        if theme in THEMES:
            self._remember(theme=theme)

    def get_cover(self):
        return self._settings().get("cover", True) is not False

    def set_cover(self, on):
        self._remember(cover=bool(on))

    def minimize(self):
        self._window.minimize()

    def close(self):
        self._window.destroy()

    # ---- update ----

    def update(self):
        with self._lock:
            if self._updating:
                return
            if self._queue.busy():
                self._queue.say("Let the queue finish (or press Stop all), then update.")
                return
            self._updating, self._step = True, "Looking for updates\u2026"
        threading.Thread(target=self._update, daemon=True).start()

    def _tell(self, text):
        self._step = text

    def _update(self):
        try:
            text, self._reopen = updater.run(self._tell)
        except Exception:
            text, self._reopen = "The update didn't work. Try again later.", False
        if self._reopen:
            self._step = text  # stays on screen only if the window can't close itself
            self._window.destroy()
            return
        self._queue.say(text, sticky=True)
        self._updating = False


def describe_to_taskbar(window):
    """So that "Pin to taskbar" keeps the cat and really opens the app."""
    try:
        ctypes.windll.ole32.CoInitialize(None)
        command = f'"{sys.executable}" "{HERE / "app.py"}"'
        taskbar.make_pinnable(window.native.Handle.ToInt64(), command, NAME, f"{ICON},0")
    except Exception:
        pass  # only pinning would suffer, so never stop the app over it


def main():
    """Returns True if the app should open again."""
    api = Api()
    page = Path(__file__).with_name("ui.html")
    if os.name == "nt":
        try:
            taskbar.identify()  # otherwise the taskbar files the window under "Python"
        except (AttributeError, OSError):
            pass
    api._window = webview.create_window(
        NAME, url=str(page), js_api=api,
        width=536, height=609,  # Windows takes about 16x39 off for its hidden frame
        resizable=False, frameless=True, easy_drag=False,
    )
    if os.name == "nt":
        api._window.events.shown += lambda: describe_to_taskbar(api._window)
    webview.start(icon=str(ICON))
    return api._reopen
