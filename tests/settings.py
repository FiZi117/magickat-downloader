"""The settings page: every setting, what it changes, the small windows, and Schizo mode with its noises and buttons."""
from realapp import *
from looks import SETTINGS
import array, sys, wave
import downloader, history, recovery, window
ok = []
def check(label, cond, extra=''): ok.append(bool(cond)); print(('PASS ' if cond else 'FAIL ') + label, '' if cond else extra, flush=True)
HOME = Path(folder('settings-py')); usual = {name: what[0] for name, what in window.OPTIONS.items()}

print('--- the Python side'); window.SETTINGS = HOME / 'settings.json'; read = lambda: json.loads(window.SETTINGS.read_text())
heard = []; window.play_sound = lambda name, volume=70: heard.append((name, volume)); api = window.Api()
check('at first: the usual ones', api.get_options() == usual == dict(sounds=True, volume=70, music=70, keep_queue=True, limit=0, schizo=False, language='en'), api.get_options())
odd = [('sounds', 1), ('sounds', None), ('volume', True), ('volume', 101), ('volume', -1), ('volume', '50'), ('volume', 5.5), ('limit', 3), ('limit', False), ('schizo', 'yes'), ('language', 'xx'), ('language', ['en']), ('language', '../en'), ('theme', 'xp'), ('', 0), (None, 0)]
check('what makes no sense changes nothing', all(api.set_option(*one) == usual for one in odd) and not window.SETTINGS.exists() and not heard, read() if window.SETTINGS.exists() else heard)
api.set_theme('lime'); api.set_option('volume', 35); check('a volume is remembered, and heard', read()['volume'] == 35 and heard == [('ding', 35)], heard); heard.clear()
api.pet(); check('petting alone is silent', heard == [], heard)
for _ in range(120): api._purring = 0; api.purr()
pets = [name for name, _ in heard]; check('when the cat comes out: one of the six, each comes, never the same twice in a row', len(pets) == 120 and set(pets) == set(window.PETS) and all(a != b for a, b in zip(pets, pets[1:])), pets); heard.clear(); api._purring = 0; api.set_option('sounds', False); api.purr(); api.laugh(); check('sounds off: silence', heard == [] and window.Api().get_options()['sounds'] is False, heard); api.set_option('sounds', True); api.set_option('volume', 0); heard.clear(); api.laugh(); check('volume 0 too', heard == [])
api.set_option('limit', 5); check('the speed limit counts at once, and next time', api._queue.limit == 5 * 2**20 == window.Api()._queue.limit); api.usual_options(); check('Default settings: this page only', api.get_options() == usual and window.Api().get_options() == usual and api.get_theme() == 'lime' and api._queue.limit == 0, read())
window.SETTINGS.write_text(json.dumps({name: {'x': 1} for name in usual} | {'sounds': False})); check('odd values in the file: the usual ones', window.Api().get_options() == {**usual, 'sounds': False}, window.Api().get_options()); window.SETTINGS.unlink()

print('--- the volume'); recovery.PRIVATE = HOME / 'App data'
def loud(path):
    with wave.open(str(path)) as f: return f.getparams()[:3], max(map(abs, array.array('h', f.readframes(f.getnframes()))))
sounds = sorted(p.stem for p in (APP / 'sounds').glob('*.wav')); check('every sound is there', set(sounds) == {'ding', 'uhoh', 'laugh', *window.PETS, *window.NOISES}, sounds)
for name in sounds:
    (shape, full), (soft_shape, soft), (big_shape, big) = loud(window.at_volume(name, 70)), loud(window.at_volume(name, 35)), loud(window.at_volume(name, 100))
    check(f'{name}: softer, louder, and never broken', shape == soft_shape == big_shape and abs(soft - full / 4) < 3 and full * 1.9 < big <= 32767 and shape[:2] == (1, 2), (full, soft, big))
