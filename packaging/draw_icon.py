"""Draw ``khervebook/app_icon.png``, the kBook app mark, from a real solid.

The Kherve family icon (kCAD, kSheet, kSlide): a brushed steel-grey
solid on a rounded tile, the name in bold white beneath. kBook's solid
is an open notebook — two curved page blocks on a cover, a code line
and a small bar chart on the pages and a bookmark ribbon over the
front edge, the accents in KherveBook blue — on kBook's slate-grey
tile. Built with Manifold, rendered isometric through a numpy z-buffer
with flat shading and outlines where the normal or depth jumps (the
renderer of KherveCAD's ``packaging/draw_icon.py``, taught one colour
per part).

Needs numpy, Pillow and manifold3d (KherveCAD's .venv has them all):

    ../KherveCAD/.venv/bin/python packaging/draw_icon.py
    python packaging/make_icon.py        # then the .ico and icon PNGs

Copyright (C) 2026 Gwilherm Kerherve

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.
"""

from pathlib import Path

import numpy as np
from manifold3d import CrossSection, Manifold
from PIL import Image, ImageDraw, ImageFilter, ImageFont

_HERE = Path(__file__).resolve().parent
OUT = _HERE.parent / "khervebook" / "app_icon.png"
SIZE = 1024
SS = 2                      # supersampling
FONT = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
NAME = "kBook"

STEEL = (205, 210, 218)     # the family's cool brushed steel
INK = (120, 128, 140)       # printed lines: a darker steel
BLUE = (70, 130, 235)       # KherveBook blue (selected-cell bar)
TILE_TOP, TILE_BOTTOM = (132, 142, 156), (46, 53, 64)    # slate
TILE_EDGE = (34, 39, 48)
TEXT_SHADOW = (28, 33, 41)

DEPTH = 86                  # page length, along the spine
PAGE_W = 60                 # spine to fore-edge
SEG = 64


def _surface(u):
    """Height of a page's top above the cover at *u* mm from the spine:
    rising out of the gutter, then nearly flat."""
    return 3.0 + 9.0 * (1.0 - np.exp(-u / 7.0)) + 0.012 * u


def _along_y(section: CrossSection, length: float) -> Manifold:
    """Extrude an (x, z) profile along +y over *length*."""
    return section.extrude(length).rotate([90, 0, 0]).translate([0, length, 0])


def _half(sign: int):
    """One side of the open book (sign -1 = left, +1 = right)."""
    us = np.linspace(0.0, PAGE_W, SEG)
    top = [(sign * u, float(_surface(u))) for u in us]
    profile = top + [(sign * PAGE_W, 3.0), (0.0, 3.0)]
    if sign > 0:
        profile = profile[::-1]
    pages = _along_y(CrossSection([profile]), DEPTH)
    cover = Manifold.cube([PAGE_W + 3, DEPTH + 4, 3.2]).translate(
        [0 if sign > 0 else -(PAGE_W + 3), -2, 0])
    return pages, cover


def _on_page(x0, x1, y0, y1, height):
    """A box standing on the (nearly flat) page surface."""
    u = max(abs(x0), abs(x1))       # the surface only rises outwards
    z0 = float(_surface(u)) - 0.6
    return Manifold.cube([x1 - x0, y1 - y0, height + 0.6]).translate(
        [x0, y0, z0])


def parts():
    """(solid, colour) pairs."""
    left_pages, left_cover = _half(-1)
    right_pages, right_cover = _half(1)
    book = left_pages + right_pages + left_cover + right_cover
    # The fore-edges of the page blocks, split into leaves by fine grooves.
    for sign in (-1, 1):
        for k in range(1, 5):
            groove = Manifold.cube([1.0, DEPTH + 2, 0.5]).translate(
                [sign * PAGE_W - (0.5 if sign > 0 else 0.5), -1, 3.2 + k * 1.8])
            book -= groove
    # Text lines on the left page (steel, slightly raised).
    lines = Manifold()
    for i, (y, w) in enumerate(((70, 34), (60, 40), (50, 28), (40, 38),
                                (30, 22), (20, 36))):
        if i == 2:
            continue        # this one is the blue code line
        lines += _on_page(-16 - w, -16, y, y + 4.2, 0.5)
    accent = _on_page(-16 - 28, -16, 50, 54.2, 0.7)
    # A small bar chart on the right page.
    for x, h in ((20, 9), (31, 15), (42, 22)):
        accent += _on_page(x, x + 7, 22, 30, h)
    axis = _on_page(16, 54, 18, 20, 0.5) + _on_page(16, 18, 18, 52, 0.5)
    # Bookmark ribbon from the gutter over the front edge, notched end.
    ribbon_2d = CrossSection([[(-3.2, -20.0), (0.0, -15.5), (3.2, -20.0),
                               (3.2, 4.0), (-3.2, 4.0)]])      # anticlockwise
    ribbon = ribbon_2d.extrude(1.0).rotate([90, 0, 0]).translate([0, -1.2, 0])
    ribbon += Manifold.cube([6.4, 14, 1.0]).translate([-3.2, -1.2, 3.2])
    return [(book, STEEL), (lines + axis, INK), (accent + ribbon, BLUE)]


