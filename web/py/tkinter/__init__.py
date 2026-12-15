"""A small stand-in for the parts of tkinter that TrompeTek uses, drawing into a web page.

The browser version runs the real game code (physics/ and ui/) in Pyodide, which has no Tk.
This package takes tkinter's place: Frame and Text become HTML elements, a Canvas keeps
its items like Tk does and hands them to web/tk.js to draw, and after() becomes a browser
timer. Only what ui/ calls is implemented; anything else raises AttributeError, so a gap
shows up in the self-test instead of drawing something wrong.
"""
import html
import json
import sys
import traceback

import js
from pyodide.ffi import create_once_callable, create_proxy

FONT_STACK = 'Menlo, Monaco, Consolas, "DejaVu Sans Mono", "Liberation Mono", monospace'
LINE_HEIGHT = 1.25          # Text line height, × font size (Tk's linespace for Menlo is about this)
DEFAULT_SIZE = 13

KEYSYMS = {"ArrowUp": "Up", "ArrowDown": "Down", "ArrowLeft": "Left", "ArrowRight": "Right",
           "Enter": "Return", "Escape": "Escape", "Tab": "Tab", " ": "space", "Backspace": "BackSpace"}
KEYCHARS = {"Return": "\r", "Escape": "\x1b", "Tab": "\t", "space": " ", "BackSpace": "\b"}

TclError = RuntimeError


def font_parts(spec):
    """(size px, bold) of a Tk font spec: ("Menlo", 11, "bold"), "Menlo 11 bold" or a Font."""
    from .font import Font
    if isinstance(spec, Font):
        return spec.size, spec.weight == "bold"
    if not spec:
        return DEFAULT_SIZE, False
    parts = spec.split() if isinstance(spec, str) else list(spec)
    size = abs(int(parts[1])) if len(parts) > 1 else DEFAULT_SIZE
    return size, "bold" in parts[2:]


def css_font(spec):
    size, bold = font_parts(spec)
    return f"{'bold ' if bold else ''}{size}px {FONT_STACK}"


def _pad(v):
    """Tk padding: n or (a, b) -> (a, b)."""
    if isinstance(v, (tuple, list)):
        return (v[0], v[1]) if len(v) > 1 else (v[0], v[0])
    return (v, v)


class Event:
    def __init__(self, **kw):
        self.__dict__.update(kw)


# ---- drawing is batched: widgets mark themselves dirty and render once per animation frame ----
_dirty = []
_flush_pending = False


def _mark(w):
    global _flush_pending
    if w not in _dirty:
        _dirty.append(w)
    if not _flush_pending:
        _flush_pending = True
        js.requestAnimationFrame(create_once_callable(lambda _t: _flush()))


def _flush():
    global _flush_pending
    _flush_pending = False
    while _dirty:
        w = _dirty.pop(0)
        try:
            w._render()
        except Exception:
            traceback.print_exc()


class Tk:
    def __init__(self):
        self.el = js.document.getElementById("tk-root")
        self.el.innerHTML = ""
        self.root = self
        self._dead = False
        self._keys = []
        self.report_callback_exception = self._report
        self._key_proxy = create_proxy(self._on_keydown)
        js.document.addEventListener("keydown", self._key_proxy)

    # callbacks from the browser run through here, like Tk's own error handling
    def _call(self, fn, *args):
        if self._dead:
            return None
        try:
            return fn(*args)
        except Exception:
            self.report_callback_exception(*sys.exc_info())
            return None

    @staticmethod
    def _report(exc, val, tb):
        traceback.print_exception(exc, val, tb)

    def _on_keydown(self, e):
        if e.metaKey or e.ctrlKey or e.altKey:
            return                      # leave browser shortcuts (reload, copy, zoom) alone
        k = e.key
        if k in KEYSYMS:
            ks = KEYSYMS[k]
            ch = KEYCHARS.get(ks, "")
        elif len(k) == 1:
            ks = ch = k
        else:
            return                      # Shift, F-keys, ...
        e.preventDefault()              # no page scrolling or focus moves on game keys
        ev = Event(keysym=ks, char=ch, state=0x1 if e.shiftKey else 0, widget=self)
        for fn in self._keys:
            self._call(fn, ev)

    def bind_all(self, sequence, fn):
        if sequence != "<Key>":
            raise NotImplementedError(sequence)
        self._keys.append(fn)

    def after(self, ms, fn, *args):
        return js.setTimeout(create_once_callable(lambda: self._call(fn, *args)), int(ms))

    def title(self, text):
        js.document.title = text

    def configure(self, **kw):
        if "bg" in kw:
            self.el.style.background = kw["bg"]

    config = configure

    def resizable(self, *_):
        pass

    def update(self):
        _flush()

    update_idletasks = update

    def mainloop(self):
        pass                            # the browser's event loop is already running

    def destroy(self):
        self._dead = True
        js.document.removeEventListener("keydown", self._key_proxy)
        js.TK.quit()

    # layout helpers shared with Frame
    def _container(self):
        return self.el


