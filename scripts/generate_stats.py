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
  Python 3.9+ (stdlib only)

Usage:
  GITHUB_TOKEN=ghp_... python scripts/generate_stats.py

The GitHub Actions workflow runs this automatically on a daily cron.
"""

import os
import json
import sys
import re
import xml.etree.ElementTree as ET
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

    lang_bytes = defaultdict(int)
    aiml_repos = 0
    for r in public:
        data = api(f"/repos/{OWNER}/{r['name']}/languages")
        if data:
            for lang, b in data.items():
                lang_bytes[lang] += b
            if "Python" in data or "Jupyter Notebook" in data:
                aiml_repos += 1

    # Recent commits (last 90 days) across non-empty repos
    since = (datetime.now(timezone.utc) - timedelta(days=90)).isoformat()
    recent_commits_90d = 0
    for r in public:
        if r.get("size", 0) == 0:
            continue
        commits = api(
            f"/repos/{OWNER}/{r['name']}/commits?author={OWNER}&since={since}&per_page=100"
        )
        if commits and isinstance(commits, list):
            recent_commits_90d += len(commits)

    pushed_dates = [r.get("pushed_at", "") for r in public if r.get("pushed_at")]
    latest_push = "—"
    if pushed_dates:
        latest_dt = datetime.fromisoformat(max(pushed_dates).replace("Z", "+00:00"))
        latest_push = latest_dt.strftime("%b %d, %Y")

    return {
        "public_repos": len(public),
        "aiml_repos": aiml_repos,
        "recent_commits_90d": recent_commits_90d,
        "latest_push": latest_push,
        "languages": dict(sorted(lang_bytes.items(), key=lambda x: -x[1])),
    }


def stats_svg(stats, dark=True):
    bg = "#0b1220" if dark else "#f8fafc"
    cell_bg = "#0f172a" if dark else "#ffffff"
    text_primary = "#f8fafc" if dark else "#0f172a"
    text_secondary = "#94a3b8" if dark else "#64748b"
    accent = "#10B981" if dark else "#059669"
    border = "#1e293b" if dark else "#e2e8f0"

    cards = [
        ("PUBLIC REPOS", str(stats["public_repos"]), 24, 42),
        ("PYTHON / ML REPOS", str(stats["aiml_repos"]), 230, 42),
        ("COMMITS (90D)", str(stats["recent_commits_90d"]), 24, 110),
        ("LATEST PUSH", stats["latest_push"], 230, 110),
    ]

    cells = ""
    for label, val, x, y in cards:
        font_sz = "22" if len(val) <= 6 else "16"
        val_y = y + 40 if len(val) <= 6 else y + 38
        cells += f'''
  <rect x="{x}" y="{y}" width="188" height="54" rx="6" fill="{cell_bg}" stroke="{border}" stroke-width="1"/>
  <text x="{x + 14}" y="{y + 18}" fill="{text_secondary}" font-size="10" font-weight="600" letter-spacing="0.6" font-family="JetBrains Mono, Consolas, monospace">{label}</text>
  <text x="{x + 14}" y="{val_y}" fill="{text_primary}" font-size="{font_sz}" font-weight="700" font-family="JetBrains Mono, Consolas, monospace">{val}</text>'''

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 442 184" width="442" height="184">
  <defs>
    <style>
      @media (prefers-reduced-motion: reduce) {{ .live {{ animation: none !important; }} }}
      .live {{ animation: livePulse 2.8s ease-in-out infinite; }}
      @keyframes livePulse {{ 0%, 100% {{ opacity: 0.35; }} 50% {{ opacity: 1; }} }}
    </style>
  </defs>
  <rect width="442" height="184" rx="8" fill="{bg}" stroke="{border}" stroke-width="1"/>
  <circle class="live" cx="28" cy="23" r="3.5" fill="{accent}"/>
  <text x="38" y="27" fill="{accent}" font-size="11" font-weight="600" font-family="JetBrains Mono, Consolas, monospace" letter-spacing="1">ACTIVITY</text>
  {cells}
</svg>'''


def langs_svg(stats, dark=True):
    bg = "#0b1220" if dark else "#f8fafc"
    text_primary = "#f8fafc" if dark else "#0f172a"
    text_secondary = "#94a3b8" if dark else "#64748b"
    accent = "#06B6D4" if dark else "#0891b2"
    border = "#1e293b" if dark else "#e2e8f0"

    colors = {
        "Python": "#10B981",
        "JavaScript": "#f59e0b",
        "TypeScript": "#06B6D4",
        "Jupyter Notebook": "#fb923c",
        "HTML": "#f43f5e",
        "CSS": "#8B5CF6",
        "C++": "#ec4899",
        "Other": "#64748b",
    }

    total = sum(stats["languages"].values()) or 1
    major = []
    other_bytes = 0
    for lang, b in stats["languages"].items():
        if (b / total * 100) >= 1.0 and len(major) < 5:
            major.append((lang, b))
        else:
            other_bytes += b
    if other_bytes > 0:
        major.append(("Other", other_bytes))

    bar_w = 394
    segments = ""
    x = 24
    for i, (lang, b) in enumerate(major):
        w = bar_w - (x - 24) if i == len(major) - 1 else max(4, round(b / total * bar_w))
        c = colors.get(lang, "#8b949e")
        segments += f'<rect x="{x}" y="42" width="{w}" height="10" fill="{c}"/>'
        x += w

    legend = ""
    for i, (lang, b) in enumerate(major):
        pct = round(b / total * 100, 1)
        c = colors.get(lang, "#8b949e")
        col = i % 2
        row = i // 2
        lx = 24 if col == 0 else 230
        ly = 84 + row * 32
        legend += f'''
  <circle cx="{lx + 5}" cy="{ly - 4}" r="4.5" fill="{c}"/>
  <text x="{lx + 16}" y="{ly}" fill="{text_primary}" font-size="12" font-family="Inter, Segoe UI, sans-serif">{lang}</text>
  <text x="{lx + 186}" y="{ly}" fill="{text_secondary}" font-size="12" font-family="JetBrains Mono, Consolas, monospace" text-anchor="end">{pct}%</text>'''

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 442 184" width="442" height="184">
  <defs>
    <style>
      @media (prefers-reduced-motion: reduce) {{ .bar-fill {{ animation: none !important; }} }}
      .bar-fill {{
        transform-origin: 24px 42px;
        animation: growBar 1.1s cubic-bezier(0.22, 1, 0.36, 1) forwards;
      }}
      @keyframes growBar {{
        from {{ transform: scaleX(0); }}
        to {{ transform: scaleX(1); }}
      }}
    </style>
    <clipPath id="bar-clip">
      <rect x="24" y="42" width="394" height="10" rx="5"/>
    </clipPath>
  </defs>
  <rect width="442" height="184" rx="8" fill="{bg}" stroke="{border}" stroke-width="1"/>
  <text x="24" y="27" fill="{accent}" font-size="11" font-weight="600" font-family="JetBrains Mono, Consolas, monospace" letter-spacing="1">LANGUAGES</text>
  <g clip-path="url(#bar-clip)">
    <g class="bar-fill">
      {segments}
    </g>
  </g>
  {legend}
</svg>'''


def fetch_medium_posts():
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
                clean_link = link_el.text.split("?")[0]
                posts.append({"title": title_el.text, "link": clean_link})
            if len(posts) >= 3:
                break
        return posts
    except Exception as e:
        print(f"Medium feed fetch failed: {e}", file=sys.stderr)
        return []


def update_blog_list(readme_path, posts):
    start_marker = "<!-- BLOG-POST-LIST:START -->"
    end_marker = "<!-- BLOG-POST-LIST:END -->"
    try:
        content = readme_path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return
    if start_marker not in content or not posts:
        return
    lines = [f"- [{p['title']}]({p['link']})" for p in posts]
    replacement = start_marker + "\n" + "\n".join(lines) + "\n" + end_marker
    new_content = re.sub(
        re.escape(start_marker) + r".*?" + re.escape(end_marker),
        replacement,
        content,
        flags=re.DOTALL,
    )
    readme_path.write_text(new_content, encoding="utf-8")
    print(f"Updated blog list with {len(posts)} posts.")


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

    posts = fetch_medium_posts()
    readme_path = Path(__file__).resolve().parent.parent / "README.md"
    update_blog_list(readme_path, posts)
    print("Done.")


if __name__ == "__main__":
    main()
