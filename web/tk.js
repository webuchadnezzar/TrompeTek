// Drawing helpers for web/py/tkinter (the tkinter stand-in). Python hands over a canvas's
// items as JSON each time they change; this draws them the way Tk would.
"use strict";

window.TK = (() => {
  const measureCtx = document.createElement("canvas").getContext("2d");

  function measure(font, text) {
    measureCtx.font = font;
    return measureCtx.measureText(text).width;
  }

  // Tk anchor -> canvas text alignment
  const ALIGN = { w: "left", nw: "left", sw: "left", e: "right", ne: "right", se: "right" };
  const BASE = { n: "top", nw: "top", ne: "top", s: "bottom", sw: "bottom", se: "bottom" };

  function arrowHead(ctx, x0, y0, x1, y1, shape) {
    // Tk arrowshape (d1, d2, d3): tip to neck along the line, tip to trailing corners, half width
    const [d1, d2, d3] = shape || [8, 10, 3];
    const len = Math.hypot(x1 - x0, y1 - y0) || 1;
    const ux = (x1 - x0) / len, uy = (y1 - y0) / len;   // towards the tip
    const px = -uy, py = ux;
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.lineTo(x1 - ux * d2 + px * d3, y1 - uy * d2 + py * d3);
    ctx.lineTo(x1 - ux * d1, y1 - uy * d1);
    ctx.lineTo(x1 - ux * d2 - px * d3, y1 - uy * d2 - py * d3);
    ctx.closePath();
    ctx.fill();
  }

  function drawCanvas(cv, json, w, h, bg) {
    const dpr = window.devicePixelRatio || 1;
    if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) {
      cv.width = Math.round(w * dpr);
      cv.height = Math.round(h * dpr);
      cv.style.width = w + "px";
      cv.style.height = h + "px";
    }
    const ctx = cv.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = bg || "#000";
    ctx.fillRect(0, 0, w, h);
    ctx.lineJoin = "round";
    ctx.lineCap = "butt";
    for (const [kind, xy, o] of JSON.parse(json)) {
      const lw = o.width === undefined ? 1 : Number(o.width);
      ctx.setLineDash(Array.isArray(o.dash) ? o.dash : []);
      if (kind === "line") {
        const col = o.fill === undefined ? "#000" : o.fill;
        if (!col || xy.length < 4) continue;
        ctx.strokeStyle = col;
        ctx.lineWidth = lw;
        ctx.beginPath();
        ctx.moveTo(xy[0], xy[1]);
        for (let i = 2; i < xy.length; i += 2) ctx.lineTo(xy[i], xy[i + 1]);
        ctx.stroke();
        if (o.arrow && o.arrow !== "none") {
          ctx.setLineDash([]);
          ctx.fillStyle = col;
          const n = xy.length;
          if (o.arrow === "last" || o.arrow === "both") arrowHead(ctx, xy[n - 4], xy[n - 3], xy[n - 2], xy[n - 1], o.arrowshape);
          if (o.arrow === "first" || o.arrow === "both") arrowHead(ctx, xy[2], xy[3], xy[0], xy[1], o.arrowshape);
        }
      } else if (kind === "rectangle" || kind === "oval" || kind === "polygon") {
        ctx.beginPath();
        if (kind === "rectangle") {
          const [x0, y0, x1, y1] = xy;
          ctx.rect(Math.min(x0, x1), Math.min(y0, y1), Math.abs(x1 - x0), Math.abs(y1 - y0));
        } else if (kind === "oval") {
          const [x0, y0, x1, y1] = xy;
          ctx.ellipse((x0 + x1) / 2, (y0 + y1) / 2, Math.abs(x1 - x0) / 2, Math.abs(y1 - y0) / 2, 0, 0, 2 * Math.PI);
        } else {
          if (xy.length < 4) continue;
          ctx.moveTo(xy[0], xy[1]);
          for (let i = 2; i < xy.length; i += 2) ctx.lineTo(xy[i], xy[i + 1]);
          ctx.closePath();
        }
        // Tk defaults: rectangles and ovals have a black outline and no fill; polygons a black fill
        const fill = o.fill === undefined ? (kind === "polygon" ? "#000" : "") : o.fill;
        const outline = o.outline === undefined ? (kind === "polygon" ? "" : "#000") : o.outline;
        if (fill) { ctx.fillStyle = fill; ctx.fill(); }
        if (outline && lw > 0) { ctx.strokeStyle = outline; ctx.lineWidth = lw; ctx.stroke(); }
      } else if (kind === "text") {
        const col = o.fill === undefined ? "#000" : o.fill;
        if (!col || o.text === undefined || o.text === "") continue;
        const anchor = o.anchor || "center";
        const lines = String(o.text).split("\n");
        const lh = (o.size || 13) * 1.2;
        ctx.save();
        ctx.translate(xy[0], xy[1]);
        if (o.angle) ctx.rotate(-Number(o.angle) * Math.PI / 180);
        ctx.font = o.font;
        ctx.fillStyle = col;
        ctx.textAlign = ALIGN[anchor] || "center";
        ctx.textBaseline = BASE[anchor] || "middle";
        const span = (lines.length - 1) * lh;
        let y = ctx.textBaseline === "top" ? 0 : ctx.textBaseline === "bottom" ? -span : -span / 2;
        for (const line of lines) { ctx.fillText(line, 0, y); y += lh; }
        ctx.restore();
      }
    }
  }

  function seeLine(el, line) {
    // scroll a Text so that `line` is visible (Tk's see())
    const mark = el.querySelector(`[data-l="${line}"]`);
    if (!mark) return;
    const top = mark.offsetTop, lh = parseFloat(getComputedStyle(el).lineHeight) || 16;
    if (top < el.scrollTop) el.scrollTop = top;
    else if (top + lh > el.scrollTop + el.clientHeight) el.scrollTop = top + lh - el.clientHeight;
  }

  function quit() {
    document.body.classList.add("quit");
  }

  return { measure, drawCanvas, seeLine, quit };
})();
