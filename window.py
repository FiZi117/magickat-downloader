"""The window: it shows ui.html and answers its buttons. The queue is downloader.py."""
import ctypes
import json
import os
import subprocess
import sys
import threading
import webbrowser
from ctypes import wintypes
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

MAC = sys.platform == "darwin"
if MAC:
    import mac

THEMES = ("aqua", "chrome", "lime", "bubblegum", "xp",
          "plain", "cone", "nightamp", "deck", "silverblue", "messenger")
DEFAULT_THEME = "deck"  # ui.html starts with the same one
SETTINGS = Path(__file__).with_name("settings.json")
HERE = Path(__file__).resolve().parent
ICON = HERE / ("logo.icns" if MAC else "logo.ico")
NAME = "Magickat Downloader"
SIZE, SMALLEST = (520, 570), (460, 460)  # every theme is tested from the smallest size up
DARK = ("bubblegum", "nightamp", "deck")
# What Windows calls each edge of a window.
EDGES = {"w": 10, "e": 11, "n": 12, "nw": 13, "ne": 14, "s": 15, "sw": 16, "se": 17}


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
        self._leaving = False  # the person said yes to closing
        self._picking = False  # the folder picker is open
        self._before = None    # where the window was before it was made full size
        self._version = updater.installed()["version"]
        self._test = updater.channel() == "test"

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

    def clear_list(self):
        self._queue.clear_list()

    def stop_all(self):
        self._queue.stop_all()

    def get_state(self):
        if not self._greeted:  # the page asks for this first, so the window works
            self._greeted = True
            news = recovery.arrived()
            if news:
                self._queue.say(news, sticky=True)
        return {**self._queue.snapshot(), "updating": self._updating, "step": self._step, "version": self._version,
                "test": self._test}

    # ---- folder, theme, window ----

    def get_folder(self):
        return self._folder

    def choose_folder(self):
        with self._lock:
            if self._updating or self._picking:  # an open picker would keep the app from reopening
                return self._folder
            self._picking = True
        try:
            kind = webview.FileDialog.FOLDER if hasattr(webview, "FileDialog") else webview.FOLDER_DIALOG
            picked = self._window.create_file_dialog(kind, directory=self._folder)
            if picked:
                self._folder = picked[0]
        finally:
            self._picking = False
        return self._folder

    def open_folder(self):
        try:
            open_file(self._folder)
        except OSError:
            self._queue.say("That folder isn't there anymore. Pick another one with Browse.")

    def _saved(self, item_id):
        """The file of a finished row, or "" (and a message) if it is gone."""
        path = self._queue.path_of(item_id)
        if path and not os.path.exists(path):
            self._queue.say("That file isn't there anymore. It was moved, renamed or deleted.")
            return ""
        return path

    def show_file(self, item_id):
        """Opens the folder of a finished download, with the file selected."""
        path = self._saved(item_id)
        if path:
            show_in_folder(path)

    def play_file(self, item_id):
        """Opens a finished download in the person's own player."""
        path = self._saved(item_id)
        if path.lower().endswith((".mp4", ".mp3")):  # the only kinds this app makes
            try:
                open_file(path)
            except OSError:
                self._queue.say(f"{'Your Mac' if MAC else 'Windows'} couldn't open that file. Use the folder button instead.")

    def open_page(self):
        if updater.REPO:
            webbrowser.open("https://github.com/" + updater.REPO)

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
        return theme if theme in THEMES else DEFAULT_THEME

    def set_theme(self, theme):
        if theme in THEMES:
            self._remember(theme=theme)

    def get_cover(self):
        return self._settings().get("cover", True) is not False

    def set_cover(self, on):
        self._remember(cover=bool(on))

    def start_resize(self, edge):
        if os.name == "nt" and edge in EDGES:
            drag_edge(self._window, EDGES[edge])
        elif MAC and edge in EDGES:
            mac.drag_edge(self._window, edge)

    def switch_full(self):
        """Fills the screen (the taskbar stays visible), or goes back. Returns True if it is full now."""
        if os.name == "nt":
            self._before = fill_screen(self._window, self._before)
        elif MAC:
            self._before = mac.fill_screen(self._window, self._before)
        return self._before is not None

    def remember_size(self, width, height):
        self._remember(size=[int(width), int(height)])

    def _size(self):
        """The size from last time, if it makes sense on this screen."""
        size = self._settings().get("size")
        if not (isinstance(size, list) and len(size) == 2 and all(type(side) is int for side in size)):
            return SIZE
        return tuple(max(least, min(side, most)) for side, least, most in zip(size, SMALLEST, screen_size()))

    def minimize(self):
        self._window.minimize()

    def close(self):
        self._leaving = True
        self._window.destroy()

    def _may_quit(self):
        """The red button or Cmd+Q on a Mac: while something is running, it asks first."""
        if self._leaving or not (self._updating or self._queue.busy()):
            return True
        threading.Thread(target=self._ask_to_close, daemon=True).start()  # the page can't answer until this returns
        return False

    def _ask_to_close(self):
        self._window.restore()
        self._window.show()
        self._window.evaluate_js("document.getElementById('close').click()")

    def _resized(self, width, height):
        if self._before is None:
            self.remember_size(width, height)

    def _full_screen(self, on):
        # The page can't answer until macOS has its thread back, so don't wait for it here.
        threading.Thread(target=self._window.evaluate_js, args=(f"macFullScreen({json.dumps(on)})",), daemon=True).start()

    # ---- update ----

    def update(self):
        with self._lock:
            if self._updating or self._picking:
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


