#!/usr/bin/env python3
"""Builds the SVG panels for the profile README. Standard library only.

  python scripts/build.py            fetch contributions (needs GITHUB_TOKEN) and draw
  python scripts/build.py --pending  draw without data: every die blank
  python scripts/build.py --sample   draw with made-up data, for previewing only
"""
import base64, datetime as dt, json, math, os, random, sys, urllib.request
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(os.environ.get("OUT_DIR", ROOT / "assets"))
CFG = json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))
DAYS, W = 365, 840

THEMES = {
    "dark": dict(text="#ECEAF3", muted="#A3A0B5", line="#343846", wafer="#151822", rim="#4A4E60",
                 dies=["#262A37", "#55318A", "#A23B8C", "#E8656A", "#FCCB77"],
                 key="#F08A7E", string="#FCCB77", ok="#7FD1AE",
                 kinds=dict(internship="#E8656A", team="#9A6BDB", training="#FCCB77")),
    "light": dict(text="#211C2E", muted="#625D73", line="#D9D6E2", wafer="#F7F6FA", rim="#B5B0C4",
                  dies=["#E5E2EC", "#F7C98F", "#EC8068", "#B03A80", "#4C2080"],
                  key="#A8326F", string="#5B2A96", ok="#1F7A57",
                  kinds=dict(internship="#D9534F", team="#6C3BAF", training="#C98A1B")),
}


