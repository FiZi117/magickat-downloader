"""Updater tests against a made-up GitHub on this PC."""
from common import *
import hashlib, http.server, json, os, re, shutil, socket, subprocess, sys, threading, time, urllib.parse
from pathlib import Path
GITHUB = {'README.md', 'release.py', '.gitignore', '.gitattributes', 'Docs/screenshot.png', 'Project history/All patch notes.txt', 'Project history/Releasing a new version.md'} | {f'For Linux/AppImage/{p.name}' for p in (APP/'For Linux/AppImage').glob('*') if p.is_file()}  # in the repository, but not in the app
E2E, T = HERE, Path(folder('update'))
REPO, MASTER = T/'repository', T/'app'
shutil.copytree(APP, REPO, ignore=shutil.ignore_patterns('.git', 'tests', '__pycache__', 'settings.json', 'queue.json', 'history.json', '*.lnk'))
shutil.copytree(REPO, MASTER, ignore=shutil.ignore_patterns(*(name.rpartition('/')[2] for name in GITHUB)))
PY = sys.executable
PYTHON, PACKAGES = ('Scripts/python.exe', 'Lib/site-packages') if os.name == 'nt' else ('bin/python', 'lib/python*/site-packages')
def link(target, path):
    if os.name == 'nt': import _winapi; _winapi.CreateJunction(str(target), str(path))  # Windows' own kind, which anybody may make
    else: os.symlink(target, path)
SHA, TEST, V3 = 'a' * 40, 'b' * 40, 'd' * 40
ok = []
def check(label, cond, extra=''):
    ok.append(bool(cond)); print(('PASS ' if cond else 'FAIL ') + label, '' if cond else extra, flush=True)

# ---- releases ----
def tree(folder): return {p.relative_to(folder).as_posix(): p.read_bytes() for p in Path(folder).rglob('*') if p.is_file()}
def manifest_of(files, version, python='3.10', **more):
    return json.dumps(dict(version=version, python=python, **more, files={n: dict(size=len(d), sha256=hashlib.sha256(d).hexdigest()) for n, d in files.items()})).encode()
BASE = {n: d for n, d in tree(MASTER).items() if n not in ('settings.json', 'manifest.json') and '__pycache__' not in n}
def release(version, change={}, drop=(), python='3.10', **more):
    files = {n: d for n, d in {**BASE, **change}.items() if n not in drop}
    return {**files, 'manifest.json': manifest_of(files, version, python, **more)}
OLD = release('2.9')
GOOD = release('3.0', {'ui.html': BASE['ui.html'] + b'<!-- 3.0 -->\n', 'window.py': BASE['window.py'] + b'\nNEWS = "blue"\n',
    'app.py': BASE['app.py'] + b'# 3.0\n', 'setup.bat': BASE['setup.bat'] + b'rem 3.0\r\n', 'themes/neon.css': b'body{}\r\n\n\r', 'extras/deep/one.txt': b'x\r\n'},
    drop=('themes/cone.css', 'logo.svg'))

# ---- the made-up GitHub ----
class Hub(http.server.BaseHTTPRequestHandler):
    files, faults, seen, commit, test, v3 = {}, {}, [], SHA, None, None  # test, v3: the files of the test branches
    def log_message(self, *a): pass
    def do_GET(self):
        path = urllib.parse.unquote(self.path); Hub.seen.append(self.path)
        if '/info/refs' in path: name, data = 'refs', f'001e# service=git-upload-pack\n00000155{Hub.commit} HEAD\0multi_ack\n003f{Hub.commit} refs/heads/main\n'.encode() + (f'003f{TEST} refs/heads/test\n0040{"c" * 40} refs/heads/test2\n0000' if Hub.test else '0000').encode() + (f'003f{V3} refs/heads/v3-temporary-beforetest\n'.encode() if Hub.v3 else b'')
        elif path.startswith('/api/'): name, data = 'api', (TEST if path.endswith('/test') else Hub.commit).encode() if Hub.test or not path.endswith('/test') else None
        else:
            sha = next((s for s in (TEST, V3) if s in path), Hub.commit)
            name = path.split(sha + '/', 1)[-1]; data = {TEST: Hub.test, V3: Hub.v3}.get(sha, Hub.files).get(name)
        fault = Hub.faults.get(name)
        if isinstance(fault, int): self.send_error(fault); return
        if data is None: self.send_error(404); return
        if fault == 'tamper': data = bytes([data[0] ^ 1]) + data[1:]
        if fault == 'short': data = data[:-5]
        if fault == 'long': data = data + b'extra'
        if callable(fault): data = fault(data)
        self.send_response(200); self.send_header('Content-Length', str(len(data))); self.end_headers()
        if fault == 'drop':
            self.wfile.write(data[:len(data)//2]); self.wfile.flush(); self.connection.shutdown(socket.SHUT_RDWR); return
        self.wfile.write(data)
hub = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Hub); threading.Thread(target=hub.serve_forever, daemon=True).start()
URL = f'http://127.0.0.1:{hub.server_port}'
def serve(files, **faults): Hub.files, Hub.faults, Hub.seen = files, {k.replace('__', '/'): v for k, v in faults.items()}, []

# ---- one installed copy ----
class Copy:
    n = 0
    def __init__(self, files=OLD):
        Copy.n += 1; self.root = T / f'{Copy.n:03d}'; self.app = self.root / "My App (new) \u0161"; self.local = self.root / 'local'
        for name, data in files.items(): self.put(name, data)
        self.put('settings.json', b'{"theme": "lime"}'); self.put('themes/mine.css', b'my own'); self.put('My notes.txt', b'mine')
        self.local.mkdir(); self.before = tree(self.app)
    def put(self, name, data): p = self.app / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)
    def env(self): return {**os.environ, 'LOCALAPPDATA': str(self.local), 'no_proxy': '127.0.0.1', 'NO_PROXY': '127.0.0.1'}
    def command(self, *args, python=None):
        return [python or PY, *args]
    def __call__(self, python=None, code=0, env={}, **opt):
        opt.setdefault('base', URL)
        e = {**self.env(), **env}
        r = subprocess.run(self.command(str(E2E/'driver.py'), str(self.app), json.dumps(opt), python=python), capture_output=True, env=e, timeout=400, stdin=subprocess.DEVNULL, cwd=TMP)
        if r.returncode != code: raise AssertionError(f'exit {r.returncode}: {opt} {r.stdout.decode()[-600:]} {r.stderr.decode()[-1500:]}')
        return json.loads(r.stdout.decode().strip().splitlines()[-1]) if code == 0 else None
    def now(self): return {n: d for n, d in tree(self.app).items() if not n.startswith('App data/')}  # without its private folder
    def untouched(self): return self.now() == self.before and (self.app/'extras').is_symlink() == (self.app/'extras').exists()
    def expected(self, files): return {**files, 'settings.json': b'{"theme": "lime"}', 'themes/mine.css': b'my own', 'My notes.txt': b'mine'}

