"""Runs a Python script on a Windows desktop of its own that nobody sees. (Elsewhere realapp.py shows nothing anyway, so it simply runs it.)

    python tests/hidden.py [--seconds 120] script.py [arguments...]

Nothing the script opens can appear on the screen or take the focus. Everything it starts (WebView2 too) belongs
to one job, so nothing is left running, and it all runs at a low priority. What it printed comes at the end.
"""
import ctypes, importlib.util, os, subprocess, sys, tempfile, time
from ctypes import POINTER, Structure, byref, c_int, c_int32, c_int64, c_size_t, c_uint64, c_void_p, sizeof
from ctypes.wintypes import BOOL, DWORD, HANDLE, LPCWSTR, LPWSTR, UINT, WORD
from pathlib import Path

INSTALLED = next((p for p in (Path(f) / 'venv' / 'Scripts' / 'python.exe' for f in (Path(__file__).resolve().parent.parent / 'App data', Path(os.environ.get('LOCALAPPDATA', '')) / 'MagickatDownloader')) if p.exists()), Path('none'))

class Start(Structure):  # STARTUPINFO
    _fields_ = [('size', DWORD), ('r1', LPWSTR), ('desktop', LPWSTR), ('title', LPWSTR), *((n, DWORD) for n in ('x', 'y', 'w', 'h', 'cx', 'cy', 'fill', 'flags')),
                ('show', WORD), ('r2', WORD), ('r3', c_void_p), ('stdin', HANDLE), ('stdout', HANDLE), ('stderr', HANDLE)]
class Started(Structure):  # PROCESS_INFORMATION
    _fields_ = [('process', HANDLE), ('thread', HANDLE), ('pid', DWORD), ('tid', DWORD)]
class Limits(Structure):  # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
    _fields_ = [('time1', c_int64), ('time2', c_int64), ('flags', DWORD), ('min', c_size_t), ('max', c_size_t), ('processes', DWORD), ('cores', c_size_t),
                ('priority', DWORD), ('class_', DWORD), ('io', c_uint64 * 6), ('memory', c_size_t * 4)]
class Used(Structure):  # JOBOBJECT_BASIC_ACCOUNTING_INFORMATION
    _fields_ = [('user', c_int64), ('kernel', c_int64), ('user2', c_int64), ('kernel2', c_int64), ('faults', DWORD), ('all', DWORD), ('active', DWORD), ('ended', DWORD)]

def system():
    k, u = ctypes.WinDLL('kernel32', use_last_error=True), ctypes.WinDLL('user32', use_last_error=True)
    for f, answer, *kinds in ((u.CreateDesktopW, HANDLE, LPCWSTR, LPCWSTR, c_void_p, DWORD, DWORD, c_void_p), (u.CloseDesktop, BOOL, HANDLE),
            (k.CreateJobObjectW, HANDLE, c_void_p, LPCWSTR), (k.SetInformationJobObject, BOOL, HANDLE, c_int, c_void_p, DWORD),
            (k.QueryInformationJobObject, BOOL, HANDLE, c_int, c_void_p, DWORD, c_void_p), (k.AssignProcessToJobObject, BOOL, HANDLE, HANDLE), (k.TerminateJobObject, BOOL, HANDLE, UINT),
            (k.CreateProcessW, BOOL, LPCWSTR, LPWSTR, c_void_p, c_void_p, BOOL, DWORD, c_void_p, LPCWSTR, c_void_p, c_void_p), (k.ResumeThread, DWORD, HANDLE),
            (k.WaitForSingleObject, DWORD, HANDLE, DWORD), (k.GetExitCodeProcess, BOOL, HANDLE, c_void_p), (k.SetHandleInformation, BOOL, HANDLE, DWORD, DWORD), (k.CloseHandle, BOOL, HANDLE)):
        f.restype, f.argtypes = answer, kinds
    return k, u

def python():
    """A Python that has the app's packages: this one, or the one that setup.bat made."""
    return sys.executable if importlib.util.find_spec('webview') or not INSTALLED.exists() else str(INSTALLED)

def run(command, seconds=120, env=None, program=None):
    """Returns (exit code, or None if it took too long, what it printed, seconds of processor time)."""
    if os.name != 'nt':
        try: r = subprocess.run([str(program or sys.executable), *map(str, command)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, encoding='utf-8', errors='replace', timeout=seconds, env={**os.environ, **(env or {})})
        except subprocess.TimeoutExpired as e: return None, (e.stdout or b'').decode('utf-8', 'replace'), 0
        return r.returncode, r.stdout, 0
    import msvcrt
    k, u = system(); name = f'magickat-test-{os.getpid()}-{time.time_ns() % 10**9}'
    def need(answer):
        if not answer: raise ctypes.WinError(ctypes.get_last_error())
        return answer
    desktop = need(u.CreateDesktopW(name, None, None, 0, 0x10000000, None))
    job, limits = need(k.CreateJobObjectW(None, None)), Limits(flags=0x2000 | 0x20, priority=0x4000)  # all end together, below normal priority
    if os.environ.get('MAGICKAT_CORES'): limits.flags |= 0x10; limits.cores = int(os.environ['MAGICKAT_CORES'], 16)  # e.g. FF000: only those processor cores
    need(k.SetInformationJobObject(job, 9, byref(limits), sizeof(limits)))
    env = {**os.environ, 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1', 'WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS': '--disable-gpu', 'MAGICKAT_HIDDEN': name, **(env or {})}
    block = ctypes.create_unicode_buffer(''.join(f'{a}={b}\0' for a, b in sorted(env.items(), key=lambda x: x[0].upper())) + '\0')
    log, code, info = tempfile.NamedTemporaryFile(prefix='magickat-', suffix='.log', delete=False), DWORD(), Started()
    try:
        out = msvcrt.get_osfhandle(log.fileno()); k.SetHandleInformation(out, 1, 1)
        start = Start(size=sizeof(Start), desktop='WinSta0\\' + name, flags=0x100, stdout=out, stderr=out)
        line = ctypes.create_unicode_buffer(subprocess.list2cmdline([str(program or python()), *map(str, command)]))
        need(k.CreateProcessW(None, line, None, None, True, 0x4 | 0x400 | 0x08000000, block, None, byref(start), byref(info)))
        k.AssignProcessToJobObject(job, info.process); k.ResumeThread(info.thread)
        late = k.WaitForSingleObject(info.process, int(seconds * 1000)) != 0
        k.GetExitCodeProcess(info.process, byref(code)); used = Used(); k.QueryInformationJobObject(job, 1, byref(used), sizeof(used), None)
    finally:
        k.TerminateJobObject(job, 1); u.CloseDesktop(desktop); log.close()
        for handle in (info.thread, info.process, job): k.CloseHandle(handle) if handle else None
    text = Path(log.name).read_text(encoding='utf-8', errors='replace')
    for _ in range(20):  # Windows needs a moment until the last one has let go of it
        try: os.remove(log.name); break
        except OSError: time.sleep(.1)
    return None if late else c_int32(code.value).value, text, (used.user + used.kernel) / 1e7

if __name__ == '__main__':
    args, seconds = sys.argv[1:], 120
    if args[:1] == ['--seconds']: seconds, args = float(args[1]), args[2:]
    if not args: sys.exit(__doc__)
    began = time.time(); code, text, cpu = run(args, seconds); sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    print(text.rstrip()); print(f"[{'took too long' if code is None else f'exit {code}'}, {time.time() - began:.0f} s, {cpu:.0f} s of processor time]"); sys.exit(1 if code is None else code)
