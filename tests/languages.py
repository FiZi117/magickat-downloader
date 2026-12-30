"""Every language: nothing is left in English, everything that is filled in has its place, and it fits in every theme."""
from realapp import *
import re, sys
import window
from every_text import every_text, in_python
from looks import CHOICES, ITEMS, SETTINGS
ok = []; PICKED = sys.argv[1:]
def check(label, cond, extra=''): ok.append(bool(cond)); print(('PASS ' if cond else 'FAIL ') + label, '' if cond else extra, flush=True)
FORMS = {'meow': ('en',), 'ru': ('one', 'few', 'many', 'other'), 'sr': ('one', 'few', 'other'), 'pt': ('one', 'other'), 'de': ('one', 'other'), 'ar': ('zero', 'one', 'two', 'few', 'many', 'other')}
SAME = re.compile(r'(?i)(pause|ok|end|min|stats|original|cover|audio|video|optionen|status|version|best|coupon|\{\} (min|h \{\} min)|april|august|september|november|gif|[\W\d]*)')
ALIKE = {'de': ('Update', 'Download', 'Start', 'Player', 'Ha ha ha', 'Hehe', 'Level up.', '15 s', '5 s', '1 s'), 'pt': ('Volume', 'Ha ha ha', 'Hehe', 'Muehehe', '1 min', '15 s', '5 s', '1 s', '{} min {} s'), 'sr': ('1 video', 'Stop', 'Ha ha ha', 'Hehe', 'Muehehe', '1 min', '15 s', '5 s', '1 s', '{} min {} s')}  # the same word there

# the page of the downloads, with a list: what is cut off, wraps, overlaps or leaves the window
MAIN = """()=>{const out=[],b=e=>(typeof e=='string'?document.querySelector(e):e).getBoundingClientRect(),all=s=>[...document.querySelectorAll(s)].filter(e=>e.getClientRects().length);
  for(const e of all('main button.b,main legend,main label,.theme-btn')){const r=b(e);if(e.scrollWidth>e.clientWidth+1&&e.clientWidth||e.scrollHeight>e.clientHeight+3&&e.clientHeight)out.push('cut off: '+e.textContent.trim());if(r.left<0||r.right>innerWidth||r.bottom>innerHeight)out.push('outside: '+e.textContent.trim());if(e.tagName=='LABEL'&&r.height>24)out.push('wraps: '+e.textContent.trim())}
  const line=s=>{const l=all(s).map(b).sort((x,y)=>x.left-y.left);return l.some((r,i)=>i&&r.left<l[i-1].right-1)};
  if(line('fieldset label,#help,#type,#sound,#rate,#quality'))out.push('the options overlap');if(line('#count,#clear,#stop'))out.push('the buttons of the list overlap');if($('count').scrollWidth>$('count').clientWidth+1||b('#count').height>20)out.push('the count does not fit');
  const hit=(x,y)=>{x=b(x);y=b(y);return x.left<y.right-1&&y.left<x.right-1&&x.top<y.bottom-1&&y.top<x.bottom-1};for(const x of ['#mascot','#ver'])for(const y of ['#update','#open','#go'])if(hit(x,y))out.push(x+' overlaps '+y);if(line('#gear,#past,#themes,#min,#full,#close'))out.push('the title bar overlaps');
  const topbar=$('topbar');if(topbar.scrollWidth>topbar.clientWidth+1)out.push('the name of the app does not fit');
  if(b('#list').height<70)out.push('list too small');const s=[...document.querySelectorAll('#list li')].map(l=>Math.round(document.documentElement.dir=='rtl'?b(l.querySelector('.x')).left:b(l.querySelector('.x')).right));if(new Set(s).size>1)out.push('columns uneven');
  for(const n of all('#list .name'))if(b(n).width<50)out.push('no room for the name: '+n.parentElement.textContent);
  const pen=document.createElement('canvas').getContext('2d');for(const s of all('main select:not(#rate)')){const c=getComputedStyle(s);pen.font=c.fontWeight+' '+c.fontSize+' '+c.fontFamily;const w=pen.measureText(s.selectedOptions[0].text).width;if(w>s.clientWidth-parseFloat(c.paddingLeft)-parseFloat(c.paddingRight)-19)out.push('too long for its box: '+s.selectedOptions[0].text)}
  return out}"""
