"""Windows only: gives the app its own taskbar identity, so it isn't treated as "Python"."""
import ctypes
import uuid
from ctypes import POINTER, Structure, byref, c_int32, c_ubyte, c_uint16, c_uint32, c_void_p, c_wchar_p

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
