// The loading screen's little trompe: water falls down the downcomer carrying bubbles, and the
// chamber's air pocket fills as the game loads (window.TT_PROGRESS, 0–100, set by boot.js).
"use strict";

(() => {
  const cv = document.getElementById("trompe");
  if (!cv) return;
  const W = 300, H = 170, dpr = window.devicePixelRatio || 1;
  cv.width = W * dpr; cv.height = H * dpr;
  const ctx = cv.getContext("2d");
  const C = { bg: "#000", earth: "#062a0c", strata: "#156b24", grass: "#33ff33", water: "#2a7fff",
              light: "#7fb8ff", air: "#e8f4ff", pocket: "#18283a", pipe: "#a8a8a8", amber: "#ffb000" };
  const still = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const HEAD_Y = 34, TAIL_Y = 62, DX = 74, DW = 9, RX = 222, RW = 11;
  const CH = { x0: 54, x1: 246, y0: 128, y1: 160 };
  const bubbles = [];
  let fill = 0, last = performance.now(), t = 0;

  function frame(now) {
    const dt = Math.min(0.05, (now - last) / 1000);
    last = now; t += dt;
    const target = Math.max(0.08, Math.min(1, (window.TT_PROGRESS || 0) / 100));
    fill += (target - fill) * Math.min(1, dt * 3);

    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = C.bg; ctx.fillRect(0, 0, W, H);
    // ground and strata
    ctx.fillStyle = C.earth; ctx.fillRect(0, 40, W, H - 40);
    ctx.strokeStyle = C.strata; ctx.setLineDash([2, 7]); ctx.lineWidth = 1;
    for (let y = 58; y < H; y += 14) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke(); }
    ctx.setLineDash([]);
    // headrace (left, high) and tailrace (right, lower)
    ctx.fillStyle = C.bg; ctx.fillRect(0, HEAD_Y - 6, DX + 14, 46 - HEAD_Y); ctx.fillRect(RX - 8, TAIL_Y - 6, W - RX + 8, 14);
    ctx.fillStyle = C.water; ctx.fillRect(0, HEAD_Y, DX + 12, 40 - HEAD_Y + 6); ctx.fillRect(RX - 6, TAIL_Y, W - RX + 6, 8);
    ctx.strokeStyle = C.grass; ctx.beginPath();
    ctx.moveTo(0, HEAD_Y - 6); ctx.lineTo(DX + 14, HEAD_Y - 6); ctx.lineTo(RX - 8, TAIL_Y - 6); ctx.lineTo(W, TAIL_Y - 6); ctx.stroke();
    // chamber: air pocket on top of the water
    const pocket = (CH.y1 - CH.y0 - 4) * fill;
    ctx.fillStyle = C.water; ctx.fillRect(CH.x0, CH.y0, CH.x1 - CH.x0, CH.y1 - CH.y0);
    ctx.fillStyle = C.pocket; ctx.fillRect(CH.x0, CH.y0, CH.x1 - CH.x0, pocket);
    ctx.strokeStyle = C.pipe; ctx.lineWidth = 2; ctx.strokeRect(CH.x0, CH.y0, CH.x1 - CH.x0, CH.y1 - CH.y0);
    // downcomer and riser
    ctx.fillStyle = C.water;
    ctx.fillRect(DX - DW / 2, HEAD_Y, DW, CH.y0 - HEAD_Y);
    ctx.fillRect(RX - RW / 2, TAIL_Y, RW, CH.y0 - TAIL_Y);
    ctx.strokeStyle = C.pipe; ctx.lineWidth = 1.5;
    for (const [x, w, y0] of [[DX, DW, HEAD_Y], [RX, RW, TAIL_Y]]) {
      ctx.beginPath(); ctx.moveTo(x - w / 2 - 1, y0); ctx.lineTo(x - w / 2 - 1, CH.y0);
      ctx.moveTo(x + w / 2 + 1, y0); ctx.lineTo(x + w / 2 + 1, CH.y0); ctx.stroke();
    }
    // flow: dashes down the downcomer, up the riser
    ctx.strokeStyle = C.light; ctx.lineWidth = 1; ctx.setLineDash([3, 7]);
    ctx.lineDashOffset = still ? 0 : -t * 40;
    ctx.beginPath(); ctx.moveTo(DX, HEAD_Y + 2); ctx.lineTo(DX, CH.y0); ctx.stroke();
    ctx.lineDashOffset = still ? 0 : t * 25;
    ctx.beginPath(); ctx.moveTo(RX, CH.y0); ctx.lineTo(RX, TAIL_Y + 2); ctx.stroke();
    ctx.setLineDash([]);
    // air line from the pocket to the surface, with a gauge
    ctx.strokeStyle = C.air; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(150, CH.y0); ctx.lineTo(150, 20); ctx.lineTo(186, 20); ctx.stroke();
    ctx.strokeStyle = C.amber; ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.arc(150, 20, 9, 0, 2 * Math.PI); ctx.stroke();
    const a = Math.PI * (1.25 - 1.5 * fill);
    ctx.beginPath(); ctx.moveTo(150, 20); ctx.lineTo(150 + 7 * Math.cos(a), 20 - 7 * Math.sin(a)); ctx.stroke();

    // bubbles: swallowed at the intake, carried down, then rise into the pocket
    if (!still && Math.random() < dt * 14) bubbles.push({ x: DX + (Math.random() - 0.5) * 4, y: HEAD_Y + 4, r: 1.6 + Math.random() * 0.8, s: 0 });
    ctx.fillStyle = C.air;
    for (let i = bubbles.length - 1; i >= 0; i--) {
      const b = bubbles[i];
      if (b.s === 0) {                       // carried down by the water
        b.y += dt * 38; b.r = Math.max(0.9, b.r - dt * 0.25);
        if (b.y >= CH.y0 + 14) { b.s = 1; b.vx = 18 + Math.random() * 40; }
      } else {                               // in the chamber: drift across and rise
        b.x += dt * b.vx; b.y -= dt * 10;
        if (b.y <= CH.y0 + pocket || b.x > CH.x1 - 30) { bubbles.splice(i, 1); continue; }
      }
      ctx.beginPath(); ctx.arc(b.x, b.y, b.r, 0, 2 * Math.PI); ctx.fill();
    }
    if (!document.body.classList.contains("ready")) requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
})();
