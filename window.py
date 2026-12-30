"""The window: it shows ui.html and answers its buttons. The queue is downloader.py."""
import ctypes
import json
import os
import random
import subprocess
import sys
import threading
import time
import wave
import webbrowser
import zlib
from array import array
from base64 import b64encode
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
import linux
import taskbar
import updater
import history
from downloader import AUDIO, PLAYABLE, QUALITIES, SOUNDS, UNFINISHED, VIDEO, DownloadQueue, explain, search

LINUX = sys.platform.startswith("linux")
THEMES = ("aqua", "chrome", "lime", "bubblegum", "xp",
          "plain", "cone", "nightamp", "deck", "silverblue", "messenger",
          "portal", "cleargreen", "console", "scene",
          "terminal", "phosphor")
DEFAULT_THEME = "deck"  # ui.html starts with the same one
SETTINGS = Path(__file__).with_name("settings.json")
HERE = Path(__file__).resolve().parent
ICON = HERE / "logo.ico"
UNINSTALL = "For Linux/uninstall.py" if LINUX else "uninstall.bat"
NAME = "Magickat Downloader"
PETS = ("purr", "mrrp", "mrp", "mrrow", "meh", "kssh")  # one of them when the cat comes out of its circle
PURR = 3.6  # seconds that sounds/purr.wav takes, the longest of them
SIZE, SMALLEST = (520, 570), (460, 460)  # every theme is tested from the smallest size up
DARK = ("bubblegum", "nightamp", "deck", "portal", "cleargreen", "scene", "terminal", "phosphor")
# What can be picked under Options. "kind" is Video ("mp4") or Audio ("mp3"), the rest are the boxes beside it.
CHOICES = {"kind": ("mp4", "mp3"), "type": VIDEO, "sound": AUDIO, "quality": QUALITIES, "rate": SOUNDS}
LANGUAGES = ("en", "de", "pt", "ru", "sr", "sr-latn", "ar", "meow")  # each has its words in languages/, except English: that is what the app is written in
# The settings page: what each setting is at first, and what it can be.
OPTIONS = {"sounds": (True, (True, False)), "volume": (70, range(101)), "music": (70, range(101)), "keep_queue": (True, (True, False)), "limit": (0, (0, 10, 5, 2, 1)),
           "schizo": (False, (True, False)), "language": ("en", LANGUAGES)}
NOISES = ("whisper", "psst", "knock", "faraway", "streets", "alley", "valley")
# What Windows calls each edge of a window.
EDGES = {"w": 10, "e": 11, "n": 12, "nw": 13, "ne": 14, "s": 15, "sw": 16, "se": 17}


