"""setup.ps1, the popups of setup.bat and uninstall.bat, and finding new programs without a restart.
With PowerShell on Linux or a Mac (pwsh) it runs both from start to finish, with pretend programs and without a window."""
from common import *
import json, os, re, shutil, subprocess, sys, time, types
from pathlib import Path
import release, window
ok = []
def check(label, cond, extra=''): ok.append(bool(cond)); print(('PASS ' if cond else 'FAIL ') + label, '' if cond else ascii(extra))
raw = (APP / 'setup.ps1').read_bytes(); text = raw.decode('ascii', 'replace')
check('setup.ps1: Windows line endings and plain letters only, which every PowerShell reads the same', raw.isascii() and b'\n' not in raw.replace(b'\r\n', b''))
check('setup.ps1: is part of the app', 'setup.ps1' in release.app_files())
setup, gone = ((APP / n).read_text() for n in ('setup.bat', 'uninstall.bat'))
check('the same programs with and without the popup', set(re.findall(r"Id = '([\w.-]+)'", text)) == set(re.findall(r'winget install --id ([\w.-]+)', setup)))
check('setup.bat: only a popup that opened ends it', '\nif errorlevel 11 if not errorlevel 12 exit /b 0\n' in setup)
check('uninstall.bat: the same, and it leaves the rest to the popup', gone.index('\nif errorlevel 11 if not errorlevel 12 exit /b 0\n') < gone.index('set /p') < gone.index('goto finish'))

# the app finds what was installed after the Desktop was started
class Key:
    def __init__(self, value): self.value = value
    def __enter__(self): return self
    def __exit__(self, *_): pass
def opened(root, key):
    if root == 'user' and lists['user'] is None: raise FileNotFoundError(key)
    return Key(lists[root])
sys.modules['winreg'] = types.SimpleNamespace(HKEY_LOCAL_MACHINE='pc', HKEY_CURRENT_USER='user', OpenKey=opened, QueryValueEx=lambda key, name: (key.value, 2))
before, name = os.environ['PATH'], os.name; sep = os.pathsep
def path_after(pc, user, now):
    lists.update(pc=pc, user=user); os.environ['PATH'] = now
    try: os.name = 'nt'; window.find_programs()
    finally: os.name = name
    found = os.environ['PATH']; os.environ['PATH'] = before; return found
lists = {}
check('new folders are found, old ones come first, none twice', (r := path_after(f'/win{sep}/py', f'/links{sep}/win{sep}', f'/venv{sep}/win')) == sep.join(('/venv', '/win', '/py', '/links')), r)
os.environ['MAGICKAT_HOME_'] = '/me'
check('a folder with a variable in it', path_after('/win', f'${{MAGICKAT_HOME_}}{os.sep}links', '/win') == f'/win{sep}/me{os.sep}links')
check('a PC without a list of its own for this user', path_after('/win', None, '/a') == f'/a{sep}/win')

pwsh = shutil.which('pwsh')
if os.name == 'nt' or not pwsh:
    print(f'NOT TESTED HERE: running setup.ps1 needs PowerShell on Linux or a Mac, and the window itself can only be seen by a person on Windows.\n{sum(ok)} of {len(ok)} passed'); sys.exit(sum(ok) != len(ok))
base = Path(folder('popups')); COMMANDS = {'Python.Python.3.13': 'py', 'yt-dlp.FFmpeg': 'ffmpeg', 'DenoLand.Deno': 'deno'}
class PC:
    def __init__(self, name, have=(), refuse=(), pip=0):
        self.root = base / name; self.bin, self.app, self.private = self.root / 'bin', self.root / "the app's folder & more", self.root / "the app's folder & more/App data"; self.before = self.root / 'local/MagickatDownloader'
        for f in (self.bin, self.app / 'Docs', self.root / 'local'): f.mkdir(parents=True)
        self.log = self.root / 'log.txt'; self.log.write_text('')
        for n in ('setup.ps1', 'uninstall.bat', 'app.py', 'Docs/Patch notes.txt'): shutil.copy(APP / n, self.app / n)
        (self.app / 'manifest.json').write_text(json.dumps({'version': '3.0', 'files': {n: {} for n in ('setup.ps1', 'uninstall.bat', 'app.py', 'Docs/Patch notes.txt', '../outside.txt')}}))
        for n in ('settings.json', 'history.json', 'my own.txt', '../outside.txt'): (self.app / n).write_text('{}')
        python = f'''#!/bin/sh\necho "python $*" >> "{self.log}"\nexit {pip}\n'''; (self.root / 'python').write_text(python)
        (self.root / 'py').write_text(f'''#!/bin/sh\necho "py $*" >> "{self.log}"\ncase "$2" in -m) /bin/mkdir -p "$5/bin"; /bin/cp "{self.root}/python" "$5/bin/python"; /bin/chmod +x "$5/bin/python";; esac\n''')
        lines = ''.join(f'''"install {i}") {"exit 1" if c in refuse else f'/bin/cp "{self.root}/py" "{self.bin}/{c}"; /bin/chmod +x "{self.bin}/{c}"'};;\n"uninstall {i}") {"exit 1" if "un" + c in refuse else f'/bin/rm "{self.bin}/{c}"'};;\n''' for i, c in COMMANDS.items())
        self.tool('winget', f'''#!/bin/sh\necho "winget $*" >> "{self.log}"\ncase "$1 $3" in\n{lines}esac\n''')
        for c in have: self.tool(c, (self.root / 'py').read_text())
    def tool(self, name, text): (self.bin / name).write_text(text); (self.bin / name).chmod(0o755)
    def run(self, *args):
        self.log.write_text('')
        r = subprocess.run([pwsh, '-NoProfile', '-File', self.app / 'setup.ps1', '-Quiet', *args], cwd=base, capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL,
                           env={'PATH': str(self.bin), 'HOME': str(self.root), 'LOCALAPPDATA': str(self.root / 'local'), 'DOTNET_SYSTEM_GLOBALIZATION_INVARIANT': '1'})
        return r.returncode, r.stdout + r.stderr, self.log.read_text()
    def note(self): return json.loads((self.private / 'setup.json').read_text())['added']