BOOK = """goals=>{const out=[],b=e=>(typeof e=='string'?document.querySelector(e):e).getBoundingClientRect(),ask=showBook;showBook=()=>{};try{for(const p of ['history','stats','achievements']){openBook(p);
  if(p=='history'){past={rows:[...Array(9)].map((_,n)=>({id:n+1,name:'A name',tag:'Original, no cover',site:'YouTube',at:1.8e9-n*50000,size:1.5e9,cut:''})),more:false,all:4999,on:true};const g=lookForLost;lookForLost=()=>{};drawHistory();lookForLost=g}
  if(p=='stats')drawStats({count:12345,songs:9876,bytes:9.9e14,seconds:3.5e5,months:[...Array(12)].map((_,n)=>['2027-'+String(n+1).padStart(2,'0'),n*30]),sites:[['YouTube',12000],['TikTok',300],['Others',45]],types:[['Original',12000],['MP4',300],['GIF',45]],longest:['A name',35990],busiest:['2027-05-12',99]});
  if(p=='achievements')drawGoals(goals);
  if($('pages').scrollWidth>$('pages').clientWidth+1)out.push(p+' is too wide');for(const e of document.querySelectorAll('#book button,#book label,.nums b,.nums span,.goals b,.part p,.months em,.line b,.goals .far,.facts div'))if(e.getClientRects().length&&(e.scrollWidth>e.clientWidth+1&&!e.closest('.icon')||!e.closest('#pages')&&b(e).height>31||e.classList.contains('far')&&b(e).height>16))out.push(p+': cut off '+e.textContent.trim());
  const t=[...document.querySelectorAll('#tabs button')].map(b),l=t.sort((x,y)=>x.left-y.left);if(l.some((r,i)=>i&&r.left<l[i-1].right+2)||l.some(r=>r.top!=l[0].top||r.right>b('#book').right+1))out.push(p+': the tabs do not fit')}
  const foot=[...document.querySelectorAll('#bookfoot>*')].filter(e=>e.getClientRects().length&&e.textContent).map(b);if(foot.some(r=>r.height>24))out.push('the foot wraps')}finally{showBook=ask;closeBook()}return out}"""
PANEL = """()=>{const out=[];for(const gif of [false,true]){$('type').value=gif?'gif':'mp4';showOptions();openTrim(gif?'box':'cut');setTime(true,359999);showTrim();const p=$('trim'),a=p.getBoundingClientRect();if(a.left<0||a.right>innerWidth||a.bottom>innerHeight)out.push('the part panel is outside');if(p.scrollWidth>p.clientWidth+1)out.push('the part panel is too full');
  for(const e of p.querySelectorAll('button,input,#hint,#length,h2 *,label,.steps>div')){if(!e.getClientRects().length||e.id=='makegif')continue;const r=e.getBoundingClientRect();if(r.left<a.left+7||r.right>a.right-7||r.bottom>a.bottom-5)out.push('part panel: '+(e.textContent||e.id)+' sticks out')}const s=[...p.querySelectorAll('.steps>div')].map(e=>e.getBoundingClientRect().top);if(new Set(s).size>1)out.push('the steps wrap');
  const foot=[...p.querySelectorAll('.foot>*')].filter(e=>e.getClientRects().length).map(e=>e.getBoundingClientRect()).sort((x,y)=>x.left-y.left);if(foot.some((r,i)=>i&&r.left<foot[i-1].right+2||r.height>27))out.push('the foot of the part panel');closeTrim('back')}$('type').value='mp4';showOptions();
  for(const audio of [false,true]){document.querySelector(`[name=kind][value=${audio?'mp3':'mp4'}]`).checked=true;showOptions();showAbout(true);const r=$('about').getBoundingClientRect();if(r.bottom>innerHeight||r.left<0||r.right>innerWidth)out.push('the explanation of the types does not fit');showAbout(false)}document.querySelector('[name=kind][value=mp4]').checked=true;showOptions();return out}"""
