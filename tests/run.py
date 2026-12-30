"""Runs every test:  python tests/run.py          (or only some:  python tests/run.py cover quality)

Needs FFmpeg, and on Linux or a Mac also Google Chrome (or Chromium). On Windows the tests that need a browser are
skipped, and real_window checks the same in the app's own window. Nothing appears on the screen there. Elsewhere a browser
stands in for that window. What was skipped is named at the end. The Python packages are installed into a temporary folder.
Ends with "ALL GOOD" and exit code 0 only if everything that ran has passed.
"""
import os, re, subprocess, sys, time, venv
from common import APP, HERE, TMP, make_site
ALL = ('shapes', 'names', 'same_title', 'taskbar_id', 'setup_bat', 'popups', 'on_linux', 'themes', 'messages', 'cover', 'quality', 'filetypes', 'iphone', 'sounds', 'choices', 'cancel', 'kinds', 'trim', 'rows', 'lookups', 'remember', 'past', 'jukebox', 'settings', 'languages', 'window_ui', 'real_window', 'review_window', 'update')
WINDOWS = os.name == 'nt'
NOT_HERE = {n: 'needs a browser, real_window does the same' for n in ('themes', 'messages', 'choices', 'window_ui')} if WINDOWS else {}
forgotten = [p.stem for p in sorted(HERE.glob('*.py')) if p.stem not in (*ALL, 'run') and 'passed' in p.read_text(encoding='utf-8')]
if forgotten: sys.exit('NOT GOOD: these tests are not in the list in run.py: ' + ', '.join(forgotten))
home = TMP / 'venv'; python = home / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
print('Getting ready...', flush=True)
if not python.exists(): venv.create(home, with_pip=True)
subprocess.run([python, '-m', 'pip', 'install', '-q', '-U', '-r', APP / 'requirements.txt', 'pillow', *([] if WINDOWS else ['playwright'])], check=True)
if WINDOWS: import hidden; os.chdir(TMP)
make_site()
failed, skipped = [], []
for name in sys.argv[1:] or ALL:
    began = time.time()
    if name in NOT_HERE: skipped.append(name); print(f'skipped {name:11} {NOT_HERE[name]}', flush=True); continue
    try:
        if WINDOWS and name not in ('real_window', 'review_window', 'jukebox', 'settings', 'languages'): code, out, _ = hidden.run([HERE / f'{name}.py'], 1800, program=python)  # so that no message box can pop up
        else:
            r = subprocess.run([python, HERE / f'{name}.py'], cwd=TMP, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=1800, stdin=subprocess.DEVNULL, env={**os.environ, 'PYTHONUTF8': '1'})
            out, code = r.stdout + r.stderr, r.returncode
    except subprocess.TimeoutExpired as e: out, code = f'{e.stdout or ""}\ntook too long', 1
    score = re.findall(r'^(\d+) of (\d+) passed$', out, re.M)
    good = code == 0 and len(score) == 1 and score[0][0] == score[0][1] != '0'
    print(f"{'ok     ' if good else 'FAILED '} {name:11} {' of '.join(score[0]) if score else 'no result'}  ({time.time() - began:.0f} s)", flush=True)
    for line in re.findall(r'^NOT TESTED HERE.*', out, re.M): print('        ' + line, flush=True)
    if not good:
        failed.append(name); (TMP / f'{name}.txt').write_text(out, encoding='utf-8'); lines = [l for l in out.splitlines() if not l.startswith(('PASS', '     '))]; print('    ' + '\n    '.join(lines[-40:]), f'\n    (all of it is in {TMP / name}.txt)', flush=True)
print(('NOT GOOD: ' + ', '.join(failed) if failed else 'ALL GOOD') + (f" (skipped here: {', '.join(skipped)})" if skipped else '')); sys.exit(bool(failed))
