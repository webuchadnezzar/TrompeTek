"""The browser version (web/): file list, and the tkinter stand-in driven through the UI self-test.

The stand-in normally runs in Pyodide and talks to the page through the `js` module. Here a fake
`js` stands in for the browser, in a separate Python process so the real tkinter is untouched.
Run the real thing in a browser with web/index.html?selftest (the console prints "UI errors: 0").
"""
import os
import re
import subprocess
import sys
import zipfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_boot_lists_every_game_file():
    with open(os.path.join(ROOT, "web", "boot.js")) as fh:
        boot = fh.read()
    listed = set(re.findall(r'"((?:physics|ui)/[\w/]+\.py)"', boot))
    on_disk = {f"{d}/{f}" for d in ("physics", "ui") for f in os.listdir(os.path.join(ROOT, d))
               if f.endswith(".py")}
    assert listed == on_disk, f"update GAME_FILES in web/boot.js: missing {on_disk - listed}, extra {listed - on_disk}"
    for f in re.findall(r'"(py/[\w/]+\.py)"', boot):
        assert os.path.exists(os.path.join(ROOT, "web", f)), f


def test_pyodide_version_is_set_in_one_place():
    with open(os.path.join(ROOT, "web", "boot.js")) as fh:
        boot = fh.read()
    assert re.search(r'PYODIDE_VERSION = "[\d.]+"', boot)
    assert not re.search(r"pyodide/v[\d.]+", boot), "use PYODIDE_VERSION"
    with open(os.path.join(ROOT, "web", "index.html")) as fh:
        page = fh.read()
    assert "cdn.jsdelivr.net" not in page, "boot.js loads Pyodide; the page shouldn't"
    assert page.count('data-game-root="../"') == 1


def _build_bundle(out):
    sys.path.insert(0, ROOT)
    try:
        import build_web
    finally:
        sys.path.remove(ROOT)
    return build_web.build(str(out))


def test_release_bundle(tmp_path):
    zip_a, sha_a = _build_bundle(tmp_path / "a")
    zip_b, sha_b = _build_bundle(tmp_path / "b")
    assert sha_a == sha_b, "the bundle should be reproducible"
    with zipfile.ZipFile(zip_a) as z:
        names = set(z.namelist())
        page = z.read("trompetek/index.html").decode()
        version = z.read("trompetek/VERSION").decode().strip()
    assert all(n.startswith("trompetek/") for n in names)
    assert not any("__pycache__" in n or n.endswith(".pyc") for n in names)
    for f in ("index.html", "boot.js", "tk.js", "style.css", "loader-art.js", "favicon.svg", "LICENSE",
              "HOSTING.md", "THIRD_PARTY_NOTICES.md", "py/web_main.py", "py/tkinter/__init__.py",
              "py/physics/model.py", "py/ui/app.py"):
        assert f"trompetek/{f}" in names, f
    assert 'data-game-root="py/"' in page and 'data-game-root="../"' not in page
    with open(os.path.join(ROOT, "ui", "app.py")) as fh:
        assert f'VERSION = "{version}"' in fh.read()
    assert os.path.basename(zip_a) == f"TrompeTek-web-v{version}.zip"
    with open(zip_a + ".sha256") as fh:
        assert fh.read() == f"{sha_a}  TrompeTek-web-v{version}.zip\n"


