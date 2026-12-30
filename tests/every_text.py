"""Finds every English text that the app can show, for the tests of the languages. A {} is where something is filled in."""
from common import *
import ast, json, re
QUOTED = r'"((?:[^"\\]|\\.)*)"'
FEW = ('the first {} videos', '{} videos', '1 video', '1 download from last time is waiting. Click Start all to go on.', '{} downloads from last time are waiting. Click Start all to go on.', 'yt-dlp is up to date.',
       'today', *(f'{{}} {unit}{s} ago' for unit in ('year', 'month', 'week', 'day') for s in ('', 's')))  # put together from pieces
NAMES = r'(MP4|MKV|GIF|MP3|M4A|WAV|OK|MB/s|[KMG]B|h|\d+ (MB/s|kbps)|(4K )?\(?\d+p\)?|\$5)'  # the same in every language, unless its list says something else

def in_page():
    """What the page's script says, through tr() and trn()."""
    page, found = (APP / 'ui.html').read_text(encoding='utf-8'), []
    for m in re.finditer(r'\btr\(' + QUOTED, page): found.append(m[1])
    for m in re.finditer(r'\btrn\([^"]*?' + QUOTED + ', ' + QUOTED, page): found += m.groups()
    return [json.loads(f'"{text}"') for text in found]

def in_python():
    """What the Python side says: whole sentences."""
    found = []
    for name in ('downloader', 'window', 'updater', 'recovery', 'history'):
        tree = ast.parse((APP / f'{name}.py').read_text(encoding='utf-8'))
        skip = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr)} | {id(v) for n in ast.walk(tree) if isinstance(n, ast.JoinedStr) for v in ast.walk(n) if v is not n}
        for n in ast.walk(tree):
            if id(n) in skip or not isinstance(n, (ast.Constant, ast.JoinedStr)): continue
            text = n.value if isinstance(n, ast.Constant) else ''.join(v.value if isinstance(v, ast.Constant) else '{}' for v in n.values)
            if isinstance(text, str) and re.match(r'(?s)([A-Z]|\{\})[^\n]* [^\n]*[.!?\u2026]$', text): found.append(text)
    import history
    return found + [text for one in history.ACHIEVEMENTS.values() for text in one[:2]] + ['Secret', 'Find out yourself', 'Others', *FEW]

def in_place(js):
    """What stands in the page itself, and in its lists. js: runs JavaScript in the open page."""
    return js("[...fixed.map(one=>one[2].trim()),...Object.values(TIPS),...Object.values(TITLES),...MONTHS,...DAYS,...FAKES,...LAUGHS]")

def every_text(js):
    return [text for text in dict.fromkeys(in_page() + in_python() + in_place(js)) if not re.fullmatch(NAMES, text)]
