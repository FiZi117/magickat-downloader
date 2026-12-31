"""The parts that only Linux uses: setup.sh, uninstall.py and linux.py. The window itself is not opened here."""
from common import *
import json, subprocess, sys, types
ok = []
def check(label, cond, extra=''): ok.append(bool(cond)); print(('PASS ' if cond else 'FAIL ') + label, '' if cond else ascii(extra))
import linux, release
for name in ('setup.sh', 'uninstall.sh'):
    raw = (APP / 'For Linux' / name).read_bytes(); check(f'{name}: Linux line endings and plain letters only', b'\r' not in raw and raw.isascii() and raw.startswith(b'#!/bin/bash\n'))
listed = json.loads((APP / 'manifest.json').read_text(encoding='utf-8'))['files']
check('the app brings its Linux part along', {'linux.py', 'For Linux/setup.sh', 'For Linux/uninstall.sh', 'For Linux/uninstall.py'} <= set(release.app_files()) & set(listed))
if not sys.platform.startswith('linux'): print(f'NOT TESTED HERE: running them needs Linux. The files were only read.\n{sum(ok)} of {len(ok)} passed'); sys.exit(not all(ok))

for name in ('setup.sh', 'uninstall.sh'): r = subprocess.run(['bash', '-n', APP / 'For Linux' / name], capture_output=True, text=True); check(f'{name}: bash can read it', r.returncode == 0, r.stderr)

# ---- uninstall ----
home = Path(folder('linux home')); share = home / 'share'; entry = share / 'applications/magickat-downloader.desktop'
def copy(name):
    here = home / name; shutil.copytree(APP, here, ignore=shutil.ignore_patterns('.git', 'tests', 'App data', '__pycache__')); (here / 'App data/venv').mkdir(parents=True)
    for extra in ('settings.json', 'queue.json', 'history.json', 'my notes.txt', 'themes/mine.css'): (here / extra).write_text('{}')
    return here
def menu(here): entry.parent.mkdir(parents=True, exist_ok=True); entry.write_text(f'Exec=env "{here}/App data/venv/bin/python" "{here}/app.py"\n'.replace('%', '%%'))
def uninstall(here, says): return subprocess.run([sys.executable, 'uninstall.py'], cwd=here / 'For Linux', input=says, capture_output=True, text=True, env={**os.environ, 'XDG_DATA_HOME': str(share)}).stdout
left = lambda here: sorted(p.relative_to(here).as_posix() for p in here.rglob('*') if p.is_file())
unlisted = {p.relative_to(APP).as_posix() for p in APP.rglob('*') if p.is_file()} - set(listed) - {'manifest.json'}
one = copy('100% one'); menu(one); before = left(one)
check('uninstall: no is no', 'Nothing was removed' in uninstall(one, 'n\n') and left(one) == before)
lock = linux.claim(one / 'App data/queue.lock'); check('uninstall: waits for an open window', 'is open' in uninstall(one, 'y\ny\n') and left(one) == sorted([*before, 'App data/queue.lock'])); lock.close()
uninstall(one, 'y\nn\n'); now = set(left(one)) - unlisted; check('uninstall: takes only its own files, and keeps the settings if asked to', now == {'settings.json', 'queue.json', 'history.json', 'my notes.txt', 'themes/mine.css'}, now)
check('uninstall: the menu entry is gone', not entry.exists())
two, three = copy('two'), copy('three'); menu(three); uninstall(two, 'y\ny\n'); now = set(left(two)) - unlisted; check('uninstall: takes the settings too', now == {'my notes.txt', 'themes/mine.css'}, now); check('uninstall: the menu entry of another copy stays', entry.exists())