a = PC('new PC')
code, out, log = a.run('-Pick', 'cancel')
check('Cancel changes nothing', code == 11 and 'winget' not in log and not a.private.exists() and re.search(r'\+ Python \|.*will be added', out), (code, out, log))
code, out, log = a.run()
check('a new PC gets everything, in the right order, without running setup twice', code == 10 and [w for w in re.findall(r'install --id (\S+)|(-m venv)|(-m pip)|(shortcut)', log)] and re.sub(r'(?s).*?(Python\.Python|yt-dlp\.FF|DenoLand|EdgeWeb|-m venv|-m pip|shortcut\.py)|.*', r'\1 ', log).split() == ['Python.Python', 'yt-dlp.FF', 'DenoLand', 'EdgeWeb', '-m', 'venv', '-m', 'pip', 'shortcut.py'], (code, out, log))
check('it remembers what it added', {'Python', 'FFmpeg', 'Deno'} <= set(a.note()), a.note())
check('and says that all is done, with no word about restarting', 'All done' in out and 'estart' not in out, out)
code, out, log = a.run()
check('again: only the app is renewed, and the note stays', code == 10 and not re.search('install --id (Python|yt-dlp|Deno)', log) and 'already here' in out and 'will be renewed' in out and 'FFmpeg' in a.note(), (out, log))
code, out, log = a.run('-Remove', '-Pick', 'cancel')
check('uninstall: Cancel changes nothing', code == 11 and (a.app / 'app.py').exists() and a.private.exists() and 'winget' not in log, (code, out))
check('settings are ticked, the programs are not, WebView2 is never offered', re.findall(r'\[(.)\] ([\w ]+?) \|', out) == [('x', 'Settings and history'), (' ', 'Python'), (' ', 'FFmpeg'), (' ', 'Deno')], out)
code, out, log = a.run('-Remove', '-Pick', 'Settings,Deno')
check('uninstall takes the app, its data and what was ticked', code == 10 and not a.private.exists() and re.findall(r'uninstall --id (\S+)', log) == ['DenoLand.Deno'] and not (a.bin / 'deno').exists() and (a.bin / 'ffmpeg').exists(), (code, out, log))
check('and nothing else', sorted(p.name for p in a.app.iterdir()) == ['my own.txt'] and (a.app / '../outside.txt').exists(), [*a.app.iterdir()])
check('it says what is gone and what stayed', re.search(r'Deno \|  \| removed', out) and re.search(r'FFmpeg \|  \| kept', out), out)
b = PC('has two', have=('py', 'ffmpeg')); b.run(); code, out, log = b.run('-Remove', '-Pick', '')
check('what was there before the app is not offered', 'Deno' in out and 'Python |' not in out and 'FFmpeg |' not in out, out)
check('without settings ticked, the settings and history stay, the rest goes', code == 10 and (b.app / 'settings.json').exists() and (b.app / 'history.json').exists() and not b.private.exists() and not (b.app / 'app.py').exists(), (code, out))
c = PC('set up long ago', have=('py', 'ffmpeg', 'deno')); (c.before / 'venv').mkdir(parents=True); c.run('-Other')
check('another copy still uses the old folder: it stays, ours is new', (c.before / 'venv').exists() and (c.private / 'venv').exists())
check('a copy from before the note: nobody knows, so all three are offered, none ticked', not (c.private / 'setup.json').exists() and re.findall(r'\[ \] (\w+)', c.run('-Remove', '-Pick', 'cancel')[1]) == ['Python', 'FFmpeg', 'Deno'])
code, out, log = c.run('-Remove', '-Other', '-Pick', 'Settings'); check('uninstall leaves it to the other copy too, and says where it is', (c.before / 'venv').exists() and not c.private.exists() and 'no other copy' in out, out)
k = PC('the only copy', have=('py', 'ffmpeg', 'deno')); (k.before / 'venv').mkdir(parents=True); k.run(); check('the only copy: setup clears the old folder away', not k.before.exists() and (k.private / 'venv').exists())
m = PC('updated, setup not run again', have=('py', 'ffmpeg', 'deno')); (m.before / 'venv').mkdir(parents=True); code, out, log = m.run('-Remove', '-Pick', 'Settings'); check('uninstall right after an update clears the old folder away too', code == 10 and not m.before.exists() and not (m.app / 'app.py').exists(), (code, out))
d = PC('all were there', have=('py', 'ffmpeg', 'deno')); d.run(); (d.private / 'setup.json').write_text('{"added": []}')
check('nothing added: nothing offered', re.findall(r'\[.\] ([\w ]+?) \|', d.run('-Remove', '-Pick', 'cancel')[1]) == ['Settings and history'])
e = PC('no Python', refuse=('py',)); code, out, log = e.run()
check('no Python: says so, and does not go on with the app', code == 10 and "couldn't be installed" in out and '! Python' in out and '! App data' in out and '-m venv' not in log and 'yt-dlp.FFmpeg' in log, (code, out, log))
f = PC('no internet', have=('py', 'ffmpeg', 'deno'), pip=1); code, out, log = f.run()
check('packages that do not arrive: no shortcut, and it says so', '! App data' in out and 'shortcut.py' not in log and 'All done' not in out, (out, log))
g = PC('no winget', have=('py',)); (g.bin / 'winget').unlink(); code, out, log = g.run()
check('no winget: names what is missing, the rest goes on', '! FFmpeg' in out and '! Deno' in out and 'shortcut.py' in log, (out, log))
h = PC('stubborn', refuse=('unffmpeg',)); h.run(); code, out, log = h.run('-Remove', '-Pick', 'Settings,FFmpeg')
check('a program that cannot be removed is named, with where to do it', code == 10 and "! FFmpeg |  | couldn't be removed" in out and 'Windows Settings' in out, (code, out))
i = PC('no list', have=('py',)); i.run(); (i.app / 'manifest.json').unlink(); code, out, log = i.run('-Remove', '-Pick', 'Settings')
check("if the app can't be removed, uninstall.bat stays", code == 11 and (i.app / 'uninstall.bat').exists() and "couldn't be removed" in out, (code, out))
j = PC('nothing of your own', have=('py',)); j.run(); (j.app / 'my own.txt').unlink(); j.run('-Remove', '-Pick', 'Settings'); check('an empty folder goes too', not j.app.exists(), [*j.root.iterdir()])