class Widget:
    def __init__(self, master, **kw):
        self.master = master
        self.root = master.root
        self.el = self._create()
        self.outer = getattr(self, "outer", self.el)
        self.outer.style.display = "none"           # like Tk: not shown until packed/gridded/placed
        master._container().appendChild(self.outer)
        self.configure(**kw)

    def _container(self):
        return self.el

    def _show(self, parent=None):
        if parent is not None:
            parent.appendChild(self.outer)
        self.outer.style.display = self._display

    _display = "block"

    def pack(self, side="top", fill=None, expand=False, padx=0, pady=0, **_):
        m, s = self.master._container(), self.outer.style
        m.style.display = "flex"
        horizontal = side in ("left", "right")
        m.style.flexDirection = "row" if horizontal else "column"
        s.order = "2" if side in ("bottom", "right") else "1"
        cross = "y" if horizontal else "x"
        s.alignSelf = "stretch" if fill in (cross, "both") else ("flex-start" if horizontal else "center")
        if expand:
            s.flex = "1 1 0"
            s.minHeight = s.minWidth = "0"
        (l, r), (t, b) = _pad(padx), _pad(pady)
        s.margin = f"{t}px {r}px {b}px {l}px"
        self._show()

    def grid(self, row=0, column=0, sticky="", padx=0, pady=0, **_):
        m, s = self.master._container(), self.outer.style
        m.style.display = "flex"
        m.style.flexDirection = "row"
        m.style.alignItems = "flex-start"
        s.order = str(column)
        s.alignSelf = "stretch" if ("n" in sticky and "s" in sticky) else "flex-start"
        (l, r), (t, b) = _pad(padx), _pad(pady)
        s.margin = f"{t}px {r}px {b}px {l}px"
        self._show()

    def place(self, in_=None, x=0, y=0, relwidth=None, relheight=None, **_):
        host = (in_ or self.master).outer if in_ is not None else self.master._container()
        host.style.position = "relative"
        s = self.outer.style
        s.position = "absolute"
        s.left, s.top = f"{x}px", f"{y}px"
        s.width = f"{relwidth * 100}%" if relwidth else ""
        s.height = f"{relheight * 100}%" if relheight else ""
        s.boxSizing = "border-box"
        s.zIndex = "10"
        self._show(host)

    def place_forget(self):
        self.outer.style.display = "none"

    pack_forget = grid_forget = place_forget

    def lift(self):
        self.outer.style.zIndex = "20"

    def configure(self, **kw):
        s = self.outer.style
        for k, v in kw.items():
            if k == "bg":
                self.el.style.background = v
            elif k == "highlightthickness":
                self._hl = v
            elif k == "highlightbackground":
                self._hlcol = v
            else:
                self._option(k, v)
        hl = getattr(self, "_hl", 0)
        s.border = f"{hl}px solid {getattr(self, '_hlcol', '#888')}" if hl else "none"

    config = configure

    def _option(self, k, v):
        pass


class Frame(Widget):
    _display = "flex"

    def _create(self):
        el = js.document.createElement("div")
        el.className = "tk-frame"
        el.style.display = "flex"
        el.style.flexDirection = "column"
        return el