print('--- a normal update')
serve(GOOD); c = Copy(); r = c()
check('installs 3.0 and asks to reopen', r['reopen'], r)
check('folder is exactly the new release plus my files', c.now() == c.expected(GOOD), set(c.now()) ^ set(c.expected(GOOD)))
check('settings, my theme and my notes kept', all(c.now()[n] == c.before[n] for n in ('settings.json', 'themes/mine.css', 'My notes.txt')))
check('added and removed files', 'extras/deep/one.txt' in c.now() and 'logo.svg' not in c.now() and 'themes/cone.css' not in c.now())
check('CRLF and odd bytes kept exactly', c.now()['setup.bat'] == GOOD['setup.bat'] and c.now()['themes/neon.css'] == b'body{}\r\n\n\r')
got = {urllib.parse.unquote(u).split(SHA + '/')[-1] for u in Hub.seen if SHA in u}
check('only changed files were downloaded, all from one commit', got == {'manifest.json', 'ui.html', 'window.py', 'app.py', 'setup.bat', 'themes/neon.css', 'extras/deep/one.txt'}, got)
check('yt-dlp upgraded, then the new requirements', [p[0] for p in r['pips']] == ['-U', '-r'] and r['pips'][0][1] == 'yt-dlp[default,curl-cffi]', r['pips'])
check('says what it is doing', any('Downloading version 3.0 (1 of 6)' in s for s in r['steps']) and any('yt-dlp' in s for s in r['steps']), r['steps'])
r2 = c(); check('clicking again before reopening is harmless', not r2['reopen'] and 'reopen' in r2['text'] and c.now() == c.expected(GOOD), r2)
r = c(do='start'); check('first start keeps the new version', r['back'] is False and r['journal'] == 'new', r)
r = c(do='arrived'); check('window works: version is final, work folder gone', r['note'].startswith('Updated to version 3.0.') and not r['work'], r)
check('message comes only once', c(do='arrived')['note'] == '')
r = c(); check('next click: up to date', r['text'] == 'Everything is up to date (version 3.0).' and not r['reopen'], r)

print('--- versions')
serve(release('2.8', {'ui.html': b'old'})); c = Copy(); r = c(); check('never downgrades', not r['reopen'] and c.untouched() and 'up to date' in r['text'], r)
serve(release('2.10', {'ui.html': b'new'})); c = Copy(); check('2.10 is newer than 2.9', c()['reopen'] and c.now()['ui.html'] == b'new')
serve(release('2.9', {'ui.html': b'forgot to change the number'})); c = Copy(); check('same number: nothing happens', not c()['reopen'] and c.untouched())
serve(release('3.0', python='3.99')); c = Copy(); r = c(); check('needs newer Python: says so, changes nothing', 'newer Python' in r['text'] and c.untouched(), r)
serve(GOOD); c = Copy(); c.put('manifest.json', b'{broken'); r = c(); check('damaged manifest on the PC heals itself', r['reopen'] and {**c.now(), **GOOD} == c.now(), r)
c = Copy(); (c.app/'manifest.json').unlink(); check('missing manifest too', c()['reopen'] and c.now()['ui.html'] == GOOD['ui.html'])
c = Copy(); c.put('downloader.py', b'damaged'); c.before = c.now(); check('damaged app file is repaired by the update', c()['reopen'] and c.now()['downloader.py'] == GOOD['downloader.py'])