class Api:
    """Everything the window can call. Names starting with "_" are hidden from it."""

    def __init__(self):
        self._window = None
        self._saving = threading.Lock()  # one at a time, or two changes at once could undo each other
        self._folder, self._lost = linux.downloads() if LINUX else str(Path.home() / "Downloads"), False
        last = self._settings().get("folder")
        if last:
            if isinstance(last, str) and os.path.isabs(last) and is_there(last):
                self._folder = last
            else:
                self._lost = True  # an unplugged drive, say. It stays in the settings, for when it is back.
        self._history = history.History(SETTINGS.with_name("history.json"))
        self._queue = DownloadQueue(self._history.saved)
        self._options = {name: value if possible(name, value := self._settings().get(name)) else usual for name, (usual, _) in OPTIONS.items()}
        self._queue.limit = self._options["limit"] * 2**20
        self._kept = None      # what queue.json says. None: it isn't this window's business
        self._safe = False     # what isn't finished will be there next time
        self._waiting = 0      # how many rows came back from last time
        self._lock = threading.Lock()  # so nothing can join the queue while an update begins
        self._updating = False
        self._step = ""        # what the update is doing
        self._purring = 0      # until when the cat still purrs
        self._petted = ""      # what was heard the last time
        self._playing = 0, ""  # the row and the file of the song in the player
        self._turns = 0        # how often something changed that isn't in the queue
        self._reopen = False   # start the app again once the window is gone
        self._leaving = False  # open uninstall.bat then
        self._greeted = False
        self._before = None    # where the window was before it was made full size
        manifest = updater.installed()
        self._version, self._compared = updater.shown(manifest), manifest["version"]
        self._channel = updater.channel()

    # ---- search ----

    def search(self, words):
        """{"rows": what was found, "error": "" or why nothing could be asked}"""
        try:
            return {"rows": search(words), "error": ""}
        except Exception as error:
            return {"rows": [], "error": explain(str(error))}

    # ---- queue ----

    def add(self, links, kind, quality, cover=True, start=0, end=0):
        """links is a list of [url, whole_playlist] pairs. start and end are the part to save, in seconds; an end
        of 0 is the end of the video. Returns True if anything was accepted."""
        good = [(url.strip(), bool(whole)) for url, whole in links
                if url.strip().lower().startswith(("http://", "https://"))]
        if not good or kind not in VIDEO + AUDIO:  # the queue itself puts an odd quality right
            self._queue.say("Paste a full link that starts with https://")
            return False
        with self._lock:
            if self._updating:
                self._queue.say("Wait for the update to finish.")
                return False
            self._queue.add(good, kind, quality, self._folder, bool(cover), start, end)
        self._history.pasted(len(good))
        if len(good) < len(links):
            self._queue.say("Some of that wasn't a link, so I skipped it.")
        return True

    def remove(self, item_id):
        self._queue.remove(item_id)

    def move(self, item_id, before=None):
        self._queue.move(item_id, before)

    def retry(self, item_id):
        self._again(self._queue.retry, item_id)

    def clear_list(self):
        self._queue.clear_list()

    def stop_all(self):
        self._queue.stop_all()

    def start_all(self):
        self._again(self._queue.start_all)

    def _again(self, action, *what):
        with self._lock:
            if self._updating:
                self._queue.say("Wait for the update to finish.")
            else:
                action(*what)

    def get_state(self, seen=None):
        """Everything the page shows. If nothing has changed since revision "seen", it only says that."""
        if not self._greeted:  # the page asks for this first, so the window works
            self._greeted = True
            self._greet()
        turns, past, earned = self._turns, self._history.version, list(self._history.news)  # before the rest: a change that comes right now is then simply sent once more
        state = self._queue.snapshot()
        state["revision"] += turns + past
        if state["revision"] == seen:
            return {"same": True, "revision": seen}
        return {**state, "updating": self._updating, "step": self._step, "version": self._version,
                "test": bool(self._channel), "kept": self._safe and self._options["keep_queue"], "past": past, "earned": earned}

    def _greet(self):
        """What there is to say when the app opens. Only one message fits, so they are joined."""
        lost = "Your last folder isn't there, so files go to Downloads for now." if self._lost else ""
        arrived = recovery.arrived()
        # A copy from before 1.0 wrote this, and only knew the compared number.
        arrived = arrived.replace(f"Updated to version {self._compared}", f"Updated to version {self._version}", 1)
        news = " ".join(filter(None, (arrived, lost)))
        if news:  # stays on screen. The page itself adds how many downloads are waiting.
            self._queue.say(news, sticky=True)
        elif self._waiting:
            self._queue.say(("1 download from last time is" if self._waiting == 1 else
                             f"{self._waiting} downloads from last time are") + " waiting. Click Start all to go on.")

    # ---- history, stats, achievements ----

    def get_history(self, words="", before=None):
        return self._history.page(words, before)

    def get_gone(self, row_ids):
        """Which of these files aren't where they were saved. On its own, because a slow drive takes a while."""
        paths = {row_id: row["path"] for row_id in row_ids if (row := self._history.row(row_id))}
        missing = gone(set(paths.values()))
        return [row_id for row_id, path in paths.items() if path in missing]

    def get_stats(self):
        return self._history.stats()

    def get_achievements(self):
        return self._history.achievements()

    def show_past(self, row_id):
        self._show(self._there(self._past_path(row_id)))

    def play_past(self, row_id):
        self._play(self._there(self._past_path(row_id)))

    def _past_path(self, row_id):
        row = self._history.row(row_id)
        return row["path"] if row else ""

    def again_past(self, row_id):
        """Downloads it once more, to the folder where it was."""
        row = self._history.row(row_id)
        if row:
            self._again(self._bring_back, row)

    def _bring_back(self, row):
        self._queue.say("Added to the queue again.")
        if not self._queue.again(row):
            self._queue.say("That one can't be downloaded again. Paste its link instead.")

    def remove_past(self, row_id):
        self._written(self._history.remove(row_id))

    def clear_past(self):
        self._written(self._history.clear())

    def reset_past(self, history, stats, achievements):
        self._written(self._history.reset(history is True, stats is True, achievements is True))

    def keep_past(self, on):
        self._written(self._history.switch(on))

    def _written(self, worked):
        if not worked:
            self._queue.say("The history couldn't be saved. Is the disk full?")

    def pet(self):
        """True if this one earned the achievement."""
        return self._history.pet()

    def purr(self):
        """The cat comes out of its circle."""
        if time.monotonic() > self._purring:  # a purr that is still going on isn't started over
            self._purring = time.monotonic() + PURR
            self._petted = random.choice([sound for sound in PETS if sound != self._petted])
            self._sound(self._petted)

    # ---- sounds ----

    def _sound(self, name):
        if self._options["sounds"] and self._options["volume"]:
            play_sound(name, self._options["volume"])

    def laugh(self):
        self._sound("laugh")

    def song(self, item_id):
        """The address of a finished song for the player in the window, or "" (and a message) if it is gone."""
        path = self._saved(item_id)
        self._playing = item_id, path  # it goes on when its row is taken off the list
        return Path(os.path.abspath(path)).as_uri() if path else ""

    def song_part(self, item_id, start):
        """Ten seconds of the song in the player, for its bars: plain samples, 22050 a second. "" if there are none.

        The page can't be trusted to listen to what it plays itself: on some PCs it only hears silence."""
        playing, path = self._playing
        if playing != item_id or not path:
            return ""
        command = ["ffmpeg", "-v", "error", "-nostdin", "-ss", str(int(start)), "-t", "10.2", "-i", os.path.abspath(path),
                   "-vn", "-ac", "1", "-ar", "22050", "-f", "s16le", "-"]
        try:
            return b64encode(subprocess.run(command, capture_output=True, stdin=subprocess.DEVNULL, timeout=20).stdout).decode()
        except (OSError, subprocess.SubprocessError):
            return ""

    # ---- the settings page ----

    def get_options(self):
        return self._options

    def set_option(self, name, value):
        """Every change counts at once. Returns all of them, as they are now."""
        if possible(name, value):
            self._set_options({name: value})
            if name in ("sounds", "volume"):
                self._sound("ding")  # so that you hear what you picked
        return self._options

    def usual_options(self):
        self._set_options({name: usual for name, (usual, _) in OPTIONS.items()})
        return self._options

    def _set_options(self, changes):
        self._options = {**self._options, **changes}
        self._queue.limit = self._options["limit"] * 2**20
        self._remember(**changes)
        self._keep_queue()
        self._turns += 1

    def get_words(self, language):
        """English text -> the same in that language. {} for English itself."""
        try:
            words = json.loads((HERE / "languages" / f"{language}.json").read_text(encoding="utf-8")) if language in LANGUAGES[1:] else {}
        except (OSError, ValueError):  # then the app simply stays English
            words = {}
        return words if isinstance(words, dict) else {}

    def uninstall(self):
        """Closes the app and opens uninstall.bat. That one asks what goes, and removes nothing before a click there."""
        if self._updating:
            self._queue.say("Wait for the update to finish.")
        elif not (HERE / UNINSTALL).exists():
            self._queue.say("uninstall.bat isn't in the app's folder. To remove the app, delete that folder.")
        else:
            self._leaving = True
            self._window.destroy()

    # ---- the list for next time ----

    def _load_queue(self):
        """Puts back the list from last time. Nothing starts by itself."""
        self._kept, self._safe = [], True
        try:
            rows = json.loads(recovery.patiently(queue_file().read_bytes))
            self._queue.load_rows(rows)
            self._kept = list(rows)
        except PermissionError:  # another program holds it. Writing now would lose what is waiting in there.
            self._kept, self._safe = None, False
        except Exception:  # no list yet, or a damaged one: that must never keep the app from opening
            pass
        self._waiting = sum("state" not in row for row in self._queue.save_rows())  # the finished ones say so

    def _keep_queue(self):
        """Writes down the list, if that has changed. Unless that is switched off, but an update always gives the list back."""
        with self._saving:
            if self._kept is None:
                return
            rows = self._queue.save_rows() if self._options["keep_queue"] or self._reopen else []
            if rows != self._kept:
                was, self._safe = self._safe, write_json(queue_file(), rows)
                if self._safe:
                    self._kept = rows
                if self._safe != was:
                    self._turns += 1  # the page asks about this before it closes

    def keep_list(self):
        """The page asks this right before it closes. True if what isn't finished will be there next time."""
        self._keep_queue()
        return self._safe

    def _watch(self):
        """Looks after queue.json, the taskbar button and the sounds, also while the window is minimized."""
        native = self._window.native
        bar, handle = (taskbar, native.Handle.ToInt64()) if hasattr(native, "Handle") else (linux, native)
        kept, written, shown = None, 0, ("off", 0)
        busy = alarm = False
        rows = self._queue.snapshot()["items"]
        before = sum(row["state"] == "done" for row in rows)  # rows that were finished when this run of downloads began
        bad = 0  # and failed
        bell, ghost = Bell(rows), Ghost()
        while True:
            time.sleep(1)
            state, was_busy = self._queue.snapshot(), busy
            rows = state["items"]
            busy = any(row["state"] in UNFINISHED for row in rows)
            finished = sum(row["state"] in ("done", "failed") for row in rows)
            failed = sum(row["state"] == "failed" for row in rows)
            if was_busy and not busy:
                bar.flash(handle)
                alarm = failed > bad
            if sound := bell.hear(rows):
                self._sound(sound)
            elif (noise := ghost.stirs(self._options["schizo"])) and time.monotonic() > self._purring:
                self._sound(noise)
            before, bad = (min(before, finished), min(bad, failed)) if busy else (finished, failed)
            alarm = alarm and not busy and not in_front(handle)  # red until someone looks
            look = ("search", 0) if self._updating else ("error", 100) if alarm else run_share(rows, before)
            if look != shown:
                bar.progress(handle, *look)
                shown = look
            if state["revision"] != kept and time.monotonic() - written > 3:
                kept, written = state["revision"], time.monotonic()
                self._keep_queue()

    # ---- folder, theme, window ----

    def get_folder(self):
        return self._folder

    def choose_folder(self):
        kind = webview.FileDialog.FOLDER if hasattr(webview, "FileDialog") else webview.FOLDER_DIALOG
        picked = self._window.create_file_dialog(kind, directory=self._folder)
        if picked:
            self._folder = picked[0]
            self._remember(folder=self._folder)
            if self._lost:
                self._lost = False
                self._queue.say("")  # takes the line about the lost folder away
        return self._folder

    def open_folder(self):
        if not os.path.isdir(self._folder):
            self._queue.say("That folder isn't there. Click Browse to pick another one.")
            return
        try:
            open_file(self._folder)
        except OSError:
            self._queue.say("Windows couldn't open that folder.")

    def _saved(self, item_id):
        return self._there(self._queue.path_of(item_id))

    def _there(self, path):
        """The path of a saved file, or "" (and a message) if it is gone."""
        if path and not os.path.exists(path):
            self._queue.say("That file isn't there anymore. It was moved, renamed or deleted.")
            return ""
        return path

    def show_file(self, item_id):
        """Opens the folder of a finished download, with the file selected."""
        self._show(self._saved(item_id))

    def _show(self, path):
        if path:
            show_in_folder(path)

    def play_file(self, item_id):
        """Opens a finished download in the person's own player."""
        self._play(self._saved(item_id))

    def _play(self, path):
        if path.lower().endswith(PLAYABLE):
            try:
                open_file(path)
            except OSError:
                self._queue.say("Windows couldn't open that file. Use the folder button instead.")
        elif path:
            self._queue.say("That isn't a video or a song, so it wasn't opened. Use the folder button instead.")

    def open_page(self):
        if updater.REPO:
            webbrowser.open("https://github.com/" + updater.REPO)

    def _settings(self):
        try:
            return read_settings()
        except OSError:
            return {}

    def _remember(self, **changes):
        with self._saving:
            try:
                old = read_settings()
            except OSError:  # another program holds it. Writing now would lose everything else in it.
                self._queue.say("Your settings couldn't be saved. Try again in a moment.")
                return
            new = {**old, **changes}
            if new != old and not write_json(SETTINGS, new):
                self._queue.say("Your settings couldn't be saved. Is the disk full?")

    def get_theme(self):
        theme = self._settings().get("theme")
        return theme if theme in THEMES else DEFAULT_THEME

    def set_theme(self, theme):
        if theme in THEMES:
            self._history.used_themes(self.get_theme(), theme)
            self._remember(theme=theme)

    def get_cover(self):
        return self._settings().get("cover", True) is not False

    def set_cover(self, on):
        self._remember(cover=bool(on))

    def get_choices(self):
        """What was picked under Options last time. Anything this version doesn't know is left out."""
        return known(self._settings().get("choices"))

    def set_choices(self, choices):
        self._remember(choices=known(choices))

    def start_resize(self, edge):
        if os.name == "nt" and edge in EDGES:
            drag_edge(self._window, EDGES[edge])
        elif LINUX and edge in EDGES:
            linux.drag_edge(self._window.native, edge)

    def start_move(self):
        """Linux only: Windows has pywebview's own way for it."""
        if LINUX:
            linux.move(self._window.native)

    def switch_full(self):
        """Fills the screen (the taskbar stays visible), or goes back. Returns True if it is full now."""
        if os.name == "nt":
            self._before = fill_screen(self._window, self._before)
        elif LINUX:
            return linux.switch_full(self._window.native)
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
            self._turns += 1
        threading.Thread(target=self._update, daemon=True).start()

    def _tell(self, text):
        self._step = text
        self._turns += 1

    def _update(self):
        try:
            text, self._reopen = updater.run(self._tell)
        except Exception:
            text, self._reopen = "The update didn't work. Try again later.", False
        if self._reopen:
            self._tell(text)  # stays on screen only if the window can't close itself
            self._window.destroy()
            return
        self._queue.say(text, sticky=True)
        self._updating = False
        self._turns += 1


