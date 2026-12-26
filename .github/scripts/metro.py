#!/usr/bin/env python3
"""Draw an animated metro map of your public repos: one line per language."""
import base64, json, os, sys, urllib.request
from html import escape

USER = os.environ.get("GH_USER", "mischhart-bsc")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = "assets/metro.svg"
MAX_LINES, MAX_STOPS = 6, 4
# Same colour for a language in all three graphics.
LANG_COLORS = {"Python": "#4cc9f0", "Jupyter Notebook": "#f77f00", "HTML": "#f72585",
               "TypeScript": "#b794f4", "JavaScript": "#ffd166", "OpenSCAD": "#80ed99"}
FALLBACK = "#9ca3af"


def get(url, auth=True):
    headers = {"User-Agent": "metro-map"}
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
    w, top, gap = 1100, 130, 84
    rows = max((len(lines) + 1) // 2, 2)
    h = top + gap * (rows - 1) + 70
    mid = top + gap * (rows - 1) / 2
    hub = w / 2
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
         f'font-family="Segoe UI,Helvetica,Arial,sans-serif" role="img" aria-label="Metro map of {escape(USER)}\'s projects">',
         f'<rect width="{w}" height="{h}" rx="16" fill="#111827"/>',
         f'<text x="32" y="44" fill="#f9fafb" font-size="22" font-weight="700">All lines lead to {escape(USER)}</text>',
         '<text x="32" y="66" fill="#9ca3af" font-size="13">Languages are the lines, projects are the stops</text>']
    sides = [lines[0::2], lines[1::2]]  # left, right
    for side, group_ in enumerate(sides):
        flip = (lambda x: x) if side == 0 else (lambda x: w - x)
        offset = (rows - len(group_)) * gap / 2
        for j, (lang, total, names) in enumerate(group_):
            i = j * 2 + side
            y, c = top + offset + gap * j, LANG_COLORS.get(lang, FALLBACK)
            path = (f"M{flip(40)} {y} H{flip(430)} "
                    f"C{flip(490)} {y} {flip(480)} {mid} {hub} {mid}")
            s.append(f'<path id="l{i}" d="{path}" fill="none" stroke="{c}" stroke-width="7" stroke-linecap="round"/>')
            for k, name in enumerate(names):
                x = flip(190 + k * 72)
                ly = y - 16 if k % 2 else y + 27  # alternate so names do not collide
                s.append(f'<circle cx="{x}" cy="{y}" r="7" fill="#111827" stroke="#f9fafb" stroke-width="3"/>')
                s.append(f'<text x="{x}" y="{ly}" fill="#e5e7eb" font-size="11" text-anchor="middle">{escape(short(name, 20))}</text>')
            dur = 7 + i * 1.1
            for car in range(3):
                fill = "#f9fafb" if car == 0 else c
                s.append(f'<g opacity="0"><rect x="-9" y="-6" width="18" height="12" rx="4" fill="{fill}" stroke="#111827" stroke-width="2"/>'
                         f'<set attributeName="opacity" to="1" begin="{car * 0.3:.1f}s"/>'
                         f'<animateMotion dur="{dur:.1f}s" begin="{car * 0.3:.1f}s" repeatCount="indefinite" rotate="auto">'
                         f'<mpath href="#l{i}"/></animateMotion></g>')
            px = flip(82)
            s.append(f'<rect x="{px - 62}" y="{y - 13}" width="124" height="26" rx="13" fill="{c}"/>'
                     f'<text x="{px}" y="{y + 4}" fill="#111827" font-size="11" font-weight="700" text-anchor="middle">'
                     f'{escape(short(lang, 16))} · {total}</text>')
    s.append(f'<circle cx="{hub}" cy="{mid}" r="42" fill="#111827" stroke="#f9fafb" stroke-width="5"/>')
    if avatar:
        s.append(f'<clipPath id="face"><circle cx="{hub}" cy="{mid}" r="37"/></clipPath>'
                 f'<image href="{avatar}" x="{hub - 37}" y="{mid - 37}" width="74" height="74" clip-path="url(#face)"/>')
    s.append(f'<rect x="{hub - 72}" y="{mid + 50}" width="144" height="24" rx="12" fill="#f9fafb"/>'
             f'<text x="{hub}" y="{mid + 66}" fill="#111827" font-size="12" font-weight="700" text-anchor="middle">@{escape(short(USER, 18))}</text>')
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