print('--- test builds')
one = release('2.11', {'ui.html': b'test one'}); two = release('2.11', {'ui.html': b'test two'})
FOLLOW = b'{"theme": "lime", "channel": "test", "size": [700, 600]}'
def tester(files=OLD): c = Copy(files); c.put('settings.json', FOLLOW); c.before = c.now(); return c
serve(OLD); Hub.test = one
c = Copy(); r = c(); check('a normal copy never sees the test branch', not r['reopen'] and c.untouched() and 'up to date (version 2.9).' in r['text'] and not [u for u in Hub.seen if TEST in u], r)
c = tester(); r = c(); check('a test copy gets the test build', r['reopen'] and c.now()['ui.html'] == b'test one', r); check('and says so', c(do='arrived')['note'].startswith('Updated to version 2.11 test.'))
check('it stays a test copy', c.now()['settings.json'] == FOLLOW)
r = c(); check('no new build: up to date', r['text'] == 'Everything is up to date (version 2.11 test).' and not r['reopen'], r)
Hub.test = two; r = c(); check('a new build with the same number arrives too', r['reopen'] and c.now()['ui.html'] == b'test two', r); c(do='arrived')
Hub.test = release('2.8', {'ui.html': b'old'}); now = c.now(); r = c(); check('but it never goes back', not r['reopen'] and c.now() == now, r)
serve(OLD, refs=429); Hub.test = one; c = tester(); check('second address works for test builds', c()['reopen'] and c.now()['ui.html'] == b'test one')
serve(GOOD); Hub.test = None; c = tester(); r = c(); check('no test branch: says so, does not take the normal version', 'no test version' in r['text'] and c.untouched(), r)
Hub.test = one
c = tester(); c.put('settings.json', b'{"channel": "v3"}'); r = c(); check('a copy that followed the 3.0 branch gets the test builds now', r['reopen'] and c.now()['ui.html'] == b'test one' and c.now()['settings.json'] == b'{"channel": "v3"}', r)
Hub.test = None
serve(release('3.0', {'ui.html': b'one'}, shown='1.0')); c = Copy(); r = c(); check('1.0 is newer than the test builds before it', r['reopen'] and any('Downloading version 1.0 (' in s for s in r['steps']), r); check('and is called 1.0', c(do='arrived')['note'].startswith('Updated to version 1.0.'))
r = c(); check('also when there is nothing newer', r['text'] == 'Everything is up to date (version 1.0).', r)
serve(release('3.1', {'ui.html': b'two'}, shown='1.1')); r = c(); check('1.1 is newer than 1.0', r['reopen'] and c.now()['ui.html'] == b'two', r); c(do='start'); r = c(do='start', tried_ago=61); check('1.1 fails: 1.0 is back, with the right names', r['back'] and c.now()['ui.html'] == b'one' and "Version 1.1 didn't start on this PC, so 1.0 is back." in c(do='arrived')['note'], r)
serve(release('3.1', {'ui.html': b'two'}, shown='1.1; rm')); r = c(); check('an odd number to show is refused', not r['reopen'] and "doesn't look right" in r['text'], r)
serve(GOOD)
for odd in (b'{"channel": "main"}', b'{"channel": "v3-temporary-beforetest"}', b'{"channel": ["test"]}', b'{"channel": {"v3": 1}}', b'{"channel": null}', b'{"channel": "../test"}', b'[]', b'"v3"', b'', b'{broken', b'\xff', b'\0' * 90, b'[' * 200_000, b'{"channel":' * 100_000):
    c = Copy(); c.put('settings.json', odd); check(f'settings {odd[:50]!r}: normal version', c()['reopen'] and c.now()['ui.html'] == GOOD['ui.html'] and c.now()['settings.json'] == odd)
serve(release('2.12', drop=[n for n in BASE if n.startswith('Docs/')], change={'Papers/Patch notes.txt': b'x'})); c = Copy(); c(); check('a renamed folder leaves nothing behind', not (c.app/'Docs').exists() and (c.app/'Papers/Patch notes.txt').exists())
c = Copy(); c.put('Docs/my own.txt', b'mine'); c(); check('unless the person put something in it', sorted(p.name for p in (c.app/'Docs').iterdir()) == ['my own.txt'])

