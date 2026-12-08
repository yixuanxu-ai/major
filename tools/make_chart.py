#!/usr/bin/env python3
"""Benchmark chart: rounded bars with the lab logo inside each bar, one PNG.  python tools/make_chart.py results.json out.png
Solid bars = measured here with tools/bench_lm.py (same protocol for every model). Hatched bars = published by the lab under a different
protocol (shot count differs), shown for context only and excluded from the average."""
import json, re, sys, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, PathPatch
from matplotlib.transforms import Affine2D
from svgpath2mpl import parse_path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
res = json.load(open(sys.argv[1])); out = sys.argv[2]
TASKS = [("arc_easy", "ARC-Easy", 25), ("arc_challenge", "ARC-Challenge", 25), ("piqa", "PIQA", 50), ("hellaswag", "HellaSwag", 25)]
# (key in results, label, params label, logo file or text, published {task: (value, note)})
MODELS = [
    ("major-1", "Major 1", "43M", "major", {}),
    ("major-1-think", "Major 1 Think", "43M", "major", {}),
    ("openai-community/gpt2", "GPT-2", "124M", "openai.svg", {}),
    ("EleutherAI/pythia-160m", "Pythia", "160M", "png:eleuther.png", {}),
    ("HuggingFaceTB/SmolLM2-135M", "SmolLM2", "135M", "huggingface.svg", {}),
    ("gemma-3-270m", "Gemma 3", "270M", "google.svg", {"arc_easy": (57.7, "0-shot"), "piqa": (67.7, "0-shot"), "arc_challenge": (29.0, "25-shot"), "hellaswag": (40.9, "10-shot")}),
    ("LiquidAI/LFM2-350M", "LFM2", "350M", "png:liquid.png", {}),
    ("Qwen/Qwen2.5-0.5B", "Qwen2.5", "494M", "qwen.svg", {}),
]
# the published Gemma 3 270M numbers with the SAME protocol as ours (0-shot) are plotted solid; different-shot ones are hatched
SAME_PROTOCOL = {"0-shot"}


def svg_paths(path):
    s = open(path).read()
    vb = [float(x) for x in re.search(r'viewBox="([^"]+)"', s).group(1).split()]
    return [parse_path(d) for d in re.findall(r'\bd="([^"]+)"', s)], vb


def logo_patches(name):
    p = f"{ROOT}/web/assets/logo/mark-white.svg" if name == "major" else f"{ROOT}/assets/labs/{name}"
    return svg_paths(p)


def value(model, task):
    key, _, _, _, pub = model
    if task in pub:
        v, note = pub[task]
        return v, (note not in SAME_PROTOCOL), note
    r = res.get(key, {}).get(task)
    return (r["acc_norm"] * 100, False, "") if r else (None, False, "")


plt.rcParams.update({"figure.facecolor": "#000", "axes.facecolor": "#000", "savefig.facecolor": "#000", "text.color": "#e8e8e8", "font.family": "DejaVu Sans"})
W, H = 17.5, 11.2
fig = plt.figure(figsize=(W, H), dpi=140)
BAR, GRID, MUTE = "#4a4a4a", "#1e1e1e", "#7a7a7a"


def put_logo(ax, spec, x, y_in_from_bar_top, top_val, size_in, color="#fff"):
    """Draw a logo centred on bar x, size_in inches, its centre y_in_from_bar_top inches below the bar top (data value top_val)."""
    ypi = (ax.get_ylim()[1] - ax.get_ylim()[0]) / ax.get_position().height / H          # data units per inch (vertical)
    y = top_val - y_in_from_bar_top * ypi
    cx, cy = fig.dpi_scale_trans.inverted().transform(ax.transData.transform((x, y)))
    if spec.startswith("png:"):                  # raster logo (white on transparent)
        from matplotlib.offsetbox import AnnotationBbox, OffsetImage
        import numpy as np
        from PIL import Image
        arr = np.asarray(Image.open(f"{ROOT}/assets/labs/{spec[4:]}"))
        ax.add_artist(AnnotationBbox(OffsetImage(arr, zoom=(size_in * fig.dpi) / max(arr.shape[:2])), (x, y), frameon=False, annotation_clip=False, zorder=5)); return
    paths, vb = logo_patches(spec)
    sc = size_in / max(vb[2], vb[3])
    tr = Affine2D().translate(-vb[0] - vb[2] / 2, -vb[1] - vb[3] / 2).scale(sc, -sc).translate(cx, cy) + fig.dpi_scale_trans
    for pth in paths:
        ax.add_patch(PathPatch(pth, facecolor=color, edgecolor="none", transform=tr, clip_on=False, zorder=5))


