"""Dev tool: dump a Tk canvas to SVG (for checking visuals without screen capture)."""
from xml.sax.saxutils import escape


def _col(c):
    return c if c else "none"


def _font(cv, spec):
    """(size, weight) of a canvas text font: a "Menlo 11 bold" spec or a named tkfont.Font."""
    import tkinter.font as tkfont
    try:
        f = tkfont.nametofont(str(spec), root=cv)
        return abs(int(f.cget("size"))), f.cget("weight")
    except Exception:
        parts = cv.tk.splitlist(spec) if spec else []
        size = abs(int(parts[1])) if len(parts) > 1 else 11
        return size, "bold" if "bold" in parts[2:] else "normal"


def canvas_to_svg(cv, w, h, bg="#000"):
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
           f'<rect width="{w}" height="{h}" fill="{bg}"/>']
    for it in cv.find_all():
        t = cv.type(it)
        xy = cv.coords(it)
        opt = lambda k: cv.itemcget(it, k)
        if t == "line":
            pts = " ".join(f"{xy[i]:.1f},{xy[i + 1]:.1f}" for i in range(0, len(xy), 2))
            dash = ' stroke-dasharray="3,6"' if opt("dash") else ""
            out.append(f'<polyline points="{pts}" fill="none" stroke="{_col(opt("fill"))}" '
                       f'stroke-width="{opt("width")}"{dash}/>')
        elif t in ("rectangle", "oval"):
            x0, y0, x1, y1 = xy
            fill, stroke = _col(opt("fill")), _col(opt("outline"))
            if t == "rectangle":
                out.append(f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" fill="{fill}" '
                           f'stroke="{stroke}" stroke-width="{opt("width")}"/>')
            else:
                out.append(f'<ellipse cx="{(x0 + x1) / 2}" cy="{(y0 + y1) / 2}" rx="{(x1 - x0) / 2}" '
                           f'ry="{(y1 - y0) / 2}" fill="{fill}" stroke="{stroke}"/>')
        elif t == "polygon":
            pts = " ".join(f"{xy[i]:.1f},{xy[i + 1]:.1f}" for i in range(0, len(xy), 2))
            out.append(f'<polygon points="{pts}" fill="{_col(opt("fill"))}" stroke="{_col(opt("outline"))}"/>')
        elif t == "text":
            x, y = xy
            anchor = opt("anchor")
            ta = "start" if "w" in anchor else "end" if "e" in anchor else "middle"
            dy = "0.9em" if anchor.startswith("n") else "0" if anchor.startswith("s") else "0.35em"
            size, weight = _font(cv, opt("font"))
            rot = f' transform="rotate({-float(opt("angle"))} {x} {y})"' if float(opt("angle") or 0) else ""
            out.append(f'<text x="{x}" y="{y}" dy="{dy}" fill="{opt("fill")}" font-family="Menlo" '
                       f'font-size="{size}" font-weight="{weight}" text-anchor="{ta}"{rot}>{escape(opt("text"))}</text>')
    out.append("</svg>")
    return "\n".join(out)
