#!/usr/bin/env python3
"""
generate_stats.py — Fetches GitHub profile data via the REST API and writes
self-contained SVG stat cards into the assets/ folder.

Outputs:
  assets/stats-dark.svg   — stats card (dark theme)
  assets/stats-light.svg  — stats card (light theme)
  assets/langs-dark.svg   — language bar (dark theme)
  assets/langs-light.svg  — language bar (light theme)

Requirements:
  Python 3.9+, requests  (pip install requests)

Usage:
  GITHUB_TOKEN=ghp_... python scripts/generate_stats.py

The GitHub Actions workflow runs this automatically on a daily cron.
"""

import os, json, sys
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

OWNER = "Satyam810"
API = "https://api.github.com"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
ASSETS = Path(__file__).resolve().parent.parent / "assets"

def api(path):
    headers = {"Accept": "application/vnd.github+json"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = Request(f"{API}{path}", headers=headers)
    try:
        with urlopen(req) as r:
            return json.loads(r.read())
    except HTTPError as e:
        print(f"API error {e.code} on {path}", file=sys.stderr)
        return None

def fetch_repos():
    repos = []
    page = 1
    while True:
        data = api(f"/users/{OWNER}/repos?per_page=100&page={page}&type=owner")
        if not data:
            break
        repos.extend(data)
        if len(data) < 100:
            break
        page += 1
    return repos

def gather_stats(repos):
    public = [r for r in repos if not r.get("private") and not r.get("fork")]
    total_stars = sum(r.get("stargazers_count", 0) for r in public)

    # Languages (aggregate bytes from each repo)
    lang_bytes = defaultdict(int)
    for r in public:
        data = api(f"/repos/{OWNER}/{r['name']}/languages")
        if data:
            for lang, b in data.items():
                lang_bytes[lang] += b

    # Recent commits (last 30 days)
    since = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
    recent_commits = 0
    for r in public:
        commits = api(f"/repos/{OWNER}/{r['name']}/commits?author={OWNER}&since={since}&per_page=100")
        if commits and isinstance(commits, list):
            recent_commits += len(commits)

    return {
        "public_repos": len(public),
        "total_stars": total_stars,
        "recent_commits_30d": recent_commits,
        "languages": dict(sorted(lang_bytes.items(), key=lambda x: -x[1])),
    }

# ── SVG templates ────────────────────────────────────────────────────────────

def stats_svg(stats, dark=True):
    bg = "#0d1117" if dark else "#ffffff"
    text_primary = "#e6edf3" if dark else "#1f2328"
    text_secondary = "#8b949e" if dark else "#656d76"
    accent = "#3B82F6"
    border = "#21262d" if dark else "#d0d7de"

    items = [
        ("Public repos", str(stats["public_repos"])),
        ("Total stars", str(stats["total_stars"])),
        ("Commits (30d)", str(stats["recent_commits_30d"])),
    ]

    # Top 5 languages for the mini list
    total_bytes = sum(stats["languages"].values()) or 1
    top_langs = list(stats["languages"].items())[:5]

    rows = ""
    for i, (label, value) in enumerate(items):
        y = 48 + i * 32
        rows += f'''
    <text x="24" y="{y}" fill="{text_secondary}" font-size="13" font-family="Inter, Segoe UI, sans-serif">{label}</text>
    <text x="200" y="{y}" fill="{text_primary}" font-size="14" font-weight="600" font-family="JetBrains Mono, Consolas, monospace">{value}</text>'''

    lang_rows = ""
    for i, (lang, b) in enumerate(top_langs):
        y = 48 + i * 24
        pct = round(b / total_bytes * 100, 1)
        lang_rows += f'''
    <text x="270" y="{y}" fill="{text_secondary}" font-size="12" font-family="Inter, Segoe UI, sans-serif">{lang}</text>
    <text x="420" y="{y}" fill="{text_primary}" font-size="12" font-family="JetBrains Mono, Consolas, monospace" text-anchor="end">{pct}%</text>'''

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 460 170" width="460" height="170">
  <rect width="460" height="170" rx="6" fill="{bg}" stroke="{border}" stroke-width="1"/>
  <text x="24" y="26" fill="{accent}" font-size="11" font-weight="600" font-family="Inter, Segoe UI, sans-serif" letter-spacing="1">GITHUB STATS</text>
  {rows}
  <line x1="244" y1="16" x2="244" y2="154" stroke="{border}" stroke-width="1"/>
  {lang_rows}
</svg>'''

def langs_svg(stats, dark=True):
    bg = "#0d1117" if dark else "#ffffff"
    text_primary = "#e6edf3" if dark else "#1f2328"
    text_secondary = "#8b949e" if dark else "#656d76"
    border = "#21262d" if dark else "#d0d7de"

    colors = {
        "Python": "#3572A5", "JavaScript": "#f1e05a", "TypeScript": "#3178c6",
        "Jupyter Notebook": "#DA5B0B", "HTML": "#e34c26", "CSS": "#563d7c",
        "C++": "#f34b7d", "C": "#555555", "Dockerfile": "#384d54",
    }

    total = sum(stats["languages"].values()) or 1
    top = list(stats["languages"].items())[:8]

    bar_width = 410
    bar_y = 36
    segments = ""
    x = 24
    for lang, b in top:
        w = max(2, round(b / total * bar_width))
        c = colors.get(lang, "#8b949e")
        segments += f'<rect x="{x}" y="{bar_y}" width="{w}" height="10" rx="2" fill="{c}"/>'
        x += w

    legend = ""
    lx, ly = 24, 66
    for lang, b in top:
        pct = round(b / total * 100, 1)
        c = colors.get(lang, "#8b949e")
        legend += f'''
    <circle cx="{lx}" cy="{ly - 4}" r="4" fill="{c}"/>
    <text x="{lx + 10}" y="{ly}" fill="{text_primary}" font-size="11" font-family="Inter, Segoe UI, sans-serif">{lang} <tspan fill="{text_secondary}">{pct}%</tspan></text>'''
        lx += max(90, len(lang) * 8 + 55)
        if lx > 390:
            lx = 24
            ly += 22

    h = ly + 16
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 460 {h}" width="460" height="{h}">
  <rect width="460" height="{h}" rx="6" fill="{bg}" stroke="{border}" stroke-width="1"/>
  <text x="24" y="24" fill="#3B82F6" font-size="11" font-weight="600" font-family="Inter, Segoe UI, sans-serif" letter-spacing="1">LANGUAGES</text>
  {segments}
  {legend}
</svg>'''

# ── Medium RSS (best-effort) ─────────────────────────────────────────────────

def fetch_medium_posts():
    """Return list of dicts with title + link, max 5."""
    import xml.etree.ElementTree as ET
    url = "https://medium.com/feed/@satyamvatsa810"
    try:
        req = Request(url, headers={"User-Agent": "generate_stats/1.0"})
        with urlopen(req, timeout=15) as r:
            root = ET.fromstring(r.read())
        posts = []
        for item in root.iter("item"):
            title_el = item.find("title")
            link_el = item.find("link")
            if title_el is not None and link_el is not None:
                posts.append({"title": title_el.text, "link": link_el.text})
            if len(posts) >= 5:
                break
        return posts
    except Exception as e:
        print(f"Medium feed fetch failed: {e}", file=sys.stderr)
        return []

def update_blog_list(readme_path, posts):
    """Replace content between BLOG-POST-LIST markers."""
    start_marker = "<!-- BLOG-POST-LIST:START -->"
    end_marker = "<!-- BLOG-POST-LIST:END -->"
    try:
        content = readme_path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return
    if start_marker not in content:
        return
    lines = []
    for p in posts:
        lines.append(f"- [{p['title']}]({p['link']})")
    if not lines:
        lines = ["- *No recent posts found — check back soon.*"]
    replacement = start_marker + "\n" + "\n".join(lines) + "\n" + end_marker
    import re
    new_content = re.sub(
        re.escape(start_marker) + r".*?" + re.escape(end_marker),
        replacement,
        content,
        flags=re.DOTALL
    )
    readme_path.write_text(new_content, encoding="utf-8")
    print(f"Updated blog list with {len(posts)} posts.")

# ── Main ─────────────────────────────────────────────────────────────────────

def main():
    print("Fetching repos...")
    repos = fetch_repos()
    if not repos:
        print("No repos found or API error. Exiting.", file=sys.stderr)
        sys.exit(1)

    print(f"Found {len(repos)} repos. Gathering stats...")
    stats = gather_stats(repos)
    print(json.dumps(stats, indent=2))

    ASSETS.mkdir(exist_ok=True)

    for dark in (True, False):
        suffix = "dark" if dark else "light"
        (ASSETS / f"stats-{suffix}.svg").write_text(stats_svg(stats, dark), encoding="utf-8")
        (ASSETS / f"langs-{suffix}.svg").write_text(langs_svg(stats, dark), encoding="utf-8")
        print(f"Wrote stats-{suffix}.svg and langs-{suffix}.svg")

    # Update Medium posts in README
    print("Fetching Medium RSS feed...")
    posts = fetch_medium_posts()
    readme_path = Path(__file__).resolve().parent.parent / "README.md"
    update_blog_list(readme_path, posts)

    print("Done.")

if __name__ == "__main__":
    main()
