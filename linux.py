"""Everything that talks to Linux itself: the window, the taskbar, sounds, files. On Windows nothing in here is used.

The window is drawn by Qt WebEngine, which is Chromium, like WebView2 on Windows. That way every theme looks the same.
"""
import os
import shutil
import subprocess
import threading
import time
from pathlib import Path

ID = "magickat-downloader"  # the same as in setup.sh and uninstall.py: this is how the taskbar finds the icon
QUIET = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
_app = _caller = _playing = None


# ---- the window ----

def prepare(name):
    """Call this first, from the main thread. False if Qt isn't there, and then no window can open either."""
    global _app, _caller
    # Many systems also have Qt 5, whose browser part is from 2020 and draws the page wrong. Without this, that one wins.
    os.environ["QT_API"], os.environ["FORCE_QT_API"] = "pyqt6", "1"
    try:
        import PyQt6.QtWebEngineWidgets  # Qt wants its browser part loaded before the app begins
        from qtpy import QtCore, QtGui, QtWidgets
        import webview.platforms.qt
    except ImportError:
        return False
    QtGui.QGuiApplication.setDesktopFileName(ID)
    # Chromium locks its page away in a sandbox. Some systems, such as Ubuntu, only allow that to programs they know, and an
    # AppImage isn't one. Without this the window wouldn't open there. The app shows only its own page.
    if os.environ.get("APPIMAGE") and not _may_lock_away():
        os.environ["QTWEBENGINE_DISABLE_SANDBOX"] = "1"
    _app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([ID])
    _app.setApplicationDisplayName(name)

    class Caller(QtCore.QObject):
        asked = QtCore.Signal(object)

        def __init__(self):
            super().__init__()
            self.asked.connect(self.answer, QtCore.Qt.ConnectionType.QueuedConnection)

        def answer(self, action):
            action()

    _caller = Caller()
    return True


def _may_lock_away():
    for name, never in (("kernel/apparmor_restrict_unprivileged_userns", "1"), ("kernel/unprivileged_userns_clone", "0"),
                        ("user/max_user_namespaces", "0")):
        try:
            if Path("/proc/sys", name).read_text().strip() == never:
                return False
        except OSError:
            pass  # this system has no such rule
    return True


def _on_window_thread(action, wait=False):
    """Windows may only be touched from the main thread."""
    done, answer = threading.Event(), []

    def run():
        try:
            answer.append(action())
        finally:
            done.set()

    _caller.asked.emit(run)
    if wait:
        done.wait(5)
        return answer[0] if answer else None


def screen_size():
    if not _app:
        return 10_000, 10_000
    area = _app.primaryScreen().availableGeometry()  # without the taskbar
    return area.width(), area.height()


def _held():
    from qtpy.QtCore import Qt
    return bool(_app.mouseButtons() & Qt.MouseButton.LeftButton)  # after a quick click the button is already up again


def move(native):
    """The desktop itself moves the window along with the mouse. Wayland allows nothing else."""
    _on_window_thread(lambda: _held() and native.windowHandle().startSystemMove())


def drag_edge(native, edge):
    from qtpy.QtCore import Qt
    sides = {"n": Qt.Edge.TopEdge, "e": Qt.Edge.RightEdge, "s": Qt.Edge.BottomEdge, "w": Qt.Edge.LeftEdge}
    wanted = [sides[letter] for letter in edge]
    edges = wanted[0] | wanted[1] if len(wanted) == 2 else wanted[0]
    _on_window_thread(lambda: _held() and native.windowHandle().startSystemResize(edges))


def minimize(native):
    """Tiling desktops such as Hyprland and Sway have no minimizing. The window stays, but its page would go black."""
    def show():
        if not native.isMinimized():
            native.webview.page().setVisible(True)

    def hide():
        native.showMinimized()
        if _app.platformName() == "wayland":
            from qtpy.QtCore import QTimer
            QTimer.singleShot(300, show)

    _on_window_thread(hide)


def switch_full(native):
    """True if the window is full size now."""
    def switch():
        full = is_full()
        native.showNormal() if full else native.showMaximized()
        return not full

    def is_full():
        return native.isMaximized() or native.isFullScreen()

    if not _on_window_thread(switch, wait=True):
        return False
    # Tiling desktops don't maximize windows, but they do have a real full screen.
    if _app.platformName() == "wayland":
        time.sleep(.4)
        if not _on_window_thread(is_full, wait=True):
            _on_window_thread(native.showFullScreen, wait=True)
            time.sleep(.4)
    return bool(_on_window_thread(is_full, wait=True))


