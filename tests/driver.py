"""Runs inside one installed copy of the app: python driver.py <app folder> <json options>. Prints one JSON line."""
import json, os, sys
sys.dont_write_bytecode = True
app, opt = sys.argv[1], json.loads(sys.argv[2])
sys.path.insert(0, app)
import ssl, subprocess, urllib.request   # these have to see the real system
real, sys.platform = sys.platform, opt.get("platform", sys.platform)   # "darwin" acts like a Mac, "linux" like everything else
import recovery, updater
sys.platform = real
class Fake:
    def __init__(self, code, out="", err=""): self.returncode, self.stdout, self.stderr = code, out, err
updater.REPO = opt.get("repo", "o/r")
base = opt.get("base", "")
updater.REFS = base + "/{repo}/info/refs?service=git-upload-pack"
updater.COMMIT = base + "/api/{repo}/commits/{branch}"
updater.RAW = base + "/raw./{repo}/{commit}/{path}"
if opt.get("quick", True): updater.time.sleep = lambda s: None
pips = []
if not opt.get("realpip"):
    def pip(*what):
        pips.append(what)
        if what[0] == "-r": return Fake(opt.get("reqcode", 0))
        return Fake(*opt.get("pip", [0, "Requirement already satisfied"]))
    updater.pip = pip
kill, fail, count = opt.get("kill"), opt.get("fail"), [0]
def watch(name):
    real = getattr(recovery, name)
    def wrapped(target, *a):
        inside = str(target).startswith(str(recovery.HERE)) or target == recovery.JOURNAL
        if inside:
            count[0] += 1
            if kill == count[0]: 
                if name == "write" and opt.get("half"):   # the power goes while the temporary file is being written
                    target.parent.mkdir(parents=True, exist_ok=True); target.with_name(target.name + recovery.TEMPORARY).write_bytes(a[0][:len(a[0])//2])
                os._exit(9)
            if fail and target.name == fail and name == "write" and not opt.get("failed"):
                opt["failed"] = True; raise PermissionError("in use")
        return real(target, *a)
    setattr(recovery, name, wrapped)
watch("write"); watch("remove")
held = open(os.path.join(app, opt["hold"]), "rb") if opt.get("hold") else None
if opt.get("tried_ago") is not None:
    e = recovery.journal(); recovery.write_journal(**{**e, "tried": recovery.time.time() - opt["tried_ago"]})
steps = []
out = {}
do = opt.get("do", "run")
if do == "run":
    r = updater.run(steps.append); out = dict(text=r.text, reopen=r.reopen)
elif do == "start":
    out = dict(back=recovery.start(), journal=(recovery.journal() or {}).get("state"))
elif do == "arrived":
    out = dict(note=recovery.arrived())
elif do == "launch":
    recovery.launch(*opt["args"])
elif do == "names":
    out = dict(private=str(recovery.PRIVATE), computer=recovery.COMPUTER, setup=recovery.SETUP)
elif do == "certificates":
    if opt.get("without"): sys.modules["certifi"] = None
    found = updater.certificates(); out = dict(roots=found and found.cert_store_stats()["x509_ca"])
elif do == "commit":
    out = dict(commit=updater.newest_commit())
elif do == "lock":
    with recovery.lock() as mine: print("locked" if mine else "no", flush=True); sys.stdin.readline()
print(json.dumps(dict(out, steps=steps, pips=pips, count=count[0], work=recovery.WORK.exists())))
