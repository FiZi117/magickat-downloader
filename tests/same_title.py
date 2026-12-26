from common import *
import os, sys, time, shutil, glob, subprocess, json
import server, downloader
OUT=folder('names'); S=folder('names_site')
server.start(S, 8771)
# two different videos with the very same title, on two addresses
def clip(path, colour, size='320x240'):
    subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i',f'color={colour}:s={size}:d=1','-f','lavfi','-i','sine=d=1','-shortest','-pix_fmt','yuv420p',path], check=True)
os.makedirs(S+'/a'); os.makedirs(S+'/b')
clip(S+'/a/first.mp4','red'); clip(S+'/b/second.mp4','blue')
for d,f in (('a','first'),('b','second')):
    open(f'{S}/{d}/p.html','w').write(f'<html><head><title>x</title><meta property="og:title" content="Video by someone"></head><body><video src="{f}.mp4"></video></body></html>')
B='http://127.0.0.1:8771'; ok=[]
q=downloader.DownloadQueue()
def check(label, cond, extra=''):
    ok.append(cond); print(('PASS ' if cond else 'FAIL ')+label, extra)
def run(link, kind='mp4', quality='1080', folder=OUT, cover=False):
    q.stop_all(); q.clear_list(); q.add([(link, False)], kind, quality, folder, cover)
    while q.busy(): time.sleep(.1)
    return q.snapshot()['items'][-1]
def ls(folder=OUT): return sorted(os.listdir(folder))
def note(path): return downloader.Stamp(None).read(path) if False else downloader.Stamp(__import__('yt_dlp').YoutubeDL({'quiet':True})).read(path)
r=run(f'{B}/a/p.html'); print('   ', ls(), r['error'])
files=ls(); title=files[0][:-4] if files else ''
check('name is just the title', len(files)==1 and '[' not in files[0] and 'temp' not in files[0], files)
r=run(f'{B}/b/p.html'); files=ls()
check('different video, same title: kept both, numbered', not r['existed'] and r['state']=='done' and len(files)==2 and f'{title} (2).mp4' in files, (files, r['error'], [note(os.path.join(OUT,f)) for f in files]))
a, b = (open(os.path.join(OUT,n),'rb').read() for n in (title+'.mp4', title+' (2).mp4')) if len(files)==2 else (b'',b'')
check('the two files differ', a!=b)
r1=run(f'{B}/a/p.html'); r2=run(f'{B}/b/p.html')
check('each one again says Already saved, nothing added', r1['existed'] and r2['existed'] and ls()==files, ls())
os.remove(os.path.join(OUT,title+'.mp4'))
r=run(f'{B}/b/p.html'); check('first deleted: second still recognised', r['existed'] and ls()==[title+' (2).mp4'], ls())
r=run(f'{B}/a/p.html'); check('deleted one comes back under the plain name', not r['existed'] and ls()==files, ls())

# someone else's file with the same name is never touched
other=OUT+'/own'; os.makedirs(other); open(f'{other}/{title}.mp4','w').write('mine')
r=run(f'{B}/a/p.html', folder=other)
check("a file you already had with that name is left alone", open(f'{other}/{title}.mp4').read()=='mine' and ls(other)==[f'{title} (2).mp4', f'{title}.mp4'], (ls(other), r['error']))
r=run(f'{B}/a/p.html', 'mp3', folder=other); r=run(f'{B}/b/p.html', 'mp3', folder=other)
check('MP3s with the same title are numbered too', f'{title}.mp3' in ls(other) and f'{title} (2).mp3' in ls(other), ls(other))
r=run(f'{B}/b/p.html', 'mp3', folder=other); check('same MP3 again: Already saved', r['existed'] and len(ls(other))==4, ls(other))

# files saved by the previous version still count
old=OUT+'/old'; os.makedirs(old); shutil.copy(S+'/a/first.mp4', f'{OUT}/old/p.html'); os.remove(f'{OUT}/old/p.html')
i = run(f'{B}/a/first.mp4', folder=old); n=ls(old); print('    direct file saved as', n)
shutil.rmtree(old); os.makedirs(old); open(f'{old}/first [first].mp4','w').write('old'); open(f'{old}/first [first].mp3','w').write('old')
r1=run(f'{B}/a/first.mp4', folder=old); r2=run(f'{B}/a/first.mp4','mp3', folder=old)
check('old-style names say Already saved', r1['existed'] and r2['existed'] and ls(old)==['first [first].mp3','first [first].mp4'], ls(old))

# MP4 playlist folders mention the quality only when it isn't 1080p
item=lambda t,u: f'<item><title>{t}</title><link>{u}</link></item>'
open(S+'/mix.rss','w').write('<?xml version="1.0"?><rss version="2.0"><channel><title>Mix</title>'+item('first',B+'/a/first.mp4')+item('second',B+'/b/second.mp4')+'</channel></rss>')
root=OUT+'/lists'; os.makedirs(root)
for quality in ('1080','720','best','2160'): run(f'{B}/mix.rss', quality=quality, folder=root)
run(f'{B}/mix.rss','mp3','720',folder=root, cover=True); run(f'{B}/mix.rss','mp3',folder=root)
check('folder names', ls(root)==['Mix mp3','Mix mp3 - no cover','Mix mp4','Mix mp4 4K','Mix mp4 720p','Mix mp4 best'], ls(root))
check('clean numbered names inside', ls(root+'/Mix mp4 720p')==['01 - first.mp4','02 - second.mp4'], ls(root+'/Mix mp4 720p'))
# a Mac hides files whose name starts with a dot, and some songs do ("...Ready")
os.makedirs(S+'/c'); shutil.copy(S+'/a/first.mp4', S+'/c/third.mp4'); open(S+'/c/p.html','w').write('<html><head><meta property="og:title" content="...Ready for it"></head><body><video src="third.mp4"></video></body></html>')
dots=folder('names_dots'); r=run(f'{B}/c/p.html', folder=dots); hidden=[f for f in os.listdir(dots) if f.startswith('.')]
check('a title that starts with dots is saved, and not hidden on a Mac', r['state']=='done' and len(os.listdir(dots))==1 and (sys.platform!='darwin' or not hidden), (os.listdir(dots), r['error']))
r=run(f'{B}/c/p.html', folder=dots); check('and is recognised the next time', r['existed'] and len(os.listdir(dots))==1, os.listdir(dots))
print(sum(ok),'of',len(ok),'passed')