def possible(name, value):
    return name in OPTIONS and type(value) is type(OPTIONS[name][0]) and value in OPTIONS[name][1]


def known(choices):
    choices = choices if isinstance(choices, dict) else {}
    return {name: choices[name] for name, allowed in CHOICES.items() if choices.get(name) in allowed}


def read_settings():
    """{} if there is nothing useful in it. An OSError means that it is there, but can't be read right now."""
    try:
        data = json.loads(SETTINGS.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError, RecursionError):  # missing, damaged, or nothing but brackets
        return {}
    return data if isinstance(data, dict) else {}


def queue_file():
    return SETTINGS.with_name("queue.json")


def write_json(path, data):
    """False if it couldn't be saved. Even a crash halfway never leaves a broken file."""
    try:
        recovery.write(path, json.dumps(data).encode())
        return True
    except OSError:
        return False


def is_there(folder):
    """Gives up after two seconds: a network drive that is switched off can take half a minute to answer."""
    found = []
    look = threading.Thread(target=lambda: found.append(os.path.isdir(folder)), daemon=True)
    look.start()
    look.join(2)
    return found == [True]


def gone(paths):
    """Which of these files aren't there anymore. A drive that doesn't answer is asked only once."""
    drives = {path: os.path.splitdrive(path)[0] + os.sep for path in paths}
    answer = {drive for drive in set(drives.values()) if is_there(drive)}
    return {path for path in paths if drives[path] not in answer or not os.path.exists(path)}