# with MP3 picked and a song playing
SONG = """()=>{const out=[],b=e=>$(e).getBoundingClientRect(),p=$('player');p.hidden=false;$('song').textContent='A song with quite a long name';placePlayer();const r=b('player');
  if(r.left<0||r.right>innerWidth||r.width<200||r.height<16)out.push('the player is outside or too small');for(const o of ['mascot','ver','go','update','open','status','bar']){const q=b(o);if(r.left<q.right-.5&&q.left<r.right-.5&&r.top<q.bottom-.5&&q.top<r.bottom-.5)out.push('the player covers '+o)}
  const m=b('mascot');if((m.left+m.right>innerWidth)!=(document.documentElement.dir=='rtl'))out.push('the cat is on the wrong side');p.hidden=true;
  for(const e of document.querySelectorAll('.actions button.b')){const g=document.createRange();g.selectNodeContents(e);if(new Set([...g.getClientRects()].map(x=>Math.round(x.top/6))).size>1)out.push('two lines: '+e.textContent)}
  const s=$('rate'),c=getComputedStyle(s),pen=document.createElement('canvas').getContext('2d');pen.font=c.fontWeight+' '+c.fontSize+' '+c.fontFamily;if(pen.measureText('192 kbps').width>s.clientWidth-parseFloat(c.paddingLeft)-parseFloat(c.paddingRight)-17)out.push('192 kbps is cut off');return out}"""
# the fake buttons of Schizo mode: the longest has a place somewhere, and every laugh fits on the smallest
SPOOK = """()=>{const out=[],names=[...FAKES,...LOCAL[lang]??[]].sort((x,y)=>tr(x).length-tr(y).length),said=$('status').textContent;noFakes();$('status').textContent='';
  for(const name of names.slice(-3)){const f=appear(name);if(!f&&innerWidth>500)out.push('no place for: '+tr(name));noFakes()}
  for(const spot of SPOTS){const f=appear(names[0],[spot]);if(!f)continue;Object.assign(f.style,{boxSizing:'border-box',width:box(f).width+'px',minWidth:0,paddingInline:0,overflow:'hidden'});for(const l of LAUGHS){f.textContent=tr(l);if(f.scrollWidth>f.clientWidth+1||f.scrollHeight>f.clientHeight+4)out.push('laugh cut off: '+tr(l)+' on '+tr(names[0]))}noFakes()}
  if(!names.slice(0,10).every(n=>{const f=appear(n);noFakes();return f}))out.push('no place for the short ones');$('status').textContent=said;return out}"""
SAYS = "texts=>texts.flatMap(t=>{notice={id:notice.id,text:t,until:Date.now()+9e6};showStatus();const s=$('status'),out=s.dataset.tip?[s.textContent]:[];return out})"
BIG = {'{}': '12'}

