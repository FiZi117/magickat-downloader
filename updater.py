"""The Update button: yt-dlp from PyPI, and the app itself from its public GitHub page.

manifest.json lists every file of a version with its size and SHA-256. Only files on that
list are ever written or deleted. The careful swapping and undoing is in recovery.py.

Everyone gets the main branch. A copy with "channel": "test" in its settings.json gets the test branch.
A Mac only takes versions that were made for it too: those have mac.py on the list.
"""
import hashlib
import http.client
import json
import re
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import namedtuple
from pathlib import Path
from urllib.parse import quote

import recovery

REPO = "FiZi117/magickat-downloader"  # the app's public GitHub page, "owner/name"

COMPONENTS = ("yt-dlp[default,curl-cffi]",)  # always brought to the newest version
MANIFEST = "manifest.json"
REFS = "https://github.com/{repo}/info/refs?service=git-upload-pack"
COMMIT = "https://api.github.com/repos/{repo}/commits/{branch}"
RAW = "https://raw.githubusercontent.com/{repo}/{commit}/{path}"
BIGGEST = 50_000_000  # bytes, for one file
RESERVED = re.compile(r"(?i)(con|prn|aux|nul|com\d|lpt\d) *(\..*)?")  # names Windows won't accept

Result = namedtuple("Result", "text reopen")


class Problem(Exception):
    """Its text is shown to the person as it is."""


class Offline(Problem):
    pass


# ---- the manifest ----

def number(version):
    """"2.10" as something that can be compared, so that it is newer than "2.9"."""
    if not isinstance(version, str) or not re.fullmatch(r"\d{1,4}(\.\d{1,4}){1,3}", version):
        raise ValueError(f"not a version: {version!r}")
    parts = [int(part) for part in version.split(".")]
    return tuple(parts + [0] * (4 - len(parts)))


def allowed(path):
    """Only plain names inside the app folder, and never the person's own files."""
    if not isinstance(path, str) or len(path) > 150:
        return False
    parts = path.split("/")
    if not all(re.fullmatch(r"[A-Za-z0-9_]([A-Za-z0-9 ._()-]*[A-Za-z0-9_()-])?", part)
               and not RESERVED.fullmatch(part) for part in parts):
        return False
    low = path.lower()
    return low not in ("settings.json", MANIFEST) and not low.endswith((".lnk", recovery.TEMPORARY))


def read_manifest(data):
    """Raises ValueError unless every single line of it makes sense."""
    manifest = json.loads(data)
    if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), dict) or not manifest["files"]:
        raise ValueError("no list of files")
    number(manifest.get("version"))
    number(manifest.get("python"))
    for path, entry in manifest["files"].items():
        if not allowed(path):
            raise ValueError(f"file name not allowed: {path!r}")
        if (not isinstance(entry, dict) or type(entry.get("size")) is not int or not 0 <= entry["size"] <= BIGGEST
                or not isinstance(entry.get("sha256"), str) or not re.fullmatch("[0-9a-f]{64}", entry["sha256"])):
            raise ValueError(f"bad entry for {path!r}")
    if len({path.lower() for path in manifest["files"]}) != len(manifest["files"]):
        raise ValueError("the same file twice")
    return manifest


def installed():
    """What is in the app folder now. Without a readable manifest, any version counts as newer."""
    try:
        return read_manifest((recovery.HERE / MANIFEST).read_bytes())
    except (OSError, ValueError):
        return {"version": "", "files": {}}