check('only the last volume is kept', sorted(p.name for p in (recovery.PRIVATE / 'sounds').iterdir()) == [f'{n} 100.wav' for n in sounds], list((recovery.PRIVATE / 'sounds').iterdir())); check('and the usual volume needs no copy', window.at_volume('ding', 70) == APP / 'sounds' / 'ding.wav')
began = time.perf_counter(); window.at_volume('faraway', 40); check('made in a moment', time.perf_counter() - began < .5, time.perf_counter() - began)

print('--- the noises'); clock = [0.]; real = window.time; window.time = types.SimpleNamespace(monotonic=lambda: clock[0]); ghost = window.Ghost(); noises = []
for second in range(4 * 3600): clock[0] = second; noise = ghost.stirs(True); noise and noises.append((second, noise))
gaps = [b[0] - a[0] for a, b in zip(noises, noises[1:])]; check('now and then: every few minutes, all kinds, never the same twice in a row', 40 <= noises[0][0] <= 151 and 150 <= min(gaps) and max(gaps) <= 541 and {n for _, n in noises} == set(window.NOISES) and all(a[1] != b[1] for a, b in zip(noises, noises[1:])), noises)
check('switched off: nothing', not any(ghost.stirs(False) for _ in range(9)) and ghost.next is None); window.time = real

print('--- the speed limit'); brake = downloader.Brake(); began = time.monotonic(); at = 0; brake.hold(50_000_000, 0, int)
brake = downloader.Brake(); brake.hold(9_000_000, 2_000_000, int); began = time.monotonic()
for n in range(1, 21): brake.hold(9_000_000 + n * 100_000, 2_000_000, int)
took = time.monotonic() - began; check('two megabytes at 2 MB/s take a second, what was there before counts nothing', .9 < took < 1.2, took)
began = time.monotonic(); brake.hold(400_000_000, 0, int); check('no limit: no waiting', time.monotonic() - began < .05)
class Enough(Exception): pass
def enough(): raise Enough
brake.hold(0, 1000, int); began = time.monotonic()
try: brake.hold(10_000_000, 1000, enough); check('a cancel ends the waiting', False)
except Enough: check('a cancel ends the waiting', time.monotonic() - began < .5)

print('--- the resets'); 
def filled():
    h = history.History(Path(folder('settings-past')) / 'history.json')
    for n in range(12): h.saved(dict(name=f'Song {n}', tag='MP3 320', url='https://youtu.be/x', path=os.path.abspath('x.mp3'), folder='/', kind='mp3', quality='320', prefix='', cut='', size=2**30, length=600, start=0, end=0, cover=True, whole=False, rescued=n < 4, crowd=1))
    h.pasted(12); h.used_themes('xp', 'lime'); return h
