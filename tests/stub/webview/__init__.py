"""Stands in for pywebview: "opens" the window, optionally clicks Update, and writes down what the person would see."""
import json, os, threading, time
LOG = os.environ["STUB_LOG"]
def log(**what):
    with open(LOG, "a") as f: f.write(json.dumps(what) + "\n")
class FileDialog: FOLDER = 1
class Event:
    def __iadd__(self, f): return self
class Window:
    class events: shown = loaded = closing = closed = resized = minimized = maximized = restored = Event()
    def __init__(self, api): self.api, self.gone = api, threading.Event()
    def destroy(self): self.gone.set()
made = []
def create_window(name, url, js_api, **k):
    import window
    if hasattr(window, "CRASH"): raise RuntimeError("crash on start")
    made.append(Window(js_api)); return made[-1]
def start(**k):
    import window
    w = made[-1]
    if hasattr(window, "HANG"):   # the page never asks for anything
        log(hung=True); return
    s = w.api.get_state()
    log(version=s["version"], notice=s["notice"]["text"], color=getattr(window, "NEWS", ""))
    if os.environ.get("STUB_CLICK") and s["version"] == os.environ["STUB_CLICK"] and (not s["notice"]["text"] or "from last time" in s["notice"]["text"]):
        w.api.update()
        while not w.gone.wait(.1):
            s = w.api.get_state()
            if not s["updating"]: log(after=s["notice"]["text"]); return
        log(closed=w.api.get_state()["step"])