def watch_full(native, tell):
    """Desktops also make a window full size on their own, for example when it is dragged to the top."""
    from qtpy.QtCore import QTimer

    def look():
        full = native.isMaximized() or native.isFullScreen()
        threading.Thread(target=tell, args=(full,), daemon=True).start()

    def changed(_):
        QTimer.singleShot(50, look)  # right now, the window itself doesn't know yet

    _on_window_thread(lambda: native.windowHandle().windowStateChanged.connect(changed))


def in_front(native):
    return bool(_app) and native.isActiveWindow()


# ---- the taskbar ----

def flash(native):
    _on_window_thread(lambda: _app.alert(native))


def progress(native, state, percent=0):
    """KDE, Ubuntu's dock and a few others show this on the button. The rest simply ignore it."""
    def send():
        try:
            from qtpy.QtDBus import QDBusConnection, QDBusMessage
            message = QDBusMessage.createSignal("/", "com.canonical.Unity.LauncherEntry", "Update")
            message.setArguments([f"application://{ID}.desktop", {
                "progress": percent / 100, "progress-visible": state in ("run", "search"), "urgent": state == "error"}])
            QDBusConnection.sessionBus().send(message)
        except Exception:
            pass  # only a decoration

    _on_window_thread(send)


# ---- sounds ----

def play(file):
    """One sound at a time, like on Windows: a new one ends the one before."""
    global _playing
    if _playing and _playing.poll() is None:
        _playing.terminate()
    for command in (["pw-play"], ["paplay"], ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"], ["aplay", "-q"]):
        if shutil.which(command[0]):
            _playing = subprocess.Popen([*command, str(file)], **QUIET)
            return


# ---- files ----

def downloads():
    """The Downloads folder, which has another name in other languages."""
    try:
        found = subprocess.run(["xdg-user-dir", "DOWNLOAD"], capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        found = ""
    usual = Path.home() / "Downloads"
    return found if os.path.isabs(found) and Path(found) != Path.home() else str(usual)


def open_file(path):
    """Also opens a folder. Raises OSError if nothing on this computer can open it."""
    # What was arranged for our own window is not for the program that opens now.
    usual = {name: value for name, value in os.environ.items() if not name.startswith(("QTWEBENGINE_", "QT_API", "FORCE_QT_API"))}
    opening = subprocess.Popen(["xdg-open", os.path.abspath(path)], env=usual, start_new_session=True, **QUIET)
    try:
        code = opening.wait(4)
    except subprocess.TimeoutExpired:
        return  # on some desktops it only ends together with the player
    if code:
        raise OSError(f"xdg-open said {code}")


def show_in_folder(path):
    """Opens the folder with the file selected, or just the folder if the file manager can't do that."""
    path = Path(os.path.abspath(path))
    place = "org.freedesktop.FileManager1"
    try:
        subprocess.run(["gdbus", "call", "--session", "--timeout", "5", "--dest", place, "--object-path", "/org/freedesktop/FileManager1",
                        "--method", f"{place}.ShowItems", f"['{path.as_uri()}']", ""], check=True, timeout=8, **QUIET)
    except (OSError, subprocess.SubprocessError):
        try:
            open_file(path.parent)
        except OSError:
            pass


# ---- starting and leaving ----

def find_programs(python):
    """Deno comes with the app's Python packages, so it is beside the app's own Python."""
    folder, now = str(Path(python).parent), os.environ.get("PATH", "")
    if folder not in now.split(os.pathsep):
        os.environ["PATH"] = os.pathsep.join(filter(None, (now, folder)))


def claim(path):
    """An open file that no other window can have at the same time, or None if one already does."""
    import fcntl
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        file = open(path, "w")
    except OSError:
        return True  # can't tell, so just go on
    try:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return file
    except OSError:
        file.close()
        return None


def advice(text):
    """The same advice as on Windows, but with what helps here."""
    if os.environ.get("APPIMAGE"):
        return text.replace("run setup.bat in the app's folder", "download the newest AppImage")
    return text.replace("setup.bat", "setup.sh").replace("in the app's folder", "in the \"For Linux\" folder of the app")


def tell(text):
    """A plain message, for when there is no window of our own to say it in."""
    print(text)
    for command in (["zenity", "--info", "--no-markup", "--title=Magickat Downloader", f"--text={text}"],
                    ["kdialog", "--title", "Magickat Downloader", "--msgbox", text],
                    ["xmessage", "-center", text]):
        if shutil.which(command[0]):
            subprocess.run(command, **QUIET)
            return