# ---------- data ----------
def fetch(login, token):
    query = ("query($l:String!){user(login:$l){contributionsCollection{contributionCalendar"
             "{weeks{contributionDays{date contributionCount}}}}}}")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": {"l": login}}).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "profile-readme"})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if body.get("errors") or not (body.get("data") or {}).get("user"):
        sys.exit(f"GitHub returned no data for {login}: {body.get('errors')}")
    weeks = body["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return {d["date"]: d["contributionCount"] for w in weeks for d in w["contributionDays"]}


def load_days(mode):
    """Returns [(date, count)], oldest first, or None when there is no data yet."""
    if mode == "--pending":
        return None
    if mode == "--sample":
        rng, today = random.Random(7), dt.date.today()
        return [((today - dt.timedelta(DAYS - 1 - i)).isoformat(),
                 0 if rng.random() < .45 else int(rng.expovariate(.25)) + 1) for i in range(DAYS)]
    token = os.environ.get("GITHUB_TOKEN") or sys.exit("GITHUB_TOKEN is not set")
    total = {}
    for login in CFG["accounts"]:
        for date, n in fetch(login, token).items():
            total[date] = total.get(date, 0) + n
    return sorted(total.items())[-DAYS:]


def levels(counts):
    """0 for empty days, then 1-4 by quartile of the active days."""
    active = sorted(c for c in counts if c)
    if not active:
        return [0] * len(counts)
    cuts = [active[max(0, math.ceil(len(active) * q) - 1)] for q in (.25, .5, .75)]
    return [0 if not c else 1 + sum(c > k for k in cuts) for c in counts]


# ---------- drawing ----------
def font(name, family, weight):
    data = base64.b64encode((ROOT / "scripts/fonts" / name).read_bytes()).decode()
    return (f"@font-face{{font-family:{family};font-weight:{weight};"
            f"src:url(data:font/woff2;base64,{data}) format('woff2')}}")


FONTS = (font("display-700.woff2", "Display", 700) + font("display-500.woff2", "Display", 500)
         + font("mono-400.woff2", "Mono", 400))


def svg(h, title, body, css=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {h}" width="{W}" height="{h}" '
            f'role="img"><title>{escape(title)}</title><style>{FONTS}'
            "text{font-family:Display,system-ui,sans-serif;font-weight:500}"
            ".b{font-weight:700}.m{font-family:Mono,ui-monospace,monospace;font-weight:400;white-space:pre}"
            f"{css}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}"
            f"</style>{body}</svg>\n")


def text(x, y, s, size, fill, cls="", extra=""):
    return f'<text x="{x:g}" y="{y:g}" font-size="{size}" fill="{fill}" class="{cls}" {extra}>{escape(s)}</text>'


def die_grid(r):
    """Finds the die size whose full dies inside radius r come closest to DAYS without going under."""
    best = None
    for w10 in range(120, 180, 2):
        for h10 in range(120, 180, 2):
            w, h = w10 / 10, h10 / 10
            nx, ny = int(r / w) + 1, int(r / h) + 1
            cells = [(i * w, j * h) for j in range(-ny, ny) for i in range(-nx, nx)
                     if max(math.hypot(x, y) for x in (i * w, (i + 1) * w) for y in (j * h, (j + 1) * h)) <= r]
            score = (len(cells) - DAYS) + 4 * abs(w - h)
            if len(cells) >= DAYS and (best is None or score < best[0]):
                best = (score, w, h, cells)
    return best[1:]


def hero(t, days):
    cx, cy, R, h = 186, 190, 176, 380
    w, dh, cells = die_grid(R - 7)
    lv = levels([c for _, c in days]) if days else []
    spare = len(cells) - len(lv)
    rows = sorted({y for _, y in cells})
    notch = f"M{cx-7} {cy+R-.4} A{R} {R} 0 1 1 {cx+7} {cy+R-.4} L{cx} {cy+R-9}Z"
    o = [f'<path d="{notch}" fill="{t["wafer"]}" stroke="{t["rim"]}" stroke-width="1.5"/>']
    for k, (x, y) in enumerate(cells):
        level = lv[k - spare] if k >= spare else 0
        o.append(f'<rect class="d" style="animation-delay:{rows.index(y)*.07:.2f}s" x="{cx+x+.9:.1f}" '
                 f'y="{cy+y+.9:.1f}" width="{w-1.8:.1f}" height="{dh-1.8:.1f}" rx="1.5" fill="{t["dies"][level]}"/>')
    o.append(f'<line class="scan" x1="{cx-R+4}" x2="{cx+R-4}" y1="{cy-R+8}" y2="{cy-R+8}" '
             f'stroke="{t["dies"][3]}" stroke-width="2" opacity="0"/>')
    x = 412
    o.append(text(x, 112, CFG["name"], 62, t["text"], "b", 'letter-spacing="-1.5"'))
    for i, s in enumerate(CFG["tagline"]):
        o.append(text(x + 2, 152 + i * 29, s, 23, t["text"]))
    o.append(f'<line x1="{x+2}" x2="{W}" y1="214" y2="214" stroke="{t["line"]}"/>')
    o.append(text(x + 2, 246, "Every die on this wafer is one day of my past year.", 17, t["muted"]))
    o.append(text(x + 2, 283, "Quiet", 15, t["muted"]))
    for i, c in enumerate(t["dies"]):
        o.append(f'<rect x="{x+50+i*21}" y="270" width="17" height="17" rx="2" fill="{c}"/>')
    o.append(text(x + 163, 283, "Busy", 15, t["muted"]))
    foot = (f"{sum(c for _, c in days):,} contributions, {days[0][0]} to {days[-1][0]}"
            if days else "First scan pending")
    o.append(text(x + 2, 324, foot, 14, t["muted"], "m"))
    css = (".d{animation:on .5s both}@keyframes on{from{opacity:.25}}"
           f".scan{{animation:scan {len(rows)*.07+.3:.1f}s linear}}"
           f"@keyframes scan{{0%{{opacity:1}}95%{{opacity:1}}100%{{opacity:0;transform:translateY({2*R-16}px)}}}}")
    return svg(h, f'{CFG["name"]}. {" ".join(CFG["tagline"])}. {foot}.', "".join(o), css)


def now(t):
    items = list(CFG["now"].items())
    lh, top, h = 29, 78, 78 + 29 * (len(items) + 1) + 16
    o = [text(0, 26, "GET", 18, t["key"], "m"), text(44, 26, "/aditi/now", 18, t["text"], "m"),
         text(W, 26, "200 OK", 18, t["ok"], "m", 'text-anchor="end"'),
         f'<line x1="0" x2="{W}" y1="44" y2="44" stroke="{t["line"]}"/>', text(0, top, "{", 17, t["muted"], "m")]
    for i, (k, v) in enumerate(items):
        comma = "," if i < len(items) - 1 else ""
        o.append(f'<text xml:space="preserve" x="24" y="{top+lh*(i+1)}" font-size="17" class="m" fill="{t["muted"]}">'
                 f'<tspan fill="{t["key"]}">"{escape(k)}"</tspan>: '
                 f'<tspan fill="{t["string"]}">{escape(json.dumps(v, ensure_ascii=False), quote=False)}</tspan>{comma}</text>')
    o.append(text(0, top + lh * (len(items) + 1), "}", 17, t["muted"], "m"))
    return svg(h, "What I am doing now: " + "; ".join(
        f"{k}: {', '.join(v) if isinstance(v, list) else v}" for k, v in items), "".join(o))


def today():
    return dt.date.today().isoformat()


def at(date, end=False):
    """Position in months. Takes YYYY-MM or YYYY-MM-DD; an end date is inclusive."""
    y, m, *d = map(int, date.split("-"))
    part = (d[0] - (not end)) / 31 if d else float(end)
    return y * 12 + m - 1 + part


def trace(t):
    """Solid bar: time served. Dashed bar: still to come. "end": null means ongoing."""
    now_ = at(today(), True)
    spans = sorted(CFG["experience"], key=lambda s: s["start"])
    a = int(min(at(s["start"]) for s in spans))
    b = math.ceil(max(at(s["end"], True) if s["end"] else now_ for s in spans))
    x0, rh, top = 262, 52, 50
    sx = lambda m: x0 + (m - a) * (W - x0) / (b - a)
    bottom, o, desc = top + rh * len(spans), [], []
    names = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    for m in range(a, b):
        if m % 3 == 0 and sx(m) < W - 30:
            o.append(f'<line x1="{sx(m):.1f}" x2="{sx(m):.1f}" y1="{top-14}" y2="{bottom}" stroke="{t["line"]}"/>')
            o.append(text(sx(m), 24, str(m // 12) if m % 12 == 0 else names[m % 12], 14, t["muted"], "m"))
    for i, s in enumerate(spans):
        y, c = top + i * rh, t["kinds"][s["kind"]]
        o.append(text(0, y + 17, s["role"], 18, t["text"], "b"))
        o.append(text(0, y + 37, s["org"], 15, t["muted"]))
        start, end = at(s["start"]), at(s["end"], True) if s["end"] else now_
        x1, x2, xn = sx(start), sx(end), sx(min(max(now_, start), end))
        upcoming = start >= now_
        if end > now_:
            o.append(f'<rect x="{x1+.75:.1f}" y="{y+9.75}" width="{x2-x1-1.5:.1f}" height="18.5" rx="3" fill="none" '
                     f'stroke="{c}" stroke-width="1.5" stroke-dasharray="4 3"/>')
        if not upcoming:
            o.append(f'<rect x="{x1:.1f}" y="{y+9}" width="{max(xn-x1, 3):.1f}" height="20" rx="3" fill="{c}"/>')
        elif x2 - x1 > 75:
            o.append(text((x1 + x2) / 2, y + 23.5, "Upcoming", 13, t["text"], "", 'text-anchor="middle"'))
        desc.append(f'{s["role"]}, {s["org"]}, {s["start"][:7]} to {(s["end"] or "present")[:7]}'
                    + (" (upcoming)" if upcoming else ""))
    kx = x0
    for k, label in (("internship", "Internship"), ("team", "Team role"), ("training", "Training")):
        o.append(f'<rect x="{kx}" y="{bottom+15}" width="13" height="13" rx="2" fill="{t["kinds"][k]}"/>')
        o.append(text(kx + 20, bottom + 27, label, 15, t["muted"]))
        kx += 42 + 8.2 * len(label)
    return svg(bottom + 42, "Experience: " + "; ".join(desc), "".join(o))


if __name__ == "__main__":
    days = load_days(sys.argv[1] if len(sys.argv) > 1 else "")
    OUT.mkdir(parents=True, exist_ok=True)
    for name, t in THEMES.items():
        for panel, content in (("wafer", hero(t, days)), ("now", now(t)), ("trace", trace(t))):
            (OUT / f"{panel}-{name}.svg").write_text(content, encoding="utf-8")
    print("drew", OUT)
