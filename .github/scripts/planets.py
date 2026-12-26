#!/usr/bin/env python3
"""Draw an animated planet system of your public repos: one orbit per language."""
import base64, json, os, random, sys, urllib.request
from html import escape

USER = os.environ.get("GH_USER", "mischhart-bsc")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = "assets/planets.svg"
MAX_LINES, MAX_STOPS = 5, 4
# Same colour for a language in all three graphics.
LANG_COLORS = {"Python": "#4cc9f0", "Jupyter Notebook": "#f77f00", "HTML": "#f72585",
               "TypeScript": "#b794f4", "JavaScript": "#ffd166", "OpenSCAD": "#80ed99"}
FALLBACK = "#9ca3af"


def get(url, auth=True):
    headers = {"User-Agent": "profile-maps"}
    if auth and TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        return r.read(), r.headers.get_content_type()


def fetch_repos():
    repos, page = [], 1
    while True:
        body, _ = get(f"https://api.github.com/users/{USER}/repos?per_page=100&page={page}")
        batch = json.loads(body)
        repos += batch
        if len(batch) < 100:
            return repos
        page += 1


def fetch_avatar():
    # Embedded as data: an SVG shown in a README cannot load outside files.
    try:
        body, kind = get(f"https://github.com/{USER}.png?size=120", auth=False)
        return f"data:{kind};base64,{base64.b64encode(body).decode()}"
    except OSError as e:
        print(f"avatar skipped: {e}", file=sys.stderr)
        return None


def group(repos):
    lines = {}
    for r in sorted(repos, key=lambda r: r.get("pushed_at") or "", reverse=True):
        if r.get("fork") or r.get("private") or r["name"].lower() == USER.lower() or not r.get("language"):
            continue
        lines.setdefault(r["language"], []).append(r["name"])
    ranked = sorted(lines.items(), key=lambda kv: -len(kv[1]))[:MAX_LINES]
    return [(lang, len(names), names[:MAX_STOPS]) for lang, names in ranked]


def short(name, n=19):
    return name if len(name) <= n else name[: n - 1] + "…"


def render(lines, avatar):
    w, h, cx, cy = 960, 620, 480, 335
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
         f'font-family="Segoe UI,Helvetica,Arial,sans-serif" role="img" aria-label="Planet system of {escape(USER)}\'s projects">',
         f'<rect width="{w}" height="{h}" rx="16" fill="#0b1020"/>']
    rnd = random.Random(7)
    for n in range(90):
        x, y, r = rnd.uniform(10, w - 10), rnd.uniform(10, h - 10), rnd.uniform(0.6, 1.6)
        s.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r:.1f}" fill="#cbd5e1" opacity="0.35">'
                 + (f'<animate attributeName="opacity" values="0.15;0.8;0.15" dur="{3 + n % 4}s" repeatCount="indefinite"/>' if n % 5 == 0 else "")
                 + "</circle>")
    s.append('<text x="32" y="44" fill="#f9fafb" font-size="22" font-weight="700">My project planets</text>')
    s.append('<text x="32" y="66" fill="#9ca3af" font-size="13">One orbit per language, one planet per project</text>')
    legend_x = 32
    for i, (lang, total, names) in enumerate(lines):
        rx, ry, c = 132 + i * 66, 84 + i * 39, LANG_COLORS.get(lang, FALLBACK)
        path = f"M{cx - rx} {cy} a{rx} {ry} 0 1 1 {2 * rx} 0 a{rx} {ry} 0 1 1 {-2 * rx} 0"
        s.append(f'<path d="{path}" fill="none" stroke="{c}" stroke-width="1.2" opacity="0.4"/>')
        dur = 36 + i * 14
        for k, name in enumerate(names):
            start = -dur * ((k / len(names) + i * 0.13) % 1)  # negative: already on the way
            size = 11 - k  # newest project is the biggest planet
            ring = (f'<ellipse rx="{size + 7}" ry="4" fill="none" stroke="#f9fafb" stroke-width="1.2" opacity="0.7" transform="rotate(-18)"/>'
                    if k == 0 else "")
            s.append(f'<g><circle r="{size}" fill="{c}"/><circle cx="{-size / 3:.1f}" cy="{-size / 3:.1f}" r="{size / 3:.1f}" fill="#fff" opacity="0.35"/>{ring}'
                     f'<text y="{size + 13}" fill="#e5e7eb" font-size="11" text-anchor="middle" stroke="#0b1020" stroke-width="3" paint-order="stroke">{escape(short(name))}</text>'
                     f'<animateMotion path="{path}" dur="{dur}s" begin="{start:.1f}s" repeatCount="indefinite"/></g>')
        s.append(f'<circle cx="{legend_x}" cy="{h - 22}" r="5" fill="{c}"/>'
                 f'<text x="{legend_x + 10}" y="{h - 18}" fill="#9ca3af" font-size="11">{escape(lang)} · {total}</text>')
        legend_x += 56 + len(lang) * 6.5
    s.append(f'<circle cx="{cx}" cy="{cy}" r="46" fill="#ffd166" opacity="0.25">'
             f'<animate attributeName="r" values="44;52;44" dur="4s" repeatCount="indefinite"/></circle>')
    s.append(f'<circle cx="{cx}" cy="{cy}" r="39" fill="#ffd166"/>')
    if avatar:
        s.append(f'<clipPath id="sun"><circle cx="{cx}" cy="{cy}" r="36"/></clipPath>'
                 f'<image href="{avatar}" x="{cx - 36}" y="{cy - 36}" width="72" height="72" clip-path="url(#sun)"/>')
    s.append("</svg>")
    return "\n".join(s)


if __name__ == "__main__":
    # Optional argument: a saved JSON repo list, for testing without the network.
    repos = json.load(open(sys.argv[1])) if len(sys.argv) > 1 else fetch_repos()
    lines = group(repos)
    if not lines:
        sys.exit("No public repos with a detected language; map left unchanged.")
    os.makedirs("assets", exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(render(lines, fetch_avatar()))
    print(f"wrote {OUT}: " + ", ".join(f"{l} ({t})" for l, t, _ in lines))
