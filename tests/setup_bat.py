"""setup.bat and uninstall.bat. Everywhere: reads them for the mistakes that batch files are known for.
On Windows it also runs setup.bat, with a pretend winget so that nothing is installed, and makes shortcuts in folders with odd names."""
from common import *
import json, os, re, shutil, subprocess, sys
from pathlib import Path
import release
ok = []
def check(label, cond, extra=''): ok.append(bool(cond)); print(('PASS ' if cond else 'FAIL ') + label, '' if cond else ascii(extra))
bare = lambda line: re.sub(r'"[^"]*"', '""', line)  # without what stands in quotes
def read(name):
    raw = (APP / name).read_bytes(); lines = raw.decode('ascii', 'replace').replace('\r\n', '\n').splitlines(); body = [l for l in lines if not l.lower().startswith('rem ')]
    check(f'{name}: Windows line endings and plain letters only', b'\n' not in raw.replace(b'\r\n', b'') and b'\r' not in raw.replace(b'\r\n', b'') and raw.isascii())
    labels = [l[1:].strip().lower() for l in body if l.startswith(':')]; jumps = {j.lower() for l in body for j in re.findall(r'(?i)\bgoto +:?(\w+)', bare(l))}
    check(f'{name}: every goto has its label, and every label its goto', len(labels) == len(set(labels)) and set(labels) == jumps, (labels, jumps))
    at = [n for n, l in enumerate(body) if l.startswith(':')]
    check(f'{name}: nothing runs on into a label', all(next(l for l in reversed(body[:n]) if l).split()[0].lower() in ('exit', 'goto', '(goto)') for n in at))
    check(f'{name}: every quote has its partner', not (odd := [l for l in body if l.count('"') % 2]), odd)
    check(f'{name}: no block over several lines, where a ) in a text would end it', not (odd := [l for l in body if not l.startswith('echo ') and (bare(l).count('(') != bare(l).count(')') or re.search(r'\(.*\becho\b.*\)', bare(l)))]), odd)
    check(f'{name}: no & | < > ^ in what it says', not (odd := [l for l in body if l.startswith('echo ') and re.search(r'[&|<>^]', bare(l))]), odd)
    known = {'LOCALAPPDATA', 'TEMP', *re.findall(r'(?i)\bset (?:/p )?"(\w+)=', '\n'.join(body))}; used = {v for l in body for v in re.findall(r'(?<!%)%(\w+)%', l)}
    check(f'{name}: every % belongs to something', used <= known and not (odd := [l for l in body if '%' in re.sub(r'%%~?\w|%~[a-z]+0|%\w+%', '', l)]), used - known or odd)
    check(f'{name}: folders are always in quotes, for names with a space or an &', not (odd := [l for l in body if re.search(r'%(LOCALAPPDATA|TEMP|~\w+)', bare(l))]), odd)
    check(f'{name}: a ! in a folder name stays what it is', 'delayedexpansion' not in '\n'.join(body).lower())
    return body
setup, gone = read('setup.bat'), read('uninstall.bat')
for program in ('Python.Python.3.13', 'yt-dlp.FFmpeg', 'DenoLand.Deno', 'Microsoft.EdgeWebView2Runtime'):  # winget also fails when it is there already
    line = next((l for l in setup if f'winget install --id {program} ' in l), '')
    check(f'setup.bat: {program} is only called missing if winget has never heard of it', re.search(rf'winget install --id {re.escape(program)} -e \|\| winget list --id {re.escape(program)} -e >nul 2>nul \|\| set "MISSING=', line), line)
check('setup.bat: starts with nothing missing', setup.index('set "MISSING="') < min(n for n, l in enumerate(setup) if 'winget' in l))
check('setup.bat: goes to its own folder first', setup[1] == 'cd /d "%~dp0"' == gone[1])
check('setup.bat: every step that has to work says so if it did not', all(l.endswith('|| goto failed') for l in setup if 'venv' in l and not l.startswith('powershell')) and sum('|| goto failed' in l for l in setup) == 3)
listed = {n for l in gone if l.startswith('for ') for n in re.search(r'in \((.*?)\) do', l)[1].split()} | {l.split('"')[1].replace('\\', '/').rpartition('/')[2] for l in gone if l.startswith('if exist')}
wanted = {n.rpartition('/')[2].removesuffix('.css').removesuffix('.wav').removesuffix('.json') for n in release.app_files()} - {'uninstall.bat'} | {'settings.json', 'queue.json', 'history.json', 'manifest.json'}
check('uninstall.bat: knows every file of the app, and the remembered options and list', wanted <= listed, wanted - listed)
if os.name != 'nt': print(f'NOT TESTED HERE: running setup.bat, the shortcuts and the WebView2 message need Windows. The files were only read.\n{sum(ok)} of {len(ok)} passed'); sys.exit()
base = Path(folder('setup'))
for name in ('\u0110a\u010dka \u0107uprija', '\u0437\u0434\u0440\u0430\u0432\u043e', '\u65e5\u672c', "O'Brien & S\u00f6hne (50%)", 'plain'):
    f = base / name; f.mkdir()
    for n in ('shortcut.py', 'taskbar.py', 'logo.ico'): shutil.copy(APP / n, f)
    r = subprocess.run([sys.executable, 'shortcut.py', str(f)], cwd=f, capture_output=True, text=True)
    lnk = f / 'Magickat Downloader.lnk'; raw = lnk.read_bytes() if lnk.exists() else b''
    check(f'a shortcut in {ascii(name)}', r.returncode == 0 and all(x.encode('utf-16-le') in raw for x in (str(f), 'app.py', 'pythonw.exe')), r.stderr)
