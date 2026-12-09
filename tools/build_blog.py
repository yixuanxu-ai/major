#!/usr/bin/env python3
"""docs/blog/*.md -> web/blog/index.html (the list) and web/blog/<post>/index.html. Run after adding or editing a post.
Each post starts with title, date, image (web/assets/blog/<image>.jpg, 1600 x 900) and summary."""
import glob, html, os, shutil
from datetime import datetime
import markdown
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT, SITE = f"{ROOT}/web/blog", "https://yixuanxu-ai.github.io/major"


def page(up, title, desc, image, path, main):
    t, d = html.escape(title), html.escape(desc)
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<script>if (!location.pathname.endsWith('/')) location.replace(location.pathname + '/' + location.search + location.hash)</script>
<title>{t}</title><meta name="theme-color" content="#000000"><meta name="description" content="{d}">
<meta property="og:title" content="{t}"><meta property="og:description" content="{d}"><meta property="og:url" content="{SITE}/{path}"><meta property="og:image" content="{SITE}/assets/blog/{image}.jpg"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{up}favicon.svg" type="image/svg+xml"><script src="{up}js/theme.js"></script><link rel="stylesheet" href="{up}css/landing.css"><link rel="stylesheet" href="{up}css/paper.css"><link rel="stylesheet" href="{up}css/blog.css"><link rel="stylesheet" href="{up}css/soft.css"></head>
<body>
<header class="nav"><div class="wrap"><a href="{up}" aria-label="Major"><img src="{up}assets/logo/wordmark-major-white.svg" alt="Major"></a>
<nav class="links"><a href="{up}#specs">Specs</a><a href="{up}#how">How it works</a><a href="{up}api/">API</a><a href="{up}paper/">Paper</a><a href="{up}blog/" class="on">Blog</a><a class="btn" href="{up}chat/">Open chat</a></nav></div></header>
{main}
<div class="wrap"><footer><span>Major is an AI and can make mistakes.</span><a href="{up}blog/">Blog</a></footer></div>
</body></html>'''


posts = []
for f in glob.glob(f"{ROOT}/docs/blog/*.md"):
    _, head, body = open(f).read().split("---\n", 2)
    p = dict(line.split(": ", 1) for line in head.strip().splitlines())
    p.update(slug=os.path.basename(f)[:-3], body=body, when=datetime.strptime(p["date"], "%d %B %Y"))
    posts.append(p)
posts.sort(key=lambda p: p["when"], reverse=True)

shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
cards = ""
for p in posts:
    t, stamp = html.escape(p["title"]), f'<time datetime="{p["when"]:%Y-%m-%d}">{p["date"]}</time>'
    cards += f'''<a class="post" href="{p["slug"]}/"><img src="../assets/blog/{p["image"]}.jpg" alt="" width="1600" height="900">{stamp}<h2>{t}</h2><p>{html.escape(p["summary"])}</p></a>\n'''
    body = markdown.markdown(p["body"], extensions=["tables", "fenced_code", "sane_lists"]).replace("<table>", '<div class="tbl"><table>').replace("</table>", "</table></div>")
    os.makedirs(f"{OUT}/{p['slug']}")
    open(f"{OUT}/{p['slug']}/index.html", "w").write(page("../../", p["title"], p["summary"], p["image"], f"blog/{p['slug']}/",
        f'<main class="wrap paper article">{stamp}<h1>{t}</h1><img class="hero-img" src="../../assets/blog/{p["image"]}.jpg" alt="" width="1600" height="900">\n{body}</main>'))
open(f"{OUT}/index.html", "w").write(page("../", "Major: blog", "News about the Major models.", posts[0]["image"], "blog/", f'<main class="wrap blog"><h1>Blog</h1><div class="posts">\n{cards}</div></main>'))
print("web/blog:", ", ".join(p["slug"] for p in posts))
