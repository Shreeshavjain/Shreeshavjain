"""Draws profile/city-3d.svg: the last 12 months of contributions as an animated 3D city,
with stars, forks, repos, top languages, commits, PRs and streaks. Real data from the GitHub
GraphQL API. Standard library only.

Mobile-first stacked layout (800x842) with locked Linear/Vercel obsidian palette:
#09090B/#0D1117 surfaces, #1E293B/30% borders, #F8FAFC primary text, #94A3B8 secondary text,
#38BDF8 cyan + #6366F1 indigo accents.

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
SURFACE_MID = "#0B0D12"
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
            size, color = langs.get(n, (0, e["node"]["color"] or TEXT_3))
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


def appear(inner, begin, dy=12):
    return (f'<g opacity="0"><animate attributeName="opacity" from="0" to="1" begin="{begin:.2f}s" dur=".5s" fill="freeze"/>'
            f'<animateTransform attributeName="transform" type="translate" from="0 {dy}" to="0 0" begin="{begin:.2f}s" dur=".5s" fill="freeze"/>{inner}</g>')


def render(d):
    # Mobile-first vertical stack: Header -> Centered Isometric Skyline -> 3x2 Big Stat Grid -> Horizontal Languages Bar
    W, H = 800, 842
    weeks = d["weeks"]
    n = len(weeks)
    # Centered skyline bounds for up to 53 weeks x 7 days:
    # minX = ox - 7*11.2 = 63.6, maxX = ox + 53*11.2 = 735.6 (symmetric ~64px padding)
    wx, wy, dx, dy = 11.2, 4.6, -11.2, 4.6
    ox, oy, HMAX = 142, 230, 96
    mx = max(c["contributionCount"] for w in weeks for c in w["contributionDays"]) or 1
    cells = [(c, day["weekday"], day["contributionCount"], day["date"]) for c, w in enumerate(weeks) for day in w["contributionDays"]]
    cells.sort(key=lambda e: (e[0] + e[1], e[0]))

    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Last 12 months of contributions as an animated 3D city with stats and top languages.">',
         f'<defs><linearGradient id="sky" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{SURFACE_1}"/>'
         f'<stop offset=".55" stop-color="{SURFACE_MID}"/><stop offset="1" stop-color="{SURFACE_0}"/></linearGradient>'
         f'<radialGradient id="glowCyan" cx="78%" cy="16%" r="50%"><stop offset="0" stop-color="{ACCENT}" stop-opacity=".12"/>'
         f'<stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/></radialGradient>'
         f'<radialGradient id="glowIndigo" cx="18%" cy="20%" r="52%"><stop offset="0" stop-color="{INDIGO}" stop-opacity=".14"/>'
         f'<stop offset="1" stop-color="{INDIGO}" stop-opacity="0"/></radialGradient>'
         f'<radialGradient id="glowFloor" cx="50%" cy="60%" r="48%"><stop offset="0" stop-color="{ACCENT}" stop-opacity=".07"/>'
         f'<stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/></radialGradient>'
         f'<linearGradient id="shoot" x1="0" x2="1"><stop offset="0" stop-color="{ACCENT}" stop-opacity="0"/><stop offset="1" stop-color="{TEXT_1}" stop-opacity=".85"/></linearGradient>'
         f'<radialGradient id="halo"><stop offset="0" stop-color="{ACCENT}" stop-opacity=".42"/><stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/></radialGradient>'
         f'<clipPath id="cardClip"><rect width="{W}" height="{H}" rx="18"/></clipPath></defs>',
         f'<g clip-path="url(#cardClip)">',
         f'<rect width="{W}" height="{H}" fill="url(#sky)"/>',
         f'<rect width="{W}" height="{H}" fill="url(#glowIndigo)"/>',
         f'<rect width="{W}" height="{H}" fill="url(#glowCyan)"/>',
         f'<rect width="{W}" height="{H}" fill="url(#glowFloor)"/>']

    # faint twinkling stars & understated streaks above skyline
    for i in range(42):
        sx, sy, r = (i * 193 + 31) % W, (i * 83 + 17) % 250, .6 + (i % 3) * .35
        star_col = ACCENT if i % 9 == 0 else INDIGO if i % 11 == 0 else TEXT_1
        o.append(f'<circle cx="{sx}" cy="{sy}" r="{r}" fill="{star_col}" opacity=".22"><animate attributeName="opacity" values=".06;.42;.06" dur="{3.2 + i % 6 * .7:.1f}s" begin="{i % 7 * .4:.1f}s" repeatCount="indefinite"/></circle>')
    for k, (y0, dur, beg) in enumerate([(85, 10, 2.5), (145, 14, 7)]):
        o.append(f'<g opacity="0"><rect x="0" y="0" width="96" height="1.5" rx="1" fill="url(#shoot)" transform="rotate(18)"/>'
                 f'<animateTransform attributeName="transform" type="translate" values="{120 + k * 210} {y0 - 40};{480 + k * 210} {y0 + 75}" keyTimes="0;1" dur="1.1s" begin="{beg}s;shoot{k}.end+{dur}s" id="shoot{k}" fill="freeze"/>'
                 f'<animate attributeName="opacity" values="0;.75;0" dur="1.1s" begin="{beg}s;shoot{k}.end+{dur}s"/></g>')

    def P(c, r, h=0.0):
        return (ox + c * wx + r * dx, oy + c * wy + r * dy - h)

    def pts(ps):
        return " ".join(f"{round(a)},{round(b)}" for a, b in ps)

    # isometric city: obsidian empty base, indigo (239) -> cyan (199) active towers
    LOOP, RIPPLE_START = 5.0, 4.2
    peak_xy = None
    for c, r, cnt, date in cells:
        h = 2.0 if cnt == 0 else 7 + (HMAX - 7) * (cnt / mx) ** .6
        lift = 7 if cnt == 0 else 20
        t_pos = c / max(n - 1, 1)
        hue = 239 - 40 * t_pos

        def faces(hh):
            A, B, C, D = P(c, r, hh), P(c + 1, r, hh), P(c + 1, r + 1, hh), P(c, r + 1, hh)
            b, cc_, dd = P(c + 1, r), P(c + 1, r + 1), P(c, r + 1)
            return [pts([A, B, C, D]), pts([B, C, cc_, b]), pts([D, C, cc_, dd])]

        flat, full, up = faces(0), faces(h), faces(h + lift)
        begin = .5 + c * .038
        p = .03 + t_pos * .8
        kt = f"0;{p:.3f};{p + .06:.3f};{p + .13:.3f};1"
        g = []
        if cnt == 0:
            base_cols = ("#141A24", "#0E131B", "#0A0E15")
            flash_top = BORDER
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

    # readable best day callout clamped inside [32, W - 244]
    if peak_xy and d["peak"]["contributionCount"]:
        (px, py), b = peak_xy
        day = dt.date.fromisoformat(d["peak"]["date"]).strftime("%d %b").lstrip("0")
        bw, bh = 212, 58
        lx = max(32, min(W - bw - 32, px - bw - 26 if px > 420 else px + 26))
        ly = max(136, min(py - 54, 420))
        anchor_x = lx + bw if lx + bw / 2 < px else lx
        inner = (f'<circle cx="{px:.1f}" cy="{py:.1f}" r="22" fill="url(#halo)"><animate attributeName="r" values="14;28;14" dur="2.2s" repeatCount="indefinite"/></circle>'
                 f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4.5" fill="{ACCENT}"/>'
                 f'<path d="M{px:.1f} {py:.1f} L{anchor_x:.1f} {ly + bh / 2:.1f}" stroke="{ACCENT}" stroke-opacity=".7" stroke-width="1.3" stroke-dasharray="3 3"/>'
                 f'<rect x="{lx:.1f}" y="{ly:.1f}" width="{bw}" height="{bh}" rx="12" fill="{SURFACE_1}" fill-opacity=".92" stroke="{BORDER}" stroke-opacity=".6"/>'
                 f'<text x="{lx + 14:.1f}" y="{ly + 24:.1f}" {MONO} font-size="14.5" fill="{ACCENT}">best day · {day}</text>'
                 f'<text x="{lx + 14:.1f}" y="{ly + 46:.1f}" {FONT} font-size="18.5" font-weight="700" fill="{TEXT_1}">{d["peak"]["contributionCount"]} contributions</text>')
        o.append(appear(inner, b + 1.2, 8))

    # clean large mobile-first headline
    o.append(f'<text x="32" y="48" {MONO} font-size="20" fill="{ACCENT}">~/year-in-code</text>')
    o.append(countup(32, 102, d["total"], .4, 54, TEXT_1))
    o.append(appear(f'<text x="{W - 32}" y="98" {FONT} font-size="20" fill="{TEXT_2}" text-anchor="end">{d["active"]} active days</text>', 1.0, 6))

    # 3x2 spacious stat grid below skyline (NO micro sub-labels)
    tiles = [("commits", d["commits"]), ("pull requests", d["prs"]), ("stars earned", d["stars"]),
             ("forks", d["forks"]), ("public repos", d["repos"]), ("best streak", d["streak"])]
    gx0, gy0, tw, th, gap = 32, 536, 236, 74, 14
    for i, (label, val) in enumerate(tiles):
        x, y = gx0 + (i % 3) * (tw + gap), gy0 + (i // 3) * (th + gap)
        b = .9 + i * .12
        val_col = ACCENT if i == 0 else INDIGO if i == 1 else TEXT_1
        suffix = "d" if label == "best streak" else ""
        inner = (f'<rect x="{x}" y="{y}" width="{tw}" height="{th}" rx="14" fill="{SURFACE_1}" fill-opacity=".68" stroke="{BORDER}" stroke-opacity=".3"/>'
                 f'<text x="{x + 18}" y="{y + 28}" {FONT} font-size="17" fill="{TEXT_2}">{label}</text>')
        o.append(appear(inner, b))
        o.append(countup(x + 18, y + 61, val, b + .25, 31, val_col, suffix=suffix))

    # horizontal segmented Top Languages bar + crisp 3-col legend
    total = sum(v[0] for _, v in d["langs"]) or 1
    top = d["langs"][:5]
    rest = total - sum(v[0] for _, v in top)
    parts = [(nm, v[0], v[1]) for nm, v in top] + ([("Other", rest, TEXT_3)] if rest > 0 else [])

    ly_head, bx, bw, bh = 738, 32, W - 64, 16
    o.append(appear(f'<text x="32" y="{ly_head}" {FONT} font-size="19" font-weight="700" fill="{TEXT_1}">Top languages</text>'
                    f'<text x="{W - 32}" y="{ly_head}" {MONO} font-size="17" fill="{TEXT_2}" text-anchor="end">{len(d["langs"])} total</text>', 1.8, 6))
    o.append(f'<clipPath id="barClip"><rect x="{bx}" y="{ly_head + 12}" width="{bw}" height="{bh}" rx="8"/></clipPath>')
    o.append(f'<rect x="{bx}" y="{ly_head + 12}" width="{bw}" height="{bh}" rx="8" fill="{BORDER}" fill-opacity=".3"/>')

    bar_segs, cur_x = [], float(bx)
    for i, (nm, size, color) in enumerate(parts):
        sw = max(2.0, size / total * bw)
        b = 1.9 + i * .12
        bar_segs.append(f'<rect x="{cur_x:.1f}" y="{ly_head + 12}" width="0" height="{bh}" fill="{color}">'
                        f'<animate attributeName="width" from="0" to="{sw:.1f}" begin="{b:.2f}s" dur=".55s" fill="freeze"/></rect>')
        cur_x += sw
        # 3-column readable legend
        col_i, row_i = i % 3, i // 3
        lx = 32 + col_i * 250
        ly = ly_head + 56 + row_i * 28
        o.append(appear(f'<circle cx="{lx + 7}" cy="{ly - 5}" r="6" fill="{color}"/>'
                        f'<text x="{lx + 21}" y="{ly}" {FONT} font-size="17.5" fill="{TEXT_1}">{nm}</text>'
                        f'<text x="{lx + 226}" y="{ly}" {MONO} font-size="16.5" fill="{TEXT_2}" text-anchor="end">{size / total * 100:.1f}%</text>', b, 4))
    o.append(f'<g clip-path="url(#barClip)">{"".join(bar_segs)}</g>')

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