goal = lambda h: {g['id']: (g['earned'], g['now']) for g in h.achievements()}; h = filled(); before, stats = goal(h), h.stats(); check('something to reset', before['first'][0] and before['paws'][0] and before['pitch'] == (False, 12) and before['lives'] == (False, 4) and stats['count'] == 12, (before, stats))
h.reset(history=True); check('history alone', h.page()['all'] == 0 and goal(h) == before and {**h.stats(), 'longest': 0} == {**stats, 'longest': 0}, h.stats())
h = filled(); h.reset(stats=True); s = h.stats(); check('stats alone: zero, but the list and the achievements stay, also how far they are', s['count'] == s['songs'] == s['bytes'] == s['seconds'] == 0 and not any(n for _, n in s['months']) and s['sites'] == s['types'] == [] and s['longest'] is s['busiest'] is None and h.page()['all'] == 12 and goal(h) == before, (s, goal(h)))
h.saved(dict(name='New', tag='MP3 320', url='https://youtu.be/x', path=os.path.abspath('x.mp3'), folder='/', kind='mp3', quality='320', prefix='', cut='', size=1, length=5, start=0, end=0, cover=True, whole=False, rescued=False, crowd=1)); check('and it goes on from there', h.stats()['count'] == 1 and h.stats()['longest'] == ['New', 5] and goal(h)['pitch'] == (False, 13), (h.stats(), goal(h)['pitch']))
h = filled(); h.reset(achievements=True); check('achievements alone: all to be earned again, none comes back by itself', not any(e or n for e, n in goal(h).values()) and h.stats() == stats and h.page()['all'] == 12, goal(h)); news = len(h.news)
h.used_themes('xp'); check('nor with the next thing you do', not any(e for e, _ in goal(h).values()) and len(h.news) == news); h.saved(dict(name='New', tag='MP3 320', url='https://youtu.be/x', path=os.path.abspath('x.mp3'), folder='/', kind='mp3', quality='320', prefix='', cut='', size=1, length=5, start=0, end=0, cover=True, whole=False, rescued=False, crowd=1)); check('one download earns the first one again', goal(h)['first'][0] and goal(h)['pitch'] == (False, 1) and h.stats()['count'] == 13, goal(h))
again = history.History(h._file); check('all of it is still so after a restart', goal(again) == goal(h) and again.stats() == h.stats())
h = filled(); h.reset(True, True, True); check('all three', h.page()['all'] == 0 and h.stats()['count'] == 0 and not any(e or n for e, n in goal(h).values())); h.reset(stats=True); h.reset(achievements=True); h.reset(stats=True); check('again and again does no harm', not any(e or n for e, n in goal(h).values()))
for x in (5, [], {'count': 'x', 'sites': 5}, {'count': 2**99, 'kinds': {'mp3': 'x'}}): h._file.write_text(json.dumps({'count': 3, 'before': x})); check(f'odd things in the file: {str(x)[:30]}', goal(history.History(h._file))['pitch'][1] == 0 and history.History(h._file).stats()['count'] == 3)

# puts a pretend button in every place there is. Returns what is wrong, and in how many it fits.
SPOOK = """names=>{const out=[];let fits=0;noFakes();for(const [at,spot] of SPOTS.entries())for(const name of names){const before=places(),fake=appear(name,[spot]);if(places()!==before)out.push(at+' '+name+': something real moved');if(!fake)continue;fits++;
  const r=box(fake),line=realOnes().filter(it=>it.matches('button.b')).map(box);if(r.left<0||r.right>innerWidth||r.top<30||r.bottom>innerHeight)out.push(at+' '+name+': outside');if(!line.some(b=>[b.top-r.top,b.bottom-r.bottom,b.left-r.left,b.right-r.right].some(d=>Math.abs(d)<1.5))&&!$('theme').href.includes('lime')&&!(fake.matches('.slim')&&Math.abs(r.top+r.height/2-box($('help')).top-box($('help')).height/2)<1.5))out.push(at+' '+name+': in line with nothing');
  const mid=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);if(mid!==fake)out.push(at+' '+name+': cannot be clicked');const w=r.width;laugh(fake);if(Math.abs(box(fake).width-w)>.6||fake.scrollWidth>fake.clientWidth+1)out.push(at+' '+name+': the laugh does not fit');if(places()!==before)out.push(at+' '+name+': the laugh moves something');fake.remove()}face(0);return {out,fits}}"""
def theme(app, name): app.js(f"showTheme('{name}')"); app.until(f"$('theme').sheet&&$('theme').sheet.href.endsWith('/{name}.css')"); app.settle()

