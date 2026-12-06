#!/usr/bin/env python3
"""Render the SVG logo set to transparent PNGs and app icons (Playwright/Chromium).
  python tools/render_icons.py"""
import asyncio
import os

from playwright.async_api import async_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L = os.path.join(ROOT, "web", "assets", "logo")
JOBS = [  # (svg, png name, width)
    ("wordmark-white", "wordmark-white", 1600), ("wordmark-black", "wordmark-black", 1600),
    ("wordmark-major-white", "wordmark-major-white", 1600), ("wordmark-major-black", "wordmark-major-black", 1600),
    ("text-white", "text-white", 1600), ("text-black", "text-black", 1600),
    ("mark-white", "mark-white", 512), ("mark-black", "mark-black", 512),
    ("wordmark-pill-white", "wordmark-pill-white", 1600), ("wordmark-pill-black", "wordmark-pill-black", 1600),
    ("icon-dark", "icon-512", 512), ("icon-dark", "icon-192", 192), ("icon-dark", "apple-touch-icon", 180),
    ("icon-dark", "favicon-32", 32), ("icon-light", "icon-light-512", 512),
]


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=["--allow-file-access-from-files"])
        for svg, name, w in JOBS:
            src = open(os.path.join(L, svg + ".svg")).read()
            pg = await b.new_page(viewport={"width": w, "height": 200}, device_scale_factor=1)
            await pg.set_content(f'<body style="margin:0;background:transparent"><div id=a style="width:{w}px;line-height:0">{src}</div></body>')
            await pg.evaluate("document.querySelector('svg').setAttribute('width','100%');document.querySelector('svg').removeAttribute('height')")
            el = await pg.query_selector("#a")
            await el.screenshot(path=os.path.join(L, "png", name + ".png"), omit_background=True)
            await pg.close()
        await b.close()
    print("rendered", len(JOBS), "pngs")


asyncio.run(main())
