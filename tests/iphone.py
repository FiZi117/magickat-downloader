"""An MP4 has to play on an iPhone: H.264 with 8 bits (or HEVC under Apple's name) and AAC, whatever the site has. As little as possible is converted."""
from made_up import *
import os
import downloader
os.environ['SVT_LOG'] = '1'  # errors only
from downloader import DownloadQueue
SITE_ = start(8791); ok = []
def check(label, cond, extra=''): ok.append(bool(cond)); print(('PASS ' if cond else 'FAIL ') + label, '' if cond else extra, flush=True)
def picture(name, size, *how): ffmpeg(*lavfi(f'testsrc2=s={size}:d=3:r=25'), '-pix_fmt', 'yuv420p', *how, MEDIA / name)
fast = ('-deadline', 'realtime', '-cpu-used', 8, '-b:v', '300k')
picture('vp9.mp4', '720x1280', '-c:v', 'libvpx-vp9', *fast); picture('av1.mp4', '360x640', '-c:v', 'libsvtav1', '-preset', 12)
picture('hev1.mp4', '360x640', '-c:v', 'libx265', '-preset', 'ultrafast', '-x265-params', 'log-level=error', '-tag:v', 'hev1')
picture('hdr.mp4', '360x640', '-pix_fmt', 'yuv420p10le', '-c:v', 'libvpx-vp9', '-profile:v', 2, *fast, '-color_primaries', 'bt2020', '-color_trc', 'smpte2084', '-colorspace', 'bt2020nc')
picture('ten.mp4', '360x640', '-c:v', 'libx264', '-pix_fmt', 'yuv420p10le'); picture('avc.mp4', '360x640', '-c:v', 'libx264')
ffmpeg('-i', MEDIA / 'opus.webm', '-c', 'copy', MEDIA / 'opus.mp4')
ffmpeg('-i', MEDIA / 'avc.mp4', '-i', MEDIA / 'aac.m4a', '-c', 'copy', '-shortest', MEDIA / 'reel.mp4')
A, O = f('a', 'aac.m4a', acodec='mp4a.40.2'), f('o', 'opus.mp4', acodec='opus')
TALL = dict(width=720, format_note='720p')  # a phone's picture
def reel(name, codec, sound=A, height=640, **more): return dict(title=name, duration=3, formats=[f('dash', f'{name}.mp4', codec, height=height, **more), sound])
VIDEOS.update(vp9=dict(title='vp9', duration=3, formats=[dict(f('dash', 'vp9.mp4', 'vp09.00.31.08', height=1280), **TALL), A, dict(f('plain', 'reel.mp4', height=640), width=360, vcodec=None, acodec=None)]),  # like Instagram
              av1=reel('av1', 'av01.0.04M.08'), hev1=reel('hev1', 'hev1.1.6.L90'), ten=reel('ten', 'avc1.6e001e'), hdr=reel('hdr', 'vp09.02.31.10'), avc=reel('avc', 'avc1.64001e', O),
              good=dict(title='good', duration=3, formats=[f('dash', 'avc.mp4', 'avc1.64001e', height=640), A]), nameless=dict(title='nameless', duration=3, formats=[dict(f('0', 'vp9.mp4', height=1280), **TALL, vcodec=None, acodec=None)]))
q = DownloadQueue(); OUT = Path(folder('iphone'))
def run(video, kind='mp4', out=OUT):
    q.stop_all(); q.clear_list(); q.add([(SITE_ + video, False)], kind, '1080', str(out)); run.seen = []
    while q.busy(): run.seen.append(q.snapshot()['items'][0]); time.sleep(.01)
    return q.snapshot()['items'][0]
def inside(path):
    got = probe(path); return got['codecs'], got['streams'][0]['codec_tag_string'], got['streams'][0]['pix_fmt']
FIXED = hasattr(downloader, 'mp4_fix')
for video, codecs, tag in (('vp9', 'h264+aac', 'avc1'), ('av1', 'h264+aac', 'avc1'), ('hev1', 'hevc+aac', 'hvc1'), ('ten', 'h264+aac', 'avc1'), ('hdr', 'h264+aac', 'avc1'), ('avc', 'h264+aac', 'avc1'), ('good', 'h264+aac', 'avc1'), ('nameless', 'h264', 'avc1')):
    row = run(video); path = OUT / f'{video}.mp4'; got = path.exists() and inside(path)
    check(f'{video}: plays on an iPhone', row['state'] == 'done' and got == (codecs, tag, 'yuv420p') and plays(path), (row, got))
    if FIXED: note = probe(path)['tags'].get('comment', ''); check(f'{video}: the note is still inside, and it is found again', note.startswith(f'MadeUp:{video}|') and run(video)['existed'] and len(list(OUT.glob(f'{video}*'))) == 1, (note, sorted(OUT.iterdir())))
