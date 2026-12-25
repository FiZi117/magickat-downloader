from common import *
import os, sys, time, glob, shutil, json
import server, window as app
from playwright.sync_api import sync_playwright
server.start(str(SITE))
B='http://127.0.0.1:8765'; OUT=folder('e2e_out')
app.SETTINGS = TMP/'ui_settings.json'; app.SETTINGS.unlink(missing_ok=True)
api = app.Api(); api._folder = OUT
names = ['add','remove','retry','clear_done','stop_all','get_state','get_folder','get_theme','set_theme','get_cover','set_cover']
results=[]
def check(label, cond, extra=''):
    results.append(cond); print(('PASS ' if cond else 'FAIL ')+label, extra)
with sync_playwright() as p:
    br = browser(p); pg = br.new_page(viewport={'width':520,'height':570}); errs=[]
    pg.on('pageerror', lambda e: errs.append(str(e)))
    for n in names: pg.expose_function('py_'+n, getattr(api,n))
    pg.add_init_script("window.pywebview={api:{"+",".join(f"{n}:(...a)=>window.py_{n}(...a)" for n in names)+",update:async()=>{},close:async()=>{window.closed_=true},minimize:async()=>{},open_folder:async()=>{},choose_folder:async()=>'x'}};addEventListener('DOMContentLoaded',()=>setTimeout(()=>dispatchEvent(new Event('pywebviewready')),50));")
    pg.goto(PAGE); pg.wait_for_timeout(700)
    def states(): return [(i['name'], i['state']) for i in api._queue.snapshot()['items']]
    def idle(t=90):
        end=time.time()+t
        while api._queue.busy() and time.time()<end: pg.wait_for_timeout(200)
        pg.wait_for_timeout(600)
    def add(text):
        pg.fill('#url', text); pg.press('#url','Enter'); pg.wait_for_timeout(150)
    status=lambda: pg.inner_text('#status')

    # several links at once, typed one after another, MP3 mixed in
    add(f'{B}/clip.mp4'); check('box clears after adding', pg.input_value('#url')=='')
    pg.check('[value=mp3]'); add(f'{B}/one.mp4 {B}/two.mp4'); pg.check('[value=mp4]'); idle()
    check('three downloads finish', [s for _,s in states()]==['done']*3, states())
    check('files saved, mp3 converted', os.path.exists(f'{OUT}/clip.mp4') and len(glob.glob(f'{OUT}/*.mp3'))==2, os.listdir(OUT))
    check('status says all done', status().startswith('All done: 3'), status())
    pg.click('#clear'); pg.wait_for_timeout(400); check('clear done empties list', states()==[] and pg.locator('#list li').count()==0)

    # playlist: own folder, numbered, one broken video does not stop the rest
    add(f'{B}/list.rss'); idle()
    st=states(); check('playlist unpacked into 4 rows', len(st)==4, st)
    check('3 saved, 1 failed', [s for _,s in st]==['done','done','done','failed'], st)
    sub=glob.glob(f'{OUT}/My*'); files=sorted(os.listdir(sub[0])) if sub else []
    check('playlist folder, numbered files', len(files)==3 and files[0].startswith('01 - ') and files[2].startswith('03 - '), (sub, files))
    pg.wait_for_timeout(5200); check('summary mentions failure', '3 saved, 1 failed' in status(), status())
    pg.screenshot(path=str(SHOTS/'shot_playlist.png'))
    pg.click('#list li.failed'); pg.wait_for_timeout(200); check('click failed shows reason', '404' in status(), status())
    # retry after the file appears
    shutil.copy(SITE/'clip.mp4',SITE/'gone.mp4'); pg.click('#list li.failed .retry'); idle()
    check('retry works', [s for _,s in states()]==['done']*4, states()); os.remove(SITE/'gone.mp4')
    pg.click('#clear')

    # each format gets its own playlist folder, and "Already saved" comes with a tip
    HINT='Suggestion: Try moving folder or add new location'
    def run(link, kind='mp4'):
        pg.check(f'[value={kind}]'); add(link); idle(); pg.wait_for_timeout(5200)  # let the "Added 2 videos" notice pass
    def inside(folder): return sorted(os.path.splitext(f)[1] for f in os.listdir(folder)) if os.path.isdir(folder) else []
    run(f'{B}/pair.rss'); check('new downloads: no tip', HINT not in status(), status()); pg.click('#clear')
    run(f'{B}/pair.rss','mp3')
    check('MP4 and MP3 go to separate folders', inside(f'{OUT}/Pair mp4')==['.mp4']*2 and inside(f'{OUT}/Pair mp3')==['.mp3']*2 and not os.path.exists(f'{OUT}/Pair'), os.listdir(OUT))
    NC='Pair mp3 - no cover'
    def covered(folder): return [b'APIC' in open(os.path.join(folder,f),'rb').read(4096) for f in sorted(os.listdir(folder))] if os.path.isdir(folder) else []
    pg.click('#clear'); pg.click('#coverbox'); run(f'{B}/pair.rss','mp3')
    check('switch off: own "- no cover" folder, downloaded, no tip', covered(f'{OUT}/{NC}')==[False,False] and HINT not in status(), (os.listdir(OUT), status()))
    check('covered folder untouched', covered(f'{OUT}/Pair mp3')==[True,True], covered(f'{OUT}/Pair mp3'))
    pg.click('#clear'); run(f'{B}/pair.rss','mp3')
    check('same options again: Already saved', pg.locator('#list li .state:has-text("Already saved")').count()==2, states())
    check('tip sits after the summary', status()=='All done: 2 saved. '+HINT, status())
    pg.click('#clear'); pg.click('#coverbox'); run(f'{B}/pair.rss','mp3')
    check('switch back on: Already saved in the covered folder', pg.locator('#list li .state:has-text("Already saved")').count()==2 and HINT in status(), states())
    api._folder=OUT+'/elsewhere'; os.makedirs(api._folder); pg.click('#coverbox'); run(f'{B}/pair.rss','mp3')
    check('new location downloads again, tip gone (old rows still listed)', covered(f'{OUT}/elsewhere/{NC}')==[False,False] and HINT not in status(), status())
    pg.click('#coverbox'); run(f'{B}/pair.rss','mp3')
    check('other order: covers after no-cover gets its own folder', covered(f'{OUT}/elsewhere/Pair mp3')==[True,True] and HINT not in status(), os.listdir(OUT+'/elsewhere'))
    api._folder=OUT; pg.click('#clear'); pg.check('[value=mp4]')
    run(f'{B}/one.mp4'); run(f'{B}/one.mp4'); check('single video already saved shows the tip too', HINT in status(), status())
    pg.click('#clear'); pg.wait_for_timeout(600); check('tip goes with Clear done', status()=='Ready', status())

    # page with several videos and no separate links
    add(f'{B}/two.html'); idle(); st=states()
    check('multi-video page kept as one row, both saved', len(st)==1 and st[0][1]=='done' and '(2 videos)' in st[0][0], st)
    pg.click('#clear')

    # keep adding while downloading; duplicate; cancel the running one
    before=set(glob.glob(f'{OUT}/**/*', recursive=True))
    add(f'{B}/slow/big.mp4'); pg.wait_for_function("[...document.querySelectorAll('#list li.downloading .state')].some(e=>parseInt(e.textContent)>3)", timeout=30000)
    add(f'{B}/three.mp4'); add(f'{B}/three.mp4'); check('duplicate skipped', len(states())==2, states())
    check('second one waits its turn', states()[1][1]=='waiting', states())
    pg.wait_for_timeout(300); pg.screenshot(path=str(SHOTS/'shot_busy.png')); print('   status while busy:', status())
    check('partial file exists while downloading', bool(glob.glob(f'{OUT}/*.part')))
    pg.wait_for_timeout(5200)
    print('   status:', status())
    pg.click('#close'); check('close asks first', pg.is_visible('#ask')); pg.keyboard.press('Escape'); check('escape keeps app open', not pg.evaluate('window.closed_||false') and pg.is_hidden('#ask'))
    pg.click('#list li.downloading .x'); idle()
    check('cancel removes row, next one runs', states()==[('three','done')], states())
    check('cancel leaves no partial file', not glob.glob(f'{OUT}/**/*.part', recursive=True) and not glob.glob(f'{OUT}/*big*'), os.listdir(OUT))

    # stop all
    pg.click('#clear'); add(f'{B}/slow/big.mp4 {B}/slow/big.mp4?b=2 {B}/slow/big.mp4?c=3'); pg.wait_for_selector('#list li.downloading', timeout=30000); pg.wait_for_timeout(500)
    pg.click('#stop'); pg.wait_for_timeout(2500)
    check('stop all empties queue and cleans up', states()==[] and not glob.glob(f'{OUT}/**/*.part', recursive=True), (states(), os.listdir(OUT)))

    # MP3 of a video already saved as MP4 keeps the MP4; asking again is recognised
    add(f'{B}/clip.mp4'); idle(); pg.wait_for_timeout(200)
    check('existing MP4 says already saved', pg.inner_text('#list li .state')=='Already saved', pg.inner_text('#list li .state'))
    pg.check('[value=mp3]'); add(f'{B}/clip.mp4'); idle()
    check('MP3 does not delete the MP4', os.path.exists(f'{OUT}/clip.mp4') and os.path.exists(f'{OUT}/clip.mp3'), os.listdir(OUT))
    pg.click('#clear'); add(f'{B}/clip.mp4'); idle(); pg.wait_for_timeout(200)
    check('existing MP3 not fetched again', pg.inner_text('#list li .state')=='Already saved', pg.inner_text('#list li .state'))
    pg.check('[value=mp4]'); pg.click('#clear')
    check('no working files left behind', not glob.glob(f'{OUT}/**/*temp*', recursive=True))

    # cancelling an MP3 leaves nothing
    pg.check('[value=mp3]'); add(f'{B}/slow/big.mp4'); pg.wait_for_selector('#list li.downloading', timeout=30000); pg.wait_for_timeout(1500)
    pg.click('#list li.downloading .x'); pg.wait_for_timeout(2500); pg.check('[value=mp4]')
    check('cancelled MP3 leaves nothing', not glob.glob(f'{OUT}/*big*'), os.listdir(OUT))

    # the album cover switch
    check('switch hidden for MP4', pg.is_hidden('#coverbox'))
    pg.check('[value=mp3]'); check('switch appears for MP3, on by default', pg.is_visible('#coverbox') and pg.is_checked('#cover'))
    pg.click('#coverbox'); pg.wait_for_timeout(300); check('clicking turns it off and remembers', not pg.is_checked('#cover') and api.get_cover() is False)
    add(f'{B}/c_jpg.html'); idle(); check('off: row is MP3 with no cover asked', api._queue.snapshot()['items'][-1]['tag']=='MP3' and not api._queue._items[-1].cover)
    pg.click('#clear'); os.remove(glob.glob(f'{OUT}/Cover jpg*.mp3')[0])
    pg.click('#coverbox'); add(f'{B}/c_jpg.html'); idle(); check('on: cover asked and saved', api._queue._items[-1].cover and not api._queue._items[-1].bare and api._queue._items[-1].state=='done', states())
    pg.check('[value=mp4]'); check('switch hides again for MP4', pg.is_hidden('#coverbox')); pg.click('#clear')

    # bad input
    add('hello'); check('non-link refused and kept in box', pg.input_value('#url')=='hello' and 'full link' in status(), status())
    # playlist question (no download: cancelled)
    pg.fill('#url','https://www.youtube.com/watch?v=abc&list=PL123'); pg.press('#url','Enter'); pg.wait_for_timeout(200)
    check('asks about playlist', pg.is_visible('#ask') and 'playlist' in pg.inner_text('#asktext')); pg.screenshot(path=str(SHOTS/'shot_ask.png'))
    check('Enter alone does not answer it', pg.is_visible('#ask') and states()==[])
    pg.click('#askbuttons button:has-text("Cancel")'); check('cancel adds nothing', states()==[] and pg.is_hidden('#ask'))
    # multi-line paste
    pg.fill('#url',''); pg.focus('#url')
    pg.evaluate("""()=>{const d=new DataTransfer(); d.setData('text','https://a.example/1\\nhttps://a.example/2'); document.getElementById('url').dispatchEvent(new ClipboardEvent('paste',{clipboardData:d,bubbles:true,cancelable:true}))}""")
    check('multi-line paste keeps links apart', pg.input_value('#url').split()==['https://a.example/1','https://a.example/2'], pg.input_value('#url'))
    check('no script errors', not errs, errs)
    br.close()
print(sum(results), 'of', len(results), 'passed')