def test(app):
    js, api = app.js, app.api; api._watch = lambda: None; keys = every_text(js); check('there is something to translate', len(keys) > 380, len(keys)); filled = [t.replace('{}', '12') for t in in_python() if re.search(r'[.!?\u2026]$', t)]
    check('the list to pick from', js("[...$('language').options].map(o=>o.value)") == list(window.LANGUAGES), js("[...$('language').options].map(o=>o.value)")); check('each has its file, and there are no others', sorted(p.stem for p in (APP / 'languages').iterdir()) == sorted(window.LANGUAGES[1:]))
    js(f"rows_={json.dumps(ITEMS)};state={{...state,items:rows_}};refresh=async()=>{{}};clearTimeout(next);draw();0")
    english = js("fixed.map(([node,name])=>name=='data'?node.data:node.getAttribute(name))"); told_ = 0
    for lang in [l for l in window.LANGUAGES[1:] if l in (PICKED or window.LANGUAGES)]:
        print(f'--- {lang}'); app.size(520, 570); words = api.get_words(lang); base = lang.split('-')[0]
        check('nothing is missing', not (gone := [k for k in keys if k not in words]), gone); check('nothing is left over', not (more := [k for k in words if k not in keys and not re.fullmatch(r'(\d+ MB/s|MB/s|KB|MB|GB|h)', k)]), more)
        each = [(k, t) for k, v in words.items() for t in (v.values() if isinstance(v, dict) else [v])]
        check('what is filled in has its place', not (odd := [(k, t) for k, t in each if t.count('{}') != k.count('{}') and not (isinstance(words[k], dict) and t.count('{}') == 0) and not (base == 'ar' and t.count('{}') == 0 and k.startswith(('{}', 'Search in {}')))]), odd)
        check('every form that numbers need', not (odd := [k for k, v in words.items() if isinstance(v, dict) and set(v) != set(FORMS[base])]), odd)
        check('no spaces or dots that got lost', not (odd := [(k, t) for k, t in each if t != t.strip() or '  ' in t or not t or base != 'meow' and re.search(r'[.!?]$', k) and len(k) > 12 and not re.search(r'[.!?\u061f]$', t)]), odd)
        if base != 'meow': check('nothing is still English', not (odd := [k for k, t in each if k == t and not SAME.fullmatch(k) and k not in ALIKE.get(base, ())]), odd)
        js(f"$('language').value='{lang}';$('language').dispatchEvent(new Event('change',{{bubbles:true}}));0"); app.until(f"lang==='{lang}'"); app.settle()
        left = js("k=>{const known=new Set(k),out=[];for(const [node,name] of fixed){if(!node.isConnected)continue;const t=(name=='data'?node.data:node.getAttribute(name)).trim();if(known.has(t))out.push(t)}return out}", [k for k in keys if words.get(k) != k]); check('the page is in that language', not left, left)
        spoken = js("texts=>texts.map(told)", filled); check('and so is what the app says', not (odd := [a for a, b in zip(filled, spoken) if a == b]), odd); both = js("told('Updated to version 1.2 test. See Patch notes for what\\'s new. Your last folder isn\\'t there, so files go to Downloads for now.')"); check('also two messages at once', both == words["Updated to version {}. See Patch notes for what's new."].replace('{}', '1.2 test') + ' ' + words["Your last folder isn't there, so files go to Downloads for now."], both)
        some = js("[told('Added 3 videos from \u201cMy list\u201d.'),told('5 years ago'),told('1 year ago'),trn(1,'{} download','{} downloads'),trn(2,'{} download','{} downloads'),trn(5,'{} download','{} downloads'),trn(21,'{} download','{} downloads'),trn(1234,'{} download','{} downloads'),dateText(new Date(2026,11,29),true,true),lengthText(83),sizeText(5.2e6),timeText(3725)]"); print('    ', ' | '.join(some)); check('numbers and dates', not any('{' in s or 'videos' in s and base != 'meow' or 'undefined' in s for s in some) and 'My list' in some[0], some)
        goals = js("api().get_achievements()"); wrong, long_ = {}, {}
        for w, hh in ((520, 570), window.SMALLEST):
            app.size(w, hh)
            for t in window.THEMES:
                js(f"showTheme('{t}')"); app.until(f"$('theme').sheet&&$('theme').sheet.href.endsWith('/{t}.css')"); app.settle(); out = js(f'({MAIN})()') + js(BOOK, goals)
                js("document.querySelector('[name=kind][value=mp3]').checked=true;showOptions();0"); out += ['audio, ' + x for x in js(f'({MAIN})()')]; out += js(f'({SONG})()'); out += js(f'({SPOOK})()'); js("document.querySelector('[name=kind][value=mp4]').checked=true;showOptions();0"); out += js(f'({PANEL})()')
                js("openSettings()"); app.settle(); out += js(f'({SETTINGS})()'); js("closeSettings()")
                if out: wrong[f'{t} {w}'] = list(dict.fromkeys(out))
                if said := js(SAYS, filled): long_[f'{t} {w}'] = said
                js("notice.until=0;showStatus();0")
        if base == 'sr': check('the phrases from there join in', js('LOCAL[lang].length') == 11 and js('LOCAL[lang].every(t=>tr(t)===t)') and bool(re.search('[\u0400-\u04ff]', js('LOCAL[lang][0]'))) == (lang == 'sr'))
        check('it fits in every theme', not wrong, json.dumps(wrong, ensure_ascii=False)); most = max(map(len, long_.values()), default=0); check('nearly every message fits on its line, the rest are in the explanation', most <= 6, json.dumps({k: v for k, v in long_.items() if len(v) > 6}, ensure_ascii=False)[:1500]); print('     too long for the line:', most)
        js("showTheme('deck');0"); app.size(520, 570); app.wait(150); app.shot(f'language {lang}.png'); js("openSettings()"); app.wait(100); app.shot(f'language {lang} settings.png'); js("closeSettings()")
    js("$('language').value='en';$('language').dispatchEvent(new Event('change',{bubbles:true}));0"); app.until("lang==='en'"); check('and back to English: as it was', js("fixed.map(([node,name])=>name=='data'?node.data:node.getAttribute(name))") == english or not print(js("e=>fixed.map(([node,name],i)=>[e[i],name=='data'?node.data:node.getAttribute(name)]).filter(p=>p[0]!=p[1])", english)))
    check('no trouble on the page', not app.errors(), app.errors()); print(f'{sum(ok)} of {len(ok)} passed'); sys.stdout.flush(); assert all(ok)
App('languages').run(test)