def channel():
    """"test" for a copy that follows the test builds, "" for everyone else."""
    try:
        settings = json.loads((recovery.HERE / "settings.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    return "test" if isinstance(settings, dict) and settings.get("channel") == "test" else ""


def matches(data, entry):
    return len(data) == entry["size"] and hashlib.sha256(data).hexdigest() == entry["sha256"]


def same_file(path, entry):
    try:
        return path.stat().st_size == entry["size"] and matches(path.read_bytes(), entry)
    except OSError:
        return False


def check_folder():
    """Used by "app.py --check": is this folder a complete version?"""
    manifest = read_manifest((recovery.HERE / MANIFEST).read_bytes())
    for path, entry in manifest["files"].items():
        if not same_file(recovery.HERE / path, entry):
            raise ValueError(f"{path} is damaged")


# ---- GitHub ----

def certificates():
    """Python from python.org comes without any on a Mac, so use the ones that came with yt-dlp."""
    if not recovery.MAC:
        return None  # the usual ones
    context = ssl.create_default_context()
    if not context.cert_store_stats()["x509_ca"]:
        try:
            import certifi
            context.load_verify_locations(certifi.where())
        except (ImportError, OSError):
            pass
    return context


def fetch(url, limit, accept="*/*"):
    request = urllib.request.Request(url, headers={"User-Agent": "MagickatDownloader", "Accept": accept})
    context = certificates()
    for attempt in range(3):
        last = attempt == 2
        try:
            with urllib.request.urlopen(request, timeout=20, context=context) as answer:
                data = answer.read(limit + 1)
                promised = int(answer.headers.get("Content-Length") or 0)
            if len(data) < min(promised, limit):
                raise ConnectionError("cut off")
            if len(data) > limit:
                raise Problem("The update on GitHub doesn't look right, so nothing was changed.")
            return data
        except urllib.error.HTTPError as error:
            if error.code in (403, 429):
                raise Problem("GitHub is getting too many requests. Try again in an hour.")
            if error.code < 500 and "raw." in url:
                raise Problem("The update on GitHub isn't complete yet. Try again later.")
            if error.code < 500:
                raise Problem("The app's page on GitHub can't be found. Ask whoever gave you the app.")
            if last:
                raise Problem("GitHub isn't working right now. Try again later.")
        except (OSError, http.client.HTTPException):
            if last:
                raise Offline("Can't reach GitHub. Check your internet, then try again.")
        time.sleep(1 + attempt)


def newest_commit(branch=""):
    """Everything is read from one commit, so files of two versions can never get mixed."""
    try:
        # The address git itself asks first. It is always fresh and has no hourly limit.
        refs = fetch(REFS.format(repo=REPO), 5_000_000)
        name = rb"refs/heads/" + branch.encode() + rb"\n" if branch else rb"HEAD"
        found = re.search(rb"([0-9a-f]{40}) " + name, refs)
        if found:
            return found[1].decode()
        missing = bool(branch)
    except Offline:
        raise
    except Problem:
        missing = False  # there is a second way to ask
    if missing:
        raise Problem("There is no test version right now.")
    commit = fetch(COMMIT.format(repo=REPO, branch=branch or "HEAD"), 100, "application/vnd.github.sha").decode("ascii", "replace").strip()
    if not re.fullmatch("[0-9a-f]{40}", commit):
        raise Problem("GitHub isn't working right now. Try again later.")
    return commit


def fetch_file(commit, path, limit):
    return fetch(RAW.format(repo=REPO, commit=commit, path=quote(path)), limit)


def newer_version(current, branch=""):
    """(commit, manifest, its exact bytes), or None if there is nothing newer."""
    commit = newest_commit(branch)
    data = fetch_file(commit, MANIFEST, 1_000_000)
    try:
        manifest = read_manifest(data)
    except ValueError:
        raise Problem("The update on GitHub doesn't look right, so nothing was changed.")
    if current["version"]:
        new, old = number(manifest["version"]), number(current["version"])
        # Test builds of one version keep its number, so there any change counts. Never go back, though.
        if new < old or (new == old and not (branch and manifest["files"] != current["files"])):
            return None
    return commit, manifest, data


# ---- installing a new version ----

def prepare(commit, manifest, data, tell):
    """Builds the complete new version in a private folder. The app folder isn't touched yet."""
    recovery.clear()
    missing = []
    for path, entry in manifest["files"].items():
        if same_file(recovery.HERE / path, entry):
            recovery.write(recovery.NEW / path, (recovery.HERE / path).read_bytes())
        else:
            missing.append(path)
    for at, path in enumerate(missing, 1):
        tell(f"Downloading version {manifest['version']} ({at} of {len(missing)})\u2026")
        entry = manifest["files"][path]
        content = fetch_file(commit, path, entry["size"])
        if not matches(content, entry):
            raise Problem("Part of the update arrived damaged, so nothing was changed. Try again later.")
        recovery.write(recovery.NEW / path, content)
    recovery.write(recovery.NEW / MANIFEST, data)


def try_out(manifest):
    """Installs new Python packages, then lets the new version load itself once, without a window."""
    if "requirements.txt" in manifest["files"]:
        if pip("-r", str(recovery.NEW / "requirements.txt")).returncode != 0:
            raise Problem("The new version needs a part that couldn't be downloaded. Try again later.")
    test = subprocess.run([sys.executable, str(recovery.NEW / "app.py"), "--check"], cwd=recovery.NEW,
                          capture_output=True, stdin=subprocess.DEVNULL, timeout=300)
    if test.returncode != 0:
        raise Problem(f"Version {manifest['version']} doesn't work on this {recovery.COMPUTER}, so you still have the old one.")


def swap(current, manifest, note):
    """Puts the new files in place, or puts everything back."""
    here, files = recovery.HERE, manifest["files"]
    ours, wanted = {path.lower() for path in current["files"]}, {path.lower() for path in files}
    # The files that can repair the rest go last, and the manifest ends it.
    late = ("recovery.py", "app.py")
    changed = sorted((p for p in files if not same_file(here / p, files[p])), key=lambda p: (p in late, p))
    changed.append(MANIFEST)
    # An old file that was edited by hand is left where it is.
    dropped = [p for p, entry in current["files"].items() if p.lower() not in wanted and same_file(here / p, entry)]
    for path in changed + dropped:
        if not (here / path).resolve().is_relative_to(here):
            raise Problem("Part of the app's folder leads somewhere else, so nothing was changed.")
    for path in changed:
        if path != MANIFEST and path.lower() not in ours and (here / path).exists():
            keep_copy(here / path)  # the person's own file, with a name the app now needs
    for path in changed + dropped:
        if (here / path).exists():
            recovery.write(recovery.OLD / path, (here / path).read_bytes())
    entry = {"old": current["version"] or "the old version", "new": manifest["version"],
             "changed": changed + dropped, "note": note}
    recovery.write_journal(state="swapping", **entry)
    try:
        for path in changed:
            recovery.write(here / path, (recovery.NEW / path).read_bytes())
        for path in dropped:
            recovery.remove(here / path)
        if not all(same_file(here / path, files[path]) for path in files):
            raise OSError("a file didn't arrive in one piece")
        recovery.write_journal(state="new", **entry)
    except Exception:
        recovery.undo(entry)  # if even this fails, the journal stays and the next start does it
        raise


def keep_copy(path):
    for name in (f"{path.stem} (yours{n}){path.suffix}" for n in ["", *(f" {i}" for i in range(2, 100))]):
        if not path.with_name(name).exists():
            recovery.write(path.with_name(name), path.read_bytes())
            return


# ---- Python packages ----

def pip(*what):
    return subprocess.run(
        [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-input", "--retries", "2", *what],
        capture_output=True, stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")


def update_components():
    """Returns (worked, something changed)."""
    result = pip("-U", *COMPONENTS)
    changed = "Successfully installed" in result.stdout
    # Offline, pip is happy with what it already has. It only mentions running out of retries.
    offline = "Retry(total=0" in result.stderr + result.stdout
    return result.returncode == 0 and (changed or not offline), changed


# ---- all of it ----

def run(tell):
    """Does everything the button promises. tell(text) shows progress."""
    with recovery.lock() as mine:
        if not mine:
            return Result("Another Magickat Downloader window is already updating.", False)
        if recovery.journal():
            return Result("The update is ready. Close and reopen the app.", False)
        current, found, trouble, not_yet = installed(), None, "", ""
        branch = channel()
        extra = " " + branch if branch else ""  # "2.11 test"
        try:
            if REPO:
                tell("Looking for a new version\u2026")
                found = newer_version(current, branch)
                if found and recovery.MAC and "mac.py" not in found[1]["files"]:
                    # Made for Windows only. Installing it would leave an app that can't open here.
                    not_yet, found = f"Version {found[1]['version']}{extra} isn't out for Mac yet.", None
                if found:
                    if sys.version_info < number(found[1]["python"])[:2]:
                        raise Problem(f"Version {found[1]['version']} needs a newer Python. "
                                      f"Run {recovery.SETUP} once, then click Update again.")
                    prepare(*found, tell)
        except Problem as problem:
            found, trouble = None, str(problem)
        except OSError:
            found, trouble = None, "The update couldn't be saved. Is the disk full?"

        tell("Updating yt-dlp\u2026")
        worked, changed = update_components()

        if found:
            version = found[1]["version"] + extra
            note = f"Updated to version {version}. See Patch notes for what's new."
            if not worked:
                note = f"Updated to version {version}, but yt-dlp couldn't update. Click Update again later."
            try:
                tell(f"Installing version {version}\u2026")
                try_out(found[1])
                swap(current, found[1], note)
                return Result("Updated. The app reopens by itself. If it doesn't, open it again.", True)
            except Problem as problem:
                trouble = str(problem)
            except (OSError, subprocess.SubprocessError):
                trouble = "The app's files couldn't be replaced, so you still have the old version. Try again later."
                if recovery.journal():
                    trouble = "The update got stuck halfway. Close and reopen the app to undo it."
        if not recovery.journal():
            recovery.clear()

    if changed:
        recovery.leave_note("Updated yt-dlp. " + (trouble or not_yet or (
            f"The app is already the newest version ({current['version']}{extra})." if REPO and current["version"] else "")))
        return Result("Updated yt-dlp. The app reopens by itself. If it doesn't, open it again.", True)
    if trouble:
        return Result(trouble, False)
    if not worked:
        return Result("Couldn't update yt-dlp. Check your internet, then try again.", False)
    if not_yet:
        return Result(not_yet, False)
    return Result(f"Everything is up to date (version {current['version']}{extra})." if REPO and current["version"]
                  else "yt-dlp is up to date.", False)
