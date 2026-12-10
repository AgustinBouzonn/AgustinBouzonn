#!/usr/bin/env python3
"""Genera assets/stats.svg y assets/top-langs.svg con datos públicos de GitHub.

Corre en GitHub Actions con el GITHUB_TOKEN del workflow, así que no depende
de ningún servicio externo que pueda caerse. Solo usa la biblioteca estándar.
"""
import json
import os
import sys
import urllib.request
from html import escape

USER = os.environ.get("GH_USER", "AgustinBouzonn")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = os.environ.get("OUT_DIR", "assets")

BG, TITLE, TEXT, MUTED = "#1a1b27", "#7aa2f7", "#c0caf5", "#565f89"
LANG_COLORS = {
    "Python": "#3572A5", "TypeScript": "#3178c6", "JavaScript": "#f1e05a",
    "Go": "#00ADD8", "PowerShell": "#012456", "HTML": "#e34c26", "CSS": "#663399",
    "Shell": "#89e051", "Lua": "#000080", "Rust": "#dea584", "Dockerfile": "#384d54",
}
SKIP_LANGS = {"HTML", "CSS", "Jupyter Notebook", "Dockerfile", "Makefile", "Batchfile", "VBScript"}


def api(path):
    req = urllib.request.Request(
        "https://api.github.com" + path,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "profile-stats"},
    )
    if TOKEN:
        req.add_header("Authorization", "Bearer " + TOKEN)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def collect():
    user = api(f"/users/{USER}")
    repos, page = [], 1
    while True:
        batch = api(f"/users/{USER}/repos?per_page=100&type=owner&page={page}")
        repos += batch
        if len(batch) < 100:
            break
        page += 1
    own = [r for r in repos if not r["fork"] and not r.get("archived")]
    langs = {}
    for r in own:
        for lang, size in api(f"/repos/{USER}/{r['name']}/languages").items():
            if lang not in SKIP_LANGS:
                langs[lang] = langs.get(lang, 0) + size
    try:
        commits = api(f"/search/commits?q=author:{USER}&per_page=1")["total_count"]
    except Exception:
        commits = None
    return {
        "stars": sum(r["stargazers_count"] for r in own),
        "repos": len(own),
        "followers": user["followers"],
        "commits": commits,
        "langs": sorted(langs.items(), key=lambda kv: -kv[1])[:8],
    }


def card(width, height, title, body):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">
<style>.t{{font:600 18px 'Segoe UI',Ubuntu,sans-serif;fill:{TITLE}}}.l{{font:400 14px 'Segoe UI',Ubuntu,sans-serif;fill:{TEXT}}}.v{{font:700 14px 'Segoe UI',Ubuntu,sans-serif;fill:{TEXT}}}.m{{font:400 11px 'Segoe UI',Ubuntu,sans-serif;fill:{MUTED}}}</style>
<rect width="{width}" height="{height}" rx="6" fill="{BG}"/>
<text x="25" y="35" class="t">{escape(title)}</text>
{body}
</svg>
"""


def stats_svg(d):
    rows = [("Estrellas en mis repos", d["stars"]), ("Repos propios públicos", d["repos"]), ("Seguidores", d["followers"])]
    if d["commits"] is not None:
        rows.append(("Commits públicos", d["commits"]))
    body = "".join(
        f'<text x="25" y="{70 + i * 28}" class="l">{escape(k)}</text><text x="300" y="{70 + i * 28}" class="v" text-anchor="end">{v:,}</text>'.replace(",", ".")
        for i, (k, v) in enumerate(rows)
    )
    return card(330, 70 + len(rows) * 28, "Estadísticas de GitHub", body)


def langs_svg(d):
    total = sum(s for _, s in d["langs"]) or 1
    x, bar = 25, ""
    for lang, size in d["langs"]:
        w = 280 * size / total
        bar += f'<rect x="{x:.1f}" y="52" width="{w:.1f}" height="8" fill="{LANG_COLORS.get(lang, TITLE)}"/>'
        x += w
    items = ""
    for i, (lang, size) in enumerate(d["langs"]):
        cx, cy = 25 + (i % 2) * 145, 85 + (i // 2) * 24
        items += (f'<circle cx="{cx + 5}" cy="{cy - 4}" r="5" fill="{LANG_COLORS.get(lang, TITLE)}"/>'
                  f'<text x="{cx + 15}" y="{cy}" class="l">{escape(lang)} <tspan class="m">{100 * size / total:.1f}%</tspan></text>')
    rows = (len(d["langs"]) + 1) // 2
    return card(330, 75 + rows * 24, "Lenguajes más usados", f'<clipPath id="c"><rect x="25" y="52" width="280" height="8" rx="4"/></clipPath><g clip-path="url(#c)">{bar}</g>{items}')


def main():
    data = collect() if "--sample" not in sys.argv else {
        "stars": 7, "repos": 7, "followers": 50, "commits": 1234,
        "langs": [("TypeScript", 900), ("Python", 600), ("Go", 400), ("JavaScript", 100), ("PowerShell", 50)],
    }
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "stats.svg"), "w", encoding="utf-8") as f:
        f.write(stats_svg(data))
    with open(os.path.join(OUT, "top-langs.svg"), "w", encoding="utf-8") as f:
        f.write(langs_svg(data))
    print(json.dumps({k: v for k, v in data.items() if k != "langs"}))


if __name__ == "__main__":
    main()
