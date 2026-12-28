"""Draws profile/fish.svg: a fish tank built from the last 12 months of the contribution graph.
Every day with contributions stays as it is. The fish swims only through the empty days and eats
a small food dot in each one, then the food comes back and it loops.
Real data from the GitHub GraphQL API. Standard library only.

Mobile-first crisp typography (860x236) with locked Linear/Vercel obsidian palette:
#09090B/#0D1117 surfaces, #1E293B/30% borders, #F8FAFC primary text, #94A3B8 secondary text,
#38BDF8 cyan + #6366F1 indigo accents.

Usage: GITHUB_TOKEN=... python3 scripts/fish.py <github-user> <output.svg> [--accent "#38BDF8"]
"""
import math
import os
import sys
from collections import deque

from city import fetch, level

P, S = 15, 12            # cell pitch, cell size
GX, GY = 34, 70          # grid origin inside the panel
SPEED = 68.0             # px per second: a calm swim
SCALE = 1.45             # slightly larger fish for crisp mobile visibility
ACCENT = "#38BDF8"       # primary cyan accent (set with --accent)
INDIGO = "#6366F1"       # secondary indigo accent
SURFACE_0 = "#09090B"
SURFACE_1 = "#0D1117"
SURFACE_MID = "#0A0D14"
BORDER = "#1E293B"
TEXT_1 = "#F8FAFC"
TEXT_2 = "#94A3B8"
TEXT_3 = "#64748B"


def _hex(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _mix(a, b, t):
    ra, ga, ba = _hex(a)
    rb, gb, bb = _hex(b)
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in ((ra, rb), (ga, gb), (ba, bb)))


def palette(accent):
    """Empty-day tile + four contribution levels flowing obsidian -> indigo -> cyan."""
    return [
        "#0F172A",
        _mix(SURFACE_1, INDIGO, 0.34),
        _mix(SURFACE_1, INDIGO, 0.62),
        _mix(INDIGO, accent, 0.58),
        accent,
    ]


CELLS = palette(ACCENT)
FOOD = "#7DD3FC"
MONO = 'font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"'


def center(c, r):
    return GX + c * P + S / 2, GY + r * P + S / 2


def route_through_empty(empty, start_xy):
    """Visit every empty day, moving only through empty days where possible (shortest hops)."""
    left = set(empty)
    cur = min(left, key=lambda e: math.dist(center(*e), start_xy))
    order = [cur]
    left.discard(cur)
    while left:
        seen, q, found = {cur: None}, deque([cur]), None
        while q:
            node = q.popleft()
            if node in left:
                found = node
                break
            c, r = node
            for nb in ((c + 1, r), (c - 1, r), (c, r + 1), (c, r - 1)):
                if nb in empty and nb not in seen:
                    seen[nb] = node
                    q.append(nb)
        if found is None:  # the rest is cut off by contribution days: hop over to the nearest
            found = min(left, key=lambda e: math.dist(center(*e), center(*cur)))
            hop = [found]
        else:
            hop, node = [], found
            while node != cur:
                hop.append(node)
                node = seen[node]
            hop.reverse()
        for h in hop:
            order.append(h)
            left.discard(h)
        cur = found
    return order


