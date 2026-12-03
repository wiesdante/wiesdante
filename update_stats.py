"""Build profile.svg: the ASCII portrait plus a neofetch-style info card.

Runs daily in GitHub Actions (.github/workflows/update.yml), standard library only.
With a token in PROFILE_TOKEN (or GITHUB_TOKEN) that can read private repos,
the stats include private repositories; without one, public repos only.
"""
import json
import os
import time
import urllib.request
from datetime import date
from html import escape
from pathlib import Path

USER = "wiesdante"
BIRTHDAY = date(2000, 5, 13)
ROOT = Path(__file__).resolve().parent
W = 62  # characters per info line

INFO = [
    ("title", f"{USER}@github"),
    ("kv", "OS", "Windows 11, Android"),
    ("kv", "Uptime", "{uptime}"),
    ("kv", "Host", "Indie / Freelance"),
    ("kv", "Kernel", "Python Dev & Unity Game Dev"),
    ("kv", "IDE", "VS Code, PyCharm, Rider"),
    ("blank",),
    ("kv", "Languages.Programming", "Python, C#, GDScript, JavaScript"),
    ("kv", "Languages.Computer", "SQL, HTML, CSS, JSON, YAML"),
    ("kv", "Languages.Real", "Turkish, English"),
    ("blank",),
    ("kv", "Engines", "Godot 4, Unity"),
    ("kv", "Tools", "Playwright, Selenium, Pandas, Electron"),
    ("kv", "Hobbies", "Gaming, building companion tools for games"),
    ("blank",),
    ("section", "Projects"),
    ("kv", "Pocket Raiders", "Godot roguelite for Android (WIP)"),
    ("kv", "Sieve", "Python scraping & data toolkit"),
    ("kv", "Phasmo Helper", "Electron overlay for Phasmophobia"),
    ("blank",),
    ("section", "Contact"),
    ("kv", "Email.Professional", "onurbilge019@gmail.com"),
    ("kv", "Email.Personal", "wiesdant3@gmail.com"),
    ("kv", "LinkedIn", "onur-bilge"),
    ("kv", "X/Twitter", "@wiesdante"),
    ("kv", "Discord", "wiesdante"),
    ("blank",),
    ("section", "GitHub Stats"),
    ("stats1",),
    ("stats2",),
    ("loc",),
]

# ---------------------------------------------------------------- data


def api(path, token):
    req = urllib.request.Request("https://api.github.com" + path)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", "profile-readme-stats")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.status, (json.loads(r.read() or b"null"))


def contributor_stats(full_name, token):
    """Weekly commits/additions/deletions per author; GitHub may need a few tries."""
    for _ in range(8):
        status, data = api(f"/repos/{full_name}/stats/contributors", token)
        if status == 200 and isinstance(data, list):
            return data
        if status == 204:
            return []
        time.sleep(5)
    return None


def fetch_stats():
    token = os.environ.get("PROFILE_TOKEN") or os.environ.get("GITHUB_TOKEN")
    _, user = api(f"/users/{USER}", token)
    repos, page = [], 1
    while True:
        path = (f"/user/repos?affiliation=owner&per_page=100&page={page}" if os.environ.get("PROFILE_TOKEN")
                else f"/users/{USER}/repos?per_page=100&page={page}")
        _, batch = api(path, token)
        repos += batch
        if len(batch) < 100:
            break
        page += 1
    repos = [r for r in repos if not r["fork"] and r["name"] != USER]
    s = {"repos": len(repos), "stars": sum(r["stargazers_count"] for r in repos),
         "followers": user["followers"], "commits": 0, "add": 0, "del": 0}
    for r in repos:
        stats = contributor_stats(r["full_name"], token)
        for c in stats or []:
            if (c.get("author") or {}).get("login", "").lower() == USER.lower():
                s["commits"] += c["total"]
                s["add"] += sum(w["a"] for w in c["weeks"])
                s["del"] += sum(w["d"] for w in c["weeks"])
    return s


