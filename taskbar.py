"""Windows only: gives the app its own taskbar identity, so it isn't treated as "Python"."""
import ctypes
import uuid
from ctypes import (POINTER, Structure, byref, c_int32, c_ubyte, c_uint16, c_uint32, c_uint64, c_void_p,
                    c_wchar_p, sizeof)

APP_ID = "MagickatDownloader.App"
_CALL = getattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE)


class GUID(Structure):
    _fields_ = [("a", c_uint32), ("b", c_uint16), ("c", c_uint16), ("d", c_ubyte * 8)]


class KEY(Structure):
    _fields_ = [("family", GUID), ("number", c_uint32)]


class VALUE(Structure):  # Windows calls this a PROPVARIANT; ours always holds text
    _fields_ = [("type", c_uint16), ("r1", c_uint16), ("r2", c_uint16), ("r3", c_uint16),
                ("text", c_wchar_p), ("spare", c_void_p)]


def _guid(text):
    return GUID.from_buffer_copy(uuid.UUID(text).bytes_le)


def identify():
    """Call before the window opens."""
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)


def make_pinnable(hwnd, command, name, icon, shell32=None):
    """Tells Windows how to start the app again if its taskbar button gets pinned."""
    shell32 = shell32 or ctypes.windll.shell32
    store = c_void_p()
    interface = _guid("886d8eeb-8cf2-4446-8d02-cdba1dbdcf99")  # IPropertyStore
    if shell32.SHGetPropertyStoreForWindow(c_void_p(hwnd), byref(interface), byref(store)) != 0:
        return False
    methods = ctypes.cast(store, POINTER(POINTER(c_void_p))).contents
    release = _CALL(c_uint32, c_void_p)(methods[2])
    set_value = _CALL(c_int32, c_void_p, POINTER(KEY), POINTER(VALUE))(methods[6])
    family = _guid("9f4c2855-9f79-4b39-a8d0-e1d42de1d5f3")  # taskbar settings
    done = True
    # 2: how to start it, 3: icon, 4: name, 5: the ID (Windows wants that one last)
    for number, text in ((2, command), (3, icon), (4, name), (5, APP_ID)):
        value = VALUE(31, 0, 0, 0, text, None)  # 31 means Unicode text
        done = set_value(store, byref(KEY(family, number)), byref(value)) == 0 and done
    release(store)
    return done


STATES = {"off": 0, "search": 1, "run": 2, "error": 4}  # Windows' own numbers for them


def progress(hwnd, state, percent=0):
    """Shows the download on the app's taskbar button. Any thread may call this. Returns True if Windows took it."""
    done = False
    try:
        ole32, bar = ctypes.windll.ole32, c_void_p()
        ready = ole32.CoInitializeEx(None, 2) >= 0  # every thread has to do this for itself
        try:
            maker, interface = (_guid(text) for text in ("56fdf344-fd6d-11d0-958a-006097c9a090",
                                                         "ea1afb91-9e28-4b86-90e9-9e9f8a5eefaf"))  # ITaskbarList3
            if ole32.CoCreateInstance(byref(maker), None, 1, byref(interface), byref(bar)) != 0:
                return False
            methods = ctypes.cast(bar, POINTER(POINTER(c_void_p))).contents
            release = _CALL(c_uint32, c_void_p)(methods[2])
            start = _CALL(c_int32, c_void_p)(methods[3])
            set_value = _CALL(c_int32, c_void_p, c_void_p, c_uint64, c_uint64)(methods[9])
            set_state = _CALL(c_int32, c_void_p, c_void_p, c_int32)(methods[10])
            try:
                done = start(bar) == 0 and set_state(bar, hwnd, STATES[state]) == 0
                if done and state in ("run", "error"):
                    # an error has no percentage of its own, so then the whole button turns red
                    share = max(0, min(int(percent), 100)) or (100 if state == "error" else 0)
                    done = set_value(bar, hwnd, share, 100) == 0
            finally:
                release(bar)
        finally:
            if ready:
                ole32.CoUninitialize()
    except Exception:
        done = False  # only the taskbar misses something
    return done


class FLASH(Structure):  # Windows calls this a FLASHWINFO
    _fields_ = [("size", c_uint32), ("window", c_void_p), ("what", c_uint32), ("times", c_uint32), ("pause", c_uint32)]


def flash(hwnd):
    """Blinks the taskbar button once, unless the person is looking at the app anyway."""
    try:
        user32 = ctypes.windll.user32
        if user32.GetForegroundWindow() != hwnd:
            user32.FlashWindowEx(byref(FLASH(sizeof(FLASH), hwnd, 2, 1, 0)))  # 2: only the taskbar button
    except Exception:
        pass
