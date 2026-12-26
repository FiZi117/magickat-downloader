"""The app opens with the folder and options from last time."""
from common import *
import json, os, shutil, threading
import window as app
from playwright.sync_api import sync_playwright
app.SETTINGS = TMP / 'choices_settings.json'; HOME = str(app.Path.home() / 'Downloads'); ok = []
def check(label, cond, extra=''): ok.append(bool(cond)); print(('PASS ' if cond else 'FAIL ') + label, '' if cond else extra)
def saved(): return json.loads(app.SETTINGS.read_text(encoding='utf-8'))
def start(settings=None):
    if settings is not None: app.SETTINGS.write_text(settings if isinstance(settings, str) else json.dumps(settings), encoding='utf-8')
    return app.Api()
class Window:  # stands in for the folder question
    def __init__(self, *answer): self.answer, self.asked = answer, None
    def create_file_dialog(self, kind, directory): self.asked = directory; return self.answer or None
note = lambda api: api._queue.snapshot()['notice']['text']

# the folder
mine = folder('choices_Müsic 音楽')
app.SETTINGS.unlink(missing_ok=True); a = start(); check('first start: Downloads, without a remark', a.get_folder() == HOME and note(a) == '', (a.get_folder(), note(a)))
check('and nothing is written yet', not app.SETTINGS.exists())
a = start({'theme': 'lime', 'channel': 'v3', 'size': [600, 600], 'cover': False}); a._window = Window(mine)
check('Browse picks a folder', a.choose_folder() == mine and a._window.asked == HOME)
check('the other settings are kept', saved() == {'theme': 'lime', 'channel': 'v3', 'size': [600, 600], 'cover': False, 'folder': mine}, saved())
a = start(); a._window = Window(); check('next time it is still there', a.get_folder() == mine and note(a) == '', (a.get_folder(), note(a)))
check('closing the question changes nothing', a.choose_folder() == mine and a._window.asked == mine and saved()['folder'] == mine)
a = start(); a._queue.add = lambda links, kind, quality, to, cover: setattr(a, 'to', to); a.add([['https://a.example/1', False]], 'mp4', '1080'); check('downloads go there, even before the window asked', a.to == mine)
shutil.rmtree(mine); a = start(); check('folder gone: Downloads, and says so', a.get_folder() == HOME and "isn't there" in note(a), (a.get_folder(), note(a)))
a.get_folder(); check('says so once', a._queue.snapshot()['notice']['id'] == 1)
a.set_choices({'kind': 'mp3'}); a.set_theme('xp'); os.makedirs(mine); a = start(); check('back again: used again', a.get_folder() == mine and note(a) == '', a.get_folder())
file = folder('choices_x') + '/file'; open(file, 'w').close()
for odd in (5, ['x'], {}, True, 'Music', file, '\0', 'x' * 9000): check(f'odd folder {str(odd)[:9]!r}: Downloads', start({'folder': odd}).get_folder() == HOME)
for odd in (None, ''): a = start({'folder': odd}); check(f'folder {odd!r}: Downloads, no remark', a.get_folder() == HOME and note(a) == '')

# the options
full = {'kind': 'mp3', 'type': 'mkv', 'sound': 'm4a', 'quality': '2160', 'rate': '320'}
a = start({'theme': 'lime'}); check('no options yet', a.get_choices() == {})
a.set_choices(full); check('options are kept, and so is the rest', start().get_choices() == full and saved()['theme'] == 'lime', saved())
a.set_choices({**full, 'quality': '9000', 'sound': 'exe', 'more': 1}); check('nothing unknown is written', saved()['choices'] == {'kind': 'mp3', 'type': 'mkv', 'rate': '320'}, saved())
for odd in ('[]', '{"choices": 5}', '{"choices": ["mp3"]}', '{"choices": {"kind": ["mp3"], "type": {}, "rate": 320, "quality": null}}', 'not json', ''): check(f'odd settings {odd[:22]!r}: the usual options', start(odd).get_choices() == {} and start().get_folder() == HOME)
a = start({'theme': 'lime'}); jobs = [threading.Thread(target=f) for _ in range(40) for f in (lambda: a.set_choices(full), lambda: a.set_cover(False), lambda: a.set_theme('xp'), lambda: a.remember_size(600, 700))]
[j.start() for j in jobs]; [j.join() for j in jobs]; check('changes at the same moment all arrive', saved() == {'theme': 'xp', 'choices': full, 'cover': False, 'size': [600, 700]}, saved())

