#!/usr/bin/env python3
"""Benchmark chart: rounded bars, white lab logos on top, one PNG.  python tools/make_chart.py results.json out.png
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
    ("major-v4", "Major 1", "43M", "major", {}),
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
fig = plt.figure(figsize=(17.5, 10.6), dpi=140)
gs = fig.add_gridspec(2, 3, left=0.04, right=0.985, top=0.775, bottom=0.095, hspace=0.46, wspace=0.14)
panels = TASKS + [("average", "Average of the four", None)]
axes = []
for i, (task, title, chance) in enumerate(panels):
    ax = fig.add_subplot(gs[i // 3, i % 3]); axes.append((ax, task, title, chance))
    ax.set_xlim(-0.6, len(MODELS) - 0.4); ax.set_ylim(0, 118)
    for sp in ax.spines.values(): sp.set_visible(False)
    ax.set_yticks([]); ax.set_xticks([])
fig.suptitle("Major 1 against small open models", x=0.04, y=0.965, ha="left", fontsize=26, fontweight="bold", color="#fff")
fig.text(0.04, 0.925, "Zero-shot multiple choice on public benchmarks of basic reasoning and commonsense. Same protocol for every solid bar (answer-likelihood, accuracy normalised by length, full test sets).\n"
         "Hatched bars are published by the lab with a different number of shots and are not in the average. A 43M-parameter model with 2-bit weights is expected to sit near chance.",
         ha="left", va="top", fontsize=11.5, color="#9a9a9a", linespacing=1.5)
fig.canvas.draw()


def to_inches(ax, x, y):
    return fig.dpi_scale_trans.inverted().transform(ax.transData.transform((x, y)))


def put_logo(ax, spec, x, y, size_in=0.36):
    cx, cy = to_inches(ax, x, y)
    if spec.startswith("png:"):                  # raster logo (white on transparent), scaled to the same visual height
        from matplotlib.offsetbox import AnnotationBbox, OffsetImage
        import numpy as np
        from PIL import Image
        arr = np.asarray(Image.open(f"{ROOT}/assets/labs/{spec[4:]}"))
        z = (size_in * fig.dpi) / max(arr.shape[:2])
        ax.add_artist(AnnotationBbox(OffsetImage(arr, zoom=z), (x, y), frameon=False, annotation_clip=False, zorder=5)); return
    if spec.startswith("text:"):
        ax.text(x, y, spec[5:], ha="center", va="center", fontsize=8.5, fontweight="bold", color="#fff", clip_on=False); return
    paths, vb = logo_patches(spec)
    s = size_in / max(vb[2], vb[3])
    tr = Affine2D().translate(-vb[0] - vb[2] / 2, -vb[1] - vb[3] / 2).scale(s, -s).translate(cx, cy) + fig.dpi_scale_trans
    for p in paths:
        ax.add_patch(PathPatch(p, facecolor="#fff", edgecolor="none", transform=tr, clip_on=False, zorder=5))


avg = {}
for ax, task, title, chance in axes:
    ax.set_title(title, loc="left", fontsize=15, fontweight="bold", color="#fff", pad=34)
    px_x = ax.transData.transform((1, 0))[0] - ax.transData.transform((0, 0))[0]
    px_y = ax.transData.transform((0, 1))[1] - ax.transData.transform((0, 0))[1]
    asp = px_x / px_y
    if chance:
        ax.axhline(chance, color="#6a6a6a", lw=1, ls=(0, (4, 4)), zorder=1)
        ax.text(len(MODELS) - 0.42, chance + 1.5, f"chance {chance}", ha="right", fontsize=8.5, color="#7a7a7a")
    for i, m in enumerate(MODELS):
        key, label, params, logo, pub = m
        if task == "average":
            vals = [value(m, t)[0] for t, _, _ in TASKS]; hatched = any(value(m, t)[1] for t, _, _ in TASKS)
            v = None if (any(x is None for x in vals) or hatched) else sum(vals) / len(vals); note = ""
            if hatched: v = None
        else:
            v, hatched, note = value(m, task)
        major = key.startswith("major")
        if v is not None:
            h = max(v, 0.8)
            ax.add_patch(FancyBboxPatch((i - 0.31, 0), 0.62, h, boxstyle="round,pad=0,rounding_size=0.15", mutation_aspect=asp,
                                        facecolor="#ffffff" if major else ("none" if hatched else "#5c5c5c"), edgecolor="#fff" if (major or hatched) else "none",
                                        hatch="////" if hatched else None, linewidth=1.2, zorder=3))
            ax.text(i, h + 2.0, f"{v:.1f}", ha="center", va="bottom", fontsize=10.5, fontweight="bold" if major else "normal", color="#fff", zorder=6)
            if hatched: ax.text(i, h + 7.5, note, ha="center", va="bottom", fontsize=7.5, color="#9a9a9a")
        else:
            ax.text(i, 3, "n/a" if task == "average" else "not\nrun", ha="center", va="bottom", fontsize=8.5, color="#6a6a6a", linespacing=1.1)
        put_logo(ax, logo, i, 112)
        ax.text(i, -4.5, label, ha="center", va="top", fontsize=9.5, color="#fff" if major else "#cfcfcf", fontweight="bold" if major else "normal")
        ax.text(i, -11, params, ha="center", va="top", fontsize=8.5, color="#7a7a7a")
# the sixth cell: how to read it
ax = fig.add_subplot(gs[1, 2]); ax.axis("off")
ax.text(0, 1.0, "How to read this", fontsize=15, fontweight="bold", color="#fff", va="top", transform=ax.transAxes)
ax.text(0, 0.88, "- Solid white: Major 1 (the chat model, 2-bit weights, int8 KV).\n- Solid grey: measured by us, same code and settings\n  (except Gemma 3 ARC-Easy and PIQA: the lab's published\n  0-shot numbers, not our runs).\n- Hatched: published by the lab, different shots.\n- Dashed line: random guessing.\n\n"
        "What this does not show:\n- Chat quality. IFEval, MT-Bench and AlpacaEval need an\n  instruction-following model or a judge model; we did\n  not run them. Gemma 3 270M IT publishes IFEval 51.2.\n- Training scale: Major saw 1.6B tokens; the other labs\n  report much more (billions to trillions of tokens).\n- Size: Major is a 13 MB file; the others are hundreds\n  of MB to GB at 16 or 32 bits per weight.",
        fontsize=10.5, color="#b5b5b5", va="top", linespacing=1.55, transform=ax.transAxes)
fig.savefig(out, dpi=140)
print("wrote", out)
