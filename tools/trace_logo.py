#!/usr/bin/env python3
"""Trace the Major 1 wordmark (ref/major-1/Major 1.png) into vector SVGs and write the logo set.

  python tools/trace_logo.py     ->  web/assets/logo/*.svg  (+ PNG icons via tools/render_icons.py)

Groups are cut at the column gaps of the artwork: the mark (left), MAJOR (letters), and the "1".
"""
import os
import sys

import numpy as np
import potrace
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "ref", "major-1", "Major 1.png")
OUT = os.path.join(ROOT, "web", "assets", "logo")
SCALE = 4                                    # trace an upscaled bitmap for smoother curves
GROUPS = {"mark": (137, 242), "major": (303, 708), "one": (750, 782)}   # x ranges in source px


def trace(bitmap, x0, y0):
    """potrace -> SVG path data (in source pixels, offset so the group's bbox starts at 0,0)."""
    bm = potrace.Bitmap(~bitmap)             # this potrace port traces the False (background) pixels
    plist = bm.trace(turdsize=6, turnpolicy=potrace.POTRACE_TURNPOLICY_MINORITY, alphamax=0.9,
                     opticurve=True, opttolerance=0.4)
    d = []
    f = lambda p: f"{p.x / SCALE - x0:.2f} {p.y / SCALE - y0:.2f}"
    for curve in plist:
        d.append(f"M{f(curve.start_point)}")
        for seg in curve.segments:
            if seg.is_corner:
                d.append(f"L{f(seg.c)}L{f(seg.end_point)}")
            else:
                d.append(f"C{f(seg.c1)} {f(seg.c2)} {f(seg.end_point)}")
        d.append("Z")
    return "".join(d)


def main():
    im = Image.open(SRC).convert("L")
    big = im.resize((im.width * SCALE, im.height * SCALE), Image.LANCZOS)
    dark = np.array(big) < 128
    paths, boxes = {}, {}
    for name, (xa, xb) in GROUPS.items():
        sub = dark[:, xa * SCALE:(xb + 1) * SCALE + 0]
        ys = np.where(sub.any(1))[0]
        y0, y1 = ys.min() / SCALE, (ys.max() + 1) / SCALE
        bitmap = np.zeros_like(dark)
        bitmap[:, xa * SCALE:(xb + 1) * SCALE] = sub
        paths[name] = (trace(bitmap, 0, 0), xa, y0, xb + 1, y1)          # absolute source coordinates
    os.makedirs(OUT, exist_ok=True)

    # absolute-coordinate paths; each SVG sets its own viewBox (crop) so nothing needs re-tracing
    def svg(parts, fill, pad=0, bg=None, rx=0, name="x", extra="", title="Major 1"):
        xs0 = min(paths[p][1] for p in parts); xs1 = max(paths[p][3] for p in parts)
        ys0 = min(paths[p][2] for p in parts); ys1 = max(paths[p][4] for p in parts)
        vx, vy, vw, vh = xs0 - pad, ys0 - pad, xs1 - xs0 + 2 * pad, ys1 - ys0 + 2 * pad
        body = "".join(f'<path d="{paths[p][0]}" data-part="{p}"/>' for p in parts)
        rect = f'<rect x="{vx:.2f}" y="{vy:.2f}" width="{vw:.2f}" height="{vh:.2f}" rx="{rx}" fill="{bg}"/>' if bg else ""
        s = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vx:.2f} {vy:.2f} {vw:.2f} {vh:.2f}" role="img" '
             f'aria-label="{title}"><title>{title}</title>{rect}<g fill="{fill}" fill-rule="evenodd">{body}</g>{extra}</svg>')
        open(os.path.join(OUT, name + ".svg"), "w").write(s)

    sets = {
        "wordmark": ["mark", "major", "one"],        # full lockup: mark + MAJOR 1
        "wordmark-major": ["mark", "major"],         # mark + MAJOR (no "1")
        "text": ["major", "one"],                    # MAJOR 1, no mark
        "text-major": ["major"],                     # MAJOR only
        "mark": ["mark"],                            # the notched-block mark alone
    }
    for key, parts in sets.items():
        svg(parts, "#ffffff", name=f"{key}-white")                  # transparent background, for dark UI
        svg(parts, "#000000", name=f"{key}-black")                  # transparent background, for light UI
        svg(parts, "currentColor", name=f"{key}")                   # inherits CSS color
    # pills (the shape in "Major 1-modified.png"): solid background, no transparency
    h = paths["mark"][4] - paths["mark"][2]
    svg(["mark", "major", "one"], "#000", pad=h * 0.55, bg="#fff", rx=h * 0.55 + 20, name="wordmark-pill-white")
    svg(["mark", "major", "one"], "#fff", pad=h * 0.55, bg="#000", rx=h * 0.55 + 20, name="wordmark-pill-black")
    # app icons: mark centred on a rounded square
    for tone, fg, bg in (("dark", "#fff", "#000"), ("light", "#000", "#fff")):
        xs0, ys0, xs1, ys1 = paths["mark"][1:]
        w, hh = xs1 - xs0, ys1 - ys0
        side = max(w, hh) * 2.0
        cx, cy = (xs0 + xs1) / 2, (ys0 + ys1) / 2
        vx, vy = cx - side / 2, cy - side / 2
        body = f'<path d="{paths["mark"][0]}"/>'
        open(os.path.join(OUT, f"icon-{tone}.svg"), "w").write(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vx:.2f} {vy:.2f} {side:.2f} {side:.2f}">'
            f'<rect x="{vx:.2f}" y="{vy:.2f}" width="{side:.2f}" height="{side:.2f}" rx="{side * 0.22:.2f}" fill="{bg}"/>'
            f'<g fill="{fg}" fill-rule="evenodd">{body}</g></svg>')
    # the mark as separate pieces (for CSS animation): one <path> per sub-shape
    import re
    d, xs0, ys0, xs1, ys1 = paths["mark"]
    pieces = [x for x in re.split(r"(?=M)", d) if x.strip()]
    body = "".join(f'<path class="p{i}" d="{x}"/>' for i, x in enumerate(pieces))
    open(os.path.join(OUT, "mark-parts.svg"), "w").write(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{xs0:.2f} {ys0:.2f} {xs1 - xs0:.2f} {ys1 - ys0:.2f}" '
        f'fill="currentColor" fill-rule="evenodd">{body}</svg>')
    print("mark pieces:", len(pieces))
    print("wrote", sorted(os.listdir(OUT)))


if __name__ == "__main__":
    main()