# and in the window
names = ['get_state', 'get_folder', 'get_theme', 'set_theme', 'get_cover', 'set_cover', 'get_choices', 'set_choices']
with sync_playwright() as p:
    br = browser(p); errs = []
    def opened():
        api = app.Api(); pg = br.new_page(viewport={'width': 520, 'height': 570}); pg.on('pageerror', lambda e: errs.append(str(e)))
        for n in names: pg.expose_function('py_' + n, getattr(api, n))
        pg.add_init_script("window.pywebview={api:{" + ",".join(f"{n}:(...a)=>window.py_{n}(...a)" for n in names) + "}};addEventListener('DOMContentLoaded',()=>setTimeout(()=>dispatchEvent(new Event('pywebviewready')),50));")
        pg.goto(PAGE); pg.wait_for_timeout(700); return pg
    look = lambda pg: pg.evaluate("[document.querySelector('[name=kind]:checked').value,...['type','quality','sound','rate'].map(i=>document.getElementById(i).value)]")
    app.SETTINGS.unlink(); pg = opened(); check('window, first start: Video, MP4, 1080p, and MP3 at 192 for audio', look(pg) == ['mp4', 'mp4', '1080', 'mp3', '192'], look(pg))
    check('looking changes nothing', not app.SETTINGS.exists())
    pg.select_option('#type', 'mkv'); pg.select_option('#quality', '720'); pg.wait_for_timeout(200); pg.close()
    pg = opened(); check('video options come back', look(pg) == ['mp4', 'mkv', '720', 'mp3', '192'] and pg.is_visible('#type'), look(pg))
    check('without a tip in the status line', pg.inner_text('#status').startswith('Ready') or 'MKV' not in pg.inner_text('#status'), pg.inner_text('#status'))
    pg.check('[value=mp3]'); pg.select_option('#rate', '320'); pg.wait_for_timeout(200); pg.close()
    pg = opened(); check('audio comes back, with the video options still there', look(pg) == ['mp3', 'mkv', '720', 'mp3', '320'] and pg.is_visible('#sound') and pg.is_visible('#rate') and pg.is_hidden('#type') and pg.is_visible('#coverbox'), look(pg))
    pg.select_option('#sound', 'wav'); pg.wait_for_timeout(200); pg.close()
    pg = opened(); check('WAV comes back with the quality and cover grayed out', look(pg) == ['mp3', 'mkv', '720', 'wav', '320'] and pg.is_disabled('#rate') and pg.is_disabled('#cover') and not pg.is_checked('#cover'), look(pg))
    pg.select_option('#sound', 'm4a'); check('and the cover setting survived', pg.is_checked('#cover') and app.Api().get_cover()); check('the link box and list start empty', pg.input_value('#url') == '' and pg.locator('#list li').count() == 0); pg.close()
    app.SETTINGS.write_text(json.dumps({'folder': '/no/such/place', 'choices': {'kind': 'new', 'type': 'avi', 'quality': '480'}})); pg = opened()
    check('options from another version: the usual ones instead', look(pg) == ['mp4', 'mp4', '480', 'mp3', '192'], look(pg))
    check('folder gone: the window shows Downloads and says so', pg.input_value('#folder') == HOME and "isn't there" in pg.inner_text('#status'), (pg.input_value('#folder'), pg.inner_text('#status')))
    pg.wait_for_timeout(5500); check('and keeps saying it', "isn't there" in pg.inner_text('#status')); check('no script errors', not errs, errs); br.close()
print(sum(ok), 'of', len(ok), 'passed')
