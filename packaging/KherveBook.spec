# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for KherveBook — one-folder (onedir) build.

Produces ``dist/KherveBook/KherveBook.exe`` alongside a folder of the
decompressed runtime (Python, Qt, the scientific stack). Build with:

    pyinstaller packaging/KherveBook.spec --noconfirm

The window/taskbar icon is baked in from ``packaging/khervebook.ico``
(regenerate it with ``python packaging/make_icon.py`` after editing the
mark in ``khervebook/icons.py``).
"""

import os
import subprocess

from PyInstaller.utils.hooks import collect_all, collect_submodules

_HERE = os.path.abspath(SPECPATH)                 # packaging/
_ROOT = os.path.dirname(_HERE)                    # project root

datas, binaries, hiddenimports = [], [], []

# Bake the resolved version into the frozen build — a PyInstaller bundle
# never ships .git, so without this khervebook/_version.py would fall
# back to the placeholder "0.1.0".
#
# The spec writes the file itself rather than trusting one left behind:
# it is gitignored, and _version.py prefers it over git, so a stale copy
# silently stamps the *previous* release's number onto a new build — the
# installer filename, the NSIS product version and the title bar all
# agreeing on the wrong thing, which is exactly how it goes unnoticed.
_version_file = os.path.join(_ROOT, "khervebook", "VERSION")


def _git(*args):
    return subprocess.check_output(
        ["git", *args], cwd=_ROOT, stderr=subprocess.DEVNULL,
    ).strip().decode()


try:
    _resolved = f"0.1.{_git('rev-list', '--count', 'HEAD')}+{_git('rev-parse', '--short', 'HEAD')}"
except (subprocess.CalledProcessError, FileNotFoundError, OSError):
    _resolved = ""                                # not a checkout; keep any bundled file

if _resolved:
    with open(_version_file, "w", encoding="utf-8") as _fh:
        _fh.write(_resolved + "\n")
    print(f"spec: baking version {_resolved}")

if os.path.isfile(_version_file):
    datas.append((_version_file, "khervebook"))

# The kBook app mark (window / Dock icon), drawn by draw_icon.py.
datas.append((os.path.join(_HERE, "..", "khervebook", "app_icon.png"),
              "khervebook"))

# The whole app package (some submodules are imported lazily inside
# functions, e.g. plotcanvas / jscell — pull them all in explicitly).
hiddenimports += collect_submodules("khervebook")

# Dependencies that ship data files or dynamically-imported submodules.
for _pkg in ("qtawesome", "lmfit", "dask", "fitz", "pygit2"):
    try:
        d, b, h = collect_all(_pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass   # optional dependency not installed — skip it

# KherveMol is embedded (the molecule cell hosts its viewer), so its
# package ships inside the bundle. It is a sibling checkout, not a pip
# package: found the same way khervebook/siblings.py finds it at run time.
# Missing at build time -> the cell says KherveMol is unavailable.
_pathex = [_ROOT]
import sys as _sys
_sys.path.insert(0, _ROOT)
from khervebook import siblings as _siblings            # noqa: E402
_khervemol = _siblings.checkout("KherveMol", "khervemol", "KHERVEMOL_PATH")
if _khervemol is not None:
    _pathex.append(str(_khervemol))
    _sys.path.append(str(_khervemol))
    hiddenimports += collect_submodules("khervemol")
    print(f"spec: bundling KherveMol from {_khervemol}")
else:
    print("spec: KherveMol not found - molecule cells will be unavailable")

a = Analysis(
    [os.path.join(_ROOT, "KherveBook.py")],
    pathex=_pathex,
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    # Trim heavy libraries the app never uses, to keep the folder smaller.
    excludes=["tkinter", "PyQt6", "PySide2", "PySide6", "PyQt5.QtQml",
              "PyQt5.QtQuick"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,                 # onedir: binaries live in COLLECT
    name="KherveBook",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,                         # GUI app: no console window
    icon=os.path.join(_HERE, "khervebook.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="KherveBook",                     # -> dist/KherveBook/
)