print('--- the person\'s own files')
LIST = b'[{"url": "https://a.test/1", "kind": "mp4", "name": "my list"}]\n'
serve(GOOD); c = Copy(); c.put('queue.json', LIST); c.put('history.json', b'{"count": 7}'); c(); c(do='start'); check('the unfinished list and the history stay as they are', c.now()['queue.json'] == LIST and c.now()['history.json'] == b'{"count": 7}' and c.now()['ui.html'] == GOOD['ui.html'])
c = Copy(); c.put('queue.json', LIST); c(kill=5, code=9); c(do='start'); check('also when an update is undone', c.now()['queue.json'] == LIST and c.now()['ui.html'] == BASE['ui.html'])
files = {n: d for n, d in GOOD.items() if n != 'manifest.json'}; files['queue.json'] = b'[]'; serve({**files, 'manifest.json': manifest_of(files, '3.0')})
c = Copy(); c.put('queue.json', LIST); c.before = c.now(); r = c(); check('a version that brings its own list is refused', c.untouched() and "doesn't look right" in r['text'], r)
serve(GOOD); c = Copy(); c.put('themes/neon.css', b'I made this'); r = c()
check('own file with a name the app now needs is kept as a copy', c.now().get('themes/neon (yours).css') == b'I made this' and c.now()['themes/neon.css'] == GOOD['themes/neon.css'])
c = Copy(); c.put('logo.svg', b'my cat'); c(); check('a dropped file that was edited is left alone', c.now()['logo.svg'] == b'my cat')
outside = T/'outside'; outside.mkdir()
if True:
    c = Copy(); link(outside, c.app/'extras'); r = c(); check('folder that leads outside is refused', not r['reopen'] and not list(outside.iterdir()) and 'somewhere else' in r['text'], r)

print('--- bad downloads')
for fault, say in dict(tamper='damaged', short='damaged', long="doesn't look right", drop="Can't reach GitHub").items():
    serve(GOOD, **{'window.py': fault}); c = Copy(); r = c(); check(f'file {fault}: refused, nothing changed', not r['reopen'] and c.untouched() and say in r['text'] and not r['work'], r)
for code, say in ((404, "isn't complete"), (429, 'too many'), (500, "isn't working")):
    serve(GOOD, **{'ui.html': code}); c = Copy(); r = c(); check(f'file gives {code}: clear message, nothing changed', not r['reopen'] and c.untouched() and say in r['text'], r)
serve(GOOD, **{'manifest.json': 'drop'}); c = Copy(); r = c(); check('manifest cut off', "Can't reach" in r['text'] and c.untouched(), r)
for junk in (b'<html>login</html>', b'[]', b'{}', b'{"version":"3.0","python":"3.10","files":{}}', b'\xff\xfe'):
    serve({**GOOD, 'manifest.json': junk}); c = Copy(); r = c(); check(f'manifest is {junk[:20]!r}: refused', "doesn't look right" in r['text'] and c.untouched(), r)
serve(GOOD, refs=429); c = Copy(); check('first address busy: second one is used', c()['reopen'])
serve(GOOD, refs=429, api=403); c = Copy(); r = c(); check('both busy: says try later', 'too many requests' in r['text'] and c.untouched(), r)
serve(GOOD, refs=404, api=404); c = Copy(); r = c(); check('no such page', "can't be found" in r['text'] and c.untouched(), r)
serve(GOOD, refs=503, api=503); c = Copy(); r = c(); check('GitHub down', "isn't working" in r['text'] and c.untouched(), r)
c = Copy(); r = c(base='http://127.0.0.1:9', pip=[0, 'already', 'Retry(total=0']); check('offline', "Can't reach GitHub. Check your internet" in r['text'] and c.untouched(), r)

print('--- a manifest that tries to escape')
evil = ['../evil.txt', 'a/../../evil.txt', '/etc/evil', 'C:/evil.txt', 'C:evil.txt', '..\\evil.txt', 'a\\b.txt', '\\\\pc\\share\\x', 'x:stream', 'settings.json', 'Settings.JSON', 'queue.json', 'Queue.json', 'history.json', 'History.json',
        'manifest.json', 'x.lnk', 'con', 'NUL.txt', 'themes/aux.css', 'com1 .txt', 'trailing.', 'trailing ', '.git/config', './app.py', 'a//b', '', ' x', 'x\n', 'x\0', '~/x', '%TEMP%/x', 'a/', 'app.py.updating', 'x'*200, 'caf\u00e9.txt']
for name in evil:
    files = {n: d for n, d in GOOD.items() if n != 'manifest.json'}; files[name] = b'evil'
    serve({**files, 'manifest.json': manifest_of(files, '3.0')})
    if evil.index(name) in (0, 2, 3, 5, 9): # the whole way for a few, the rest by asking the checker
        c = Copy(); r = c(); bad = c.untouched() and "doesn't look right" in r['text'] and not list(c.root.rglob('evil*'))
        check(f'refused: {name!r}', bad, r)
sys.path.insert(0, str(MASTER)); import updater  # the copy, so nothing here can touch the repository
check(f'all {len(evil)} bad names refused', not [n for n in evil if updater.allowed(n)], [n for n in evil if updater.allowed(n)])
check('every real file name accepted', all(updater.allowed(n) for n in BASE))
for label, change in (('same file twice', lambda m: m['files'].update({'APP.PY': m['files']['app.py']})), ('negative size', lambda m: m['files']['app.py'].update(size=-1)),
                      ('huge size', lambda m: m['files']['app.py'].update(size=10**12)), ('no hash', lambda m: m['files']['app.py'].pop('sha256')), ('odd version', lambda m: m.update(version='3.0; rm'))):
    m = json.loads(GOOD['manifest.json']); change(m)
    try: updater.read_manifest(json.dumps(m)); check('refused: ' + label, False)
    except ValueError: check('refused: ' + label, True)