# the black window ends as soon as the popup is there, and goes on if it can't open
def black(name, popup, *args):
    pc = PC(name); script = pc.app / 'setup.ps1'; words = script.read_text(); at = words.index('Add-Type -AssemblyName PresentationFramework'); began = time.time()
    if popup is not None: script.write_text(words[:at] + popup)
    r = subprocess.run([pwsh, '-NoProfile', '-File', script, *args], cwd=pc.app, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60, stdin=subprocess.DEVNULL,
                       env={'PATH': f'{pc.bin}:/usr/bin:/bin', 'HOME': str(pc.root), 'TMPDIR': str(pc.root), 'LOCALAPPDATA': str(pc.root / 'local'), 'DOTNET_SYSTEM_GLOBALIZATION_INVARIANT': '1'})
    return pc, r.returncode, time.time() - began
late = "Set-Content -LiteralPath $Tell -Value 'open'; Start-Sleep 12; Set-Content -LiteralPath (Join-Path $here 'later.txt') -Value \"$Remove\"; exit 10"
for args, word in ((), 'False'), (('-Remove',), 'True'):
    pc, code, took = black(f'popup {word}', late, *args); early = not (pc.app / 'later.txt').exists(); end = time.time() + 20
    while time.time() < end and not (pc.app / 'later.txt').exists(): time.sleep(.2)
    check(f'the black window ends, the popup stays ({word})', code == 11 and early and (pc.app / 'later.txt').read_text().strip() == word and not [*pc.root.glob('magickat-window*')], (code, took, [*pc.root.iterdir()]))
check('a popup that can not open: the black window goes on', black('no popup', None)[1] == 1)
check('a popup that breaks: the same', black('broken popup', "throw 'no'")[1] == 1)
check('a popup that is done before it could say so', black('quick popup', 'exit 10')[1] == 11)
print('NOT TESTED HERE: the window itself. Only a person on Windows can see it.')
print(sum(ok), 'of', len(ok), 'passed'); sys.exit(sum(ok) != len(ok))