def test(app):
    js, api = app.js, app.api; said = lambda: json.loads(app.settings.read_text()) if app.settings.exists() else {}; app.size(520, 570)
    print('--- the page'); check('the gear stands where the speaker was', js("[...document.querySelectorAll('.title button')].map(b=>b.id).join()") == 'gear,past,themes,min,full,close' and js("$('gear').dataset.tip") == 'Settings')
    app.click('#gear'); check('it opens the settings where the history opens', js('settingsOpen()') and app.seen('#prefs') and not app.seen('#queue') and app.seen('#bar') and app.seen('#go') and js("$('gear').dataset.tip") == 'Back to the downloads')
    check('the rows, in the order that was agreed', js("[...document.querySelectorAll('.opt b')].map(b=>b.textContent)") == ['Sounds', 'Save queue when exiting', 'Speed limit', 'Schizo mode', 'Language', 'Reset', 'Uninstall'] and js("$('n-schizo').parentElement.textContent") == 'Schizo mode')
    app.click('#past'); check('the history takes over', js('bookOpen()&&!settingsOpen()') and app.seen('#prefs') == 0); app.click('#gear'); check('and back', js('!bookOpen()&&settingsOpen()') and app.seen('#book') == 0)
    app.press('Escape'); check('Escape closes it', not js('settingsOpen()') and app.seen('#queue') and js('document.activeElement.id') == 'url'); app.click('#gear'); app.click('#leave'); check('Back too', not js('settingsOpen()')); app.click('#gear'); app.click('#gear'); check('and the gear', not js('settingsOpen()'))
    app.click('#gear'); app.click('#go'); check('Download goes back to the downloads', not js('settingsOpen()') and app.text('#status') == 'Paste a link or type a name first.'); app.click('#gear'); heard.clear()
    app.click('#sounds + span', at=None) if False else js("$('sounds').click()"); app.until("!options.sounds"); check('sounds off: remembered, and the volume stays, for the songs', said()['sounds'] is False and not js("$('volume').disabled") and not heard, said()); js("$('sounds').click()"); app.until("options.sounds"); check('on again, with a ding', heard == [('ding', 70)], heard)
    js("$('volume').value=30;$('volume').dispatchEvent(new Event('input'));$('volume').dispatchEvent(new Event('change',{bubbles:true}));0"); app.until("options.volume===30"); check('the volume', said()['volume'] == 30 and heard[-1] == ('ding', 30) and js("$('volume').style.getPropertyValue('--at')") == '30%', heard); check('it counts for songs too', abs(js('tape.volume') - (.3 * .7) ** 2) < .001, js('tape.volume'))
    js("$('limit').value='2';$('limit').dispatchEvent(new Event('change',{bubbles:true}));0"); app.until("options.limit===2"); check('the speed limit', said()['limit'] == 2 and api._queue.limit == 2 * 2**20)
    js("$('schizo').click()"); app.until("options.schizo"); check('Schizo mode', said()['schizo'] is True and js('ghost') > 0)
    row = dict(url='https://x.test/a', kind='mp3', quality='320', folder=str(app.downloads), name='Kept song', read=True, state='done', path=str(app.downloads / 'a.mp3'), size=5_200_000, length=60, fetched=True); file = app.home / 'queue.json'
    api._kept, api._safe = [], True; api._queue.load_rows([row, {**row, 'name': 'Not yet', 'state': 'stopped'}]); api._keep_queue(); check('the list is written down, finished ones too', [r['name'] for r in json.loads(file.read_text())] == ['Kept song', 'Not yet'] and api.get_state()['kept'])
    js("$('keep_queue').click()"); app.until("!options.keep_queue"); check('switched off: nothing is kept', json.loads(file.read_text()) == [] and api.get_state()['kept'] is False and api.keep_list() is True, file.read_text()); api._reopen = True; api._keep_queue(); check('but an update brings it back', len(json.loads(file.read_text())) == 2); api._reopen = False
    app.click('#usual'); check('Default settings asks first', app.seen('#usualbox') and not app.seen('#byebox') and app.text('#smallname') == 'Are you sure?' and js('document.activeElement.id') == 'usualno'); app.shot('sure.png'); before = api.get_options(); app.click('#usualno'); app.wait(150); check('Cancel changes nothing', not app.seen('#small') and api.get_options() == before != usual); app.click('#usual'); app.click('#usualgo'); app.until("options.keep_queue&&!options.schizo"); check('Default settings', api.get_options() == usual and 'theme and folder stayed' in app.text('#status') and js("$('volume').value+$('limit').value+$('language').value") == '700en' and len(json.loads(file.read_text())) == 2, (api.get_options(), app.text('#status')))
    api2 = window.Api(); api2._load_queue(); check('next time: only what is unfinished waits', api2._waiting == 1 and [r['state'] for r in api2._queue.snapshot()['items']] == ['done', 'stopped'], api2._waiting); bell = window.Bell(api2._queue.snapshot()['items']); check('and no ding for the old ones', bell.hear(api2._queue.snapshot()['items']) == '')
    app.press('Escape'); app.until("rows.size===2"); check('an old finished row shows as finished', app.text('#list li .state') == 'Done \u2713' and '1 of 2 done' == app.text('#count')); api._queue.start_all(); api._queue.stop_all(); api._queue.clear_list(); api._queue.load_rows([row]); app.until("rows.size===1", seconds=30); js('notice.until=0;draw()'); check('with only old ones, the app opens as ready', app.text('#status') == 'Ready' and js('bar.goal') == 0, (app.text('#status'), js('bar.goal')))

    print('--- its small windows'); app.click('#gear'); js("$('reset').click()"); ticks = lambda: js("PARTS.map(p=>$(p).checked)"); check('Reset asks what: history is ticked', app.seen('#resetbox') and not app.seen('#byebox') and ticks() == [True, False, False] and js('document.activeElement.id') == 'resetno'); app.click('#r-history'); check('nothing ticked: nothing to reset', js("$('resetgo').disabled"))
    app.press('Escape'); check('Escape closes only the small one', not app.seen('#small') and js('settingsOpen()')); js("$('reset').click()"); app.click('#smallx'); check('the cross too', not app.seen('#small')); js("$('reset').click()"); app.click((8, 300)); check('and a click beside it', not app.seen('#small'))
    asked = []; api._history.reset = lambda *a: asked.append(a) or True; js("$('reset').click()"); app.click('#r-stats'); app.click('#resetgo'); app.until(lambda: asked); app.wait(150); check('Reset resets what is ticked', asked == [(True, True, False)] and not app.seen('#small') and 'starts from zero' in app.text('#status'), (asked, app.text('#status')))
    themes = [t for t in window.THEMES if t == 'nightamp'] ; js("$('bye').click()"); check('Uninstall asks first', app.seen('#byebox') and not app.seen('#resetbox') and js('document.activeElement.id') == 'byeno'); app.click('#byeno'); check('Cancel', not app.seen('#small') and not api._leaving)
    real = window.HERE; window.HERE = app.home; api.uninstall(); check('without its file it says so', not api._leaving and 'uninstall.bat' in api.get_state()['notice']['text']); window.HERE = real; api._updating = True; api.uninstall(); check('not during an update', not api._leaving); api._updating = False
    ended = []; keep = api._window; api._window = types.SimpleNamespace(destroy=lambda: ended.append(1)); js("$('bye').click()"); app.click('#byego'); app.until(lambda: ended); check('Continue: the app closes, and uninstall.bat is next', api._leaving and ended == [1]); api._window, api._leaving = keep, False

    print('--- in every theme'); app.click('#gear') if not js('settingsOpen()') else None
    for w, hh in ((520, 570), window.SMALLEST, (1200, 800)):
        app.size(w, hh); wrong = {}
        for t in window.THEMES:
            theme(app, t)
            if out := js(f'({SETTINGS})()'): wrong[t] = out
        check(f'{w}x{hh}: everything fits', not wrong, wrong)
    app.press('Escape')

    print('--- the buttons of Schizo mode'); names = ['$5', 'Free cookies', "it's like I know what you mean"]; api._queue.clear_list(); api._queue.load_rows([row, {**row, 'state': 'stopped'}]); app.wait(2300); js("notice.until=news.until=0;draw()")
    for w, hh in ((520, 570), window.SMALLEST, (1200, 800)):
        app.size(w, hh); wrong, fits = {}, {}
        for t in window.THEMES:
            theme(app, t); got = js(SPOOK, names); fits[t] = got['fits']
            if got['out']: wrong[t] = got['out']
        check(f'{w}x{hh}: in line, on nothing, and nothing real moves', not wrong, wrong); check(f'{w}x{hh}: there is room in every theme', min(fits.values()) >= 3, fits); print('     places:', fits)
    theme(app, 'deck'); app.size(520, 570); app.wait(1900); heard.clear(); js("window.one=appear('Do not press',[SPOTS[3]]);0"); app.settle(); calls = len(api._queue.snapshot()['items']); app.click('.fake'); check('a click: it laughs, so does the cat, and nothing else happens', app.text('.fake') in js('LAUGHS') and js("FACES[2].style.display") == '' and [x[0] for x in heard] == ['laugh'] and len(api._queue.snapshot()['items']) == calls, (app.text('.fake'), heard)); app.click('.fake'); check('only once', len(heard) == 1); app.until("!document.querySelector('.fake')", seconds=5); check('then it is gone, and the cat calm', js("FACES[0].style.display") == '')
    app.settle(); MIDDLE = "(()=>{const r=box(document.querySelector('#mascot .ring')),f=FACES[2].getBoundingClientRect(),c=document.querySelector('#mascot svg').clientWidth;return [(f.left+f.right-r.left-r.right)/2/c,(f.top+f.bottom-r.top-r.bottom)/2/c,f.width/c]})()"
    off = {}; js("$('mascot').style.removeProperty('--zoom');face(2);0")
    for w, hh in ((520, 570), window.SMALLEST, (1200, 800)):
        app.size(w, hh)
        for t in window.THEMES:
            theme(app, t); app.until("!document.querySelector('#mascot .cat').getAnimations().length"); x, y, big = js(MIDDLE)
            if abs(x) > .02 or not .1 < y < .16 or not .5 < big < .6: off[t, w] = (x, y, big)
            if w == 520: app.shot(f'laugh {t}.png')
    check('the laughing face is in the middle of the circle, a bit lower so that the top of the head shows, in every theme and size', not off, off); js("$('mascot').style.setProperty('--zoom',2.22);0"); app.wait(500); again = js(MIDDLE); check('also after it came out of the circle', abs(again[0]) < .02 and .1 < again[1] < .16, again); js('face(0);0'); theme(app, 'deck'); app.size(520, 570)
    js("appear('Stop');0"); app.click('#gear'); check('none on another page', js("!document.querySelector('.fake')")); app.press('Escape'); js("appear('Stop');0"); app.size(500, 560); app.wait(100); check('nor when the window changes', js("!document.querySelector('.fake')"))
    js("appear('Stop',[SPOTS[3]]);notice={id:notice.id,text:'word '.repeat(90),until:Date.now()+1500};showStatus();0"); under = js("(()=>{const f=document.querySelector('.fake');return !!f&&inTheWay(f)})()"); check('a long message pushes it away', not under)
    js("window.between_=0;options={...options,schizo:true};window.t_=setTimeout;window.setTimeout=(f,ms)=>t_(f,ms>9000&&ms<340000?30:ms);haunt();0"); app.until("document.querySelector('.fake')", 'no button ever came', 10); check('they come by themselves', True); js("window.waits=[];window.setTimeout=(f,ms)=>{waits.push(ms);return 0};for(let i=0;i<300;i++)haunt();window.setTimeout=t_;0"); waits = js('waits'); check('one every 15 to 60 seconds, at random', len(waits) == 300 and 15000 <= min(waits) < 20000 and 55000 < max(waits) <= 60000, (min(waits), max(waits))); js("options={...options,schizo:false};haunt();0"); check('and are gone when it is switched off', js("!document.querySelector('.fake')"))
    check('no trouble on the page', not app.errors(), app.errors()); print(f'{sum(ok)} of {len(ok)} passed'); sys.stdout.flush(); assert all(ok)
App('settings').run(test)