def panel(rect, task, title, big):
    """One bar chart, bars sorted ascending (as in the reference style), logos inside the bars near their tops."""
    ax = fig.add_axes(rect)
    rows = []
    for m in MODELS:
        if task == "average":
            vals = [value(m, t)[0] for t, _, _ in TASKS]; hatched = any(value(m, t)[1] for t, _, _ in TASKS)
            v = None if (any(x is None for x in vals) or hatched) else sum(vals) / len(vals); note = ""
        else:
            v, hatched, note = value(m, task)
        if v is not None: rows.append((v, m, hatched, note))
    rows.sort(key=lambda r: r[0])
    top = max(r[0] for r in rows); ymax = (int(top / 10) + 1) * 10 + (0 if big else 0)
    ax.set_xlim(-0.65, len(rows) - 0.35); ax.set_ylim(0, ymax * 1.06)
    for sp in ax.spines.values(): sp.set_visible(False)
    ax.set_xticks([]); ax.set_yticks(range(0, ymax + 1, 10)); ax.tick_params(axis="y", length=0, labelsize=9 if big else 7.5, labelcolor=MUTE, pad=6)
    ax.set_yticklabels([str(t) for t in range(0, ymax + 1, 10)])
    for t in range(0, ymax + 1, 10): ax.axhline(t, color=GRID, lw=1, zorder=0)
    fig.canvas.draw()
    px_x = ax.transData.transform((1, 0))[0] - ax.transData.transform((0, 0))[0]
    px_y = ax.transData.transform((0, 1))[1] - ax.transData.transform((0, 0))[1]
    asp, bw = px_x / px_y, 0.76
    in_per_x = px_x / fig.dpi
    for i, (v, m, hatched, note) in enumerate(rows):
        major = m[0].startswith("major")
        rs = 0.13; ext = rs * asp * 1.2                      # extend below the axis so only the TOP corners show as rounded
        ax.add_patch(FancyBboxPatch((i - bw / 2, -ext), bw, v + ext, boxstyle="round,pad=0,rounding_size=%.3f" % rs, mutation_aspect=asp,
                                    facecolor="#fff" if major else ("none" if hatched else BAR), edgecolor="#fff" if hatched else "none",
                                    hatch="////" if hatched else None, linewidth=1.2, zorder=3))
        ax.text(i, v + ymax * 0.015, f"{v:.1f}", ha="center", va="bottom", fontsize=13 if big else 8.5, fontweight="bold", color="#fff", zorder=6)
        if hatched: ax.text(i, v + ymax * 0.085, note, ha="center", va="bottom", fontsize=8 if big else 6.5, color="#9a9a9a")
        lg = min(0.5 if big else 0.27, bw * in_per_x * 0.55) * (0.78 if m[3] == "png:eleuther.png" else 1.0)
        put_logo(ax, m[3], i, lg * 0.95, v, lg, "#000" if major else "#fff")
        ax.text(i, -ymax * 0.035, m[1] if big else m[1].replace("Major 1 Think", "Major 1\nThink"), ha="center", va="top", fontsize=11 if big else 5.9, fontweight="bold" if major else "normal", color="#fff" if major else "#cfcfcf")
        if big: ax.text(i, -ymax * 0.095, m[2], ha="center", va="top", fontsize=9, color=MUTE)
    ax.axhline(0, color="#3a3a3a", lw=1.2, zorder=1)
    fig.text(rect[0], rect[1] + rect[3] + (0.022 if big else 0.016), title, ha="left", fontsize=17 if big else 12.5, fontweight="bold", color="#fff")
    return ax


fig.text(0.055, 0.962, "Major against small open models", ha="left", va="top", fontsize=28, fontweight="bold", color="#fff")
fig.text(0.055, 0.918, "Zero-shot multiple choice on four public benchmarks of basic reasoning and commonsense. Higher is better. The white bars are Major.", ha="left", va="top", fontsize=12.5, color="#9a9a9a")
panel([0.055, 0.505, 0.93, 0.35], "average", "Average of ARC-Easy, ARC-Challenge, PIQA and HellaSwag", True)
xs = [0.055, 0.2925, 0.53, 0.7675]
for x, (task, title, chance) in zip(xs, TASKS):
    panel([x, 0.165, 0.2175, 0.20], task, title + f"  (chance {chance})", False)
fig.text(0.055, 0.02, "Solid grey bars are models we measured with one script and one protocol (answer log-likelihood, accuracy normalised by length, full test sets); Major uses its deployed numerics\n"
         "(2-bit weights, int8 KV). Gemma 3 270M was not run by us: its ARC-Easy and PIQA bars are Google's published 0-shot numbers, and its hatched bars use different shot counts (not comparable).\n"
         "Gemma has no average bar because its four numbers do not share one protocol. This does not measure chat quality (IFEval, MT-Bench and AlpacaEval were not run). Major saw 1.6B training tokens,\n"
         "the other labs report billions to trillions, and Major is a 13 MB file against hundreds of MB to GB. Read it as context, not a controlled comparison.",
         ha="left", va="bottom", fontsize=9.6, color="#8a8a8a", linespacing=1.55)
fig.savefig(out, dpi=140)
print("wrote", out)