s = (APP / 'setup.bat').read_text(encoding='utf-8').replace('\r\n', '\n')
a, b = s.index('echo Setting up the app'), s.index('echo.\nif defined MISSING')
s = s[:a] + 'echo MIDDLE\n' + s[b:]  # the part that installs things is cut out
sysdir = Path(os.environ['SystemRoot']) / 'System32'
no, yes = sysdir / "where.exe", sysdir / "doskey.exe"   # one always says no here, the other always yes
def case(name, winget, have, webview='159.0.4402.78'):
    """have: the programs that work. "old py" is one that is there, but says no."""
    d = base / name; d.mkdir(); (d / "bin").mkdir(); script = re.sub(r"\bwinget (?=install|list)", "call winget ", s) if winget == "there" else s  # "call", because that one is a batch file
    (d / "setup.bat").write_text(script, encoding="utf-8", newline="\r\n")
    shutil.copy(no, d / "bin/where.exe")
    shutil.copy(sysdir / "findstr.exe", d / "bin"); (d / "bin/reg.bat").write_text(f"@echo     pv    REG_SZ    {webview}\n" if webview else "@exit /b 1\n")
    if winget == "there": (d / "bin/winget.bat").write_text('@if "%1"=="install" exit /b 1\n@exit /b 0\n')  # nothing to install, because it is all there
    elif winget: shutil.copy(winget, d / "bin/winget.exe")
    for x in have: shutil.copy(no if x == "old py" else yes, d / f"bin/{x.split()[-1]}.exe")
    r = subprocess.run([str(sysdir / "cmd.exe"), "/d", "/c", "setup.bat"], cwd=d, env={"SystemRoot": os.environ["SystemRoot"], "PATH": str(d / "bin"), "PATHEXT": ".EXE;.BAT;.COM"}, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
    return " | ".join(l.strip() for l in (r.stdout + r.stderr).splitlines() if l.strip())
want = [("no winget, nothing there", None, [], "Python couldn't be installed"), ("refused, nothing there", no, [], "Python couldn't be installed"),
        ("just installed", yes, [], "Python was just installed"), ("all there", None, ["py", "ffmpeg", "deno"], "Done. Now open"),
        ("installs work", yes, ["py"], "Done. Now open"), ("both refused", no, ["py"], "installed: FFmpeg Deno |"), ("deno refused", no, ["py", "ffmpeg"], "installed: Deno |"),
        ("only an old Python, and refused", no, ["old py", "ffmpeg", "deno"], "installed: Python 3.13 |"), ("only an old Python, all refused", no, ["old py"], "installed: Python 3.13 FFmpeg Deno WebView2 |", ""),
        ("all there, but not found", "there", ["old py"], "Done. Now open", ""), ("Python there, but not found", "there", [], "Python was just installed", ""),
        ("WebView2 refused", no, ["py", "ffmpeg", "deno"], "installed: WebView2 |", ""), ("WebView2 was uninstalled", no, ["py", "ffmpeg", "deno"], "installed: WebView2 |", "0.0.0.0"), ("WebView2 installed", yes, ["py", "ffmpeg", "deno"], "Done. Now open", "")]
for name, winget, have, text, *webview in want:
    out = case(name, winget, have, *webview); check('setup: ' + name, text in out and (('MIDDLE' in out) == bool({'py', 'old py'} & {*have})), out)
r = subprocess.run([sys.executable, '-c', "import sys; sys.path.insert(0, sys.argv[1]); import app, recovery, webview.platforms.winforms as w; w.is_chromium = False; app.tell = lambda t: print(t); recovery.start = recovery.give_up = lambda: False; app.main()", str(APP)], capture_output=True, text=True, timeout=60)
check('without WebView2 the app says so instead of opening an empty window', 'WebView2 is missing' in r.stdout and 'setup.bat' in r.stdout, r.stdout + r.stderr)
print(sum(ok), 'of', len(ok), 'passed')
