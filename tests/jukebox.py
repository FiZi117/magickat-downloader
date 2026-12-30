"""Searching by name, the player and the sounds: first on the Python side, then in the window (elsewhere than on Windows a browser stands in for it)."""
from common import *
import json, sys, time, types
import downloader, window
from downloader import Item
results = []
def check(label, cond, extra=''): results.append(bool(cond)); print(('PASS ' if cond else 'FAIL ') + label, '' if cond else extra, flush=True)
VIDEO = dict(id='abcdefghij', title='x', duration=61.0, channel='Paws and Tapes', timestamp=((time.time() + 43200) // 86400 - 3) * 86400)
def video(n, **more): return {**VIDEO, 'id': f'abcdefghi-{n}', 'title': f'Song {n} <b>', **more}

print('--- searching')
usual, asked = downloader.yt_dlp.YoutubeDL.extract_info, []
def answer(entries):
    def extract_info(self, url, download=True, **k): asked.append((url, download, self.params.get('extract_flat'))); return {'entries': entries}
    downloader.yt_dlp.YoutubeDL.extract_info = extract_info
answer([video(1), video(2, duration=None), None, video(3, id='UC" onerror='), video(4, channel=None, uploader='Someone'), video(5, title=None), *[video(n) for n in (6, 7, 8, 9)]])
rows = downloader.search('daft: punk'); check('five videos, without live ones and nonsense', [r['name'] for r in rows] == [f'Song {n} <b>' for n in (1, 4, 6, 7, 8)], rows)
check('YouTube is asked once, for the list only', asked == [('ytsearch20:daft: punk', False, True)], asked)
check('with everything the window shows', rows[0] == dict(url='https://www.youtube.com/watch?v=abcdefghi-1', name='Song 1 <b>', by='Paws and Tapes', site='YouTube', length=61, age='3 days ago', picture='https://i.ytimg.com/vi/abcdefghi-1/mqdefault.jpg') and rows[1]['by'] == 'Someone', rows[:2])
import yt_dlp, yt_dlp.utils._utils as U; from yt_dlp.extractor.youtube import YoutubeTabIE; reads = YoutubeTabIE(yt_dlp.YoutubeDL({'quiet': True}))._parse_time_text
said = [(f'{n} {u}{"s" * (n > 1)} ago') for u, most in (('day', 6), ('week', 4), ('month', 11), ('year', 21)) for n in range(1, most + 1)]
same = {'1 week ago': ('7 days ago',), '1 month ago': ('1 month ago', '4 weeks ago')}; wrong = []; real = U.dt.datetime
class Then(real):
    @classmethod
    def now(cls, tz=None): return cls.today_ if tz else cls.today_.replace(tzinfo=None)
for n in range(0, 1500, 7):  # on any day of the year
    now = real(2026, 1, 1, tzinfo=U.dt.timezone.utc) + U.dt.timedelta(days=n, hours=n % 24); Then.today_ = Then(*now.timetuple()[:6], tzinfo=U.dt.timezone.utc); U.dt.datetime = Then
    wrong += [(str(now), x, got) for x in said if (got := downloader.age(U.datetime_from_str('now-' + x.replace(' ', '').replace('ago', ''), precision='auto').timestamp(), now.timestamp())) not in same.get(x, (x,))]
U.dt.datetime = real; check('how old a video is comes out as YouTube says it', not wrong and downloader.age(reads('5 hours ago')) == 'today' and downloader.age(reads('3 years ago')) == '3 years ago' and downloader.age(None) == '', wrong[:9])
check('yt-dlp still knows that search', any(ie.suitable('ytsearch10:x') and ie.IE_NAME == 'youtube:search' for ie in yt_dlp.extractor.gen_extractors()))

print('--- which sound')
row = lambda n, state: dict(id=n, state=state)
def hears(*steps, first=()):
    bell = window.Bell([row(*r) for r in first]); return [bell.hear([row(*r) for r in rows]) for rows in steps]
check('one ding when all of it is done', hears([(1, 'downloading'), (2, 'waiting')], [(1, 'done'), (2, 'downloading')], [(1, 'done'), (2, 'done')], [(1, 'done'), (2, 'done')]) == ['', '', 'ding', ''])
check('uh-oh if one failed, but only at the end', hears([(1, 'downloading'), (2, 'waiting')], [(1, 'failed'), (2, 'downloading')], [(1, 'failed'), (2, 'done')]) == ['', '', 'uhoh'])
check('one that was over within a second counts too', hears([(1, 'failed')]) == ['uhoh'] and hears([(1, 'done')]) == ['ding'])
check('Stop all is silent', hears([(1, 'done'), (2, 'downloading')], [(1, 'done'), (2, 'stopped')]) == ['', ''])
check('rows from last time are silent, and so is clearing the list', hears([(1, 'stopped'), (2, 'failed')], [], first=[(1, 'stopped'), (2, 'failed')]) == ['', ''])
check('tried again: it counts again', hears([(1, 'waiting')], [(1, 'failed')], [], first=[(1, 'failed')]) == ['', 'uhoh', ''])
for name in ('ding', 'uhoh', 'laugh', *window.PETS, *window.NOISES):
    head = (APP / 'sounds' / f'{name}.wav').read_bytes(); check(f'{name}.wav is a plain, small WAV', head[:4] == b'RIFF' and head[8:12] == b'WAVE' and head[20:22] == b'\1\0' and len(head) < 100_000)
window.play_sound('no such sound'); check('a sound that is missing does no harm', True)

def player(app):
    js, api, q = app.js, app.api, app.api._queue; music = app.home / 'my # music ü'; music.mkdir()
    played = []; window.play_sound = lambda name, volume: played.append(name)
    def song(n, name, ending, kind='mp3', seconds=4):
        path = music / f'{name}.{ending}'
        ffmpeg('-f', 'lavfi', '-i', f'sine=f=110:d={seconds}', '-f', 'lavfi', '-i', f'anoisesrc=d={seconds}:a=.3', '-filter_complex', '[0][1]amix', '-ar', '48000', path)
        return Item(n, 'https://x/' + name, kind, '', str(music), name, state='done', fetched=True, path=str(path), size=path.stat().st_size)
    broken = music / 'broken.mp3'; broken.write_bytes(b'nothing' * 99)
    q._items[:] = [song(901, 'one', 'mp3'), Item(902, 'https://x/film', 'mp4', '', str(music), 'A film', state='done', path=str(music / 'one.mp3')), song(903, 'two', 'opus', 'audio', 2), song(904, 'three', 'wav', 'wav', 2),
                   Item(905, 'https://x/b', 'mp3', '', str(music), 'broken', state='done', path=str(broken)), Item(906, 'https://x/g', 'mp3', '', str(music), 'gone', state='done', path=str(music / 'gone.mp3')), Item(907, 'https://x/w', 'mp3', '', str(music), 'still coming')]
    q._items.pop(); js('refresh()'); app.until("document.querySelectorAll('#list li').length==6"); ear = lambda n: f'#list li:nth-child({n}) .hear'
    visible = lambda s: js("s=>getComputedStyle(document.querySelector(s)).visibility=='visible'", s); at = lambda: js('tape.currentTime')
    check('songs have a play button, a film does not', [visible(ear(n)) for n in range(1, 7)] == [True, False, True, True, True, True])
    check('nothing to see of the player yet', not app.seen('#player'))
    before = js(BOXES); app.click(ear(1)); app.until('tape.currentTime>.3'); check('a click plays it, and nothing in the window moves', app.seen('#player') and js(BOXES) == before, js(BOXES))
    check('with its name, and the button of its row says pause', app.text('#song') == 'one' and js("document.querySelector('#list li').classList.contains('on')") and js("document.querySelector('#list li .hear').dataset.tip") == 'Pause')
    app.until("caps.some(c=>c>.3)"); check('the bars follow the real sound', js("parts[0] instanceof Int16Array && Math.max(...levels.subarray(3,8))>.01 && !tape.heard"))
    peak = lambda hz: js("hz=>{const old=parts,part=new Int16Array(225000);for(let i=0;i<part.length;i++)part[i]=16000*Math.sin(2*Math.PI*hz*i/22050);parts={0:part,1:null};levels.fill(0);for(let i=0;i<9;i++)pitches();const h=heights(20),k=h.indexOf(Math.max(...h));parts=old;levels.fill(0);return k}", hz)
    check('low notes are left, high ones right', peak(60) <= 2 and 8 <= peak(1000) <= 13 and peak(9000) >= 18, [peak(x) for x in (60, 1000, 9000)])
    check('only the song in the player is read', api.song_part(903, 0) == '' and api.song_part(901, 0) != '')
    check('the cat stays still while a song plays', js("new Promise(r=>{const seen=new Set(),look=()=>{seen.add($('mascot').className+Math.round(document.querySelector('#mascot svg .cat').getBoundingClientRect().top*10));};const i=setInterval(look,30);setTimeout(()=>{clearInterval(i);r(!tape.paused && seen.size===1)},600)})"))
    old = js(BOXES); app.click('#loud'); app.settle(); check('the speaker opens the volume where the bars are, and nothing moves', js("getComputedStyle($('music')).visibility=='visible' && document.activeElement.id=='music'") and js(BOXES) == old)
    app.shot('loud.png')
    for _ in range(30):  # the ding for the six rows that are done comes within a second or two
        if played: break
        app.wait(100)
    dings = len(played); box = js("(()=>{const r=$('music').getBoundingClientRect();return [r.left+r.width*.5,r.top+r.height/2]})()"); app.click(tuple(box)); app.until('options.music<60'); check('a click in the middle: half as loud, remembered, the music goes on, no ding', 45 <= api.get_options()['music'] <= 55 and abs(js('tape.volume') - (js('options.music') * .7 / 100) ** 2) < .001 and not js('tape.paused') and len(played) == dings, (api.get_options(), js('tape.volume'), played))
    js("$('music').value=0;$('music').dispatchEvent(new Event('input'));0"); check('all the way down: silent, and the speaker shows it', js("tape.volume===0 && $('loud').classList.contains('silent')")); js("$('music').value=70;$('music').dispatchEvent(new Event('change'));0"); app.until('options.music===70 && tape.volume>.2')
    press(app, 'Escape') if 'press' in globals() else app.click('#loud'); app.settle(); check('and it closes again', js("getComputedStyle($('music')).visibility=='hidden'"))
    app.shot('player.png'); app.click('#turn'); app.wait(300); t = at(); app.wait(400); check('pause', at() == t and js("$('turn').dataset.tip") == 'Play' and js("$('player').hidden") is False)
    app.wait(1800); check('then the bars come down, and nothing runs any more', js('dancing===0 && caps.every(c=>c===0)'), js('caps'))
    box = js("(()=>{const r=$('seek').getBoundingClientRect();return [r.left+r.width*.5,r.top+r.height/2]})()"); app.click(tuple(box)); check('a click on the line goes there', 1.6 < at() < 2.4, at())
    app.click(ear(1)); app.until('!tape.paused'); check('the button of the row goes on too', at() >= 1.6)
    api.remove(901); js('refresh()'); app.wait(300); check('it goes on when its row is taken off the list', not js('tape.paused') and app.text('#song') == 'one')
    app.until('tape.ended||tape.paused', seconds=9); app.wait(200); check('and stops at its end', js('tape.paused') and app.text('#song') == 'one' and at() == 0, at())
    app.click(ear(2)); app.until('tape.currentTime>.2'); check('Opus plays too', app.text('#song') == 'two'); app.until("song.name==='three' && tape.currentTime>.1", 'the next song never came', 9); check('at its end the next song of the list follows', js("document.querySelector('#list li:nth-child(3)').classList.contains('on')"))
    app.click('#past'); app.wait(200); check('the history opens, the music goes on', js('bookOpen()&&!tape.paused') and app.seen('#player')); app.click('#past')
    app.until("song.name!=='three' || $('player').hidden", seconds=9); app.wait(400); check('a file that is no song closes the player and says why', not app.seen('#player') and "can't be played" in app.text('#status'), app.text('#status'))
    app.click(ear(5)); app.wait(500); check('one that is gone too', not app.seen('#player') and "isn't there anymore" in app.text('#status'), app.text('#status'))
    app.click(ear(2)); app.until('tape.currentTime>.1'); app.click('#hide'); app.wait(200); check('the cross closes it and lets go of the file', not app.seen('#player') and js("tape.paused && !tape.getAttribute('src') && dancing===0"))

    print('--- its place, in every theme')
    js("song={id:903,name:'A very long name of a song that will definitely not fit on one single line'}; $('song').textContent=song.name; $('player').hidden=false; 0")
    for w, h in ((520, 570), (460, 460), (460, 520), (500, 560), (640, 700), (1920, 1040), (1500, 460)):
        app.size(w, h); wrong = []
        for t in window.THEMES:
            js('t=>showTheme(t)', t); app.until(f"document.getElementById('theme').sheet&&document.getElementById('theme').sheet.href.endsWith('/{t}.css')"); app.settle(); wrong += [f'{t}: {x}' for x in js(ROOM)]
            if (w, h) in ((520, 570), (460, 460)): app.shot(f'player_{t}_{w}.png')
        check(f'{w}x{h}: it covers nothing and shows everything', not wrong, wrong[:6])
    app.size(520, 700); app.size(520, 500); spot = "Math.round($('player').getBoundingClientRect().top)"; now = js(spot); check('it moves along when only the height changes', now == js(f'placePlayer(), {spot}'), now)
    js("showTheme('deck'); closePlayer(); 0"); app.size(520, 570)

    print('--- searching in the window')
    picture = 'data:image/gif;base64,R0lGODlhAQABAAAAACwAAAAAAQABAAA='; seen, hold = [], [.3]
    def find(words): seen.append(words); time.sleep(hold[0]); return dict(rows=[dict(url=f'https://www.youtube.com/watch?v=abcdefghi-{n}', name=f'{words} {n} <i>', by='A channel with quite a long name that never fits' if n == 3 else 'Channel', site='YouTube', age='16 years ago' if n != 4 else '', length=[59, 185, 3725, 9, 10][n], picture=picture if n else 'https://127.0.0.1:9/no.jpg') for n in range(5)] if words != 'nothing' else [], error='')
    api.search = find; app.fill('#url', 'around the world'); before = js(BOXES); app.press('Enter'); app.wait(100)
    check('words and Enter: it shows that it is looking', app.seen('#found .soon') == 5 and js(BOXES) == before); app.until("document.querySelectorAll('#found button:not(.soon)').length==5")
    check('five results, with where they are from and how long', js("document.querySelector('#found b').textContent") == 'around the world 0 <i>' and js("document.querySelector('#found small').textContent") == 'YouTube \u00b7 Channel \u00b7 16 years ago' and js("document.querySelector('#found button:last-child small').textContent") == 'YouTube \u00b7 Channel' and js("[...document.querySelectorAll('#found .pic i')].map(e=>e.textContent)") == ['0:59', '3:05', '1:02:05', '0:09', '0:10'] and seen == ['around the world'], seen)
    app.wait(300); check('a picture that does not come leaves no broken sign', app.seen('#found img') == 4); app.shot('found.png'); n = len(q._items)
    app.click('#found button:nth-child(2)'); check('a click only puts its link in the box', js("$('url').value") == 'https://www.youtube.com/watch?v=abcdefghi-1' and js("$('url').classList.contains('ready')") and not app.seen('#found') and len(q._items) == n and 'around the world 1' in app.text('#status'), app.text('#status'))
    app.fill('#url', 'cat'); app.click('#go'); app.until("document.querySelectorAll('#found button:not(.soon)').length==5"); app.press('ArrowDown'); app.press('ArrowDown'); app.press('Enter'); check('the Download button searches too, and the keys pick one', js("$('url').value").endswith('-1') and not app.seen('#found'), js("$('url').value"))
    app.fill('#url', 'cat'); app.press('Enter'); app.wait(500); app.press('Escape'); check('Escape closes it', not app.seen('#found') and js("document.activeElement.id") == 'url')
    app.press('Enter'); app.wait(50); app.fill('#url', 'other words'); app.wait(600); check('an answer that comes after you typed on is left alone', not app.seen('#found'))
    app.fill('#url', 'nothing'); app.press('Enter'); app.wait(600); check('nothing found: says so', not app.seen('#found') and app.text('#status').startswith('Nothing found'), app.text('#status'))
    api.search = types.MethodType(window.Api.search, api); app.fill('#url', 'no internet')
    def fail(*a, **k): raise OSError('getaddrinfo failed')
    downloader.yt_dlp.YoutubeDL.extract_info = fail; app.press('Enter'); app.wait(400); check('no internet: says so', "can't be reached" in app.text('#status'), app.text('#status'))
    downloader.yt_dlp.YoutubeDL.extract_info = usual; api.search = lambda words: seen.append('NO') or dict(rows=[], error='')
    app.fill('#url', 'youtube.com/watch?v=abc'); app.press('Enter'); app.wait(200); check('a link without https is not searched for', seen[-1] != 'NO' and 'https://' in app.text('#status'), app.text('#status'))
    app.fill('#url', ''); api.search = find; hold[0] = 0; wrong = []
    for w, h in ((520, 570), (460, 460)):
        app.size(w, h)
        for t in window.THEMES:
            js('t=>showTheme(t)', t); app.until(f"document.getElementById('theme').sheet&&document.getElementById('theme').sheet.href.endsWith('/{t}.css')"); js("search('A very long title that does not fit on a single line, whatever you do with it')"); app.until("document.querySelectorAll('#found button:not(.soon)').length==5")
            wrong += [f'{t} {w}: {x}' for x in js("(()=>{const out=[],f=$('found').getBoundingClientRect(),u=$('url').getBoundingClientRect();if(f.left<0||f.right>innerWidth||f.bottom>innerHeight||f.top<u.bottom)out.push('outside');for(const b of document.querySelectorAll('#found button')){const r=b.getBoundingClientRect();if(r.right>f.right||r.bottom>f.bottom)out.push('sticks out');const s=b.querySelector('small');if(s.scrollWidth>s.clientWidth+1)out.push('the age is cut off')}return out})()")]; app.shot(f'found_{t}_{w}.png')
    check('the results fit into the smallest window in every theme', not wrong, wrong[:5]); js("closeFound(); showTheme('deck'); 0"); app.size(520, 570)

    print('--- the soft buttons'); weak = []; whites = []
    js("document.head.append(Object.assign(document.createElement('style'),{id:'still',textContent:'*{transition:none!important}'}));0")
    TONES = """(()=>{const light=c=>{const v=c.match(/[\\d.]+/g).slice(0,3).map(x=>x/255).map(x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4);return .2126*v[0]+.7152*v[1]+.0722*v[2]}, out=[];
        const look=(id,how)=>{const s=getComputedStyle($(id)),a=light(s.color),b=light(s.backgroundColor);out.push([id+how,(Math.max(a,b)+.05)/(Math.min(a,b)+.05),s.backgroundColor])};
        for(const id of ['gear','past','themes','cut'])look(id,'');for(const [id,c] of [['gear','on'],['past','on'],['cut','on']]){$(id).classList.add(c);look(id,' '+c);$(id).classList.remove(c)}return out})()"""
    for t in window.THEMES:
        js('t=>showTheme(t)', t); app.until(f"document.getElementById('theme').sheet&&document.getElementById('theme').sheet.href.endsWith('/{t}.css')"); tones = js(TONES)
        weak += [(t, name, round(c, 1)) for name, c, _ in tones if c < 4.5]; whites += [t] if len({b for _, _, b in tones[:4]}) > 1 or tones[0][2] == 'rgb(255, 255, 255)' else []
        app.shot(f'soft {t}.png')
    check('what is on them is easy to read in every theme, also when open', not weak, weak); check('all four have the same soft color, never white', not whites, whites); js("document.getElementById('still').remove(); showTheme('deck'); 0")

    print('--- the sounds in the window')
    played.clear(); app.wait(1200); check('silent so far', not played, played)
    [app.click('#mascot') for _ in range(9)]; app.wait(200); check('petting the cat: silent', not played, played); app.click('#mascot'); app.wait(200); check('it comes out of its circle: one sound', len(played) == 1 and played[0] in window.PETS and js("$('mascot').classList.contains('out')"), played); api.purr(); check('not twice at once', len(played) == 1, played); app.until("!$('mascot').classList.contains('out')", seconds=8)
    js("useOptions(api().set_option('sounds',false))"); check('switched off, and remembered', json.loads(app.settings.read_text())['sounds'] is False and len(played) == 1, played)
    api._purring = 0; js('smile();0'); app.wait(200); q._items.append(Item(950, 'https://x/f', 'mp3', '', str(music), 'f', state='failed', error='x')); app.wait(1300); check('off means off', len(played) == 1, played)
    js("useOptions(api().set_option('sounds',true))"); check('on again: a ding tells you', played[1:] == ['ding'] and json.loads(app.settings.read_text())['sounds'] is True, played)
    q._items.append(Item(951, 'https://x/g', 'mp3', '', str(music), 'g', state='failed', error='x')); app.wait(1300); check('a download that fails: uh-oh', played[2:] == ['uhoh'], played)
    check('no trouble on the way', not app.errors(), app.errors()); print(sum(results), 'of', len(results), 'passed', flush=True)

BOXES = "[...document.querySelectorAll('main > fieldset, main button.b, #bar, #status, #mascot, #list li, #list .name, #list .state')].filter(e=>e.getClientRects().length).map(e=>{const r=e.getBoundingClientRect();return [r.left,r.top,r.right,r.bottom].map(Math.round).join()})"
ROOM = """(()=>{placePlayer(); const out=[],r=e=>(typeof e=='string'?document.querySelector(e):e).getBoundingClientRect(),p=r('#player');
  for(const o of ['#status','#bar','#queue','#go','#update','#open','#mascot','#ver']){const q=r(o);if(p.left<q.right-.5&&q.left<p.right-.5&&p.top<q.bottom-.5&&q.top<p.bottom-.5)out.push('covers '+o)}
  if(p.height<16||p.left<0||p.right>innerWidth||p.bottom>innerHeight)out.push('no room: '+Math.round(p.height));
  for(const e of $('player').querySelectorAll('button,#song,#seek,#music,time,canvas')){const q=r(e);if(q.width<9||q.left<p.left||q.right>p.right||q.top<p.top-1||q.bottom>p.bottom+1)out.push((e.id||e.tagName)+' '+Math.round(q.width)+'x'+Math.round(q.height))}
  if(r('#song').width<60)out.push('no room for the name'); return out})()"""

if __name__ == '__main__':
    from realapp import App
    if os.name == 'nt' and not os.environ.get('MAGICKAT_HIDDEN'): import hidden; code, out, _ = hidden.run([__file__], 600); print(out); sys.exit(code)
    App('jukebox').run(player)
    sys.exit(0 if all(results) else 1)