print('--- releases that don\'t work')
for label, change in (('syntax error', {'window.py': b'def broken(:\n'}), ('crashes when loaded', {'updater.py': b'raise RuntimeError\n'}), ('needs a missing package', {'downloader.py': b'import not_there\n' + BASE['downloader.py']}), ('broken app.py', {'app.py': b'import nonsense_\n'})):
    serve(release('3.0', change)); c = Copy(); r = c(); check(f'{label}: refused, nothing changed', not r['reopen'] and c.untouched() and "doesn't work on this PC" in r['text'], r)
serve(GOOD); c = Copy(); r = c(reqcode=1); check('new package can\'t be installed: nothing changed', not r['reopen'] and c.untouched() and 'part that' in r['text'], r)

print('--- a file that can\'t be replaced')
for name in ('app.py', 'ui.html', 'manifest.json', 'window.py'):
    serve(GOOD); c = Copy(); r = c(fail=name); check(f'{name} in use: all put back', not r['reopen'] and c.untouched() and 'old version' in r['text'] and not r['work'], r)
c = Copy(); os.chmod(c.app/'ui.html', 0o444); check('read-only file is still updated', c()['reopen'] and c.now()['ui.html'] == GOOD['ui.html'])

print('--- power cut')
serve(GOOD); c = Copy(); total = c()['count']; bad, kinds = [], set()
for half in (False, True):
    for k in range(1, total + 1):
        serve(GOOD); c = Copy(); c(kill=k, half=half, code=9)
        mixed = c.now()
        r = c(do='start'); r2 = c(do='start')
        kinds.add('mixed' if mixed not in (c.before, c.expected(GOOD)) else 'clean')
        if not (c.untouched() and r2['back'] is False and r2['journal'] is None): bad.append((k, half, r, set(c.now()) ^ set(c.before)))
        elif not c()['reopen'] or c.now() != c.expected(GOOD): bad.append((k, 'could not update afterwards'))
check(f'cut at each of the {total} steps: old version complete again, and Update works after', not bad and 'mixed' in kinds, bad)
bad = []
for j in range(1, 40):   # and cut again while it is putting things back
    serve(GOOD); c = Copy(); c(kill=total - 1, code=9)
    try: c(do='start', kill=j); break
    except AssertionError as e:
        if 'exit 9' not in str(e): raise
    c(do='start')
    if not c.untouched(): bad.append(j)
check(f'cut again during the repair ({j - 1} places): still complete', not bad and j > 5, (bad, j))

print('--- a new version that never shows its window')
serve(GOOD); c = Copy(); c(); c(do='start'); r = c(do='start'); check('second start within a minute: still trying', r['back'] is False and c.now() == c.expected(GOOD), r)
r = c(do='start', tried_ago=61); check('after a minute: old version back', r['back'] is True and c.untouched(), r)
check('and says so', "3.0 didn't start on this PC, so 2.9 is back" in c(do='arrived')['note'])

print('--- yt-dlp only')
c = Copy(); r = c(repo=''); check('no page set: speaks only about yt-dlp', r['text'] == 'yt-dlp is up to date.' and not r['reopen'], r)
r = c(repo='', pip=[0, 'Successfully installed yt-dlp']); check('no page set, yt-dlp newer: reopens', r['reopen'], r); check('note after reopening', c(do='arrived')['note'].strip() == 'Updated yt-dlp.')
r = c(repo='', pip=[1]); check('pip fails', "Couldn't update yt-dlp" in r['text'], r)
r = c(repo='', pip=[0, '', 'WARNING: Retrying (Retry(total=0, connect=None']); check('pip offline but content: not called a success', "Couldn't update yt-dlp" in r['text'], r)
serve(OLD); r = c(pip=[0, 'Successfully installed yt-dlp']); check('yt-dlp newer, app same', r['reopen'] and 'already the newest version (2.9)' in c(do='arrived')['note'], r)
serve(GOOD, refs=503, api=503); r = c(pip=[0, 'Successfully installed yt-dlp']); n = c(do='arrived')['note']; check('yt-dlp newer, GitHub down: says both', r['reopen'] and n.startswith('Updated yt-dlp.') and "GitHub isn't working" in n, (r, n))
serve(GOOD); c = Copy(); r = c(pip=[1]); check('app updates even when yt-dlp can\'t', r['reopen'] and "yt-dlp couldn't" in c(do='arrived')['note'], r)

print('--- two windows')  # marker
serve(GOOD); c = Copy()
e = {**c.env()}
p = subprocess.Popen(c.command(str(E2E/'driver.py'), str(c.app), '{"do":"lock"}'), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=e, cwd=TMP); p.stdout.readline()
r = c(); check('second window refuses while the first updates', 'Another' in r['text'] and c.untouched(), r)
p.kill(); p.wait()
time.sleep(.5); check('a crashed window doesn\'t block the next', c()['reopen'])

