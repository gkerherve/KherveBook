"""Generate every packaged icon from the kBook app mark.

The mark is ``khervebook/app_icon.png`` (1024 px, drawn by
``packaging/draw_icon.py``: the Kherve family style — a steel open book
on kBook's slate tile, "kBook" beneath). From it this writes:

- ``packaging/khervebook.ico``   — Windows exe / installer icon
- ``packaging/khervebook.icns``  — macOS app bundle icon
- ``packaging/icons/khervebook_<n>.png`` — 16 … 1024 px (README, sites)

If the picture is missing the older vector mark in ``khervebook.icons``
is rendered instead. Re-run after redrawing the mark:

    python packaging/make_icon.py

Copyright (C) 2026 Gwilherm Kerherve

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.
"""

import io
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# Allow "python packaging/make_icon.py" from anywhere in the checkout.
_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

#: Icon sizes Windows requests, small to large.
SIZES = (16, 24, 32, 48, 64, 128, 256)
#: The PNG set kept in packaging/icons/.
PNG_SIZES = (16, 24, 32, 48, 64, 128, 256, 512, 1024)


def _master():
    """The mark as a 1024 px RGBA Pillow image."""
    from PIL import Image
    from khervebook import icons
    if os.path.isfile(icons.APP_ICON_PNG):
        return Image.open(icons.APP_ICON_PNG).convert("RGBA")
    from PyQt5.QtCore import QBuffer, QIODevice
    from PyQt5.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])       # noqa: F841
    buf = QBuffer()
    buf.open(QIODevice.ReadWrite)
    icons._paint_kbook_vector(1024).save(buf, "PNG")
    return Image.open(io.BytesIO(bytes(buf.data()))).convert("RGBA")


def build(out_path: str) -> str:
    """Write the multi-size Windows .ico to *out_path*."""
    _master().save(out_path, format="ICO", sizes=[(s, s) for s in SIZES])
    return out_path


def build_all() -> list:
    from PIL import Image
    master = _master()
    written = [build(os.path.join(_HERE, "khervebook.ico"))]
    icns = os.path.join(_HERE, "khervebook.icns")
    master.save(icns, format="ICNS")
    written.append(icns)
    folder = os.path.join(_HERE, "icons")
    os.makedirs(folder, exist_ok=True)
    for size in PNG_SIZES:
        path = os.path.join(folder, f"khervebook_{size}.png")
        master.resize((size, size), Image.LANCZOS).save(path)
        written.append(path)
    return written


if __name__ == "__main__":
    for path in build_all():
        print("wrote", path)
