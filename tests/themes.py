from common import *
import json, sys
from window import SMALLEST, THEMES as THEMES_OF_APP
# the usual size, the smallest, and every odd shape someone could drag it into
SIZES=((520,570),SMALLEST,(SMALLEST[0],1000),(1500,SMALLEST[1]),(777,641),(1920,1040))
from playwright.sync_api import sync_playwright
def it(i,name,state,pct=0,tag="MP4 1080p",existed=False,error=""):
    return dict(id=i,name=name,tag=tag,state=state,percent=pct,speed=3400000 if state=="downloading" else 0,eta=83,part="",error=error,existed=existed,saved=state=="done")
ITEMS=[it(1,"01 - How to make sourdough at home","done"),it(2,"A very long video title that will definitely not fit on one single line of the list","done",existed=True,tag="MP3"),
 it(3,"Private one","failed",error="This video is private."),it(4,"Lo-fi beats to study to","downloading",64),it(5,"Cat compilation 2026","waiting"),it(6,"https://youtu.be/dQw4w9WgXcQ","reading"),it(7,"Stopped one","stopped")]
THEMES=THEMES_OF_APP
bad=0; n=0
with sync_playwright() as p:
    br=browser(p)
    for w,h in SIZES:
        for t in THEMES:
            for filled in (True,'done',False):
                pg=br.new_page(viewport={'width':w,'height':h})
                DONE=[it(n,f"0{n} - Song number {n}","done",tag="MP3",existed=True) for n in range(1,10)]
                data=json.dumps(DONE if filled=='done' else ITEMS if filled else []); already='true' if filled=='done' else 'false'
                pg.add_init_script("window.pywebview={api:{get_state:async()=>({items:"+data+",notice:{id:0,text:''},updating:false,version:'2.9',already:"+already+"}),get_cover:async()=>true,get_choices:async()=>({}),get_theme:async()=>'"+t+"',get_folder:async()=>'C:\\\\Somewhere\\\\quite long\\\\Downloads'}};addEventListener('DOMContentLoaded',()=>setTimeout(()=>dispatchEvent(new Event('pywebviewready')),30));")
                pg.goto(PAGE); pg.wait_for_timeout(500)
                if w==520 and not filled:  # the top right buttons answer to the mouse
                    pg.mouse.move(200,300); pg.wait_for_timeout(200); shot=lambda: pg.screenshot(clip=dict(x=370,y=0,width=150,height=40)); calm=shot(); looks=[calm]
                    for button in ('#min','#full','#close','#themes'):
                        pg.hover(button); pg.wait_for_timeout(200); looks.append(shot())
                    n+=1; bad+=len(set(looks))<5
                    if len(set(looks))<5: print(t,'a button does not react to the mouse')
                    for i,x in enumerate(looks): (SHOTS/f'h_{t}_{i}.png').write_bytes(x)
                    pg.mouse.move(200,300)
                if w==520 and filled is True:  # and so does everything else you can click
                    pg.mouse.move(200,12); pg.wait_for_timeout(250); shot=lambda: pg.evaluate("['#go','#update','#clear','#quality','#list li','[value=mp3]','#type','#help'].map(s=>{const c=getComputedStyle(document.querySelector(s));return c.filter+c.boxShadow+c.backgroundColor+c.backgroundImage+c.borderColor})"); calm=shot(); dead=[]
                    for i,s in enumerate(('#go','#update','#clear','#quality','#list li','label:has([value=mp3])','#type','#help')):
                        pg.hover(s,position=dict(x=9,y=9)); pg.wait_for_timeout(220); now=shot(); dead+=[s] if now[i]==calm[i] else []
                        pg.screenshot(path=str(SHOTS/f'm_{t}_{i}.png'))
                    n+=1; bad+=bool(dead); pg.mouse.move(200,12)
                    if dead: print(t,'does not react to the mouse:',dead)
                if filled: pg.check('[value=mp3]'); pg.wait_for_timeout(150)
                r=pg.evaluate("""()=>{const out=[];const box=s=>document.querySelector(s).getBoundingClientRect();
                  const video=!!document.querySelector('[value=mp4]').checked, names=['#url','#help',...(video?['#type','#quality']:['#sound','#rate']),'#queue','.bar','#status','#mascot','#go','#update','#open','#clear','#stop','#list'];
                  for(const n of names){const b=box(n); if(b.right>innerWidth+1||b.bottom>innerHeight+1||b.left<-1||b.top<-1) out.push(n+' outside window'); if(b.width<8||b.height<4) out.push(n+' collapsed '+Math.round(b.width)+'x'+Math.round(b.height));}
                  const hit=(a,b)=>{const x=box(a),y=box(b);return x.left<y.right-1&&y.left<x.right-1&&x.top<y.bottom-1&&y.top<x.bottom-1};
                  for(const o of ['.bar','#status','#go','#update','#open','#queue']) if(hit('#mascot',o)) out.push('cat overlaps '+o);
                  for(const [a,b] of [['#queue','.bar'],['#queue','#status'],['#queue','#go'],['.bar','#status'],['#status','#go'],['#clear','#list']]) if(hit(a,b)) out.push(a+' overlaps '+b);
                  for(const b of document.querySelectorAll('button.b')) if(b.scrollHeight>b.clientHeight+3||b.scrollWidth>b.clientWidth+1) out.push('button text cut off: '+b.textContent);
                  { const labels=[...document.querySelectorAll('fieldset label')].filter(l=>l.offsetWidth); const last=labels.pop().getBoundingClientRect(), T=document.querySelector(video?'#type':'#sound'); if(video) T.selectedIndex=T.options.length-1; const q=box(video?'#quality':'#rate'), t=T.getBoundingClientRect(), h=box('#help'); const w=box('#help');
                    if(last.height>24||w.left<last.right-6) out.push('no room for the question mark'); if(t.right>q.left||h.right>t.left) out.push('file type overlaps');
                    if(new Set([...document.querySelectorAll('main fieldset')].map(f=>Math.round(f.getBoundingClientRect().right))).size>1) out.push('boxes uneven');
                    if(!video){ const S=document.querySelector('#sound'), at=()=>[box('#help').left,box('#sound').left,box('#sound').right,box('#rate').left,box('#rate').right,box('#coverbox').left].map(Math.round).join(), before=at(); for(const v of ['m4a','wav','audio','mp3']){ S.value=v; showOptions(); if(at()!=before) out.push(v+' moves the boxes '+before+' '+at()); if(document.querySelector('#rate').disabled!=(v!='mp3')) out.push(v+' quality box'); } }
                    document.querySelector('#help').click(); const a=box('#about'), m=box('#help'); if(a.left<0||a.right>innerWidth||a.bottom>innerHeight||a.width<250||a.top<m.bottom) out.push('explanation outside window');
                    if(getComputedStyle(document.querySelector('#about')).backgroundColor!='rgb(255, 255, 255)') out.push('explanation not white'); }
                  if(document.querySelector('#clear').getBoundingClientRect().bottom>box('#queue').bottom+1) out.push('queue buttons spill out');
                  if(!document.querySelector('#coverbox').hidden){const c=box('#coverbox'), q=box('#help'), fs=[...document.querySelectorAll('main fieldset')].map(f=>Math.round(f.getBoundingClientRect().right));
                    if(new Set(fs).size>1) out.push('boxes uneven '+fs); if(c.right>q.left-3) out.push('switch hits the question mark'); if(box('#rate').width<83) out.push('MP3 quality too narrow'); if(document.querySelector('#coverbox').innerText.trim()!=(innerWidth>(['chrome','bubblegum'].some(t=>document.querySelector('#theme').href.includes(t))?550:519)?'Save album cover':'Cover')) out.push('switch text');
                    for(const l of document.querySelectorAll('fieldset label')) if(l.getBoundingClientRect().height>24) out.push('label wraps: '+l.textContent.trim());}
                  { const v=box('#ver'), m=box('#mascot'); if(v.left<m.right || v.bottom>m.bottom || m.bottom-v.bottom>14) out.push('version not beside the cat');
                    if(v.right>innerWidth||v.bottom>innerHeight||v.width<10) out.push('version cut off'); for(const o of ['.bar','#status','#go','#update','#open','#queue']) if(hit('#ver',o)) out.push('version overlaps '+o); }
                  { const b=document.querySelector('.bar'), r=document.createRange(); r.selectNodeContents(b); const used=r.getBoundingClientRect(), all=b.getBoundingClientRect();
                    const spare=all.right-used.right; if(spare<4||spare>26||used.height>all.height) out.push('progress line does not fit: '+Math.round(spare)+' px left'); }
                  for(const b of document.querySelectorAll('button,select,input:not([name=kind]):not(#cover)')){ const r=b.getBoundingClientRect(); if(!r.width||b.closest('#list')) continue;  // the window's edges must not cover any button
                    for(const [x,y] of [[r.left+3,r.top+r.height/2],[r.right-3,r.top+r.height/2],[r.left+r.width/2,r.top+2],[r.left+r.width/2,r.bottom-3]]){ const e=document.elementFromPoint(x,y); if(e&&e.classList.contains('edge')) out.push('edge covers '+(b.id||b.className)); } }
                  for(const li of document.querySelectorAll('#list li')){ const a=[...li.querySelectorAll('.icon')].filter(x=>x.offsetWidth).pop().getBoundingClientRect(), l=document.querySelector('#list li .icon.x').getBoundingClientRect(); if(Math.abs(a.left-l.left)>1) out.push('columns uneven'); }
                  if(box('#list').height<70) out.push('list too small '+Math.round(box('#list').height));
                  const s=document.querySelector('#status'); if(s.scrollHeight>s.clientHeight+1) out.push('status text cut off');
                  return {out, text:s.textContent, lines:Math.round(s.scrollHeight), list:Math.round(box('#list').height), cat:Math.round(box('#mascot').height)}}""")
                n+=1; bad+=bool(r['out'] or (filled=='done' and 'Suggestion' not in r['text']))
                if filled=='done':
                    print(f"  tip {w}x{h} {t:11}", '; '.join(r['out']) or 'ok', '' if 'Suggestion' in r['text'] else 'MISSING TIP')
                    if (w,h) in SIZES[:2] or w==777: pg.screenshot(path=str(SHOTS/f"t_{t}_d_{w}.png"))
                    pg.close(); continue
                if filled: print(f"{w}x{h} {t:11} list {r['list']}px cat {r['cat']}px", '; '.join(r['out']) or 'ok')
                elif r['out']: print(f"{w}x{h} {t} EMPTY", r['out'])
                if h!=1000: pg.screenshot(path=str(SHOTS/f"t_{t}_{'f' if filled else 'e'}_{w}.png"))
                pg.close()
    br.close()
print(n-bad,'of',n,'passed')
