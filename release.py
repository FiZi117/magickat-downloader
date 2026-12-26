"""Prepares a new version for GitHub.

  python release.py 3.0       makes this folder version 3.0
  python release.py           makes the list again without changing the version
  python release.py --verify       after uploading: checks what GitHub gives out against this folder
  python release.py --verify test  the same for the test branch

It writes manifest.json, which the app's Update button works from. Never edit that by hand.
"""
import json
import os
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True

import updater

HERE = Path(__file__).resolve().parent
PYTHON = "3.10"  # oldest Python the app runs on. Raising it means some people must run setup again.
APP_FILES = ("*.py", "*.html", "*.svg", "*.ico", "*.icns", "*.bat", "*.command", "requirements.txt",
             "themes/*.css", "Docs/*.txt")
NOT_APP = {"release.py", "README.md", ".gitignore", ".gitattributes", "manifest.json", "settings.json"}
WINDOWS_LINES = (".bat", ".txt")  # these need Windows line endings (requirements.txt doesn't mind)
PICTURES = (".ico", ".icns")
PRIVATE = re.compile(rb"(?i)[a-z]:[\\/]+users[\\/]+\w|/home/\w|/Users/\w|gh[pousr]_\w{20}|github_pat_\w"
                     rb"|[\w.+-]+@[\w-]+\.[a-z]{2,}")


def app_files():
    found = {p.relative_to(HERE).as_posix(): p for pattern in APP_FILES for p in HERE.glob(pattern)}
    return {name: found[name] for name in sorted(found) if name not in NOT_APP}


def extras():
    names = ["README.md", ".gitignore", ".gitattributes"]
    return [HERE / n for n in names] + [p for p in HERE.glob("tests/**/*") if p.suffix in (".py", ".html", ".rss")]


def problems(files, version):
    for name, path in files.items():
        data = path.read_bytes()
        if not updater.allowed(name):
            yield f"{name}: the updater doesn't accept this file name"
        if len(data) > updater.BIGGEST:
            yield f"{name}: too big"
        if name.endswith(".py"):
            try:
                compile(data, name, "exec")
            except (SyntaxError, ValueError) as error:
                yield f"{name}: {error}"
        if name.endswith(WINDOWS_LINES) and name != "requirements.txt" and re.search(rb"(?<!\r)\n", data):
            yield f"{name}: needs Windows line endings (CRLF)"
        if name.endswith(".command"):
            if b"\r" in data:
                yield f"{name}: needs Mac line endings (LF)"
            if os.name != "nt" and not os.access(path, os.X_OK):  # Windows can't tell
                yield f"{name}: a Mac can't open it yet. Run this once: chmod +x {name}"
        if not name.endswith(PICTURES) and (leak := PRIVATE.search(data)):
            yield f"{name}: looks like private information: {leak[0].decode(errors='replace')}"
    for path in extras():  # not in the app, but just as public
        if leak := PRIVATE.search(path.read_bytes()):
            yield f"{path.relative_to(HERE)}: looks like private information: {leak[0].decode(errors='replace')}"
    notes = files.get("Docs/Patch notes.txt")
    if not notes or not re.search(rf"(?m)^{re.escape(version)} - ", notes.read_text(encoding="utf-8")):
        yield f"Patch notes.txt has no entry for {version}"
    for needed in ("app.py", "recovery.py", "updater.py", "window.py", "ui.html", "requirements.txt"):
        if needed not in files:
            yield f"{needed} is missing"


def make(version):
    old = updater.installed()
    version = version or old["version"]
    try:
        updater.number(version)
    except ValueError:
        sys.exit("Give a version, like: python release.py 3.0")
    if old["version"] and updater.number(version) < updater.number(old["version"]):
        sys.exit(f"{version} is older than {old['version']}. The app never goes back to an older version.")
    files = app_files()
    wrong = list(problems(files, version))
    if wrong:
        sys.exit("Not ready yet:\n- " + "\n- ".join(wrong))

    entries = {}
    for name, path in files.items():
        data = path.read_bytes()
        entries[name] = {"size": len(data), "sha256": updater.hashlib.sha256(data).hexdigest()}
    text = json.dumps({"version": version, "python": PYTHON, "files": entries}, indent=1) + "\n"
    updater.read_manifest(text)
    (HERE / updater.MANIFEST).write_bytes(text.encode())

    before = old["files"]
    print(f"Version {version}, {len(files)} files.")
    for title, names in (("New", files.keys() - before.keys()), ("Removed", before.keys() - files.keys()),
                         ("Changed", {n for n in files if n in before and entries[n] != before[n]})):
        if names:
            print(f"{title}: {', '.join(sorted(names))}")
    if entries != before and version == old["version"]:
        print(f"NOTE: the version is still {version}. People who already have {version} won't get these changes.")
    if not updater.REPO:
        print('NOTE: REPO in updater.py is still empty, so the app can\'t find its updates. Set it to "owner/name".')
    others = [p for p in HERE.rglob("*") if p.is_file() and not {".git", "tests"} & set(p.relative_to(HERE).parts) and "__pycache__" not in p.parts
              and p.suffix != ".lnk" and (n := p.relative_to(HERE).as_posix()) not in files and n not in NOT_APP]
    for path in others:
        print(f"NOTE: {path.relative_to(HERE)} is not part of the app and won't reach anyone.")


def verify(branch=""):
    if not updater.REPO:
        sys.exit("Set REPO in updater.py first.")
    try:
        commit = updater.newest_commit(branch)
        manifest = updater.read_manifest(updater.fetch_file(commit, updater.MANIFEST, 1_000_000))
        bad = [path for path, entry in manifest["files"].items()
               if not updater.matches(updater.fetch_file(commit, path, entry["size"]), entry)]
    except (updater.Problem, ValueError) as error:
        sys.exit(f"Not right yet: {error}")
    if bad:
        sys.exit("GitHub gives out different contents for: " + ", ".join(bad))
    if manifest != updater.installed():
        sys.exit(f"GitHub has {manifest['version']}, but it isn't the same as this folder.")
    print(f"Good: version {manifest['version']} is on GitHub and complete. {'Test copies' if branch else 'The Update button'} will find it.")


if __name__ == "__main__":
    arguments = sys.argv[1:]
    if arguments[:1] == ["--verify"] and arguments[1:] in ([], ["test"]):
        verify(*arguments[1:])
    elif len(arguments) > 1 or (arguments and arguments[0].startswith("-")):
        sys.exit(__doc__)
    else:
        make(arguments[0] if arguments else "")
