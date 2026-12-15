// Loads Python (Pyodide) and TrompeTek's own Python files, then starts the game.
// The loading screen shows real download progress; everything lives in this page only.
"use strict";

// Settings come from boot.js's own <script> tag in index.html, so hosts never need to edit this file:
//   data-game-root  folder holding physics/ and ui/ ("../" in the repository, "py/" in the release bundle)
//   data-pyodide    folder Pyodide is loaded from (default: the jsDelivr CDN; see HOSTING.md to self-host)
const CONFIG = (document.currentScript && document.currentScript.dataset) || {};
const PYODIDE_VERSION = "314.0.8";
const PYODIDE_URL = new URL(CONFIG.pyodide || `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`,
                            document.baseURI).href;
// What Pyodide downloads that is worth a progress bar: the Python runtime and its standard library.
const RUNTIME_BYTES = 9597892 + 2545550;

// TrompeTek's files, relative to data-game-root.
// tests/test_web.py checks this list against physics/ and ui/.
const GAME_FILES = [
  "physics/__init__.py", "physics/__main__.py", "physics/airline.py", "physics/assumptions.py",
  "physics/failures.py", "physics/generator.py", "physics/library.py", "physics/model.py",
  "physics/properties.py", "physics/solver.py", "physics/units.py",
  "ui/__init__.py", "ui/app.py", "ui/controls.py", "ui/scene.py", "ui/selftest.py",
  "ui/svgdump.py", "ui/theme.py",
];
// The tkinter stand-in and the start-up module, relative to web/.
const WEB_FILES = ["py/tkinter/__init__.py", "py/tkinter/font.py", "py/web_main.py"];

const GAME_ROOT = new URL(CONFIG.gameRoot || "../", document.baseURI);
const WEB_ROOT = new URL("./", document.baseURI);
const HOME = "/home/pyodide/trompetek";

const $ = (id) => document.getElementById(id);
const t0 = performance.now();
const STALL_S = 30;          // no progress at all for this long: say so instead of waiting forever
let shown = 0, lastActivity = performance.now(), finished = false;

function progress(pct, label) {
  lastActivity = performance.now();
  shown = Math.max(shown, Math.min(100, pct));
  window.TT_PROGRESS = shown;
  $("bar-fill").style.width = shown.toFixed(1) + "%";
  $("bar-pct").textContent = Math.floor(shown) + "%";
  if (label) $("status").textContent = label;
}
const ticker = setInterval(() => {
  $("elapsed").textContent = ((performance.now() - t0) / 1000).toFixed(0) + " s";
  if (!finished && performance.now() - lastActivity > STALL_S * 1000) {
    fail(new Error(`No progress for ${STALL_S} s. The download from ${new URL(PYODIDE_URL).host} may be blocked ` +
                   "(by a network filter or an extension) or very slow."));
  }
}, 250);
window.addEventListener("unhandledrejection", (e) => { if (!finished) fail(e.reason); });

// Count the bytes of the runtime as they arrive (fetch is wrapped only while Pyodide loads).
function countDownloads(onBytes) {
  const realFetch = window.fetch;
  window.fetch = async (input, init) => {
    const res = await realFetch(input, init);
    const url = String((input && input.url) || input);
    if (!res.ok || !res.body || !/\.(wasm|zip)(\?|$)/.test(url)) return res;
    const reader = res.body.getReader();
    const body = new ReadableStream({
      async pull(ctrl) {
        const { done, value } = await reader.read();
        if (done) { ctrl.close(); return; }
        onBytes(value.byteLength);
        ctrl.enqueue(value);
      },
      cancel(reason) { reader.cancel(reason); },
    });
    return new Response(body, { status: res.status, statusText: res.statusText, headers: res.headers });
  };
  return () => { window.fetch = realFetch; };
}

async function fetchText(url) {
  const res = await fetch(url, { cache: "no-cache" });
  if (!res.ok) throw new Error(`${url}: HTTP ${res.status}`);
  return res.text();
}

function loadScript(src) {
  return new Promise((resolve, reject) => {
    const el = document.createElement("script");
    el.src = src;
    el.onload = resolve;
    el.onerror = () => reject(new Error(`Failed to fetch ${src}`));
    document.head.appendChild(el);
  });
}

function fail(err) {
  if (finished) return;
  finished = true;
  clearInterval(ticker);
  console.error(err);
  document.body.classList.add("failed");
  $("status").textContent = "TrompeTek couldn't start.";
  let msg = String((err && err.message) || err);
  if (/failed to fetch|networkerror|load failed/i.test(msg)) {
    msg = `A download failed (${msg}). Check your connection; some networks and extensions block ${new URL(PYODIDE_URL).host}, ` +
          "where the browser's Python comes from.";
  }
  $("error").textContent = msg.slice(0, 2000);
}

function fitToWindow() {
  // the game is a fixed-size retro screen: shrink it to fit narrow windows, never enlarge
  const app = $("tk-root");
  app.style.zoom = "1";
  const w = app.scrollWidth + 16, h = app.scrollHeight + 16;
  const z = Math.min(1, window.innerWidth / w, Math.max(0.5, window.innerHeight / h));
  app.style.zoom = String(z);
}

async function main() {
  if (typeof WebAssembly !== "object") throw new Error("This browser has no WebAssembly support.");
  progress(1, "Downloading Python for the browser (about 12 MB, cached after the first visit)…");

  let bytes = 0;
  const restore = countDownloads((n) => {
    bytes += n;
    lastActivity = performance.now();
    $("bytes").textContent = (bytes / 1e6).toFixed(1) + " MB";
    progress(2 + 76 * Math.min(1, bytes / RUNTIME_BYTES));
  });
  let pyodide;
  try {
    await loadScript(PYODIDE_URL + "pyodide.js");
    pyodide = await loadPyodide({ indexURL: PYODIDE_URL, stdout: (s) => console.log(s), stderr: (s) => console.warn(s) });
  } finally {
    restore();
  }

  progress(80, "Loading TrompeTek's physics and drawing code…");
  const all = [
    ...GAME_FILES.map((f) => [new URL(f, GAME_ROOT), `${HOME}/${f}`]),
    ...WEB_FILES.map((f) => [new URL(f, WEB_ROOT), `${HOME}/${f.replace(/^py\//, "")}`]),
  ];
  let done = 0;
  await Promise.all(all.map(async ([url, path]) => {
    const text = await fetchText(url);
    pyodide.FS.mkdirTree(path.slice(0, path.lastIndexOf("/")));
    pyodide.FS.writeFile(path, text);
    done += 1;
    progress(80 + 12 * done / all.length);
  }));

  progress(93, "Starting the model (first solve)…");
  await new Promise((r) => setTimeout(r, 30));   // let the label paint before Python takes over
  const selftest = new URLSearchParams(location.search).has("selftest");
  pyodide.runPython(`
import os, sys
sys.path.insert(0, ${JSON.stringify(HOME)})
os.chdir(${JSON.stringify(HOME)})
import web_main
web_main.start(selftest=${selftest ? "True" : "False"})
`);
  progress(100, "Ready.");
  finished = true;
  clearInterval(ticker);
  window.trompetek = { pyodide };          // handy for the browser console
  await new Promise((r) => requestAnimationFrame(r));
  document.body.classList.add("ready");
  setTimeout(() => { $("loader").style.display = "none"; }, 700);   // after its fade-out
  fitToWindow();
  window.addEventListener("resize", fitToWindow);
  window.focus();                          // so the keys work straight away, also inside an <iframe>
}

main().catch(fail);