def uptime(today=None):
    t = today or date.today()
    y, m, d = t.year - BIRTHDAY.year, t.month - BIRTHDAY.month, t.day - BIRTHDAY.day
    if d < 0:
        m -= 1
        prev = date(t.year, t.month, 1).toordinal() - 1
        d += date.fromordinal(prev).day
    if m < 0:
        y, m = y - 1, m + 12
    pl = lambda n, w: f"{n} {w}{'' if n == 1 else 's'}"
    return f"{pl(y, 'year')}, {pl(m, 'month')}, {pl(d, 'day')}"


# ---------------------------------------------------------------- svg

def span(cls, text):
    return f'<tspan class="{cls}">{escape(text)}</tspan>'


def kv(key, value, width=W):
    dots = width - len(key) - len(value) - 6
    return [("p", ". "), ("k", key), ("p", ":"), ("d", " " + "." * max(1, dots) + " "), ("v", value)]


def render_line(item, s):
    kind = item[0]
    if kind == "title":
        return [("t", item[1]), ("p", " " + "─" * (W - len(item[1]) - 1))]
    if kind == "section":
        return [("p", "- "), ("t", item[1]), ("p", " " + "─" * (W - len(item[1]) - 3))]
    if kind == "blank":
        return []
    if kind == "kv":
        return kv(item[1], item[2].format(uptime=uptime()))
    n = lambda v: f"{v:,}"
    if kind == "stats1":
        return kv("Repos", n(s["repos"]), 36) + [("p", " | ")] + kv("Stars", n(s["stars"]), W - 39)[1:]
    if kind == "stats2":
        return kv("Commits", n(s["commits"]), 36) + [("p", " | ")] + kv("Followers", n(s["followers"]), W - 39)[1:]
    if kind == "loc":
        a, d = n(s["add"]) + "++", n(s["del"]) + "--"
        total = n(s["add"] - s["del"])
        tail = f" ( {a}, {d} )"
        parts = kv("Lines of Code on GitHub", total, W - len(tail))
        return parts + [("p", " ( "), ("add", a), ("p", ", "), ("del", d), ("p", " )")]
    raise ValueError(kind)


def build_svg(s):
    art = json.loads((ROOT / "ascii_art.json").read_text(encoding="utf-8"))
    fs, lh, cw = 14, 18, 8.43  # font size, line height, approx char width
    pad = 24
    art_w = len("".join(t for t, _ in art[0])) * cw
    info_x = pad + art_w + 28
    width = round(info_x + W * cw + pad)
    height = pad * 2 + len(INFO) * lh
    art_top = pad + (len(INFO) - len(art)) * lh / 2

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="ConsolasFallback,Consolas,\'Courier New\',monospace" '
        f'font-size="{fs}px">',
        "<style>.k{fill:#ffa657}.v{fill:#a5d6ff}.d{fill:#616e7f}.p{fill:#8b949e}"
        ".t{fill:#e6edf3;font-weight:bold}.add{fill:#3fb950}.del{fill:#f85149}"
        "text,tspan{white-space:pre}</style>",
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12" '
        'fill="#0d1117" stroke="#30363d"/>',
    ]
    for i, runs in enumerate(art):
        y = art_top + (i + 1) * lh - 4
        parts = "".join(
            f'<tspan fill="{c}">{escape(t)}</tspan>' if c else escape(t) for t, c in runs)
        out.append(f'<text x="{pad}" y="{y:.1f}" xml:space="preserve">{parts}</text>')
    for i, item in enumerate(INFO):
        y = pad + (i + 1) * lh - 4
        parts = "".join(span(c, t) for c, t in render_line(item, s))
        if parts:
            out.append(f'<text x="{info_x:.1f}" y="{y}" xml:space="preserve">{parts}</text>')
    out.append("</svg>")
    return "\n".join(out)


if __name__ == "__main__":
    (ROOT / "profile.svg").write_text(build_svg(fetch_stats()), encoding="utf-8")
    print("profile.svg written")