if True:
    print('--- the real program, from click to reopened window')
    def play(c, click='2.9', wait=lambda l: len(l) >= 3, extra={}, limit=60):
        log = c.root/'log'; log.unlink(missing_ok=True); runner = c.root/'site'; runner.mkdir(exist_ok=True)
        # sitecustomize points the updater at the made-up GitHub in every process, and stands in for pip
        (runner/'sitecustomize.py').write_text(f'''
import sys, importlib.abc, importlib.util
class F(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path, target=None):
        if name != "updater": return None
        sys.meta_path.remove(self); spec = importlib.util.find_spec("updater"); run = spec.loader.exec_module
        def go(m):
            run(m); m.REPO="o/r"; m.REFS="{URL}/{{repo}}/info/refs?service=x"; m.RAW="{URL}/raw./{{repo}}/{{commit}}/{{path}}"
            class R: returncode, stdout, stderr = 0, "", ""
            m.pip = lambda *a: R
        spec.loader.exec_module = go; return spec
sys.meta_path.insert(0, F())''')
        env = {**c.env(), 'PYTHONPATH': os.pathsep.join([str(runner), str(E2E/'stub')]), 'STUB_LOG': str(log), 'STUB_CLICK': click, **extra}
        subprocess.run([PY, 'app.py'], cwd=c.app, env=env, timeout=120)
        end = time.time() + limit
        lines = lambda: [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []
        while time.time() < end and not wait(lines()): time.sleep(.2)
        time.sleep(.5); return lines()
    serve(GOOD); c = Copy(); l = play(c)
    check('2.9 opens, Update, closes, 3.0 opens by itself with a message', len(l) == 3 and l[0]['version'] == '2.9' and l[2]['version'] == '3.0' and l[2]['color'] == 'blue' and l[2]['notice'].startswith('Updated to version 3.0'), l)
    check('and it is final', not list(c.root.rglob('journal.json')) and c.now() == c.expected(GOOD))
    serve(release('3.0', {'window.py': BASE['window.py'] + b'\nCRASH = 1\n'})); c = Copy(); l = play(c)
    check('3.0 crashes while opening: 2.9 comes back by itself and says so', len(l) == 3 and l[2]['version'] == '2.9' and "3.0 didn't start" in l[2]['notice'] and c.untouched(), l)
    serve(release('3.0', {'window.py': BASE['window.py'] + b'\nHANG = 1\n'})); c = Copy(); l = play(c)
    j = next(c.root.rglob('journal.json')); d = json.loads(j.read_text()); d['tried'] -= 61; j.write_text(json.dumps(d))
    l = play(c, click='', wait=lambda l: len(l) >= 1)
    check('3.0 opens but its page is dead: the next start brings 2.9 back', l and l[-1]['version'] == '2.9' and c.untouched(), l)
    serve(GOOD); c = Copy(); c(kill=5, code=9); l = play(c, click='', wait=lambda l: len(l) >= 1)
    check('power cut, then a normal double-click: 2.9 opens and explains', l and l[0]['version'] == '2.9' and 'interrupted' in l[0]['notice'] and c.untouched(), l)

    print('--- from the versions that people really have')
    def earlier(commit):
        """The files of a version as GitHub gave them out, from this repository's own history. None if that isn't here (a ZIP has none)."""
        def show(name): r = subprocess.run(['git', '-C', str(HERE), 'show', f'{commit}:{name}'], capture_output=True); return r.stdout if r.returncode == 0 else None
        try: names = json.loads(show('manifest.json') or b'{}').get('files')
        except OSError: names = None  # no Git
        return {n: show(n) for n in (*names, 'manifest.json')} if names else None
    NEW = release('3.0', {'ui.html': BASE['ui.html'] + b'<!-- one -->\n'}, shown='1.0'); NEXT = release('3.0', {'ui.html': BASE['ui.html'] + b'<!-- two -->\n'}, shown='1.0')
    ROW = {'url': 'https://a.test/1', 'kind': 'mp4', 'quality': '720', 'folder': str(T), 'name': 'my list', 'whole': False, 'prefix': '', 'depth': 0, 'read': True, 'cover': False, 'pieces': []}
    MINE = {'theme': 'lime', 'cover': False, 'choices': {'kind': 'mp3', 'type': 'original', 'sound': 'wav', 'quality': '720', 'rate': '320'}, 'folder': str(T), 'size': [700, 600]}
    for name, commit, version, more in (('the 3.0 test build', 'af19244', '3.0', {'channel': 'v3'}), ('2.11', 'be9528f', '2.11', {})):
        old = earlier(commit); wish = {**MINE, **more}
        if not old: print(f'NOT TESTED HERE: updating from {name}, because this folder has no Git history with it.'); continue
        check(f'{name}: is complete', all(d is not None and hashlib.sha256(d).hexdigest() == json.loads(old['manifest.json'])['files'][n]['sha256'] for n, d in old.items() if n != 'manifest.json'))
        def ready(): c = Copy(old); c.put('settings.json', json.dumps(wish).encode()); c.put('queue.json', json.dumps([ROW]).encode()); return c
        def kept(c): now = c.now(); return json.loads(now['settings.json']) == wish and [r['url'] for r in json.loads(now['queue.json'])] == [ROW['url']] and now['themes/mine.css'] == b'my own' and now['My notes.txt'] == b'mine'
        def is_now(c, files): now = c.now(); return all(now.get(n) == d for n, d in files.items()) and set(now) == {*files, 'settings.json', 'queue.json', 'themes/mine.css', 'My notes.txt'}
        three = bool(more); extra = ' test' if three else ''
        # what the others have must not reach this copy
        if three: serve(release('9.9')); Hub.test, Hub.v3 = NEW, NEW  # its first update comes from its own branch, the next ones from test
        else: serve(NEW); Hub.test, Hub.v3 = release('9.8'), release('9.7')
        c = ready(); r = c(); check(f'{name}: updates to this version', r['reopen'] and is_now(c, NEW), (r, set(c.now()) ^ set(NEW)))
        check(f'{name}: settings and list exactly as they were', [c.now()[n] for n in ('settings.json', 'queue.json')] == [json.dumps(x).encode() for x in (wish, [ROW])])
        r = c(do='arrived'); check(f'{name}: says so', r['note'].startswith(f'Updated to version 3.0{extra}.'), r)
        r = c(); check(f'{name}: then it is up to date', not r['reopen'] and f'up to date (version 1.0{extra})' in r['text'], r)
        if three: Hub.test, Hub.v3 = NEXT, None
        else: Hub.files = NEXT
        r = c(); check(f'{name}: ' + ('takes the next build with the same number' if three else 'the same number again is nothing new'), r['reopen'] == three and is_now(c, NEXT if three else NEW) and kept(c), r)
        if three: Hub.v3 = NEXT
        c = ready(); c(kill=9, code=9); r = c(do='start'); check(f'{name}: a power cut halfway brings it back', r['back'] is True and is_now(c, old) and kept(c), r)
        c = ready(); c(); c(do='start'); r = c(do='start', tried_ago=61); check(f'{name}: a new version that never opens is taken back', r['back'] is True and is_now(c, old) and kept(c), r)
        # and with its own window, from the click to the reopened window
        if three: Hub.test = Hub.v3 = NEW
        else: Hub.files = NEW
        c = ready(); l = play(c, click=version)
        check(f'{name}: click, close, reopen, with everything in place', len(l) == 3 and l[2]['notice'].startswith(f'Updated to version 1.0{extra}.') and l[2]['version'] == '1.0' and is_now(c, NEW) and kept(c), l)
        if three: Hub.test = NEXT; l = play(c, click='1.0'); check(f'{name}: and the same for the next build, by this version', len(l) == 3 and is_now(c, NEXT) and kept(c), l)
    Hub.test = Hub.v3 = None

    print('--- with the real pip')
    venv = T/'venv'; subprocess.run([PY, '-m', 'venv', str(venv)], check=True)
    site = next(venv.glob(PACKAGES)); (site/'more.pth').write_text(str(next(Path(sys.prefix).glob(PACKAGES))))
    vp = str(venv/PYTHON)
    serve(release('3.0', {'requirements.txt': BASE['requirements.txt'] + b'snowballstemmer\n', 'downloader.py': b'import snowballstemmer\n' + BASE['downloader.py']}))
    had = subprocess.run([vp, '-c', 'import snowballstemmer'], capture_output=True).returncode
    c = Copy(); r = c(python=vp, realpip=True); check('a new Python package arrives with the update', had == 1 and r['reopen'] and subprocess.run([vp, '-c', 'import snowballstemmer']).returncode == 0, r)
    c = Copy(); r = c(python=vp, realpip=True, repo='', env={'PIP_INDEX_URL': 'http://127.0.0.1:9/simple'}); check('real pip without internet: says so', "Couldn't update yt-dlp" in r['text'], r)
    c = Copy(); r = c(python=vp, realpip=True, repo=''); check('real pip with internet: up to date', r['text'] == 'yt-dlp is up to date.' or r['reopen'], r)

    print('--- the real GitHub (another project\'s public page, only reading)')
    updater.REPO = 'yt-dlp/yt-dlp'
    commit = updater.newest_commit(); check('finds the newest commit', re.fullmatch('[0-9a-f]{40}', commit), commit)
    check('reads a file of that commit', b'yt-dlp' in updater.fetch_file(commit, 'README.md', 1_000_000))
    updater.REPO = 'yt-dlp/there-is-no-such-project'
    try: updater.newest_commit(); check('unknown project', False)
    except updater.Problem as e: print('     unknown project says:', e); check('unknown project gives a message', True)

    print('--- the button inside the app')
    import window
    window.updater.run = lambda tell: (tell('Working'), time.sleep(.5), updater.Result('Everything is up to date (version 2.9).', False))[2]
    api = window.Api(); api._queue.busy = lambda: True; api.update(); check('refuses while downloads run', not api._updating and 'Let the queue finish' in api._queue.snapshot()['notice']['text'])
    del api._queue.busy; item = window.DownloadQueue; api.update(); time.sleep(.1); s = api.get_state()
    check('shows its progress', s['updating'] and s['step'] == 'Working' and s['version'] == updater.shown(updater.installed()), s)
    check('nothing can be added meanwhile', api.add([['https://x.test/a', False]], 'mp4', '1080') is False)
    called = []; api._queue.retry = called.append; api.retry(1); check('nor retried', not called)
    time.sleep(.7); s = api.get_state(); check('then says the result', not s['updating'] and 'up to date' in s['notice']['text'], s); api.retry(1); check('retry works again', called == [1])
    window.updater.run = lambda tell: 1 / 0; api.update(); time.sleep(.3); s = api.get_state(); check('even a bug in the updater leaves the app usable', not s['updating'] and "didn't work" in s['notice']['text'], s)

    print('--- release.py')
    f = T/'repo'; shutil.copytree(REPO, f); run = lambda *a: subprocess.run([PY, 'release.py', *a], cwd=f, capture_output=True, text=True)
    r = run('99.0'); check('asks for patch notes first', r.returncode and 'no entry for 99.0' in r.stderr, r)
    notes = f/'Docs/Patch notes.txt'; notes.write_bytes(notes.read_bytes().replace(b'Newest first.\r\n\r\n', b'Newest first.\r\n\r\n99.0 - 1 January 2027\r\nAdded\r\n- x\r\n\r\n', 1)); (f/'themes/new.css').write_text('x'); (f/'stray.mp4').write_text('x')
    r = run('99.0'); check('makes 99.0', r.returncode == 0 and json.loads((f/'manifest.json').read_text())['version'] == '101.0' and json.loads((f/'manifest.json').read_text())['shown'] == '99.0' and 'New: themes/new.css' in r.stdout and 'stray.mp4 is not part' in r.stdout, r)
    r = run('0.9'); check('refuses to go back', r.returncode and '0.9 is older than 99.0' in r.stderr, r)
    (f/'window.py').write_text('def x(:'); check('refuses broken Python', 'window.py' in run().stderr); shutil.copy(REPO/'window.py', f)
    (f/'ui.html').write_text('C:' + '\\Users\\' + 'someone'); check('refuses private paths', 'private' in run().stderr); shutil.copy(REPO/'ui.html', f)
    (f/'setup.bat').write_bytes(b'a\nb'); check('refuses wrong line endings in .bat', 'CRLF' in run().stderr); shutil.copy(REPO/'setup.bat', f); run()
    serve({n: d for n, d in tree(f).items()}); c = Copy(); r = c(); check('what release.py made installs over 2.9', r['reopen'] and c.now()['themes/new.css'] == b'x', r)
    shutil.copy(REPO/'ui.html', f); go = f"import sys; sys.argv=['x']; import updater as u, release; u.RAW='{URL}/raw./{{repo}}/{{commit}}/{{path}}'; u.REFS='{URL}/{{repo}}/info/refs?service=x'; release.verify()"
    env = {**os.environ, 'no_proxy': '127.0.0.1'}; ask = lambda: subprocess.run([PY, '-c', go], cwd=f, env=env, capture_output=True, text=True)
    r = ask(); check('--verify is happy with a complete upload', r.returncode == 0 and 'Good: version 99.0' in r.stdout, r)
    Hub.files = {**Hub.files, 'setup.bat': Hub.files['setup.bat'].replace(b'\r\n', b'\n')}; r = ask(); check('--verify notices rewritten line endings', r.returncode and 'setup.bat' in r.stderr, r)
    Hub.test = {n: d for n, d in tree(f).items()}; Hub.files = {}
    go = f"import runpy, sys; sys.path.insert(0, '.'); import updater as u; u.RAW='{URL}/raw./{{repo}}/{{commit}}/{{path}}'; u.REFS='{URL}/{{repo}}/info/refs?service=x'; sys.argv[1:] = ['--verify', 'test']; runpy.run_path('release.py', run_name='__main__')"
    r = ask(); check('--verify test looks at the test branch', r.returncode == 0 and 'Good: version 99.0' in r.stdout and 'Test copies' in r.stdout, r)
    r = run('--verify', 'v3'); check('--verify does not know other names', r.returncode and '--verify test' in r.stderr, r); Hub.test = None
    (f/'queue.json').write_text('[]'); (f/'history.json').write_text('{}'); r = run(); check('the unfinished list and the history never get into a version', r.returncode == 0 and 'history.json' not in r.stdout + (f/'manifest.json').read_text() and 'queue.json' not in r.stdout + (f/'manifest.json').read_text(), r)
    one = [l for p in MASTER.glob('*.py') for l in p.read_text().splitlines() if 'FiZi117' in l]
    check('the page is written in exactly one place', one == ['REPO = "FiZi117/magickat-downloader"  # the app\'s public GitHub page, "owner/name"'], one)
    a, b = ({n: d for n, d in tree(x).items() if n not in ('settings.json', 'queue.json', 'history.json') and '__pycache__' not in n} for x in (MASTER, REPO))
    check('upload folder has exactly the app plus the files for GitHub', set(a) == set(json.loads(a['manifest.json'])['files']) | {'manifest.json'} and set(b) - set(a) == GITHUB, set(a) ^ set(b))
print(sum(ok), 'of', len(ok), 'passed')
