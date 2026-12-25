from common import *
import os, sys, time, shutil, glob
import server, downloader
server.start(str(SITE), 8768)
OUT=folder('cancel')
q = downloader.DownloadQueue()
q.add([('http://127.0.0.1:8768/slow/dash/movie.mpd', False)], 'mp4', '2160', OUT)
end=time.time()+60
while time.time()<end and not glob.glob(OUT+'/*.part'): time.sleep(.05)
time.sleep(1); print('during:', os.listdir(OUT)); assert os.listdir(OUT)
q.stop_all(); time.sleep(3); print('after cancel:', os.listdir(OUT), 'PASS' if (one := not os.listdir(OUT)) else 'FAIL')
# the moment after the picture is complete and the sound is still arriving
names=['v [id] 1080p.temp-video.f137.mp4','v [id] 1080p.temp-video.f140.m4a','v [id] 2160p60.temp-video.f315.webm','v [id].temp-video.mp4','v (720p).mp4','holiday.final.mp4']
for n in names: open(f'{OUT}/{n}','w').close()
downloader.remove_leftovers({f'{OUT}/{n}' for n in names})
print('kept:', sorted(os.listdir(OUT)), 'PASS' if (two := sorted(os.listdir(OUT))==['holiday.final.mp4','v (720p).mp4']) else 'FAIL')
print(one + two, 'of 2 passed')
