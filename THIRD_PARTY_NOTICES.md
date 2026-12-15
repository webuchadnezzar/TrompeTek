# Third-party notices

TrompeTek's own code is under the GNU General Public License v3.0 (see [LICENSE](LICENSE)).
The source code uses only the Python standard library.

The macOS app (`TrompeTek.app`) is built with PyInstaller and bundles the following. Their
licence texts are inside the app at `TrompeTek.app/Contents/Resources/licenses/`.

| Component | Licence | File in the app |
|---|---|---|
| Python 3.13 (python.org build) | PSF License Agreement | `Python-and-bundled-libraries.txt` |
| OpenSSL 3 (used by Python's `ssl` and `hashlib` modules) | Apache License 2.0 | `Python-and-bundled-libraries.txt` |
| expat, zlib, libmpdec, HACL\*, and the other libraries Python includes | Various permissive licences | `Python-and-bundled-libraries.txt` |
| Tcl 8.6 | Tcl/Tk licence (BSD-style) | `Tcl.txt` |
| Tk 8.6 | Tcl/Tk licence (BSD-style) | `Tk.txt` |
| PyInstaller bootloader | GPL-2.0 with the PyInstaller bootloader exception | `PyInstaller.txt` |

`./build.sh` copies these files from the Python installation and PyInstaller package
that it builds with, so they always match the versions in the app.

## Browser version

The browser version (`web/`) loads [Pyodide](https://pyodide.org) (Mozilla Public License 2.0),
which includes CPython and its standard library (PSF License), from the jsDelivr CDN at run time.
The release bundle (`TrompeTek-web-vX.Y.Z.zip`) does not contain those files.

`build_web.py --with-pyodide` builds a bundle that does include Pyodide's core files, for sites
that host it themselves. Pyodide's source code is at https://github.com/pyodide/pyodide and its
licence at https://github.com/pyodide/pyodide/blob/main/LICENSE; anyone hosting that bundle
should keep this notice with it.
