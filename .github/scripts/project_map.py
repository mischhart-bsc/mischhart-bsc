#!/usr/bin/env python3
"""Animated network of your public repos. Size = stars, links = shared topic or language."""
import json, math, os, random, sys, zlib
from html import escape
from planets import USER, fetch_avatar, fetch_repos, short

OUT = "assets/project-map.svg"
MAX_NODES = 18
W, H = 960, 600
CX, CY = W / 2, 335
COLORS = {"Python": "#4cc9f0", "Jupyter Notebook": "#f77f00", "HTML": "#f72585",
          "TypeScript": "#b794f4", "JavaScript": "#ffd166", "Java": "#80ed99"}
GREY = "#9ca3af"


def pick(repos):
    own = [r for r in repos if not r.get("fork") and not r.get("private")
           and r["name"].lower() != USER.lower()]
    own.sort(key=lambda r: r.get("pushed_at") or "", reverse=True)
    return own[:MAX_NODES]


def links(repos):
    """Each repo links to up to two related ones; a shared topic beats a shared language."""
    edges = set()
    for i, a in enumerate(repos):
        scored = []
        for j, b in enumerate(repos):
            if i == j:
                continue
            topics = len(set(a.get("topics") or []) & set(b.get("topics") or []))
            same = bool(a.get("language")) and a.get("language") == b.get("language")
            if topics or same:
                scored.append((-(topics * 2 + same), (j - i) % len(repos), j))
        for *_, j in sorted(scored)[:2]:
            edges.add((min(i, j), max(i, j)))
    return sorted(edges)


def layout(repos, edges):
    """Small force layout, seeded by the repo names so the map stays stable between runs."""
    rnd = random.Random(zlib.crc32("".join(sorted(r["name"] for r in repos)).encode()))
    pos = [[CX + rnd.uniform(-300, 300), CY + rnd.uniform(-190, 190)] for _ in repos]
    for step in range(500):
        heat = 12 * (1 - step / 500) + 0.5
        move = [[0.0, 0.0] for _ in repos]
        for i, (x, y) in enumerate(pos):
            for j, (u, v) in enumerate(pos):
                if i != j:
                    dx, dy = x - u, y - v
                    d2 = dx * dx + dy * dy + 0.01
                    move[i][0] += dx * 2600 / d2
                    move[i][1] += dy * 2600 / d2
            move[i][0] += (CX - x) * 0.025
            move[i][1] += (CY - y) * 0.06
        for i, j in edges:
            dx, dy = pos[j][0] - pos[i][0], pos[j][1] - pos[i][1]
            for k, d in enumerate((dx, dy)):
                move[i][k] += d * 0.045
                move[j][k] -= d * 0.045
        for p, (mx, my) in zip(pos, move):
            length = math.hypot(mx, my) or 1
            p[0] += mx / length * min(length, heat)
            p[1] += my / length * min(length, heat)
        # Keep labels apart, clear of the avatar, and inside the card.
        for i, p in enumerate(pos):
            for q in pos[i + 1:]:
                dx, dy = p[0] - q[0], p[1] - q[1]
                if abs(dx) < 130 and abs(dy) < 52:
                    push = (52 - abs(dy)) / 2 * (1 if dy >= 0 else -1)
                    p[1] += push * 0.5
                    q[1] -= push * 0.5
                    p[0] += 2 if dx >= 0 else -2
                    q[0] -= 2 if dx >= 0 else -2
            dx, dy = p[0] - CX, p[1] - CY
            d = math.hypot(dx, dy) or 1
            if d < 95:
                p[0], p[1] = CX + dx / d * 95, CY + dy / d * 95
            p[0] = min(max(p[0], 80), W - 80)
            p[1] = min(max(p[1], 110), H - 55)
    return pos


def render(repos, edges, pos, avatar):
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
         f'font-family="Segoe UI,Helvetica,Arial,sans-serif" role="img" aria-label="Project network of {escape(USER)}">',
         f'<rect width="{W}" height="{H}" rx="16" fill="#111827"/>',
         '<text x="32" y="44" fill="#f9fafb" font-size="22" font-weight="700">My project constellation</text>',
         '<text x="32" y="66" fill="#9ca3af" font-size="13">Bigger dots have more stars. Links mean a shared language or topic.</text>']
    color = lambda r: COLORS.get(r.get("language"), GREY)
    for x, y in pos:
        s.append(f'<line x1="{CX}" y1="{CY}" x2="{x:.0f}" y2="{y:.0f}" stroke="#374151" stroke-width="1" opacity="0.5"/>')
    for n, (i, j) in enumerate(edges):
        (x1, y1), (x2, y2), c = pos[i], pos[j], color(repos[i])
        mx, my = (x1 + x2) / 2 + (y1 - y2) * 0.12, (y1 + y2) / 2 + (x2 - x1) * 0.12
        d = f"M{x1:.0f} {y1:.0f} Q{mx:.0f} {my:.0f} {x2:.0f} {y2:.0f}"
        s.append(f'<path d="{d}" fill="none" stroke="{c}" stroke-width="1.5" opacity="0.55"/>')
        s.append(f'<circle r="3" fill="{c}" opacity="0"><set attributeName="opacity" to="1" begin="{n % 7 * 0.5}s"/>'
                 f'<animateMotion path="{d}" dur="{3 + n % 4}s" begin="{n % 7 * 0.5}s" repeatCount="indefinite"/></circle>')
    for n, (r, (x, y)) in enumerate(zip(repos, pos)):
        stars = r.get("stargazers_count", 0)
        rad = min(9 + 4 * math.sqrt(stars), 24)
        s.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{rad:.1f}" fill="{color(r)}" stroke="#111827" stroke-width="2">'
                 f'<animate attributeName="r" values="{rad:.1f};{rad + 2:.1f};{rad:.1f}" dur="{3 + n % 3}s" repeatCount="indefinite"/></circle>')
        s.append(f'<text x="{x:.0f}" y="{y + rad + 14:.0f}" fill="#e5e7eb" font-size="11" text-anchor="middle" '
                 f'stroke="#111827" stroke-width="3" paint-order="stroke">{escape(short(r["name"], 22))}'
                 f'{f" ★{stars}" if stars else ""}</text>')
    s.append(f'<circle cx="{CX}" cy="{CY}" r="40" fill="#111827" stroke="#f9fafb" stroke-width="4"/>')
    if avatar:
        s.append(f'<clipPath id="me"><circle cx="{CX}" cy="{CY}" r="36"/></clipPath>'
                 f'<image href="{avatar}" x="{CX - 36}" y="{CY - 36}" width="72" height="72" clip-path="url(#me)"/>')
    used = sorted({r.get("language") or "Other" for r in repos})
    x = 32
    for lang in used:
        s.append(f'<circle cx="{x}" cy="{H - 22}" r="5" fill="{COLORS.get(lang, GREY)}"/>'
                 f'<text x="{x + 10}" y="{H - 18}" fill="#9ca3af" font-size="11">{escape(lang)}</text>')
        x += 34 + len(lang) * 6.5
    s.append("</svg>")
    return "\n".join(s)


if __name__ == "__main__":
    repos = pick(json.load(open(sys.argv[1])) if len(sys.argv) > 1 else fetch_repos())
    if not repos:
        sys.exit("No public repos found; map left unchanged.")
    edges = links(repos)
    os.makedirs("assets", exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(render(repos, edges, layout(repos, edges), fetch_avatar()))
    print(f"wrote {OUT}: {len(repos)} repos, {len(edges)} links")
