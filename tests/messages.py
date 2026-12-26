"""Update messages and version label in every theme, at both window sizes."""
from common import *
import json, sys
from window import SMALLEST, THEMES
from playwright.sync_api import sync_playwright

TEXTS=["Downloading version 10.12 (24 of 25)\u2026","Updated. The app reopens by itself. If it doesn't, open it again.","Updated yt-dlp. The app is already the newest version (10.12).",
 "Updated to version 10.12, but yt-dlp couldn't update. Click Update again later.","Updated to version 10.12. See Patch notes for what's new.",
 "Stopped. 112 saved, 13 failed, 375 not downloaded. Click \u21BB to download one.",
 "The update was interrupted, so you still have 10.11. Click Update to try again.",
 "Updated yt-dlp. The app's files couldn't be replaced, so you still have the old version. Try again later.","Version 10.12 needs a newer Python. Run setup.bat once, then click Update again.",
 "Version 10.12 needs a newer Python. Run setup.command once, then click Update again.","Updated yt-dlp. Version 10.12 test isn't out for Mac yet.",
 "Updated yt-dlp. Part of the update arrived damaged, so nothing was changed. Try again later.","Updated yt-dlp. The app's page on GitHub can't be found. Ask whoever gave you the app."]
bad=0; n=0
with sync_playwright() as p:
    br=browser(p)
    for w,h in ((520,570),SMALLEST,(1200,800)):
        for t in THEMES:
            pg=br.new_page(viewport={'width':w,'height':h}); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
            pg.add_init_script("window.S={items:[],notice:{id:0,text:''},updating:true,step:'x',version:'10.12',test:true};window.pywebview={api:{get_state:async()=>S,get_cover:async()=>true,get_theme:async()=>'"+t+"',get_folder:async()=>'C:\\\\Downloads',close:async()=>{window.closed_=1}}};addEventListener('DOMContentLoaded',()=>setTimeout(()=>dispatchEvent(new Event('pywebviewready')),30));")
            pg.goto(PAGE); pg.wait_for_timeout(500)
            for mode in ('step','notice'):
                for i,x in enumerate(TEXTS):
                    pg.evaluate("([m,x,i])=>{S=m=='step'?{...S,updating:true,step:x}:{...S,updating:false,notice:{id:i+1,text:x,sticky:true}}; return refresh()}",[mode,x,i])
                    r=pg.evaluate("""()=>{const o=[],b=s=>document.querySelector(s).getBoundingClientRect(),s=document.querySelector('#status');
                      const hit=(a,c)=>{const x=b(a),y=b(c);return x.left<y.right-1&&y.left<x.right-1&&x.top<y.bottom-1&&y.top<x.bottom-1};
                      if(s.scrollHeight>s.clientHeight+1||s.scrollWidth>s.clientWidth+1)o.push('cut off');
                      for(const c of ['#go','#update','#open','#mascot','#ver','.bar','#queue']) if(hit('#status',c)) o.push('status hits '+c);
                      for(const c of ['#go','#update','#open','#queue','.bar']) if(hit('#ver',c)) o.push('version hits '+c);
                      if(b('#ver').width<10||b('#ver').left<b('#mascot').right) o.push('version misplaced'); if(b('#go').bottom>innerHeight+1) o.push('buttons off screen');
                      return [s.textContent,o]}""")
                    n+=1
                    if r[1] or r[0]!=x: bad+=1; print(w,h,t,mode,r)
            if w==520: pg.screenshot(path=str(SHOTS/f'u_{t}.png'))
            if t=='xp':
                pg.evaluate("()=>{S={...S,updating:true};return refresh()}"); press(pg,'#close'); q=pg.inner_text('#asktext'); pg.click('#askbuttons button:has-text("Keep")'); kept=not pg.evaluate("window.closed_"); press(pg,'#close'); pg.click('#askbuttons button:has-text("Close anyway")'); pg.wait_for_timeout(100)
                ok=('update is running' in q) and kept and pg.evaluate("window.closed_==1"); n+=1; bad+=not ok; print('close during update asks first:',ok)
            if errs: bad+=1; print(t,errs)
            pg.close()
    br.close()
print(n-bad,'of',n,'passed')