def run_share(rows, before):
    """What the taskbar button shows: how much of this run is done. "before" rows were already finished."""
    left = [row for row in rows if row["state"] in UNFINISHED]
    now = next((row["percent"] for row in left if row["state"] in ("downloading", "processing")), None)
    finished = sum(row["state"] in ("done", "failed") for row in rows) - before
    if not left:
        return "off", 0
    if now is None and not finished:
        return "search", 0
    return "run", (finished * 100 + (now or 0)) // (finished + len(left))


class Bell:
    """One sound for a whole run of downloads, however long the list is."""

    def __init__(self, rows):
        self.over, self.heard = self.ended(rows), set()

    @staticmethod
    def ended(rows):
        return {row["id"]: row["state"] for row in rows if row["state"] not in UNFINISHED}

    def hear(self, rows):
        """The rows as they are now. Returns the sound to play, or "" if there is none."""
        was, self.over = self.over, self.ended(rows)
        self.heard |= {state for row_id, state in self.over.items() if was.get(row_id) != state}
        if len(self.over) < len(rows) or not self.heard:
            return ""
        heard, self.heard = self.heard, set()
        return "uhoh" if "failed" in heard else "" if "stopped" in heard else "ding"  # whoever presses Stop knows that it stopped


class Ghost:
    """Schizo mode: a noise every few minutes, never the same one twice in a row."""

    def __init__(self):
        self.next, self.last = None, ""

    def stirs(self, on):
        """The noise that is to be heard now, or "" for none. Asked every second."""
        now = time.monotonic()
        if not on:
            self.next = None
        elif self.next is None:
            self.next = now + random.uniform(40, 150)
        elif now >= self.next:
            self.next, self.last = now + random.uniform(150, 540), random.choice([noise for noise in NOISES if noise != self.last])
            return self.last
        return ""


