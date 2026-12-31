"""Removes the app from Linux, after asking. uninstall.sh starts it in the terminal, the app itself with --window."""
import json
import os
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SHARE = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
ENTRY = SHARE / "applications/magickat-downloader.desktop"
ICON = SHARE / "icons/hicolor/scalable/apps/magickat-downloader.svg"
PERSONAL = ("settings.json", "queue.json", "history.json")
KEPT = ("Your downloads are always kept. FFmpeg and Qt stay installed too, because other programs may use them. "
        "You can remove those with your package manager.")
if os.environ.get("APPIMAGE"):  # there they are inside that one file
    KEPT = "Your downloads are always kept. Afterwards you can delete the AppImage file itself."


def is_open():
    """The app holds this file as long as its window is open."""
    import fcntl
    for path in (HERE / "App data").glob("queue.lock"):
        with open(path) as file:
            try:
                fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                return True
    return False


def remove(personal):
    """Only the app's own files. Anything else in this folder is kept."""
    names = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))["files"]
    if ENTRY.exists() and str(HERE).replace("%", "%%") + "/app.py" in ENTRY.read_text(encoding="utf-8"):  # not that of another copy
        ENTRY.unlink()
        ICON.unlink(missing_ok=True)
    for name in [*names, *(PERSONAL if personal else ())]:
        path = HERE / name
        if ".." in name.split("/") or not path.parent.resolve().is_relative_to(HERE):
            continue
        path.unlink(missing_ok=True)
        empty(path.parent)
    shutil.rmtree(HERE / "App data", ignore_errors=True)
    (HERE / "manifest.json").unlink()
    empty(HERE, HERE.parent)


def empty(folder, until=HERE):
    """Takes away folders with nothing left in them."""
    while folder != until:
        try:
            folder.rmdir()
        except OSError:
            return
        folder = folder.parent


def in_terminal():
    print(f"This removes Magickat Downloader from:\n  {HERE}\n{KEPT}\n")
    if not re.match("(?i)y", input("Remove it? [y/N] ")):
        return print("Nothing was removed.")
    personal = bool(re.match("(?i)y", input("Also remove your settings and history? [y/N] ")))
    if is_open():
        return print("Magickat Downloader is open. Close it first, then run this again.")
    remove(personal)
    print("Magickat Downloader has been removed.")


def in_window():
    from PyQt6.QtWidgets import QApplication, QCheckBox, QMessageBox
    app = QApplication(["magickat-downloader"])
    box = QMessageBox(QMessageBox.Icon.Question, "Remove Magickat Downloader", "Remove Magickat Downloader?")
    box.setInformativeText(KEPT)
    settings = QCheckBox("Also remove my settings and history")
    settings.setChecked(True)
    box.setCheckBox(settings)
    yes = box.addButton("Remove", QMessageBox.ButtonRole.DestructiveRole)
    box.setDefaultButton(box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole))
    box.exec()
    if box.clickedButton() is not yes:
        return
    if is_open():
        text = "Another Magickat Downloader window is open. Close it first, then try again."
    else:
        try:
            remove(settings.isChecked())
            text = "Magickat Downloader has been removed."
        except (OSError, ValueError, KeyError) as error:
            text = f"The app couldn't be removed completely.\n\n({error})"
    QMessageBox.information(None, "Magickat Downloader", text)


if __name__ == "__main__":
    in_window() if "--window" in sys.argv else in_terminal()