class Canvas(Widget):
    """Keeps its items in drawing order, like Tk's canvas; web/tk.js draws them each frame they change."""

    def _create(self):
        self.outer = js.document.createElement("div")
        self.outer.className = "tk-canvas"
        self.cv = js.document.createElement("canvas")
        self.outer.appendChild(self.cv)
        self.width, self.height, self.bg = 100, 100, "#000"
        self._items = {}
        self._next = 1
        return self.outer

    def _option(self, k, v):
        if k in ("width", "height"):
            setattr(self, k, int(v))
            _mark(self)

    def configure(self, **kw):
        if "bg" in kw:
            self.bg = kw.pop("bg")
        super().configure(**kw)
        _mark(self)

    config = configure

    # ---- items ----
    def _create_item(self, kind, args, opts):
        coords = []
        for a in args:
            if isinstance(a, (list, tuple)):
                coords.extend(float(v) for v in a)
            else:
                coords.append(float(a))
        tags = opts.pop("tags", ())
        if isinstance(tags, str):
            tags = (tags,)
        i = self._next
        self._next += 1
        self._items[i] = [kind, coords, opts, tuple(tags)]
        _mark(self)
        return i

    def create_line(self, *a, **kw):
        return self._create_item("line", a, kw)

    def create_rectangle(self, *a, **kw):
        return self._create_item("rectangle", a, kw)

    def create_oval(self, *a, **kw):
        return self._create_item("oval", a, kw)

    def create_polygon(self, *a, **kw):
        return self._create_item("polygon", a, kw)

    def create_text(self, *a, **kw):
        return self._create_item("text", a, kw)

    def _ids(self, tag_or_id):
        if tag_or_id == "all":
            return list(self._items)
        if isinstance(tag_or_id, int):
            return [tag_or_id] if tag_or_id in self._items else []
        return [i for i, it in self._items.items() if tag_or_id in it[3]]

    def delete(self, *tags):
        for t in tags:
            for i in self._ids(t):
                del self._items[i]
        _mark(self)

    def tag_raise(self, tag, above=None):
        for i in self._ids(tag):
            self._items[i] = self._items.pop(i)
        _mark(self)

    def find_all(self):
        return tuple(self._items)

    def find_withtag(self, tag):
        return tuple(self._ids(tag))

    def type(self, i):
        return self._items[i][0]

    def coords(self, i, *new):
        if new:
            self._items[i][1] = [float(v) for v in (new[0] if len(new) == 1 else new)]
            _mark(self)
        return list(self._items[i][1])

    def itemcget(self, i, option):
        v = self._items[i][2].get(option, "")
        if option == "dash":
            return " ".join(str(x) for x in v) if v else ""
        if option == "font":
            size, bold = font_parts(v)
            return f"Menlo {size}{' bold' if bold else ''}"
        return "" if v is None else str(v)

    def itemconfigure(self, i, **kw):
        for j in self._ids(i):
            self._items[j][2].update(kw)
        _mark(self)

    itemconfig = itemconfigure

    def _render(self):
        items = []
        for kind, coords, o, _tags in self._items.values():
            if o.get("state") == "hidden":
                continue
            d = {k: o[k] for k in ("fill", "outline", "width", "dash", "arrow", "arrowshape", "anchor",
                                   "text", "angle") if k in o}
            if "font" in o or kind == "text":
                d["font"] = css_font(o.get("font"))
                d["size"] = font_parts(o.get("font"))[0]
            items.append([kind, coords, d])
        js.TK.drawCanvas(self.cv, json.dumps(items), self.width, self.height, self.bg)


