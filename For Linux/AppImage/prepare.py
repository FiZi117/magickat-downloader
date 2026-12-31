"""Runs before the app at every start of the AppImage: puts the app's files in their folder and adds it to the app menu."""
import fcntl
import json
import os
import shutil
import sys
from pathlib import Path

INSIDE = Path(__file__).resolve().parent
HERE = Path(sys.argv[1])
PRIVATE = HERE / "App data"
SHARE = HERE.parent
ENTRY = SHARE / "applications/magickat-downloader.desktop"


def write(target, data):
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".new")
    temporary.write_bytes(data)
    os.replace(temporary, target)


def manifest(folder):
    try:
        return json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"version": "0", "files": {}}


def number(version):
    return [int(part) for part in version.split(".")]


def in_use():
    """An open window holds this file, and an unfinished update has a journal. Then nothing is replaced."""
    if any(PRIVATE.glob("update-*/journal.json")):
        return True
    for path in PRIVATE.glob("queue.lock"):
        with open(path) as file:
            try:
                fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                return True
    return False


def put_files():
    """Only the first time, and when this is another AppImage than last time. In between, the Update button may have
    brought something newer than what is in here, and that stays."""
    build, stamp = (INSIDE / "build.txt").read_text(), PRIVATE / "appimage.txt"
    if (HERE / "app.py").exists() and ((stamp.exists() and stamp.read_text() == build) or in_use()):
        return
    old, new = manifest(HERE), manifest(INSIDE / "app")
    if number(new["version"]) >= number(old["version"]):
        for name in old["files"]:
            if name not in new["files"] and ".." not in name.split("/"):
                (HERE / name).unlink(missing_ok=True)
        for name in [*new["files"], "manifest.json"]:
            write(HERE / name, (INSIDE / "app" / name).read_bytes())
        shutil.rmtree(PRIVATE / "venv", ignore_errors=True)  # the packages in here are newer
    if not (HERE / "settings.json").exists():
        write(HERE / "settings.json", (INSIDE / "app/settings.json").read_bytes())
    write(stamp, build.encode())


def point_python():
    """The app's Python is a link to the one in here, and that is somewhere else at every start."""
    folder, inside = PRIVATE / "venv", INSIDE / "usr/bin"
    link = folder / "bin/python"
    if link.exists() and in_use():
        return  # another window is open and uses its own
    (folder / "bin").mkdir(parents=True, exist_ok=True)
    (folder / "lib/python3.12/site-packages").mkdir(parents=True, exist_ok=True)
    write(folder / "pyvenv.cfg", f"home = {inside}\ninclude-system-site-packages = true\nversion = 3.12\n".encode())
    temporary = link.with_name("python.new")
    temporary.unlink(missing_ok=True)
    temporary.symlink_to(inside / "python3.12")
    os.replace(temporary, link)


def add_to_menu():
    """So that the app is in the menu and the taskbar finds its icon. Never touches the entry of a copy from the ZIP."""
    file = os.environ.get("APPIMAGE")
    if not file or (ENTRY.exists() and "X-Magickat-AppImage" not in ENTRY.read_text(encoding="utf-8")):
        return
    command = file
    for sign in '\\"`$':
        command = command.replace(sign, ("\\\\\\\\" if sign == "\\" else "\\\\" + sign))
    folder = str(HERE).replace("%", "%%")  # uninstall.py looks for this, to know that the entry is its own
    text = (INSIDE / "magickat-downloader.desktop").read_text(encoding="utf-8").replace(
        "Exec=AppRun", 'Exec="' + command.replace("%", "%%") + '"') + f"X-Magickat-AppImage={folder}/app.py\n"
    icon = SHARE / "icons/hicolor/scalable/apps/magickat-downloader.svg"
    if not icon.exists():
        write(icon, (INSIDE / "magickat-downloader.svg").read_bytes())
    if not ENTRY.exists() or ENTRY.read_text(encoding="utf-8") != text:
        write(ENTRY, text.encode())


try:
    HERE.mkdir(parents=True, exist_ok=True)
    put_files()
    point_python()
except OSError as error:
    sys.path.insert(0, str(INSIDE / "app"))
    import linux
    linux.tell(f"Magickat Downloader couldn't start, because its folder can't be written. Is the disk full?\n\n{HERE}\n({error})")
    sys.exit(1)
try:
    add_to_menu()
except OSError:
    pass  # only the menu would suffer
