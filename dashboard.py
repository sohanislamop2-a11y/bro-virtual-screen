#!/usr/bin/env python3
"""Local dashboard HTML banay: status, RAM, last screenshot, diary tail.
Local only — public server na."""
import os, html
BASE = os.path.dirname(os.path.abspath(__file__))

def main():
    mem = {}
    for line in open("/proc/meminfo"):
        if ":" in line:
            k, v = line.split(":", 1)
            mem[k] = int(v.split()[0]) // 1024
    diary = []
    dpath = os.path.join(BASE, "work-diary.log")
    if os.path.exists(dpath):
        diary = open(dpath).readlines()[-15:]
    theme = "light"
    tpath = os.path.join(BASE, "theme.txt")
    if os.path.exists(tpath):
        theme = open(tpath).read().strip() or "light"
    bg = "#20242c" if theme == "dark" else "#e8ecf1"
    fg = "#e8ecf1" if theme == "dark" else "#20242c"
    version = open(os.path.join(BASE, "VERSION")).read().strip() \
        if os.path.exists(os.path.join(BASE, "VERSION")) else "?"
    page = f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<title>Bro Virtual Screen Dashboard</title></head>
<body style="background:{bg};color:{fg};font-family:sans-serif;padding:20px">
<h1>Bro Virtual Screen Dashboard v{version}</h1>
<p>RAM available: {mem.get('MemAvailable',0)} MB / {mem.get('MemTotal',0)} MB</p>
<p>Theme: {theme} | Local only, public na</p>
<h2>Last screenshot</h2>
<img src="proof/ready.png" style="max-width:900px;border:2px solid {fg}">
<h2>Work diary (last 15)</h2>
<pre>{html.escape(''.join(diary))}</pre>
</body></html>"""
    out = os.path.join(BASE, "dashboard.html")
    with open(out, "w") as f:
        f.write(page)
    print(f"dashboard {out} theme={theme} RAM={mem.get('MemAvailable',0)}MB")

if __name__ == "__main__":
    main()
