"""Starts Magickat Downloader. The window is window.py, the queue is downloader.py.

Keep this file and recovery.py small and boring: together they put the old version
back when an update goes wrong, so they have to work even when nothing else does.
"""
import ctypes
import os
import subprocess
import sys

sys.dont_write_bytecode = True  # keeps a __pycache__ folder out of the app folder

# Without a console (pythonw) there is no stdout.
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

import recovery


def tell(text):
    """A plain system message, for when there is no window of our own to say it in."""
    if os.name == "nt":
        ctypes.windll.user32.MessageBoxW(None, text, "Magickat Downloader", 0x40)
    elif sys.platform == "darwin":
        subprocess.run(["osascript", "-e", "on run words", "-e", "activate", "-e",
                        'display alert "Magickat Downloader" message (item 1 of words)', "-e", "end run", text],
                       capture_output=True, stdin=subprocess.DEVNULL)
    else:
        print(text)


def repair():
    """Downloads the Python packages again, for example after a power cut during an update."""
    tell("Some parts of the app are missing. Click OK to download them again.\n"
         "It takes a minute or two, then the app opens by itself.")
    command = [sys.executable, "-m", "pip", "install", "--force-reinstall",
               "-r", str(recovery.HERE / "requirements.txt")]
    return subprocess.run(command, capture_output=True, stdin=subprocess.DEVNULL,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode == 0


def main():
    if "--check" in sys.argv:  # an update tries a new version this way before installing it
        import updater
        import window
        updater.check_folder()
        return
    if recovery.start():
        recovery.launch()  # the old version is back, so begin again with its files
        return
    try:
        import window
        reopen = window.main()
    except Exception as error:
        if recovery.give_up():
            recovery.launch()
        elif isinstance(error, ImportError) and "--repaired" not in sys.argv and repair():
            recovery.launch("--repaired")
        else:
            place = recovery.HERE if sys.platform == "darwin" else "the app's folder"
            tell(f"Magickat Downloader couldn't start. Check your internet, then run {recovery.SETUP} "
                 f"in {place}. It won't touch your downloads.\n\n({error})")
        return
    if reopen:
        recovery.launch()


if __name__ == "__main__":
    main()
    if sys.platform == "darwin":
        os._exit(0)  # the closed window can leave a thread waiting forever, and with it a dead app in the Dock
