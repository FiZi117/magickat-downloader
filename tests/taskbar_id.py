from common import *
import sys, ctypes, uuid
import taskbar, window as app
from ctypes import c_void_p, c_int32, c_uint32, c_uint64, POINTER, sizeof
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
# the progress on the taskbar button: again a stand-in for Windows' object that writes down what it is told
told, asked = [], {}
W = c_void_p(123456).value
F = lambda answer, *kinds: lambda f: ctypes.CFUNCTYPE(answer, c_void_p, *kinds)(f)
freed = F(c_uint32)(lambda this: told.append('released') or 0)
begin = F(c_int32)(lambda this: asked.get('begin', 0))
value = F(c_int32, c_void_p, c_uint64, c_uint64)(lambda this, hwnd, now, all_: told.append((hwnd, 'value', now, all_)) or 0)
state = F(c_int32, c_void_p, c_int32)(lambda this, hwnd, what: told.append((hwnd, 'state', what)) or 0)
line = (c_void_p * 21)()
for at, f in ((2, freed), (3, begin), (9, value), (10, state)): line[at] = ctypes.cast(f, c_void_p)
button = c_void_p(ctypes.addressof(line))
class Ole:
    def CoInitializeEx(self, _, how): told.append('ready'); return asked.get('ready', 0)
    def CoUninitialize(self): told.append('over')
    def CoCreateInstance(self, kind, outer, where, iid, out):
        asked['made'] = [str(uuid.UUID(bytes_le=bytes(x._obj))) for x in (kind, iid)]
        out._obj.value = ctypes.addressof(button); return asked.get('create', 0)
windll.ole32 = Ole()
def show(*what): told.clear(); done = taskbar.progress(W, *what); return done, [t for t in told if type(t) is tuple], told[0] == 'ready' and told[-2:] == ['released', 'over']
check('taskbar: asks for the right object', show('off') and asked['made'] == ['56fdf344-fd6d-11d0-958a-006097c9a090', 'ea1afb91-9e28-4b86-90e9-9e9f8a5eefaf'], asked)
looks = {what: show(*what) for what in (('off',), ('search',), ('run', 40), ('run', 0), ('run', 250), ('error',), ('error', 30))}
s, v = lambda n: (W, 'state', n), lambda n: (W, 'value', n, 100)
check('taskbar: off, search, run and error', [x[1] for x in looks.values()] == [[s(0)], [s(1)], [s(2), v(40)], [s(2), v(0)], [s(2), v(100)], [s(4), v(100)], [s(4), v(30)]], looks)
check('taskbar: says that it worked, and lets go every time', all(x[0] is True and x[2] for x in looks.values()))
asked['ready'] = -2147417850  # this thread already belongs to somebody who chose another way
told.clear(); check('taskbar: leaves a thread that somebody else set up as it is', taskbar.progress(W, 'run', 5) and told[-1] == 'released', told); asked.pop('ready')
asked['begin'] = -2147467263; check('no taskbar: nothing happens', show('run', 5) == (False, [], True), told); asked.pop('begin')
told.clear(); asked['create'] = -1; check('no such object: nothing happens', taskbar.progress(W, 'run', 5) is False and told == ['ready', 'over'], told); asked.pop('create')
check('nonsense never raises', not any(taskbar.progress(*x) for x in ((W, 'what'), (W, 'run', 'x'), (W, None), (W, 'run', None))) and told[-1] == 'over', told)
windll.ole32 = None; check('nor does a missing Windows', taskbar.progress(W, 'run', 5) is False)
blinks = []
class User:
    front = 7
    def GetForegroundWindow(self): return self.front
    def FlashWindowEx(self, how): f = how._obj; blinks.append((f.size, f.window, f.what, f.times, f.pause)); return 0
windll.user32 = User(); taskbar.flash(W); check('blinks once, only the button', blinks == [(32, W, 2, 1, 0)], blinks)
User.front = W; taskbar.flash(W); check('but not while you look at the app', len(blinks) == 1, blinks)
windll.user32 = None; check('and never raises', taskbar.flash(W) is None and taskbar.flash(None) is None)
# start-up wiring
calls = {}
class Event:
    def __iadd__(self, f): return self
class FakeView:
    def create_window(self, *a, **k): w = Win(); w.events = Win(); w.events.shown = w.events.closing = w.events.closed = w.events.loaded = Event(); calls['win'] = k; return w
    def start(self, **k): calls['start'] = k
app.SETTINGS = TMP/'taskbar_settings.json'; app.SETTINGS.unlink(missing_ok=True)  # and no list from last time
windll.kernel32 = Win(); windll.kernel32.CloseHandle = lambda handle: 1
app.webview = FakeView(); app.main()
check('window starts with the cat icon', calls['start'].get('icon', '').endswith('logo.ico') and app.ICON.exists(), calls['start'])
print(sum(ok), 'of', len(ok), 'passed')