def show_in_folder(path):
    if os.name == "nt":
        # As one text: Explorer wants the quotes around the path only.
        subprocess.Popen(f'explorer /select,"{os.path.abspath(path)}"')
    elif MAC:
        mac.show_in_folder(os.path.abspath(path))


def open_file(path):
    if os.name == "nt":
        os.startfile(os.path.abspath(path))
    elif MAC:
        mac.open_file(os.path.abspath(path))


def screen_size():
    if MAC:
        return mac.screen_size()
    if os.name != "nt":
        return 10_000, 10_000
    area = wintypes.RECT()
    ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(area), 0)  # without the taskbar
    return area.right - area.left, area.bottom - area.top


def drag_edge(window, edge):
    """Tells Windows that the mouse grabbed an edge. It does the resizing itself, as for any other window."""
    try:
        from System import Action
        form = window.native
        handle = form.Handle.ToInt64()

        def begin():
            user32, at = ctypes.windll.user32, wintypes.POINT()
            if not (user32.GetAsyncKeyState(1) | user32.GetAsyncKeyState(2)) & 0x8000:
                return  # a quick click: the button is already up again
            user32.GetCursorPos(ctypes.byref(at))
            user32.ReleaseCapture()
            place = (at.y & 0xFFFF) << 16 | at.x & 0xFFFF
            user32.PostMessageW(wintypes.HWND(handle), 0xA1, wintypes.WPARAM(edge), wintypes.LPARAM(place))

        form.BeginInvoke(Action(begin))  # it has to happen on the window's own thread
    except Exception:
        pass  # then the window simply keeps its size


def fill_screen(window, before):
    """Returns where the window was, or None once it is back there."""
    try:
        from System import Action
        from System.Windows.Forms import Screen
        form, now = window.native, []

        def switch():
            now.append(form.Bounds if before is None else None)
            form.Bounds = Screen.FromControl(form).WorkingArea if before is None else before

        form.Invoke(Action(switch))  # waits until it is done
        return now[0]
    except Exception:
        return before


def describe_to_taskbar(window, name=NAME):
    """So that "Pin to taskbar" keeps the cat and really opens the app."""
    try:
        ctypes.windll.ole32.CoInitialize(None)
        command = f'"{sys.executable}" "{HERE / "app.py"}"'
        taskbar.make_pinnable(window.native.Handle.ToInt64(), command, name, f"{ICON},0")
    except Exception:
        pass  # only pinning would suffer, so never stop the app over it


def main():
    """Returns True if the app should open again."""
    api = Api()
    name = NAME
    if api._test:  # so that it never gets mixed up with the normal app
        name += " TEST"
        taskbar.APP_ID += ".Test"
    page = Path(__file__).with_name("ui.html")
    if os.name == "nt":
        try:
            taskbar.identify()  # otherwise the taskbar files the window under "Python"
        except (AttributeError, OSError):
            pass
    width, height = api._size()
    if os.name == "nt":
        width, height = width + 16, height + 39  # Windows takes about that much off for its hidden frame
    api._window = webview.create_window(
        # On a Mac straight from the file: pywebview's little web server can take many seconds to start there.
        name, url=page.resolve().as_uri() if MAC else str(page), js_api=api,
        width=width, height=height,
        min_size=SMALLEST, frameless=True, easy_drag=False,
        screen=webview.screens[0] if MAC else None,  # with two screens, dragging counts from the first one
        background_color="#101828" if api.get_theme() in DARK else "#ffffff",  # seen while it grows
    )
    if os.name == "nt":
        api._window.events.shown += lambda: describe_to_taskbar(api._window, name)
    if MAC:
        api._window.events.closing += api._may_quit
        api._window.events.shown += lambda: mac.show_buttons(api._window)
        api._window.events.shown += lambda: mac.watch(api._window, api._resized, api._full_screen)
    webview.start(icon=None if MAC and mac.in_bundle() else str(ICON))
    return api._reopen
