"""Makes the AppImage: python3 "For Linux/AppImage/build.py" WORKFOLDER RESULT

Runs on Ubuntu 24.04 with python3-pyqt6.qtwebengine, qt6-wayland, ffmpeg, python3-pip, patchelf and squashfs-tools, because
what is on this system goes inside. It then works on any Linux at least that new (glibc 2.39).
WORKFOLDER needs runtime-x86_64 from github.com/AppImage/type2-runtime.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
REPO = SOURCE.parent.parent
WORK, RESULT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
APPDIR = WORK / "AppDir"
LIB = "usr/lib/x86_64-linux-gnu"
QT = Path("/", LIB, "qt6")
# These belong to the system: its C library, its graphics drivers, its screen and its fonts.
THEIRS = re.compile(r"(ld-linux.*|lib(c|m|dl|rt|pthread|resolv|util|anl|mvec|nss_\w+|stdc\+\+|gcc_s|GL|EGL|GLX|GLdispatch|glapi|drm|gbm"
                    r"|xcb|X11|X11-xcb|xcb-dri[23]|wayland-client|asound|fontconfig|freetype|harfbuzz|expat|z))\.so.*")


def run(*command, **more):
    return subprocess.run([str(part) for part in command], check=True, **more)


def copy(source, target, skip=()):
    target = APPDIR / target
    target.parent.mkdir(parents=True, exist_ok=True)
    if Path(source).is_dir():
        shutil.copytree(source, target, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", *skip))
    else:
        shutil.copy2(source, target)


def is_program(path):
    if path.is_symlink() or not path.is_file():
        return False
    with open(path, "rb") as file:
        return file.read(4) == b"\x7fELF"


def needs(path):
    """name -> where this system has it, also what those need in turn."""
    text = subprocess.run(["ldd", path], capture_output=True, text=True).stdout
    if missing := re.findall(r"(\S+) => not found", text):
        raise SystemExit(f"{path} needs {missing}")
    return dict(re.findall(r"(\S+) => (/\S+)", text))


if APPDIR.exists():
    raise SystemExit(f"{APPDIR} is already there. Use an empty folder.")

# ---- Python and Qt ----
copy("/usr/bin/python3.12", "usr/bin/python3.12")
copy("/usr/lib/python3.12", "usr/lib/python3.12", ("test", "tests", "idlelib", "tkinter", "turtledemo", "lib2to3", "ensurepip",
     "config-*", "sitecustomize.py", "EXTERNALLY-MANAGED", "pydoc_data", "*.a"))
packages = "usr/lib/python3/dist-packages"
for name in ("PyQt6", "pip", "setuptools", "wheel", "pkg_resources"):
    if (Path("/usr/lib/python3/dist-packages") / name).exists():
        copy(Path("/usr/lib/python3/dist-packages") / name, f"{packages}/{name}", ("*.pyi",))
copy(SOURCE / "sitecustomize.py", "usr/lib/python3.12/sitecustomize.py")
for group in ("platforms", "xcbglintegrations", "wayland-decoration-client", "wayland-graphics-integration-client", "wayland-shell-integration",
              "platforminputcontexts", "imageformats", "tls"):
    copy(QT / "plugins" / group, f"{LIB}/qt6/plugins/{group}")
portal = QT / "plugins/platformthemes/libqxdgdesktopportal.so"
if portal.exists():
    copy(portal, f"{LIB}/qt6/plugins/platformthemes/{portal.name}")
copy("/usr/lib/qt6/libexec/QtWebEngineProcess", "usr/lib/qt6/libexec/QtWebEngineProcess")
copy("/usr/share/qt6/resources", "usr/share/qt6/resources")
copy("/usr/share/qt6/translations/qtwebengine_locales", "usr/share/qt6/translations/qtwebengine_locales")
places = "Plugins={0}/lib/x86_64-linux-gnu/qt6/plugins\nLibraryExecutables={0}/lib/qt6/libexec\nData={0}/share/qt6\nTranslations={0}/share/qt6/translations\n"
for folder, up in (("usr/bin", ".."), ("usr/lib/qt6/libexec", "../../..")):
    (APPDIR / folder / "qt.conf").write_text("[Paths]\nPrefix=.\n" + places.format(up))
for name in ("libsoftokn3.so", "libfreebl3.so", "libfreeblpriv3.so", "libnssckbi.so", "libnssdbm3.so"):  # opened by name, so ldd doesn't tell
    for place in (Path("/", LIB, name), Path("/", LIB, "nss", name)):
        if place.exists():
            copy(place.resolve(), f"{LIB}/{name}")
for name in ("libssl.so.3", "libcrypto.so.3", "libpci.so.3"):
    if (place := Path("/", LIB, name)).exists():
        copy(place.resolve(), f"{LIB}/{name}")

# ---- the programs and the app ----
for name in ("ffmpeg", "ffprobe"):
    copy(f"/usr/bin/{name}", f"programs/ffmpeg/{name}")
run("/usr/bin/python3.12", "-m", "pip", "install", "-q", "--no-compile", "--break-system-packages", "--ignore-installed", "--target", WORK / "packages", "-r", REPO / "requirements.txt")
copy(WORK / "packages/bin/deno", "programs/deno/deno")
copy(WORK / "packages", packages, ("bin",))
manifest = json.loads((REPO / "manifest.json").read_text(encoding="utf-8"))
for name in [*manifest["files"], "manifest.json"]:
    copy(REPO / name, f"app/{name}")
(APPDIR / "app/settings.json").write_text('{"channel": "linux"}')  # until the Linux version is released, see setup.sh

# ---- the libraries that these need ----
programs = [path for path in APPDIR.rglob("*") if is_program(path)]
wanted = {}
with ThreadPoolExecutor() as pool:
    for found in pool.map(needs, programs):
        wanted |= found
for name, place in wanted.items():
    if not THEIRS.fullmatch(name) and not (APPDIR / LIB / name).exists() and not place.startswith(str(APPDIR)):
        copy(Path(place).resolve(), f"{LIB}/{name}")


def look_inside(path):
    """Every program looks for its libraries in here first, without telling that to the programs it opens."""
    way = os.path.relpath(APPDIR / LIB, path.parent)
    if path.name != "deno":  # needs nothing, and is made in a way that doesn't survive changes
        run("patchelf", "--force-rpath", "--set-rpath", "$ORIGIN" if way == "." else f"$ORIGIN/{way}", path)


with ThreadPoolExecutor() as pool:
    list(pool.map(look_inside, [path for path in APPDIR.rglob("*") if is_program(path) and "curl_cffi" not in str(path)]))

# ---- who made what is inside ----
owners = subprocess.run(["dpkg", "-S", *sorted({str(Path(p).resolve()) for n, p in wanted.items() if not THEIRS.fullmatch(n)}), "/usr/bin/ffmpeg",
                         "/usr/bin/python3.12"], capture_output=True, text=True).stdout
for package in sorted({line.split(":")[0] for line in owners.splitlines()} | {"libqt6webenginecore6", "python3-pyqt6", "python3-pyqt6.qtwebengine", "qt6-wayland"}):
    terms = Path("/usr/share/doc", package, "copyright")
    if terms.exists():
        copy(terms.resolve(), f"licenses/{package}.txt")

# ---- the AppImage itself ----
for name in ("AppRun", "prepare.py", "magickat-downloader.desktop"):
    copy(SOURCE / name, name)
copy(REPO / "logo.svg", "magickat-downloader.svg")
(APPDIR / ".DirIcon").symlink_to("magickat-downloader.svg")
os.chmod(APPDIR / "AppRun", 0o755)
run("/usr/bin/python3.12", "-m", "compileall", "-q", "-j", "0", "--invalidation-mode", "unchecked-hash", "-s", APPDIR, APPDIR / "usr/lib/python3.12", APPDIR / packages,
    stdout=subprocess.DEVNULL)
(APPDIR / "build.txt").write_text(hashlib.sha256((REPO / "manifest.json").read_bytes() + os.urandom(8)).hexdigest()[:16])
image = WORK / "image.squashfs"
run("mksquashfs", APPDIR, image, "-root-owned", "-noappend", "-comp", "zstd", "-Xcompression-level", "19", "-b", "1M", "-quiet", "-no-progress")
with open(RESULT, "wb") as result:
    for part in (WORK / "runtime-x86_64", image):
        with open(part, "rb") as file:
            shutil.copyfileobj(file, result)
os.chmod(RESULT, 0o755)
print(f"{RESULT.name}: {RESULT.stat().st_size / 1e6:.0f} MB")