def render(items, px: int):
    """Isometric z-buffer render of [(Manifold, rgb)] into a px² RGBA."""
    verts, faces, cols = [], [], []
    off = 0
    for m, rgb in items:
        mesh = m.to_mesh()
        v = np.asarray(mesh.vert_properties)[:, :3].astype(float)
        f = np.asarray(mesh.tri_verts) + off
        verts.append(v)
        faces.append(f)
        cols.append(np.tile(np.array(rgb, float), (len(f), 1)))
        off += len(v)
    v = np.vstack(verts)
    f = np.vstack(faces)
    col = np.vstack(cols)
    v -= (v.min(0) + v.max(0)) / 2
    yaw, pitch = np.radians(-32), np.radians(34)
    right = np.array([np.cos(yaw), np.sin(yaw), 0])
    fwd = np.array([-np.sin(yaw) * np.cos(pitch),
                    np.cos(yaw) * np.cos(pitch), -np.sin(pitch)])
    upv = np.cross(right, fwd)
    sx, sy, sz = v @ right, v @ upv, v @ fwd
    span = max(sx.max() - sx.min(), sy.max() - sy.min())
    k = px * 0.94 / span
    X = (sx - (sx.max() + sx.min()) / 2) * k + px / 2
    Y = px / 2 - (sy - (sy.max() + sy.min()) / 2) * k
    Z = sz
    tri = v[f]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    light = np.array([-0.35, -0.55, 0.76])
    light /= np.linalg.norm(light)
    shade = 0.42 + 0.58 * np.clip(n @ light, 0, 1) + 0.12 * np.clip(n[:, 2], 0, 1)
    zbuf = np.full((px, px), np.inf)
    ibuf = np.full((px, px), -1)
    for t, (a, b, c) in enumerate(f):
        if n[t] @ fwd > 0:
            continue
        xs, ys, zs = X[[a, b, c]], Y[[a, b, c]], Z[[a, b, c]]
        x0, x1 = int(max(xs.min(), 0)), int(min(xs.max() + 1, px))
        y0, y1 = int(max(ys.min(), 0)), int(min(ys.max() + 1, px))
        if x0 >= x1 or y0 >= y1:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5)
        d = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
        if abs(d) < 1e-9:
            continue
        w0 = ((ys[1] - ys[2]) * (gx - xs[2]) + (xs[2] - xs[1]) * (gy - ys[2])) / d
        w1 = ((ys[2] - ys[0]) * (gx - xs[2]) + (xs[0] - xs[2]) * (gy - ys[2])) / d
        w2 = 1 - w0 - w1
        ins = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        z = w0 * zs[0] + w1 * zs[1] + w2 * zs[2]
        sub = zbuf[y0:y1, x0:x1]
        win = ins & (z < sub)
        sub[win] = z[win]
        ibuf[y0:y1, x0:x1][win] = t
    hit = ibuf >= 0
    s = np.where(hit, shade[ibuf], 0)
    base = np.where(hit[..., None], col[np.maximum(ibuf, 0)], 0)
    rgb = np.clip(s[..., None] * base, 0, 255)
    # Outlines: creases (normal jumps), colour changes and silhouettes.
    nb = np.where(hit[..., None], n[ibuf], 0)
    edge = np.zeros((px, px), bool)
    for dy, dx in ((0, 1), (1, 0)):
        a_n, b_n = nb[:px - dy, :px - dx], nb[dy:, dx:]
        a_h, b_h = hit[:px - dy, :px - dx], hit[dy:, dx:]
        a_c, b_c = base[:px - dy, :px - dx], base[dy:, dx:]
        crease = (a_h & b_h) & ((a_n * b_n).sum(-1) < 0.82)
        recolour = (a_h & b_h) & (np.abs(a_c - b_c).sum(-1) > 1)
        sil = a_h ^ b_h
        edge[:px - dy, :px - dx] |= crease | recolour | sil
    rgb[edge] = (45, 48, 56)
    alpha = np.where(hit | edge, 255, 0).astype(np.uint8)
    return Image.fromarray(np.dstack([rgb.astype(np.uint8), alpha]), "RGBA")


def background(px: int) -> Image.Image:
    """kBook's slate tile: a cool grey gradient with a soft top glow."""
    yy, xx = np.mgrid[0:px, 0:px] / px
    t = np.clip(yy, 0, 1)
    top, bot = np.array(TILE_TOP, float), np.array(TILE_BOTTOM, float)
    g = top * (1 - t[..., None]) + bot * t[..., None]
    glow = np.exp(-(((xx - .55) / .35) ** 2 + ((yy - .25) / .25) ** 2))
    g = g + glow[..., None] * np.array([22, 24, 28])
    grad = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    mask = Image.new("L", (px, px), 0)
    m = int(px * 0.045)
    box = [m, m, px - m, px - m]
    ImageDraw.Draw(mask).rounded_rectangle(box, radius=int(px * .2), fill=255)
    out = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    out.paste(grad, (0, 0), mask)
    ImageDraw.Draw(out).rounded_rectangle(box, radius=int(px * .2),
                                          outline=TILE_EDGE + (255,),
                                          width=int(px * .008))
    return out


def main() -> None:
    px = SIZE * SS
    img = background(px)
    model = render(parts(), int(px * 0.76))
    shadow = Image.new("RGBA", model.size, (10, 14, 20, 0))
    shadow.putalpha(model.getchannel("A").point(lambda a: a * 0.5))
    shadow = shadow.filter(ImageFilter.GaussianBlur(px * 0.012))
    ox, oy = (px - model.width) // 2, int(px * -0.02)
    img.alpha_composite(shadow, (ox + int(px * .012), oy + int(px * .02)))
    img.alpha_composite(model, (ox, oy))
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT, int(px * 0.215))
    w = d.textlength(NAME, font=font)
    tx, ty = (px - w) / 2, px * 0.685
    d.text((tx + px * .008, ty + px * .01), NAME, font=font,
           fill=TEXT_SHADOW + (255,))
    d.text((tx, ty), NAME, font=font, fill=(255, 255, 255, 255))
    img.resize((SIZE, SIZE), Image.LANCZOS).save(OUT)
    print(OUT)


if __name__ == "__main__":
    main()
