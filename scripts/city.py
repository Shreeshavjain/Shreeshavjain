"""Draws profile/city-3d.svg: the last 12 months of contributions as an animated 3D city,
with stars, forks, repos, top languages, commits, PRs and streaks. Real data from the GitHub
GraphQL API. Standard library only.

Restyled in a Linear/Vercel obsidian palette (#09090B/#0D1117 surfaces, #1E293B/30% borders,
#F8FAFC primary text, #94A3B8 secondary text, #38BDF8 cyan + #6366F1 indigo accents).

Usage: GITHUB_TOKEN=... python3 scripts/city.py <github-user> <output.svg> [--accent "#38BDF8"]
"""
import datetime as dt
import json
import math
import os
import sys
import urllib.request

ACCENT = "#38BDF8"     # primary cyan accent (set with --accent)
INDIGO = "#6366F1"     # secondary indigo accent
SURFACE_0 = "#09090B"
SURFACE_1 = "#0D1117"
BORDER = "#1E293B"
TEXT_1 = "#F8FAFC"
TEXT_2 = "#94A3B8"
TEXT_3 = "#64748B"

QUERY = """
query($login: String!, $after: String) {
  user(login: $login) {
    name
    login
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100, after: $after) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes {
        stargazerCount
        forkCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name color } } }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { contributionCount weekday date } }
      }
    }
  }
}
"""


