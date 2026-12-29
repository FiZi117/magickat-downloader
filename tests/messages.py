"""Everything the status line may have to say, in every theme: it fits, and nothing around it moves."""
from common import *
import json, sys
from window import SMALLEST, THEMES
from looks import CHOICES, MESSAGE, TEXTS, TOO_LONG
from playwright.sync_api import sync_playwright

bad=0; n=0
with sync_playwright() as p:
    br=browser(p)
    for w,h in ((520,570),SMALLEST,(1200,800)):
        for t in THEMES:
            pg=br.new_page(viewport={'width':w,'height':h}); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
            pg.add_init_script("window.S={items:[],notice:{id:0,text:''},updating:true,step:'x',version:'10.12',test:true};window.pywebview={api:{get_state:async()=>S,get_cover:async()=>true,get_choices:async()=>("+CHOICES+"),get_options:async()=>({sounds:true,volume:70,keep_queue:true,limit:0,schizo:false,language:'en'}),get_words:async()=>({}),get_theme:async()=>'"+t+"',get_folder:async()=>'C:\\\\Downloads',close:async()=>{window.closed_=1}}};addEventListener('DOMContentLoaded',()=>setTimeout(()=>dispatchEvent(new Event('pywebviewready')),30));")
            pg.goto(PAGE); pg.wait_for_timeout(500)
            for mode in ('step','notice'):
                for i,x in enumerate(TEXTS+TOO_LONG):
                    pg.evaluate("([m,x,i])=>{S=m=='step'?{...S,updating:true,step:x}:{...S,updating:false,notice:{id:i+1,text:x,sticky:true}}; return refresh()}",[mode,x,i])
                    r=pg.evaluate(MESSAGE)
                    n+=1
                    if r[1] or r[0]!=x or r[2] and x not in TOO_LONG: bad+=1; print(w,h,t,mode,r)
            if w==520: pg.screenshot(path=str(SHOTS/f'u_{t}.png'))
            if t=='xp':
                pg.evaluate("()=>{S={...S,updating:true};return refresh()}"); pg.click('#close'); q=pg.inner_text('#asktext'); pg.click('#askbuttons button:has-text("Keep")'); kept=not pg.evaluate("window.closed_"); pg.click('#close'); pg.click('#askbuttons button:has-text("Close anyway")'); pg.wait_for_timeout(100)
                ok=('update is running' in q) and kept and pg.evaluate("window.closed_==1"); n+=1; bad+=not ok; print('close during update asks first:',ok)
            if errs: bad+=1; print(t,errs)
            pg.close()
    br.close()
print(n-bad,'of',n,'passed')