FAKE_BROWSER = r'''
import json, sys, types
from html.parser import HTMLParser

timers, frames, handlers, problems = [], [], {}, []

class Style:
    def __setattr__(self, k, v): object.__setattr__(self, k, v)
    def __getattr__(self, k): return ""

class El:
    def __init__(self, tag="div"):
        self.tag, self.style, self.children, self.innerHTML = tag, Style(), [], ""
        self.className = ""
    def appendChild(self, c): self.children.append(c)
    def addEventListener(self, kind, fn): handlers.setdefault(kind, []).append(fn)
    def removeEventListener(self, kind, fn): handlers.get(kind, []).remove(fn)

class Check(HTMLParser):
    """Text widgets must produce spans with only data-t / data-l / style attributes."""
    def handle_starttag(self, tag, attrs):
        if tag != "span" or any(k not in ("data-t", "data-l", "style") for k, _ in attrs):
            problems.append(f"bad markup: <{tag} {attrs}>")

class TK:
    @staticmethod
    def measure(font, text): return 6.6 * len(text)
    @staticmethod
    def drawCanvas(cv, data, w, h, bg):
        for kind, xy, o in json.loads(data):
            if kind not in ("line", "rectangle", "oval", "polygon", "text") or len(xy) % 2:
                problems.append(f"bad canvas item {kind} {xy}")
    @staticmethod
    def seeLine(el, line): pass
    @staticmethod
    def quit(): handlers["quit"] = True

doc = types.SimpleNamespace(getElementById=lambda i: El(), createElement=El,
                            addEventListener=lambda k, f: handlers.setdefault(k, []).append(f),
                            removeEventListener=lambda k, f: handlers.get(k, []).remove(f), title="")
js = types.ModuleType("js")
js.document, js.TK = doc, TK
js.setTimeout = lambda fn, ms: timers.append(fn) or len(timers)
js.requestAnimationFrame = lambda fn: frames.append(fn)
ffi = types.ModuleType("pyodide.ffi")
ffi.create_proxy = ffi.create_once_callable = lambda f: f
sys.modules.update({"js": js, "pyodide": types.ModuleType("pyodide"), "pyodide.ffi": ffi})
sys.platform = "emscripten"

sys.path[:0] = [sys.argv[1], sys.argv[2]]      # the tkinter stand-in and web_main; physics and ui
import web_main
import ui.app as app_mod
app_mod.SAVE_DIR = sys.argv[3]

def run_frames():
    while frames:
        frames.pop(0)(0)
    for w in [app.board, app.menu, app.readouts, app.log, app.settings]:
        Check().feed(w.el.innerHTML)

class Key:
    def __init__(self, key, shift=False):
        self.key, self.shiftKey = key, shift
        self.metaKey = self.ctrlKey = self.altKey = False
    def preventDefault(self): pass

app = web_main.start(selftest=False)
run_frames()
for k in ["ArrowDown", "ArrowRight", "ArrowRight", "z", "y", "u", "Tab", "1", "h", "Escape", "f", "Escape",
          "a", "Escape", "i", "[", "]", "s", "l", "Tab", "Tab", "Tab", "Enter", "ArrowDown", "Enter",
          "Escape", "r"]:
    for fn in handlers["keydown"]:
        fn(Key(k, shift=(k == "ArrowRight")))
    run_frames()
for _ in range(5):              # a few animation frames
    timers.pop(0)()
    run_frames()

# then the whole UI self-test, its timers run back to back
timers.clear()
app = web_main.start(selftest=True)
n = 0
while timers and n < 10000:
    timers.pop(0)()
    n += 1
    run_frames()
print("PROBLEMS", len(problems), problems[:5])
print("ERRORS", len(app.errors))
print("QUIT", handlers.get("quit"))
'''


@pytest.mark.parametrize("layout", ["repository", "bundle"])
def test_web_shim_runs_the_ui_selftest(tmp_path, layout):
    if layout == "repository":
        web_py, game = os.path.join(ROOT, "web", "py"), ROOT
    else:
        zip_path, _ = _build_bundle(tmp_path / "dist")
        web_py = game = str(tmp_path / "dist" / "web" / "trompetek" / "py")
    script = tmp_path / "fake_browser.py"
    script.write_text(FAKE_BROWSER)
    r = subprocess.run([sys.executable, "-I", str(script), web_py, game, str(tmp_path / "saves")],
                       capture_output=True, text=True, timeout=300, cwd=tmp_path)
    out = r.stdout + r.stderr
    assert r.returncode == 0, out[-3000:]
    assert "UI errors: 0" in out, out[-3000:]
    assert "PROBLEMS 0" in out, out[-3000:]
    assert "ERRORS 0" in out, out[-3000:]
    assert "QUIT True" in out, out[-3000:]
