#!/usr/bin/env python3
"""docs/WHITEPAPER.md -> web/paper.html (same look as the landing page). Run after editing the paper."""
import os, re
import markdown
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
md = open(f"{ROOT}/docs/WHITEPAPER.md").read()
body = markdown.markdown(md, extensions=["tables", "fenced_code", "sane_lists"])
body = body.replace('src="benchmarks.png"', 'src="../assets/benchmarks.png"')
html = f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<script>if (!location.pathname.endsWith('/')) location.replace(location.pathname + '/' + location.search + location.hash)</script>
<title>Major: white paper</title><meta name="theme-color" content="#000000">
<link rel="icon" href="../favicon.svg" type="image/svg+xml"><script src="../js/theme.js"></script><link rel="stylesheet" href="../css/landing.css"><link rel="stylesheet" href="../css/paper.css"><link rel="stylesheet" href="../css/soft.css"></head>
<body>
<header class="nav"><div class="wrap"><a href="../" aria-label="Major"><img src="../assets/logo/wordmark-major-white.svg" alt="Major"></a>
<nav class="links"><a href="../#specs">Specs</a><a href="../#how">How it works</a><a href="../api/">API</a><a href="./" class="on">Paper</a><a href="../blog/">Blog</a><a class="btn" href="../chat/">Open chat</a></nav></div></header>
<main class="wrap paper">{body}</main>
<div class="wrap"><footer><span>Major is an AI and can make mistakes.</span><span>Technical report</span></footer></div>
</body></html>'''
open(f"{ROOT}/web/paper.html", "w").write(html)
print("web/paper.html", len(html), "bytes")
