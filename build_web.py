#!/usr/bin/env python3
"""Build the browser version's release bundle: dist/TrompeTek-web-vX.Y.Z.zip (+ .sha256).

The zip holds one folder, trompetek/, that any static web host can serve as is:

    trompetek/index.html, boot.js, tk.js, ...    the page (from web/)
    trompetek/py/physics, py/ui                  the game's Python (from physics/, ui/)
    trompetek/py/tkinter, py/web_main.py         the tkinter stand-in (from web/py/)
    trompetek/VERSION, HOSTING.md, LICENSE, THIRD_PARTY_NOTICES.md

How to host it: HOSTING.md. The zip is reproducible: the same sources give the same bytes and
checksum (sorted entries, fixed timestamps).

    python3 build_web.py                  # the release bundle (Pyodide from the jsDelivr CDN)
    python3 build_web.py --with-pyodide   # also download Pyodide into trompetek/pyodide/ (~12 MB)
                                          #   for hosts that don't want a third-party CDN
"""
import argparse
import hashlib
import os
import re
import shutil
import sys
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
TOP = "trompetek"
# The files Pyodide's core loads (checked in a browser: nothing else is requested).
PYODIDE_FILES = ["pyodide.js", "pyodide.asm.mjs", "pyodide.asm.wasm", "pyodide-lock.json",
                 "python_stdlib.zip"]
ZIP_TIME = (2026, 1, 1, 0, 0, 0)


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as fh:
        return fh.read()


def version():
    return re.search(r'^VERSION = "(.+)"', read("ui/app.py"), re.M).group(1)


def pyodide_version():
    return re.search(r'PYODIDE_VERSION = "(.+)"', read("web/boot.js")).group(1)


def bundle_files():
    """{path inside the bundle: bytes}, without Pyodide."""
    files = {}
    web = os.path.join(ROOT, "web")
    for dirpath, dirnames, filenames in os.walk(web):
        dirnames[:] = sorted(d for d in dirnames if d != "__pycache__")
        for f in filenames:
            if f.startswith(".") or f.endswith(".pyc"):
                continue
            full = os.path.join(dirpath, f)
            with open(full, "rb") as fh:
                files[os.path.relpath(full, web).replace(os.sep, "/")] = fh.read()
    for pkg in ("physics", "ui"):
        for f in sorted(os.listdir(os.path.join(ROOT, pkg))):
            if f.endswith(".py"):
                with open(os.path.join(ROOT, pkg, f), "rb") as fh:
                    files[f"py/{pkg}/{f}"] = fh.read()
    for f in ("LICENSE", "THIRD_PARTY_NOTICES.md", "HOSTING.md"):
        with open(os.path.join(ROOT, f), "rb") as fh:
            files[f] = fh.read()
    files["VERSION"] = (version() + "\n").encode()

    # the page: the game's Python sits in py/ here, not in the folder above
    page = files["index.html"].decode()
    if page.count('data-game-root="../"') != 1:
        sys.exit('build_web: web/index.html must have exactly one data-game-root="../"')
    files["index.html"] = page.replace('data-game-root="../"', 'data-game-root="py/"').encode()

    # every file boot.js asks for must be in the bundle
    boot = files["boot.js"].decode()
    wanted = [f"py/{f}" for f in re.findall(r'"((?:physics|ui)/[\w/]+\.py)"', boot)]
    wanted += re.findall(r'"(py/[\w/]+\.py)"', boot)
    missing = [f for f in wanted if f not in files]
    if missing:
        sys.exit(f"build_web: boot.js asks for files the bundle lacks: {missing}")
    return files


def add_pyodide(files, cache_dir):
    """Download Pyodide's core into pyodide/ and point the page at it."""
    base = f"https://cdn.jsdelivr.net/pyodide/v{pyodide_version()}/full/"
    os.makedirs(cache_dir, exist_ok=True)
    for f in PYODIDE_FILES:
        cached = os.path.join(cache_dir, f)
        if not os.path.exists(cached):
            print(f"  downloading {base}{f}")
            with urllib.request.urlopen(base + f, timeout=120) as res, open(cached + ".part", "wb") as out:
                shutil.copyfileobj(res, out)
            os.replace(cached + ".part", cached)
        with open(cached, "rb") as fh:
            files[f"pyodide/{f}"] = fh.read()
    page = files["index.html"].decode()
    files["index.html"] = page.replace('data-game-root="py/"', 'data-game-root="py/" data-pyodide="pyodide/"').encode()


def write_zip(files, path):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name in sorted(files):
            info = zipfile.ZipInfo(f"{TOP}/{name}", ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, files[name])


def build(out_dir, with_pyodide=False):
    files = bundle_files()
    name = f"TrompeTek-web-v{version()}"
    if with_pyodide:
        add_pyodide(files, os.path.join(ROOT, "build", f"pyodide-{pyodide_version()}"))
        name += "-with-pyodide"
    os.makedirs(out_dir, exist_ok=True)
    zip_path = os.path.join(out_dir, name + ".zip")
    write_zip(files, zip_path)
    with open(zip_path, "rb") as fh:
        digest = hashlib.sha256(fh.read()).hexdigest()
    with open(zip_path + ".sha256", "w") as fh:
        fh.write(f"{digest}  {name}.zip\n")
    # an unzipped copy, handy for trying it: python3 -m http.server -d dist/web 8000
    site = os.path.join(out_dir, "web")
    shutil.rmtree(site, ignore_errors=True)
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(site)
    return zip_path, digest


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--with-pyodide", action="store_true", help="include Pyodide instead of using the CDN")
    ap.add_argument("--out", default=os.path.join(ROOT, "dist"), help="output folder (default dist/)")
    args = ap.parse_args()
    zip_path, digest = build(args.out, args.with_pyodide)
    size = os.path.getsize(zip_path)
    print(f"Built: {zip_path}  ({size / 1024:.0f} KB)")
    print(f"SHA-256: {digest}")
    print(f"Try it: python3 -m http.server -d {os.path.join(args.out, 'web')} 8000, "
          f"then open http://localhost:8000/{TOP}/")


if __name__ == "__main__":
    main()