def fetch(login, token):
    repos, after, user = [], None, None
    while True:
        body = json.dumps({"query": QUERY, "variables": {"login": login, "after": after}}).encode()
        req = urllib.request.Request("https://api.github.com/graphql", data=body, headers={
            "Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "profile-city"})
        data = json.load(urllib.request.urlopen(req, timeout=60))
        if data.get("errors"):
            raise SystemExit(f"GitHub API error: {data['errors']}")
        user = data["data"]["user"]
        page = user["repositories"]
        repos += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            break
        after = page["pageInfo"]["endCursor"]
    cc = user["contributionsCollection"]
    weeks = cc["contributionCalendar"]["weeks"]
    langs = {}
    for r in repos:
        for e in r["languages"]["edges"]:
            n = e["node"]["name"]
            size, color = langs.get(n, (0, e["node"]["color"] or "#64748B"))
            langs[n] = (size + e["size"], color)
    days = [d for w in weeks for d in w["contributionDays"]]
    best, run = 0, 0
    for d in days:
        run = run + 1 if d["contributionCount"] else 0
        best = max(best, run)
    peak = max(days, key=lambda d: d["contributionCount"])
    return {
        "name": user["name"] or user["login"],
        "weeks": weeks,
        "total": cc["contributionCalendar"]["totalContributions"],
        "commits": cc["totalCommitContributions"],
        "prs": cc["totalPullRequestContributions"],
        "issues": cc["totalIssueContributions"],
        "stars": sum(r["stargazerCount"] for r in repos),
        "forks": sum(r["forkCount"] for r in repos),
        "repos": user["repositories"]["totalCount"],
        "streak": best,
        "active": sum(1 for d in days if d["contributionCount"]),
        "peak": peak,
        "langs": sorted(langs.items(), key=lambda kv: -kv[1][0]),
    }


def level(cnt):
    return 0 if cnt == 0 else 1 if cnt < 3 else 2 if cnt < 6 else 3 if cnt < 10 else 4


FONT = 'font-family="Segoe UI,Helvetica,Arial,sans-serif"'
MONO = 'font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"'


def countup(x, y, value, begin, size, fill, anchor="start", weight=800, suffix=""):
    """Number that counts up from 0 to value. SMIL <set> swaps a few text frames."""
    steps = max(2, min(16, value + 1))
    out = []
    for k in range(steps):
        frac = 1 - (1 - k / (steps - 1)) ** 3  # ease out
        v = round(value * frac)
        t = begin + k * .07
        nxt = f'<set attributeName="opacity" to="0" begin="{t + .07:.2f}s"/>' if k < steps - 1 else ""
        out.append(f'<text x="{x}" y="{y}" {FONT} font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}" opacity="0">'
                   f'{v:,}{suffix}<set attributeName="opacity" to="1" begin="{t:.2f}s"/>{nxt}</text>')
    return "".join(out)


def appear(inner, begin, dy=14):
    return (f'<g opacity="0"><animate attributeName="opacity" from="0" to="1" begin="{begin:.2f}s" dur=".5s" fill="freeze"/>'
            f'<animateTransform attributeName="transform" type="translate" from="0 {dy}" to="0 0" begin="{begin:.2f}s" dur=".5s" fill="freeze"/>{inner}</g>')


def render(d):
    W, H = 1200, 720
    weeks = d["weeks"]
    n = len(weeks)
    wx, wy, dx, dy = 11.2, 6.5, -11.2, 6.5  # one week step, one weekday step (isometric)
    ox, oy, HMAX = 236, 238, 118
    mx = max(c["contributionCount"] for w in weeks for c in w["contributionDays"]) or 1
    cells = [(c, day["weekday"], day["contributionCount"], day["date"]) for c, w in enumerate(weeks) for day in w["contributionDays"]]
    cells.sort(key=lambda e: (e[0] + e[1], e[0]))

    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
         f'<defs><linearGradient id="sky" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{SURFACE_1}"/>'
         f'<stop offset=".55" stop-color="#0B0D12"/><stop offset="1" stop-color="{SURFACE_0}"/></linearGradient>'
         f'<radialGradient id="glowCyan" cx="78%" cy="18%" r="48%"><stop offset="0" stop-color="{ACCENT}" stop-opacity=".12"/>'
         f'<stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/></radialGradient>'
         f'<radialGradient id="glowIndigo" cx="18%" cy="22%" r="52%"><stop offset="0" stop-color="{INDIGO}" stop-opacity=".14"/>'
         f'<stop offset="1" stop-color="{INDIGO}" stop-opacity="0"/></radialGradient>'
         f'<radialGradient id="glowFloor" cx="42%" cy="82%" r="48%"><stop offset="0" stop-color="{ACCENT}" stop-opacity=".07"/>'
         f'<stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/></radialGradient>'
         f'<linearGradient id="shoot" x1="0" x2="1"><stop offset="0" stop-color="{ACCENT}" stop-opacity="0"/><stop offset="1" stop-color="{TEXT_1}" stop-opacity=".85"/></linearGradient>'
         f'<radialGradient id="halo"><stop offset="0" stop-color="{ACCENT}" stop-opacity=".42"/><stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/></radialGradient>'
         f'<clipPath id="cardClip"><rect width="{W}" height="{H}" rx="18"/></clipPath></defs>',
         f'<g clip-path="url(#cardClip)">',
         f'<rect width="{W}" height="{H}" fill="url(#sky)"/>',
         f'<rect width="{W}" height="{H}" fill="url(#glowIndigo)"/>',
         f'<rect width="{W}" height="{H}" fill="url(#glowCyan)"/>',
         f'<rect width="{W}" height="{H}" fill="url(#glowFloor)"/>']

    # subtle sky: faint twinkling stars and two understated shooting streaks
    for i in range(56):
        sx, sy, r = (i * 211 + 37) % W, (i * 97 + 11) % 320, .6 + (i % 3) * .35
        star_col = ACCENT if i % 9 == 0 else INDIGO if i % 11 == 0 else TEXT_1
        o.append(f'<circle cx="{sx}" cy="{sy}" r="{r}" fill="{star_col}" opacity=".22"><animate attributeName="opacity" values=".06;.42;.06" dur="{3.2 + i % 6 * .7:.1f}s" begin="{i % 7 * .4:.1f}s" repeatCount="indefinite"/></circle>')
    for k, (y0, dur, beg) in enumerate([(70, 10, 2.5), (150, 14, 7)]):
        o.append(f'<g opacity="0"><rect x="0" y="0" width="110" height="1.5" rx="1" fill="url(#shoot)" transform="rotate(20)"/>'
                 f'<animateTransform attributeName="transform" type="translate" values="{200 + k * 300} {y0 - 60};{620 + k * 300} {y0 + 90}" keyTimes="0;1" dur="1.1s" begin="{beg}s;shoot{k}.end+{dur}s" id="shoot{k}" fill="freeze"/>'
                 f'<animate attributeName="opacity" values="0;.75;0" dur="1.1s" begin="{beg}s;shoot{k}.end+{dur}s"/></g>')

    def P(c, r, h=0.0):
        return (ox + c * wx + r * dx, oy + c * wy + r * dy - h)

    def pts(ps):
        return " ".join(f"{round(a)},{round(b)}" for a, b in ps)

    # the city: obsidian base with sleek indigo (#6366F1, hue 239) -> cyan (#38BDF8, hue 199) bars
    LOOP, RIPPLE_START = 5.0, 4.2
    peak_xy = None
    for c, r, cnt, date in cells:
        h = 2.0 if cnt == 0 else 7 + (HMAX - 7) * (cnt / mx) ** .6
        lift = 8 if cnt == 0 else 24
        t_pos = c / max(n - 1, 1)
        hue = 239 - 40 * t_pos  # smooth indigo (239) -> cyan (199)

        def faces(hh):
            A, B, C, D = P(c, r, hh), P(c + 1, r, hh), P(c + 1, r + 1, hh), P(c, r + 1, hh)
            b, cc_, dd = P(c + 1, r), P(c + 1, r + 1), P(c, r + 1)
            return [pts([A, B, C, D]), pts([B, C, cc_, b]), pts([D, C, cc_, dd])]

        flat, full, up = faces(0), faces(h), faces(h + lift)
        begin = .5 + c * .04
        p = .03 + t_pos * .8
        kt = f"0;{p:.3f};{p + .06:.3f};{p + .13:.3f};1"
        g = []
        if cnt == 0:
            base_cols = ("#141A24", "#0E131B", "#0A0E15")
            flash_top = "#1E293B"
            for i, (col, f0, f1, f2) in enumerate(zip(base_cols, flat, full, up)):
                flash = (f'<animate attributeName="fill" values="{col};{col};{flash_top};{col};{col}" keyTimes="{kt}" dur="{LOOP}s" begin="{RIPPLE_START}s" repeatCount="indefinite"/>' if i == 0 else "")
                g.append(f'<polygon points="{f0}" fill="{col}">'
                         f'<animate attributeName="points" from="{f0}" to="{f1}" begin="{begin:.2f}s" dur=".7s" fill="freeze"/>'
                         f'<animate attributeName="points" values="{f1};{f1};{f2};{f1};{f1}" keyTimes="{kt}" dur="{LOOP}s" begin="{RIPPLE_START}s" repeatCount="indefinite"/>{flash}</polygon>')
        else:
            lv = level(cnt)
            sat = 74 + lv * 4
            lt = 40 + 6 * lv
            flash_top = f"hsl({hue:.0f},96%,{min(lt + 26, 86)}%)"
            for i, (shift, f0, f1, f2) in enumerate(zip((0, -14, -24), flat, full, up)):
                col = f"hsl({hue:.0f},{sat}%,{max(lt + shift, 10)}%)"
                flash = (f'<animate attributeName="fill" values="{col};{col};{flash_top};{col};{col}" keyTimes="{kt}" dur="{LOOP}s" begin="{RIPPLE_START}s" repeatCount="indefinite"/>' if i == 0 else "")
                g.append(f'<polygon points="{f0}" fill="{col}">'
                         f'<animate attributeName="points" from="{f0}" to="{f1}" begin="{begin:.2f}s" dur=".7s" fill="freeze"/>'
                         f'<animate attributeName="points" values="{f1};{f1};{f2};{f1};{f1}" keyTimes="{kt}" dur="{LOOP}s" begin="{RIPPLE_START}s" repeatCount="indefinite"/>{flash}</polygon>')
        o.append("".join(g))
        if date == d["peak"]["date"]:
            peak_xy = (P(c + .5, r + .5, h), begin)

    # best day marker
    if peak_xy and d["peak"]["contributionCount"]:
        (px, py), b = peak_xy
        day = dt.date.fromisoformat(d["peak"]["date"]).strftime("%d %b %Y").lstrip("0")
        left = px > 600
        lx = px - 190 if left else px + 30
        ly = py - 62
        inner = (f'<circle cx="{px:.1f}" cy="{py:.1f}" r="24" fill="url(#halo)"><animate attributeName="r" values="16;30;16" dur="2.2s" repeatCount="indefinite"/></circle>'
                 f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4" fill="{ACCENT}"/>'
                 f'<path d="M{px:.1f} {py:.1f} L{lx + (160 if left else 0):.1f} {ly + 24:.1f}" stroke="{ACCENT}" stroke-opacity=".7" stroke-width="1.2" stroke-dasharray="3 3"/>'
                 f'<rect x="{lx:.1f}" y="{ly:.1f}" width="160" height="48" rx="10" fill="{SURFACE_1}" fill-opacity=".92" stroke="{BORDER}" stroke-opacity=".6"/>'
                 f'<text x="{lx + 12:.1f}" y="{ly + 20:.1f}" {MONO} font-size="11.5" fill="{ACCENT}">best day · {day}</text>'
                 f'<text x="{lx + 12:.1f}" y="{ly + 39:.1f}" {FONT} font-size="15" font-weight="700" fill="{TEXT_1}">{d["peak"]["contributionCount"]} contributions</text>')
        o.append(appear(inner, b + 1.4, 8))

    # headline
    o.append(f'<text x="44" y="56" {MONO} font-size="15" fill="{ACCENT}">~/year-in-code</text>')
    o.append(countup(44, 108, d["total"], .4, 46, TEXT_1))
    o.append(appear(f'<text x="44" y="136" {FONT} font-size="17" fill="{TEXT_2}">contributions in the last 12 months · {d["active"]} active days</text>', 1.2, 6))

    # stat tiles
    tiles = [("commits", d["commits"], "12 months"), ("pull requests", d["prs"], "12 months"),
             ("stars earned", d["stars"], "all repos"), ("forks", d["forks"], "all repos"),
             ("public repos", d["repos"], "owned"), ("best streak", d["streak"], "days in a row")]
    x0, y0, tw, th, gap = 870, 92, 142, 84, 12
    for i, (label, val, sub) in enumerate(tiles):
        x, y = x0 + (i % 2) * (tw + gap), y0 + (i // 2) * (th + gap)
        b = 1.0 + i * .15
        val_col = ACCENT if i == 0 else INDIGO if i == 1 else TEXT_1
        inner = (f'<rect x="{x}" y="{y}" width="{tw}" height="{th}" rx="14" fill="{SURFACE_1}" fill-opacity=".68" stroke="{BORDER}" stroke-opacity=".3"/>'
                 f'<text x="{x + 14}" y="{y + 24}" {FONT} font-size="13" fill="{TEXT_2}">{label}</text>'
                 f'<text x="{x + 14}" y="{y + 74}" {MONO} font-size="10.5" fill="{TEXT_3}">{sub}</text>')
        o.append(appear(inner, b))
        o.append(countup(x + 14, y + 57, val, b + .3, 28, val_col))

    # languages: donut that draws itself, then turns slowly
    total = sum(v[0] for _, v in d["langs"]) or 1
    top = d["langs"][:5]
    rest = total - sum(v[0] for _, v in top)
    parts = [(nm, v[0], v[1]) for nm, v in top] + ([("Other", rest, "#64748B")] if rest > 0 else [])
    cx, cy, R = 930, 560, 56
    circ = 2 * math.pi * R
    o.append(appear(f'<text x="{x0}" y="{cy - 88}" {FONT} font-size="15" font-weight="700" fill="{TEXT_1}">Top languages</text>'
                    f'<text x="{x0 + 296}" y="{cy - 88}" {MONO} font-size="10.5" fill="{TEXT_3}" text-anchor="end">by code size</text>', 2.0, 6))
    seg, acc = [], 0.0
    for i, (nm, size, color) in enumerate(parts):
        ln = size / total * circ
        b = 2.2 + i * .18
        seg.append(f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="none" stroke="{color}" stroke-width="18" stroke-dasharray="0 {circ:.1f}" stroke-dashoffset="{-acc:.1f}">'
                   f'<animate attributeName="stroke-dasharray" from="0 {circ:.1f}" to="{max(ln - 2, .5):.1f} {circ:.1f}" begin="{b:.2f}s" dur=".6s" fill="freeze"/></circle>')
        acc += ln
        ly = cy - 62 + i * 24
        o.append(appear(f'<circle cx="{x0 + 132}" cy="{ly - 4}" r="5" fill="{color}"/>'
                        f'<text x="{x0 + 144}" y="{ly}" {FONT} font-size="13.5" fill="{TEXT_1}">{nm}</text>'
                        f'<text x="{x0 + 296}" y="{ly}" {MONO} font-size="12.5" fill="{TEXT_2}" text-anchor="end">{size / total * 100:.1f}%</text>', b, 4))
    o.append(f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="none" stroke="{BORDER}" stroke-opacity=".3" stroke-width="18"/>')
    o.append(f'<g transform="rotate(-90 {cx} {cy})"><g>{"".join(seg)}'
             f'<animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" to="360 {cx} {cy}" dur="40s" begin="3.5s" repeatCount="indefinite"/></g></g>')
    o.append(f'<text x="{cx}" y="{cy + 6}" {FONT} font-size="17" font-weight="800" fill="{TEXT_1}" text-anchor="middle">{len(d["langs"])}</text>'
             f'<text x="{cx}" y="{cy + 22}" {FONT} font-size="10" fill="{TEXT_2}" text-anchor="middle">languages</text>')

    o.append(f'<text x="44" y="{H - 28}" {MONO} font-size="11" fill="{TEXT_3}">one building per day · taller = more contributions · updated {dt.date.today():%d %b %Y}</text>')
    o.append(f'</g><rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="18" fill="none" stroke="{BORDER}" stroke-opacity=".3" stroke-width="1"/></svg>')
    return "".join(o)


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--accent" in args:
        i = args.index("--accent")
        ACCENT = args[i + 1]
        del args[i:i + 2]
    login, out = args[0], args[1]
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("Set GITHUB_TOKEN")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(render(fetch(login, token)))
    print(f"wrote {out}")
