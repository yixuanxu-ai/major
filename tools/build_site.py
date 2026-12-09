#!/usr/bin/env python3
"""web/ -> site/ : the same pages as the live server, as plain static files (for GitHub Pages).
   /  -> index.html     /chat/ -> chat/index.html     /paper/ -> paper/index.html     /api/ -> api/index.html     /blog/ is copied as it is (tools/build_blog.py)
The static chat page has no engine of its own: js/api.js reads config.json ("the current link") and talks to that backend."""
import os, shutil
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, S = f"{ROOT}/web", f"{ROOT}/site"
shutil.rmtree(S, ignore_errors=True); os.makedirs(S)
for d in ("css", "js", "assets", "fonts", "blog"):
    shutil.copytree(f"{W}/{d}", f"{S}/{d}")
for f in ("index.html", "favicon.svg", "favicon.png", "config.json"):
    shutil.copy(f"{W}/{f}", f"{S}/{f}")
for src, dst in (("chat.html", "chat"), ("paper.html", "paper"), ("api.html", "api")):
    os.makedirs(f"{S}/{dst}"); shutil.copy(f"{W}/{src}", f"{S}/{dst}/index.html")
open(f"{S}/.nojekyll", "w").close()
print("site/ built:", sum(len(fs) for _, _, fs in os.walk(S)), "files")