# ---- linux.py ----
env = {**os.environ, "QT_API": "pyqt5"}; r = subprocess.run([sys.executable, "-c", "import sys, os; sys.path.insert(0, sys.argv[1]); import linux; linux.prepare('x'); print(os.environ['QT_API'], os.environ['FORCE_QT_API'])", str(APP)], capture_output=True, text=True, env={**env, "QT_QPA_PLATFORM": "offscreen"}); check("the window never takes an old Qt 5", r.stdout.strip() == "pyqt6 1", r.stdout + r.stderr)
mine = linux.claim(home / 'new/queue.lock'); check('one window looks after the list', mine and linux.claim(home / 'new/queue.lock') is None); mine.close(); again = linux.claim(home / 'new/queue.lock'); check('and lets go of it', again); again.close()
tools = home / 'tools'; tools.mkdir(); log = home / 'log'
def tool(name, script): (tools / name).write_text(f'#!/bin/bash\n{script}\n'); (tools / name).chmod(0o755)
os.environ['PATH'] = f"{tools}:{os.environ['PATH']}"; os.environ['LOG'] = str(log); os.environ['HOME'] = str(home)
said = lambda: log.read_text().splitlines() if log.exists() else []
tool('xdg-open', 'echo "open $1" >> "$LOG"'); tool('gdbus', 'echo "${@: -2:1}" >> "$LOG"')
file = home / "it's 100% #1.mp3"; file.write_text('')
linux.show_in_folder(file); check('the folder button points at the file, whatever its name', said() == [f"['{file.as_uri()}']"] and said()[0].count("'") == 2, said())
tool('gdbus', 'exit 1'); linux.show_in_folder(file); check('and opens the folder if that is not possible', said()[-1] == f'open {home}', said())
tool('xdg-open', 'exit 3')
try: linux.open_file(file); check('no player: says so', False)
except OSError: check('no player: says so', True)
linux.show_in_folder(file); check('no file manager: no trouble', True)
tool('xdg-user-dir', 'echo "$HOME/Preuzimanja"'); check('Downloads has its own name in other languages', linux.downloads() == str(home / 'Preuzimanja'), linux.downloads())
tool('xdg-user-dir', 'echo "$HOME"'); check('or the usual one', linux.downloads() == str(home / 'Downloads'), linux.downloads())
tool('pw-play', 'echo "play $1" >> "$LOG"; exec sleep 9'); linux.play('one'); first = linux._playing; linux.play('two'); first.wait(3); check('a new sound ends the one before', linux._playing.poll() is None and first.returncode); linux._playing.kill()
os.environ['PATH'] = '/usr/bin'; linux.find_programs('/x y/bin/python'); linux.find_programs('/x y/bin/python'); check("finds Deno beside the app's own Python", os.environ['PATH'] == '/usr/bin:/x y/bin', os.environ['PATH'])
# ---- a tiling desktop, such as Hyprland or Sway: it neither maximizes nor minimizes ----
class Tiled:
    full = maximizes = False
    def isMaximized(self): return False if not self.maximizes else self.full
    def isFullScreen(self): return False if self.maximizes else self.full
    def showMaximized(self): self.full = self.maximizes
    def showFullScreen(self): self.full = True; self.really = True
    def showNormal(self): self.full = False
import types; linux._app = types.SimpleNamespace(platformName=lambda: 'wayland'); linux._on_window_thread = lambda action, wait=False: action()
tiled = Tiled(); check('full size: a real full screen where windows are never maximized', [linux.switch_full(tiled), tiled.full, linux.switch_full(tiled), tiled.full] == [True, True, False, False])
usual = Tiled(); usual.maximizes = True; check('and an ordinary one everywhere else', linux.switch_full(usual) and not hasattr(usual, 'really') and not linux.switch_full(usual))
# ---- the AppImage ----
os.environ['APPIMAGE'] = '/x/Magickat.AppImage'
check('the AppImage gives its own advice', linux.advice("run setup.bat in the app's folder. Fine.") == 'download the newest AppImage. Fine.')
del os.environ['APPIMAGE']
check('and the ZIP points to setup.sh', 'setup.sh in the "For Linux" folder' in linux.advice("run setup.bat in the app's folder."))

# ---- closing ----
fake = """import sys, threading, types; sys.path.insert(0, sys.argv[1]); sys.argv[1:] = []
import app, recovery
def main(): threading.Thread(target=threading.Event().wait).start()  # an answer that never gets through
sys.modules['window'] = types.SimpleNamespace(main=main); recovery.start = lambda: False; app.main()"""
try: gone = subprocess.run([sys.executable, '-c', fake, str(APP)], timeout=20).returncode == 0
except subprocess.TimeoutExpired: gone = False
check('a closed window never leaves the app running, unseen', gone)
print(f'{sum(ok)} of {len(ok)} passed'); sys.exit(not all(ok))