def at_volume(name, volume):
    """The file of a sound that is this loud. Windows has no volume for one sound, so there is a copy for the last one that was picked."""
    original, usual = HERE / "sounds" / f"{name}.wav", OPTIONS["volume"][0]
    if volume == usual:
        return original
    folder = recovery.PRIVATE / "sounds"
    copy = folder / f"{name} {volume}.wav"
    if copy.exists():
        return copy
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob(f"{name} *.wav"):
        try:
            old.unlink()
        except OSError:  # it is being played
            pass
    with wave.open(str(original)) as file:
        shape, notes = file.getparams(), array("h", file.readframes(file.getnframes()))
    much = (volume / usual) ** 2  # half as far on the slider sounds about half as loud
    louder = array("h", (max(-32768, min(32767, round(note * much))) for note in notes))
    half = copy.with_suffix(".new")
    with wave.open(str(half), "wb") as file:
        file.setparams(shape)
        file.writeframes(louder.tobytes())
    os.replace(half, copy)
    return copy


def play_sound(name, volume=OPTIONS["volume"][0]):
    """Windows plays it, not the page, so it also comes on time from a minimized window."""
    if os.name != "nt" and not LINUX:
        return
    try:
        file = at_volume(name, volume)
    except (OSError, wave.Error, EOFError):
        file = HERE / "sounds" / f"{name}.wav"
    if LINUX:
        linux.play(file)
        return
    try:
        import winsound
        winsound.PlaySound(str(file), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    except (ImportError, RuntimeError):
        pass  # a PC without speakers


def in_front(handle):
    if LINUX and not isinstance(handle, int):
        return linux.in_front(handle)
    return os.name == "nt" and ctypes.windll.user32.GetForegroundWindow() == handle


def claim_queue():
    """Only one window looks after queue.json. Returns None if another one already does."""
    if LINUX:
        return linux.claim(queue_file().with_name("App data") / "queue.lock")
    if os.name != "nt":
        return True
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    name = f"MagickatDownloader-{zlib.crc32(os.path.normcase(queue_file()).encode()):08x}"
    mine = kernel32.CreateMutexW(None, False, name)
    if ctypes.get_last_error() == 183:  # it was there already
        kernel32.CloseHandle(wintypes.HANDLE(mine))
        return None
    return mine


def let_go(mine):
    """Before the app reopens itself, or the new window would think that this one is still there."""
    if os.name == "nt" and mine:
        ctypes.windll.kernel32.CloseHandle(wintypes.HANDLE(mine))
    elif hasattr(mine, "close"):
        mine.close()


def show_in_folder(path):
    if os.name == "nt":
        # As one text: Explorer wants the quotes around the path only.
        subprocess.Popen(f'explorer /select,"{os.path.abspath(path)}"')
    elif LINUX:
        linux.show_in_folder(path)


def open_file(path):
    if os.name == "nt":
        os.startfile(os.path.abspath(path))
    elif LINUX:
        linux.open_file(path)


def screen_size():
    if LINUX:
        return linux.screen_size()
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


def can_draw():
    """False on the few PCs without WebView2 (some Windows 10 and LTSC editions). The window would stay empty there."""
    if os.name != "nt":
        return True
    try:
        from webview.platforms import winforms
        return winforms.is_chromium
    except (ImportError, AttributeError):  # can't tell, so just try
        return True


def find_programs():
    """Setup adds FFmpeg and Deno to Windows' list of folders, but whatever was already open then, such as the
    Desktop, still hands out the old list. Reading it fresh here means that nobody has to restart the PC."""
    if os.name != "nt":
        if LINUX:
            linux.find_programs(sys.executable)
        return
    import winreg
    folders = os.environ.get("PATH", "").split(os.pathsep)
    for root, key in ((winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                      (winreg.HKEY_CURRENT_USER, "Environment")):
        try:
            with winreg.OpenKey(root, key) as opened:
                folders += os.path.expandvars(str(winreg.QueryValueEx(opened, "Path")[0])).split(os.pathsep)
        except OSError:
            pass  # that list doesn't exist on this PC
    os.environ["PATH"] = os.pathsep.join(dict.fromkeys(filter(None, folders)))


def main():
    """Returns True if the app should open again."""
    find_programs()
    if not can_draw():
        raise RuntimeError("Microsoft Edge WebView2 is missing")  # app.py says so, and that setup.bat helps
    api = Api()
    mine = claim_queue()
    if mine:
        api._load_queue()
    name = NAME
    if api._channel:  # so that it never gets mixed up with the normal app
        name += " TEST"
        taskbar.APP_ID += "." + api._channel.capitalize()
    page = Path(__file__).with_name("ui.html")
    if os.name == "nt":
        try:
            taskbar.identify()  # otherwise the taskbar files the window under "Python"
        except (AttributeError, OSError):
            pass
    ours = LINUX and linux.prepare(name)
    width, height = api._size()
    # Windows takes about that much off for its hidden frame.
    wider, higher = (0, 0) if ours else (16, 39)
    api._window = webview.create_window(
        name, url=page.as_uri(), js_api=api,  # as an address, so that a # in the folder does no harm
        width=width + wider, height=height + higher,
        min_size=SMALLEST, frameless=True, easy_drag=False,
        background_color="#101828" if api.get_theme() in DARK else "#ffffff",  # seen while it grows
    )
    if os.name == "nt":
        api._window.events.shown += lambda: describe_to_taskbar(api._window, name)
        api._window.events.shown += lambda: threading.Thread(target=api._watch, daemon=True).start()
    if ours:
        api._window.events.loaded += lambda: threading.Thread(target=api._watch, daemon=True).start()
        # Linux desktops also make a window full size on their own, for example when it is dragged to the top.
        api._window.events.maximized += lambda: api._window.evaluate_js("fullNow(true)")
        api._window.events.restored += lambda: api._window.evaluate_js("fullNow(false)")
    webview.start(icon=str(HERE / "logo.svg"), gui="qt") if ours else webview.start(icon=str(ICON))
    api._keep_queue()
    api._queue.close()
    api._history.flush()
    let_go(mine)
    if api._leaving:
        if LINUX:
            subprocess.Popen([sys.executable, str(HERE / UNINSTALL), "--window"], start_new_session=True, **linux.QUIET)
        else:
            open_file(HERE / UNINSTALL)
    return api._reopen
