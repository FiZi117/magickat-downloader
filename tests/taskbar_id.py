from common import *
import sys, ctypes, uuid
import taskbar, window as app
from ctypes import c_void_p, c_int32, c_uint32, POINTER, sizeof
got, released = [], []
def set_value(this, key, value):
    k, v = key.contents, value.contents
    got.append((str(uuid.UUID(bytes_le=bytes(k.family))), k.number, v.type, v.text)); return 0
def release(this): released.append(1); return 0
SET = ctypes.CFUNCTYPE(c_int32, c_void_p, POINTER(taskbar.KEY), POINTER(taskbar.VALUE))(set_value)
REL = ctypes.CFUNCTYPE(c_uint32, c_void_p)(release)
table = (c_void_p * 8)(); table[2] = ctypes.cast(REL, c_void_p); table[6] = ctypes.cast(SET, c_void_p)
obj = c_void_p(ctypes.addressof(table))
asked = {}
class Shell:
    def SHGetPropertyStoreForWindow(self, hwnd, iid, out):
        asked['hwnd'] = hwnd.value; asked['iid'] = str(uuid.UUID(bytes_le=bytes(iid._obj)))
        out._obj.value = ctypes.addressof(obj); return 0
    def SetCurrentProcessExplicitAppUserModelID(self, x): asked['app'] = x
class Win: pass
windll = Win(); windll.shell32 = Shell(); windll.ole32 = Win(); windll.ole32.CoInitialize = lambda x: 0
ok = []
def check(label, cond, extra=''): ok.append(cond); print(('PASS ' if cond else 'FAIL ') + label, extra)
check('structure sizes match 64-bit Windows', (sizeof(taskbar.GUID), sizeof(taskbar.KEY), sizeof(taskbar.VALUE)) == (16, 20, 24), (sizeof(taskbar.GUID), sizeof(taskbar.KEY), sizeof(taskbar.VALUE)))
ctypes.windll = windll
window = Win(); window.native = Win(); window.native.Handle = Win(); window.native.Handle.ToInt64 = lambda: 123456
taskbar.identify(); app.describe_to_taskbar(window)
check('process ID set', asked.get('app') == 'MagickatDownloader.App')
check('asks for the right window and interface', asked.get('hwnd') == 123456 and asked.get('iid') == '886d8eeb-8cf2-4446-8d02-cdba1dbdcf99', asked)
check('four settings, ID last', [g[1] for g in got] == [2, 3, 4, 5] and all(g[0] == '9f4c2855-9f79-4b39-a8d0-e1d42de1d5f3' and g[2] == 31 for g in got), got)
for g in got: print('     ', g[1], g[3])
check('released', released == [1])
window.native = None
try: app.describe_to_taskbar(window); check('a failure never stops the app', True)
except Exception as e: check('a failure never stops the app', False, e)
# start-up wiring
calls = {}
class Event(list):
    def __iadd__(self, what): self.append(what); return self
class FakeView:
    screens = ['the first screen', 'the second one']
    def create_window(self, *a, **k): w = Win(); w.events = Win(); w.events.shown, w.events.closing = Event(), Event(); calls['win'] = k; return w
    def start(self, **k): calls['start'] = k
app.webview = FakeView(); app.main()
check('window starts with the cat icon', calls['start'].get('icon', '').endswith('logo.icns' if app.MAC else 'logo.ico') and app.ICON.exists(), calls['start'])
extra = 0 if os.name != 'nt' else 16
check('window has the right size and screen', calls['win']['width'] == app.SIZE[0] + extra and calls['win']['screen'] == ('the first screen' if app.MAC else None), calls['win'])
print(sum(ok), 'of', len(ok), 'passed')
