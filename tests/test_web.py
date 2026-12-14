"""The browser version (web/): file list, and the tkinter stand-in driven through the UI self-test.

The stand-in normally runs in Pyodide and talks to the page through the `js` module. Here a fake
`js` stands in for the browser, in a separate Python process so the real tkinter is untouched.
Run the real thing in a browser with web/index.html?selftest (the console prints "UI errors: 0").
"""
import os
import re
import subprocess
import sys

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


def test_pyodide_version_is_the_same_everywhere():
    with open(os.path.join(ROOT, "web", "boot.js")) as fh:
        boot = re.findall(r"pyodide/(v[\d.]+)/", fh.read())
    with open(os.path.join(ROOT, "web", "index.html")) as fh:
        page = re.findall(r"pyodide/(v[\d.]+)/", fh.read())
    assert len(set(boot + page)) == 1, (boot, page)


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

sys.path[:0] = [sys.argv[1] + "/web/py", sys.argv[1]]
import web_main
import ui.app as app_mod
app_mod.SAVE_DIR = sys.argv[2]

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


def test_web_shim_runs_the_ui_selftest(tmp_path):
    script = tmp_path / "fake_browser.py"
    script.write_text(FAKE_BROWSER)
    r = subprocess.run([sys.executable, "-I", str(script), ROOT, str(tmp_path / "saves")],
                       capture_output=True, text=True, timeout=300, cwd=tmp_path)
    out = r.stdout + r.stderr
    assert r.returncode == 0, out[-3000:]
    assert "UI errors: 0" in out, out[-3000:]
    assert "PROBLEMS 0" in out, out[-3000:]
    assert "ERRORS 0" in out, out[-3000:]
    assert "QUIT True" in out, out[-3000:]
