"""Makes changing the app's own files safe. Standard library only.

Before an update touches anything, the old files are copied and a journal is written.
As long as the journal exists, the old version can be put back:
- "swapping": the update was cut off halfway (a power cut), so the next start undoes it.
- "new": all files are in place, but the new version hasn't shown its window yet.
"""
import json
import os
import shutil
import subprocess
import sys
import time
import zlib
from contextlib import contextmanager
from pathlib import Path

MAC = sys.platform == "darwin"
COMPUTER, SETUP = ("Mac", "setup.command") if MAC else ("PC", "setup.bat")  # for messages

HERE = Path(__file__).resolve().parent
PRIVATE = Path(os.environ.get("LOCALAPPDATA")
               or Path.home() / ("Library/Application Support" if MAC else ".cache")) / "MagickatDownloader"
# Each copy of the app gets its own, in case someone has two.
_KEY = f"update-{zlib.crc32(os.path.normcase(HERE).encode()):08x}"
WORK = PRIVATE / _KEY
NEW, OLD, JOURNAL = WORK / "new", WORK / "old", WORK / "journal.json"
LOCK, NOTE = PRIVATE / f"{_KEY}.lock", PRIVATE / f"{_KEY}.txt"
TEMPORARY = ".updating"
PATIENCE = 60  # seconds a new version gets to show its window


# ---- small, careful file work ----

def patiently(action, *args):
    """OneDrive and antivirus programs hold on to files for a moment, so try for a few seconds."""
    for attempt in range(15):
        try:
            return action(*args)
        except PermissionError:
            if attempt == 14:
                raise
            time.sleep(0.3)


def write(target, data):
    """The target is always the whole old file or the whole new one, even after a power cut."""
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + TEMPORARY)
    with open(temporary, "wb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
    if os.name != "nt" and target.suffix == ".command":
        os.chmod(temporary, 0o755)  # a Mac only opens these with a double-click if they may be run
    if os.name == "nt" and target.exists():
        os.chmod(target, 0o666)  # Windows won't replace a read-only file
    patiently(os.replace, temporary, target)


def remove(target):
    """Deletes a file, and its folder if nothing else is in there."""
    if target.exists():
        if os.name == "nt":
            os.chmod(target, 0o666)
        patiently(os.remove, target)
    for folder in target.parents:
        if folder == HERE or not folder.is_relative_to(HERE):
            break
        try:
            folder.rmdir()
        except OSError:
            break


@contextmanager
def lock(wait=0):
    """Gives True to one window at a time. The system lets go of it when the app closes or crashes."""
    PRIVATE.mkdir(parents=True, exist_ok=True)
    with open(LOCK, "a+b") as file:
        until, mine = time.monotonic() + wait, False
        while not mine:
            try:
                _grab(file, True)
                mine = True
            except OSError:
                if time.monotonic() >= until:
                    break
                time.sleep(0.2)
        try:
            yield mine
        finally:
            if mine:
                _grab(file, False)


def _grab(file, on):
    if os.name == "nt":
        import msvcrt
        file.seek(0)
        msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK if on else msvcrt.LK_UNLCK, 1)
    else:
        import fcntl
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB if on else fcntl.LOCK_UN)


# ---- the journal ----

def journal():
    try:
        data = json.loads(JOURNAL.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("state") in ("swapping", "new") else None


def write_journal(**data):
    write(JOURNAL, json.dumps(data).encode())


def clear():
    """The journal goes first: without it, the rest is only leftovers."""
    if JOURNAL.exists():
        patiently(os.remove, JOURNAL)
    shutil.rmtree(WORK, ignore_errors=True)


def undo(entry):
    """Puts every file back as it was before the update."""
    for path in entry["changed"]:
        target, backup = HERE / path, OLD / path
        target.with_name(target.name + TEMPORARY).unlink(missing_ok=True)
        if not backup.exists():  # the update added this file
            remove(target)
        elif not target.exists() or target.read_bytes() != backup.read_bytes():
            write(target, backup.read_bytes())
    clear()


# ---- starting the app ----

def start():
    """Runs before anything else. True means the old version was just put back."""
    if not journal():
        return False
    try:
        with lock(wait=30) as mine:
            entry = journal()
            if not mine or not entry:
                return False
            if entry["state"] == "swapping":
                undo(entry)
                leave_note(f"The update was interrupted, so you still have {entry['old']}. Click Update to try again.")
                return True
            if not entry.get("tried"):
                write_journal(**{**entry, "tried": time.time()})
            elif abs(time.time() - entry["tried"]) > PATIENCE:
                return _back(entry)
    except (OSError, KeyError):
        pass  # try to open anyway; the journal is still there for the next start
    return False


def give_up():
    """Called when the app crashes while starting. True if that was a new version and it is gone now."""
    try:
        with lock(wait=5) as mine:
            entry = journal()
            return bool(mine and entry and entry["state"] == "new" and _back(entry))
    except (OSError, KeyError):
        return False


def _back(entry):
    undo(entry)
    leave_note(f"Version {entry['new']} didn't start on this {COMPUTER}, so {entry['old']} is back.")
    return True


def arrived():
    """Called when the window works: a new version is now here to stay. Returns what to say, if anything."""
    entry = journal()
    try:
        if entry and entry["state"] == "new":
            clear()
            return entry.get("note", "")
        text = NOTE.read_text(encoding="utf-8")
        NOTE.unlink()
        return text
    except OSError:
        return ""


def leave_note(text):
    """Something to say after the app has reopened."""
    try:
        write(NOTE, text.encode("utf-8"))
    except OSError:
        pass


def launch(*args):
    """Opens the app again. Call this last, right before this one ends."""
    command = [sys.executable, str(HERE / "app.py")]
    launcher = os.environ.get("MAGICKAT_LAUNCHER", "")
    if MAC and os.path.isfile(launcher) and os.access(launcher, os.X_OK):
        command = [launcher]  # the app itself, so that the Dock doesn't show "Python"
    subprocess.Popen([*command, *args], cwd=HERE, close_fds=True, start_new_session=MAC,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