if FIXED:
    check('a larger VP9 still beats a smaller H.264', probe(OUT / 'vp9.mp4')['height'] == 1280)
    for video, what in (('avc', 'v'), ('hev1', 'v'), ('good', 'v'), ('good', 'a'), ('vp9', 'a')): check(f'{video}: what is fine is only copied ({what})', same_stream(OUT / f'{video}.mp4', MEDIA / (f"{dict(good='avc').get(video, video)}.mp4" if what == 'v' else 'aac.m4a'), what))
    check('HDR ends as normal colours', probe(OUT / 'hdr.mp4')['streams'][0].get('color_transfer') == 'bt709', probe(OUT / 'hdr.mp4')['streams'][0])
    row = run('vp9', 'mkv'); check('an MKV stays as it is', probe(OUT / 'vp9.mkv')['codecs'] == 'vp9+aac', row)
    # saved by the app before this check was there
    old = Path(folder('iphone_old')); ffmpeg('-i', MEDIA / 'vp9.mp4', '-i', MEDIA / 'aac.m4a', '-c', 'copy', '-metadata', 'comment=MadeUp:vp9|720p', old / 'vp9.mp4'); was = (old / 'vp9.mp4').read_bytes()
    row = run('vp9', out=old); new = [p for p in old.iterdir() if p.name != 'vp9.mp4']
    check('an old one is saved again next to it, and left alone', not row['existed'] and len(new) == 1 and inside(new[0])[0] == 'h264+aac' and (old / 'vp9.mp4').read_bytes() == was, (row, new))
    check('and then the new one is found', run('vp9', out=old)['existed'] and len(list(old.iterdir())) == 2, sorted(old.iterdir()))
    # too much work
    usual, downloader.MOST_WORK = downloader.MOST_WORK, 1; big = Path(folder('iphone_big')); row = run('vp9', out=big)
    check('too much work: kept as it is', row['state'] == 'done' and inside(big / 'vp9.mp4')[0] == 'vp9+aac', row)
    row = run('vp9', out=big); check('and it is found again', row['existed'] and len(list(big.iterdir())) == 1, row)
    downloader.MOST_WORK = usual
    check('1080p is converted, 1440p and 4K are not', [downloader.too_much(w, h, 60, 60) for w, h in ((1920, 1080), (1080, 1920), (2560, 1440), (3840, 2160))] == [False, False, True, True])
    check('converting does not blow the file up', all((OUT / f'{n}.mp4').stat().st_size < (MEDIA / f'{n}.mp4').stat().st_size * 3 + 250_000 for n in ('vp9', 'av1')), [((OUT / f'{n}.mp4').stat().st_size, (MEDIA / f'{n}.mp4').stat().st_size) for n in ('vp9', 'av1')])
    # cancelled while it converts; and FFmpeg failing at it
    picture('long.mp4', '1280x720', '-t', 3, '-c:v', 'libvpx-vp9', *fast); ffmpeg('-stream_loop', 60, '-i', MEDIA / 'long.mp4', '-c', 'copy', MEDIA / 'longer.mp4')
    VIDEOS['longer'] = dict(title='longer', duration=183, formats=[f('dash', 'longer.mp4', 'vp09.00.31.08', height=720), A]); gone = Path(folder('iphone_gone'))
    q.clear_list(); q.add([(SITE_ + 'longer', False)], 'mp4', '1080', str(gone)); seen = set(); end = time.time() + 40
    while time.time() < end and not (list(gone.glob('*.fix.mp4')) and len(seen) > 4): seen.add(q.snapshot()['items'][0]['percent']); time.sleep(.05)
    began = list(gone.glob('*.fix.mp4')); check('the percentage goes on while it converts', len({p for p in seen if 60 <= p < 99}) > 2, seen)
    q.stop_all(); time.sleep(3); check('a cancel ends it and leaves nothing', began and not list(gone.iterdir()), (began, list(gone.iterdir())))
    usual, downloader.ANEW = downloader.ANEW, ['-c:v', 'nonsense']; bad = Path(folder('iphone_bad')); row = run('vp9', out=bad); downloader.ANEW = usual
    check('if converting fails, the video is still saved', row['state'] == 'done' and len(list(bad.iterdir())) == 1, (row, list(bad.iterdir())))
    if os.name != 'nt':  # Fedora's FFmpeg, for example, can't make H.264
        import shutil, stat
        real, usual, tools = shutil.which('ffmpeg'), os.environ['PATH'], Path(folder('iphone_tools')); log = tools / 'log'
        for lacks, video, was in (('libx264', 'vp9', 'vp9+aac'), ('zscale', 'hdr', 'vp9+aac')):
            log.write_text(''); fake = tools / 'ffmpeg'; (tools / 'ffprobe').unlink(missing_ok=True); os.symlink(shutil.which('ffprobe', path=usual), tools / 'ffprobe')
            fake.write_text(f"""#!/bin/bash
case "$*" in *-encoders*|*-filters*) {real} "$@" | grep -v {lacks}; exit;; *{lacks}*) echo tried >> "{log}"; exit 1;; esac
exec {real} "$@"
"""); fake.chmod(0o755); os.environ['PATH'] = f'{tools}:{usual}'; downloader.knows.cache_clear(); there = Path(folder('iphone_without')); row = run(video, out=there)
            check(f'an FFmpeg without {lacks}: the video is kept as it is', row['state'] == 'done' and inside(there / f'{video}.mp4')[0] == was and not log.read_text(), (row, log.read_text()))
            check('and it is not downloaded again and again', run(video, out=there)['existed'] and len(list(there.iterdir())) == 1, sorted(there.iterdir()))
        os.environ['PATH'] = usual; downloader.knows.cache_clear()
print(sum(ok), 'of', len(ok), 'passed')