class Text(Widget):
    """Text with tags: rendered as spans, each carrying its tags' colours and fonts."""

    def _create(self):
        el = js.document.createElement("div")
        el.className = "tk-text"
        self._chunks = []           # [(text, tags)]
        self._tags = {}             # tag -> options, in creation order (= Tk's tag priority)
        self._binds = {}            # tag -> callback
        self._see = None
        self._height = None
        self._font = None
        self._padx = self._pady = 1
        self._width = None
        self._click_proxy = create_proxy(self._on_click)
        el.addEventListener("click", self._click_proxy)
        return el

    def _option(self, k, v):
        s = self.el.style
        if k == "fg":
            s.color = v
        elif k == "font":
            self._font = v
            s.font = css_font(v)
        elif k == "width":
            self._width = v
        elif k == "height":
            self._height = v
        elif k == "padx":
            self._padx = v
        elif k == "pady":
            self._pady = v
        elif k == "wrap":
            s.whiteSpace = "pre-wrap" if v in ("word", "char") else "pre"
        # state, relief, cursor and takefocus have nothing to do here
        self._size()

    def _size(self):
        s = self.el.style
        size = font_parts(self._font)[0]
        s.lineHeight = f"{size * LINE_HEIGHT:.2f}px"
        s.padding = f"{self._pady}px {self._padx}px"
        if self._width:
            s.width = f"{self._width + 1}ch"     # one spare: Tk rounds glyphs to whole pixels, the browser doesn't
        if self._height:
            s.height = f"{self._height * size * LINE_HEIGHT:.2f}px"

    def cget(self, k):
        if k not in ("width", "height"):
            raise NotImplementedError(f"Text.cget({k!r})")
        return getattr(self, "_" + k)

    def insert(self, index, text, tags=()):
        if index != "end":
            raise NotImplementedError(f"Text.insert at {index!r}")
        if isinstance(tags, str):
            tags = (tags,)
        self._chunks.append((text, tuple(tags)))
        _mark(self)

    def delete(self, start, end=None):
        if start != "1.0":
            raise NotImplementedError(f"Text.delete from {start!r}")
        self._chunks = []
        self._see = None
        _mark(self)

    def get(self, start="1.0", end="end"):
        return "".join(t for t, _ in self._chunks) + "\n"

    def index(self, idx):
        if idx not in ("end-1c", "end", "insert"):
            raise NotImplementedError(f"Text.index({idx!r})")
        text = "".join(t for t, _ in self._chunks)
        line = text.count("\n") + 1
        return f"{line}.{len(text) - text.rfind(chr(10)) - 1}"

    def see(self, idx):
        self._see = int(str(idx).split(".")[0])
        _mark(self)

    def tag_configure(self, tag, **kw):
        self._tags.setdefault(tag, {}).update(kw)
        _mark(self)

    tag_config = tag_configure

    def tag_names(self, index=None):
        return tuple(dict.fromkeys([*self._tags, *self._binds]))

    def tag_delete(self, *tags):
        for t in tags:
            self._tags.pop(t, None)
            self._binds.pop(t, None)

    def tag_bind(self, tag, sequence, fn):
        if sequence != "<Button-1>":
            raise NotImplementedError(sequence)
        self._binds[tag] = fn
        self._tags.setdefault(tag, {})

    def tag_raise(self, tag, above=None):
        if tag in self._tags:
            self._tags[tag] = self._tags.pop(tag)

    def _on_click(self, e):
        t = e.target
        span = t.closest("[data-t]") if hasattr(t, "closest") else None
        if span is None:
            return
        for tag in span.dataset.t.split(" "):
            fn = self._binds.get(tag)
            if fn:
                self.root._call(fn, Event(widget=self, x=e.offsetX, y=e.offsetY))

    def _style(self, tags):
        fg = bg = font = None
        clickable = False
        for name, o in self._tags.items():          # later-created tags win, as in Tk
            if name in tags:
                fg = o.get("foreground", fg)
                bg = o.get("background", bg)
                font = o.get("font", font)
        for t in tags:
            if t in self._binds:
                clickable = True
        css = []
        if fg:
            css.append(f"color:{fg}")
        if bg:
            css.append(f"background:{bg}")
        if font:
            css.append(f"font:{css_font(font)}")
            size = font_parts(font)[0]
            if size > font_parts(self._font)[0]:
                css.append(f"line-height:{size * LINE_HEIGHT:.2f}px")
        if clickable:
            css.append("cursor:pointer")
        return ";".join(css)

    def _render(self):
        out, line = [], 1
        out.append('<span data-l="1"></span>')
        for text, tags in self._chunks:
            parts = text.split("\n")
            attrs = f' data-t="{html.escape(" ".join(tags))}"' if tags else ""
            style = self._style(tags) if tags else ""
            if style:
                attrs += f' style="{html.escape(style, quote=True)}"'
            for k, part in enumerate(parts):
                if k:
                    line += 1
                    out.append(f'\n<span data-l="{line}"></span>')
                if part:
                    out.append(f"<span{attrs}>{html.escape(part)}</span>")
        self.el.innerHTML = "".join(out)
        if self._see is not None:
            js.TK.seeLine(self.el, self._see)
            self._see = None