def smooth(points, rc=6.5):
    """Polyline -> path with rounded corners. Returns path data, total length and the
    distance along the path where each input point is reached."""
    def qlen(a, b, c):
        n, total, prev = 12, 0.0, a
        for i in range(1, n + 1):
            t = i / n
            p = ((1 - t) ** 2 * a[0] + 2 * (1 - t) * t * b[0] + t * t * c[0], (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * b[1] + t * t * c[1])
            total += math.dist(prev, p)
            prev = p
        return total

    d = [f"M{points[0][0]:.1f} {points[0][1]:.1f}"]
    at, pos, dist = [0.0], points[0], 0.0
    for i in range(1, len(points)):
        v = points[i]
        if i == len(points) - 1:
            dist += math.dist(pos, v)
            d.append(f"L{v[0]:.1f} {v[1]:.1f}")
            at.append(dist)
            break
        a, b = points[i - 1], points[i + 1]
        lin, lout = math.dist(a, v), math.dist(v, b)
        if lin == 0 or lout == 0:
            at.append(dist)
            continue
        r = min(rc, lin / 2, lout / 2)
        p1 = (v[0] + (a[0] - v[0]) / lin * r, v[1] + (a[1] - v[1]) / lin * r)
        p2 = (v[0] + (b[0] - v[0]) / lout * r, v[1] + (b[1] - v[1]) / lout * r)
        dist += math.dist(pos, p1)
        d.append(f"L{p1[0]:.1f} {p1[1]:.1f}")
        ql = qlen(p1, v, p2)
        at.append(dist + ql / 2)
        dist += ql
        d.append(f"Q{v[0]:.1f} {v[1]:.1f} {p2[0]:.1f} {p2[1]:.1f}")
        pos = p2
    return " ".join(d), dist, at


def fish_shape():
    """Mouth at (0,0), facing +x. Sleek obsidian-compatible cyan/indigo fish."""
    return (
        f'<g><polygon points="-21,0 -32,-10 -28,0 -32,10" fill="{INDIGO}">'
        '<animateTransform attributeName="transform" type="rotate" values="-14 -21 0;14 -21 0;-14 -21 0" dur=".7s" repeatCount="indefinite"/></polygon></g>'
        f'<path d="M-15 -6 Q-10 -15 -3 -6 Z M-15 6 Q-10 15 -3 6 Z" fill="{INDIGO}" fill-opacity=".9"/>'
        '<ellipse cx="-10" cy="0" rx="12" ry="8" fill="url(#fb)"/>'
        f'<path d="M-15 -6 Q-12 0 -15 6" stroke="{TEXT_1}" stroke-opacity=".4" stroke-width="1.2" fill="none"/>'
        f'<circle cx="-5" cy="0" r="2.6" fill="{TEXT_1}"/><circle cx="-4.4" cy="0" r="1.3" fill="{SURFACE_0}"/>'
        f'<polygon points="-2,0 2.5,-1 2.5,1" fill="{SURFACE_1}">'
        '<animate attributeName="points" values="-2,0 2.5,-1 2.5,1;-3,0 2.5,-4.5 2.5,4.5;-2,0 2.5,-1 2.5,1" dur=".45s" repeatCount="indefinite"/></polygon>'
    )


def render(weeks, total):
    n = len(weeks)
    W = GX * 2 + n * P - (P - S)
    H = GY + 7 * P - (P - S) + 64
    days = {}
    for c, wk in enumerate(weeks):
        for d in wk["contributionDays"]:
            days[(c, d["weekday"])] = d["contributionCount"]
    empty = {k for k, v in days.items() if v == 0}
    active = len(days) - len(empty)

    entry = (-50.0, GY + 3 * P + S / 2)
    order = route_through_empty(empty, entry) if empty else []
    pts = [entry] + [center(*e) for e in order] + [(W + 50.0, center(*order[-1])[1] if order else entry[1])]
    path, L, at = smooth(pts)
    move = L / SPEED
    T = move + 2.5
    eaten = {}
    for i, e in enumerate(order):
        eaten.setdefault(e, at[i + 1] / SPEED / T)
    back = (move + .4) / T

    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Fish tank: a fish swims through the empty days of the contribution graph and eats the food in them.">',
         f'<defs><linearGradient id="tank" x1="0" y1="0" x2=".35" y2="1"><stop offset="0" stop-color="{SURFACE_1}"/><stop offset=".55" stop-color="{SURFACE_MID}"/><stop offset="1" stop-color="{SURFACE_0}"/></linearGradient>'
         f'<radialGradient id="aqIndigo" cx="15%" cy="15%" r="55%"><stop offset="0" stop-color="{INDIGO}" stop-opacity=".12"/><stop offset="1" stop-color="{INDIGO}" stop-opacity="0"/></radialGradient>'
         f'<radialGradient id="aqCyan" cx="85%" cy="85%" r="50%"><stop offset="0" stop-color="{ACCENT}" stop-opacity=".10"/><stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/></radialGradient>'
         f'<linearGradient id="ray" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{ACCENT}" stop-opacity=".045"/><stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/></linearGradient>'
         f'<linearGradient id="fb" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{INDIGO}"/><stop offset="1" stop-color="{ACCENT}"/></linearGradient>'
         f'<clipPath id="panel"><rect width="{W}" height="{H}" rx="18"/></clipPath></defs>',
         f'<g clip-path="url(#panel)"><rect width="{W}" height="{H}" fill="url(#tank)"/>'
         f'<rect width="{W}" height="{H}" fill="url(#aqIndigo)"/>'
         f'<rect width="{W}" height="{H}" fill="url(#aqCyan)"/>']
    for i, x in enumerate((120, 420, 700)):  # faint light rays, swaying
        o.append(f'<polygon points="{x},0 {x + 70},0 {x + 150},{H} {x + 20},{H}" fill="url(#ray)">'
                 f'<animateTransform attributeName="transform" type="translate" values="0 0;{16 - i * 8} 0;0 0" dur="{9 + i * 2}s" repeatCount="indefinite"/></polygon>')
    for i in range(9):  # subtle bubbles rising from the floor
        x = 40 + (i * 97) % (W - 80)
        bcol = ACCENT if i % 2 == 0 else INDIGO
        o.append(f'<circle cx="{x}" cy="{H + 10}" r="{1.5 + i % 3 * .7}" fill="none" stroke="{bcol}" stroke-opacity=".24">'
                 f'<animate attributeName="cy" values="{H + 10};-10" dur="{7 + i % 4 * 1.5}s" begin="{i * .9:.1f}s" repeatCount="indefinite"/></circle>')

    for (c, r), cnt in days.items():
        x, y = GX + c * P, GY + r * P
        if cnt:
            o.append(f'<rect x="{x}" y="{y}" width="{S}" height="{S}" rx="2.5" fill="{CELLS[level(cnt)]}"/>')
        else:
            o.append(f'<rect x="{x}" y="{y}" width="{S}" height="{S}" rx="2.5" fill="{BORDER}" fill-opacity=".22"/>')
    for (c, r), k in eaten.items():  # slightly larger food dots for crisp mobile visibility
        cx, cy = center(c, r)
        g = min(back + c / n * .06, .985)
        o.append(f'<circle cx="{cx}" cy="{cy}" r="2.1" fill="{FOOD}" fill-opacity=".8">'
                 f'<animate attributeName="opacity" values=".8;.8;0;0;.8;.8" keyTimes="0;{k:.4f};{k + .002:.4f};{g:.4f};{min(g + .01, .995):.4f};1" dur="{T:.2f}s" repeatCount="indefinite"/></circle>')

    motion = f'path="{path}" rotate="auto" keyPoints="0;1;1" keyTimes="0;{move / T:.4f};1" calcMode="linear" dur="{T:.2f}s" repeatCount="indefinite"'
    for i in range(1, 4):  # bubble trail
        o.append(f'<circle cx="{-34 * SCALE - i * 8}" cy="{(-1) ** i * 3}" r="{3 - i * .6}" fill="none" stroke="{ACCENT}" stroke-opacity="{.36 - i * .08:.2f}" stroke-width="1">'
                 f'<animateMotion {motion}/></circle>')
    o.append(f'<g><g transform="scale({SCALE})">{fish_shape()}</g><animateMotion {motion}/></g>')

    # large, uncrowded mobile-first header and footer (no tiny corner micro-captions)
    o.append(f'<text x="{GX}" y="44" {MONO} font-size="21" font-weight="600" fill="{ACCENT}">~/fish-tank</text>')
    o.append(f'<text x="{W - GX}" y="44" {MONO} font-size="18.5" fill="{TEXT_2}" text-anchor="end">{active} active · {len(empty)} empty</text>')
    o.append(f'<text x="{W / 2}" y="{H - 22}" {MONO} font-size="19" fill="{TEXT_2}" text-anchor="middle">{total:,} contributions · fish eats empty days only</text>')
    o.append(f'</g><rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="18" fill="none" stroke="{BORDER}" stroke-opacity=".3" stroke-width="1"/></svg>')
    return "".join(o)


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--accent" in args:
        i = args.index("--accent")
        ACCENT = args[i + 1]
        CELLS[:] = palette(ACCENT)
        del args[i:i + 2]
    login, out = args[0], args[1]
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("Set GITHUB_TOKEN")
    data = fetch(login, token)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(render(data["weeks"], data["total"]))
    print(f"wrote {out}")
