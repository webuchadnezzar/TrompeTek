"""tkinter.font stand-in: fonts measure their text with the browser's own text metrics."""
from . import FONT_STACK, DEFAULT_SIZE

import js


class Font:
    def __init__(self, root=None, font=None, name=None, family="Menlo", size=DEFAULT_SIZE,
                 weight="normal", **_):
        self.family, self.size, self.weight = family, abs(int(size)), weight
        self.css = f"{'bold ' if weight == 'bold' else ''}{self.size}px {FONT_STACK}"
        self._widths = {}

    def measure(self, text, displayof=None):
        w = self._widths.get(text)
        if w is None:
            w = self._widths[text] = float(js.TK.measure(self.css, text))
        return w

    def cget(self, option):
        return {"family": self.family, "size": self.size, "weight": self.weight}[option]

    def metrics(self, option=None):
        m = {"ascent": round(self.size * 0.95), "descent": round(self.size * 0.3),
             "linespace": round(self.size * 1.25), "fixed": 1}
        return m[option] if option else m


def nametofont(name, root=None):
    return Font()
