#!/usr/bin/env python3
"""Living profile generator.

Draws four animated SVGs for the GitHub profile README:
  scene.svg           the sky over Istanbul right now + a garden of contributions
  projects.svg        pinned repositories
  garden-beds.svg     languages used across public repositories
  growing-season.svg  last 26 weeks of contributions + streaks

Only the Python standard library is used. Weather comes from Open-Meteo (no key).
Contributions come from the GitHub GraphQL API (GITHUB_TOKEN). Run with --demo to
use made-up contribution data locally.
"""
import argparse
import json
import math
import os
import random
import urllib.request
from datetime import date, datetime, timedelta, timezone
from html import escape

USER = os.environ.get("GH_USER", "cre1na")
LAT, LON = 41.0082, 28.9784
CITY = "ISTANBUL, TÜRKIYE"
TZ = timezone(timedelta(hours=3))  # Istanbul has been fixed at UTC+3 since 2016
W = 800
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"
SANS = "-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"


# ───────────────────────────── helpers ─────────────────────────────

def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def mix(a, b, t):
    t = clamp(t)
    pa = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    pb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(pa, pb))


def get_json(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers=headers or {})
    req.add_header("User-Agent", "living-profile-generator")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def svg(width, height, body, rx=16):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">'
        f'<defs><clipPath id="card"><rect width="{width}" height="{height}" rx="{rx}"/></clipPath></defs>'
        f'<g clip-path="url(#card)">{body}</g></svg>'
    )


# ───────────────────────────── data ─────────────────────────────

def describe(code):
    """WMO weather code -> (label, precipitation kind, fog)."""
    if code == 0:
        return "CLEAR", None, False
    if code == 1:
        return "MOSTLY CLEAR", None, False
    if code == 2:
        return "PARTLY CLOUDY", None, False
    if code == 3:
        return "CLOUDY", None, False
    if code in (45, 48):
        return "FOGGY", None, True
    if 51 <= code <= 57:
        return "DRIZZLE", "drizzle", False
    if 61 <= code <= 67 or 80 <= code <= 82:
        return "RAIN", "rain", False
    if 71 <= code <= 77 or code in (85, 86):
        return "SNOW", "snow", False
    if code >= 95:
        return "STORM", "storm", False
    return "CLOUDY", None, False


def fetch_weather():
    url = (
        f"https://api.open-meteo.com/v1/forecast?latitude={LAT}&longitude={LON}"
        "&current=temperature_2m,weather_code,cloud_cover,wind_speed_10m,snow_depth"
        "&daily=sunrise,sunset&timezone=Europe%2FIstanbul&forecast_days=1"
    )
    try:
        d = get_json(url)
        c = d["current"]
        parse = lambda s: datetime.fromisoformat(s).replace(tzinfo=TZ)
        return {
            "temp": c["temperature_2m"],
            "code": c["weather_code"],
            "cloud": c["cloud_cover"],
            "wind": c["wind_speed_10m"],
            "snow_depth": c.get("snow_depth") or 0,
            "sunrise": parse(d["daily"]["sunrise"][0]),
            "sunset": parse(d["daily"]["sunset"][0]),
        }
    except Exception as e:  # never fail the run because of the weather
        print("weather unavailable:", e)
        today = datetime.now(TZ).replace(second=0, microsecond=0)
        return {"temp": 12, "code": 3, "cloud": 70, "wind": 10, "snow_depth": 0,
                "sunrise": today.replace(hour=7, minute=30), "sunset": today.replace(hour=17, minute=0)}


QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
    pinnedItems(first: 6, types: REPOSITORY) {
      nodes { ... on Repository { name description stargazerCount primaryLanguage { name color } } }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC,
                 orderBy: {field: PUSHED_AT, direction: DESC}) {
      nodes {
        name description stargazerCount primaryLanguage { name color }
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name color } } }
      }
    }
  }
}
"""


def fetch_github(token):
    body = json.dumps({"query": QUERY, "variables": {"login": USER}}).encode()
    d = get_json("https://api.github.com/graphql", data=body,
                 headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"})
    if "errors" in d:
        raise SystemExit(f"GitHub API error: {d['errors']}")
    u = d["data"]["user"]
    days = [(date.fromisoformat(x["date"]), x["contributionCount"])
            for w in u["contributionsCollection"]["contributionCalendar"]["weeks"]
            for x in w["contributionDays"]]
    repos = u["repositories"]["nodes"]
    pinned = [p for p in u["pinnedItems"]["nodes"] if p] or repos[:3]
    sizes = {}
    for r in repos:
        for e in r["languages"]["edges"]:
            n = e["node"]["name"]
            sizes.setdefault(n, [0, e["node"]["color"] or "#8b949e"])[0] += e["size"]
    return days, pinned, sizes


def demo_github(today):
    rnd = random.Random(7)
    days = []
    start = today - timedelta(days=370)
    for i in range(371):
        d = start + timedelta(days=i)
        busy = 0.35 + 0.3 * math.sin(i / 40)
        days.append((d, rnd.choice([0, 0, 1, 2, 3, 5, 8]) if rnd.random() < busy else 0))
    pinned = [
        {"name": "MiniMind-Frontend", "description": "Mobile UI/UX and Flutter frontend implementation for MiniMind, an interactive preschool app.",
         "stargazerCount": 0, "primaryLanguage": {"name": "Dart", "color": "#00B4AB"}},
        {"name": "gpa-calculator-cpp", "description": "A dynamic and architectural GPA Calculator written in C++, focused on practicing advanced OOP.",
         "stargazerCount": 0, "primaryLanguage": {"name": "C++", "color": "#f34b7d"}},
        {"name": USER, "description": None, "stargazerCount": 0, "primaryLanguage": None},
    ]
    sizes = {"Dart": [950, "#00B4AB"], "C#": [25, "#178600"], "C++": [25, "#f34b7d"]}
    return days, pinned, sizes


# ───────────────────────────── scene ─────────────────────────────

SEASON = {12: "winter", 1: "winter", 2: "winter", 3: "spring", 4: "spring", 5: "spring",
          6: "summer", 7: "summer", 8: "summer", 9: "autumn", 10: "autumn", 11: "autumn"}
SKY = {"day": ("#3f86d1", "#a9d3f2"), "dawn": ("#3b4a80", "#f2a37f"),
       "dusk": ("#2c3364", "#ee8a62"), "night": ("#070b1f", "#1f2752")}
SKY_GREY = {"day": ("#7d8799", "#c3c9d3"), "dawn": ("#4a4f6b", "#a99aa3"),
            "dusk": ("#3d4470", "#9aa0b8"), "night": ("#10131f", "#2a2f45")}
HILLS = {"winter": ("#a3b0a3", "#87977f"), "spring": ("#a6cf8c", "#7fb26a"),
         "summer": ("#b9d27e", "#8fb35a"), "autumn": ("#cdb178", "#a68b55")}
FLOWER = {"winter": "#f4f1ea", "spring": "#f7a1c4", "summer": "#f6c945", "autumn": "#e8743b"}
DARK = {"day": 0.0, "dawn": 0.3, "dusk": 0.35, "night": 0.62}


def moon_phase(now):
    ref = datetime(2000, 1, 6, 18, 14, tzinfo=timezone.utc)
    return ((now - ref).total_seconds() / 86400 / 29.530588) % 1


def scene(wx, now, weeks, year_total, demo=False):
    rnd = random.Random(now.strftime("%Y%m%d"))
    season = SEASON[now.month]
    label, precip, fog = describe(wx["code"])
    snowy = precip == "snow" or wx["snow_depth"] > 0.005
    cloud = clamp(wx["cloud"] / 100)
    sr, ss = wx["sunrise"], wx["sunset"]
    edge = timedelta(minutes=50)
    if abs(now - sr) <= edge:
        phase = "dawn"
    elif abs(now - ss) <= edge:
        phase = "dusk"
    elif sr < now < ss:
        phase = "day"
    else:
        phase = "night"
    dark = DARK[phase] + (0.12 if cloud > 0.7 and phase == "day" else 0) + (0.1 if precip else 0)
    night_ink = "#141a38"
    L = lambda c: mix(c, night_ink, dark)  # landscape colour at this hour

    out = []
    grey = clamp(cloud * 0.75 + (0.3 if precip or fog else 0))
    top = mix(SKY[phase][0], SKY_GREY[phase][0], grey)
    bottom = mix(SKY[phase][1], SKY_GREY[phase][1], grey)
    out.append(
        f'<defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/></linearGradient>'
        f'<radialGradient id="glow"><stop offset="0" stop-color="#fff6d5" stop-opacity=".55"/>'
        f'<stop offset="1" stop-color="#fff6d5" stop-opacity="0"/></radialGradient>'
        f'<radialGradient id="win"><stop offset="0" stop-color="#ffd36b" stop-opacity=".7"/>'
        f'<stop offset="1" stop-color="#ffd36b" stop-opacity="0"/></radialGradient></defs>'
        f'<rect width="{W}" height="380" fill="url(#sky)"/>'
    )

    # stars
    star_alpha = {"night": 1, "dawn": 0.3, "dusk": 0.35}.get(phase, 0)
    for _ in range(int(55 * star_alpha * (1 - cloud * 0.85))):
        x, y, r = rnd.uniform(10, 790), rnd.uniform(8, 190), rnd.uniform(0.6, 1.6)
        d = rnd.uniform(2, 5)
        out.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r:.1f}" fill="#fff">'
                   f'<animate attributeName="opacity" values=".9;.2;.9" dur="{d:.1f}s" '
                   f'begin="-{rnd.uniform(0, d):.1f}s" repeatCount="indefinite"/></circle>')

    # sun or moon, travelling along an arc
    if sr <= now <= ss:
        f, body = (now - sr) / (ss - sr), "sun"
    else:
        start = ss if now > ss else ss - timedelta(days=1)
        end = sr + timedelta(days=1) if now > ss else sr
        f, body = (now - start) / (end - start), "moon"
    f = clamp(f)
    bx, by = 70 + f * 660, 262 - math.sin(math.pi * f) * 205
    if body == "sun":
        low = math.sin(math.pi * f) < 0.35
        alpha = 1 - 0.7 * clamp((cloud - 0.4) / 0.6)
        out.append(f'<g opacity="{alpha:.2f}"><circle cx="{bx:.0f}" cy="{by:.0f}" r="60" fill="url(#glow)">'
                   f'<animate attributeName="r" values="56;64;56" dur="6s" repeatCount="indefinite"/></circle>'
                   f'<circle cx="{bx:.0f}" cy="{by:.0f}" r="22" fill="{"#ffb347" if low else "#ffe27a"}"/></g>')
    else:
        p = moon_phase(now)
        off = 2.3 * 16 * (1 - abs(1 - 2 * p)) * (-1 if p < 0.5 else 1)
        alpha = 1 - 0.6 * clamp((cloud - 0.5) / 0.5)
        out.append(f'<mask id="moon"><rect width="{W}" height="380" fill="#fff"/>'
                   f'<circle cx="{bx + off:.1f}" cy="{by - 2:.0f}" r="16" fill="#000"/></mask>'
                   f'<g opacity="{alpha:.2f}"><circle cx="{bx:.0f}" cy="{by:.0f}" r="40" fill="url(#glow)" opacity=".5"/>'
                   f'<g mask="url(#moon)"><circle cx="{bx:.0f}" cy="{by:.0f}" r="15" fill="#f4f1de"/>'
                   f'<circle cx="{bx - 5:.0f}" cy="{by - 3:.0f}" r="3" fill="#e0dcc4"/>'
                   f'<circle cx="{bx + 4:.0f}" cy="{by + 5:.0f}" r="2" fill="#e0dcc4"/></g></g>')

    # clouds drifting across
    if precip:
        cc = "#7f8898" if phase == "day" else "#3a4058"
    else:
        cc = {"day": "#f5f7fa", "dawn": "#f1dcd8", "dusk": "#e9d9e0", "night": "#3d4566"}[phase]
    n_clouds = 0 if cloud < 0.08 else 1 + round(cloud * 6)
    for i in range(n_clouds):
        y, s = rnd.uniform(30, 150), rnd.uniform(0.6, 1.3)
        dur = rnd.uniform(110, 180) / (1 + wx["wind"] / 30)
        puffs = "".join(
            f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}"/>'
            for cx, cy, rx, ry in ((0, 0, 48, 16), (-24, -8, 24, 16), (12, -14, 28, 20), (36, -4, 22, 13))
        )
        out.append(f'<g><animateTransform attributeName="transform" type="translate" values="-160 0;980 0" '
                   f'dur="{dur:.0f}s" begin="-{rnd.uniform(0, dur):.0f}s" repeatCount="indefinite"/>'
                   f'<g transform="translate(0 {y:.0f}) scale({s:.2f})" fill="{cc}" opacity=".95">{puffs}</g></g>')
    if cloud > 0.85:  # overcast ceiling
        out.append(f'<g fill="{cc}" opacity=".55">' + "".join(
            f'<ellipse cx="{x}" cy="{rnd.randint(-10, 15)}" rx="{rnd.randint(70, 110)}" ry="{rnd.randint(28, 40)}"/>'
            for x in range(0, 860, 90)) + '</g>')

    # hills
    far, near = ("#dde4ec", "#c6d0dc") if snowy else HILLS[season]
    out.append(f'<path d="M0 215 C120 180 220 200 330 190 S560 150 660 172 S780 200 800 190 L800 380 L0 380Z" fill="{L(far)}"/>')
    out.append(f'<path d="M0 262 C150 232 260 252 380 244 S600 214 700 236 S790 250 800 246 L800 380 L0 380Z" fill="{L(near)}"/>')

    # trees
    for tx, th in ((112, 74), (160, 62), (548, 66)):
        out.append(tree(tx, 302, th, season, snowy, L))

    # ground strip
    ground = "#e9eef3" if snowy else mix(near, "#4b5b3c", 0.35)
    out.append(f'<rect y="300" width="{W}" height="80" fill="{L(ground)}"/>')
    out.append(f'<rect y="300" width="{W}" height="3" fill="{L(mix(ground, "#ffffff", .3))}"/>')

    # the garden: one plant per week
    out.append(garden(weeks, season, snowy, wx["wind"], L, rnd))

    # house
    hx, base = 592, 302
    lit = phase != "day" or precip == "storm"
    out.append(
        f'<rect x="{hx}" y="{base - 38}" width="46" height="38" fill="{L("#f3e3c3")}"/>'
        f'<rect x="{hx + 33}" y="{base - 62}" width="7" height="16" fill="{L("#8a5a3c")}"/>'
        f'<polygon points="{hx - 6},{base - 38} {hx + 23},{base - 63} {hx + 52},{base - 38}" fill="{L("#b5523b")}"/>'
        + (f'<polyline points="{hx - 6},{base - 38} {hx + 23},{base - 63} {hx + 52},{base - 38}" fill="none" '
           f'stroke="#f4f7fb" stroke-width="3" stroke-linejoin="round"/>' if snowy else "")
        + (f'<circle cx="{hx + 13}" cy="{base - 22}" r="22" fill="url(#win)"/>' if lit else "")
        + f'<rect x="{hx + 8}" y="{base - 28}" width="11" height="11" fill="{"#ffd36b" if lit else L("#9cc3e6")}"/>'
        f'<rect x="{hx + 28}" y="{base - 24}" width="10" height="24" fill="{L("#8a5a3c")}"/>'
    )
    if wx["temp"] < 16:  # someone has the stove on
        for i in range(3):
            out.append(f'<circle cx="{hx + 36.5}" cy="{base - 64}" r="4" fill="#e9edf2" opacity="0">'
                       f'<animateTransform attributeName="transform" type="translate" values="0 0;10 -34" dur="4.5s" begin="{i * 1.5}s" repeatCount="indefinite"/>'
                       f'<animate attributeName="opacity" values=".6;0" dur="4.5s" begin="{i * 1.5}s" repeatCount="indefinite"/>'
                       f'<animate attributeName="r" values="3;8" dur="4.5s" begin="{i * 1.5}s" repeatCount="indefinite"/></circle>')

    # the cat
    out.append(cat(668, 302, phase))

    # weather on top
    if precip in ("rain", "storm", "drizzle"):
        n, dur = (40, 1.1) if precip == "drizzle" else (110, 0.65)
        out.append(f'<g stroke="#dfe8f5" stroke-width="1.2" stroke-linecap="round" opacity=".6">')
        for _ in range(n):
            x = rnd.uniform(0, 840)
            out.append(f'<line x1="{x:.0f}" y1="-30" x2="{x - 3:.0f}" y2="-18">'
                       f'<animateTransform attributeName="transform" type="translate" values="0 0;-30 420" '
                       f'dur="{dur * rnd.uniform(.85, 1.15):.2f}s" begin="-{rnd.uniform(0, 1):.2f}s" repeatCount="indefinite"/></line>')
        out.append('</g>')
    if precip == "snow":
        out.append('<g fill="#ffffff">')
        for _ in range(80):
            x, d = rnd.uniform(-20, 800), rnd.uniform(6, 11)
            out.append(f'<circle cx="{x:.0f}" cy="-8" r="{rnd.uniform(1.2, 2.8):.1f}" opacity="{rnd.uniform(.6, 1):.2f}">'
                       f'<animateTransform attributeName="transform" type="translate" values="0 0;14 200;-6 400" '
                       f'dur="{d:.1f}s" begin="-{rnd.uniform(0, d):.1f}s" repeatCount="indefinite"/></circle>')
        out.append('</g>')
    if precip == "storm":
        out.append(f'<rect width="{W}" height="380" fill="#fff" opacity="0">'
                   '<animate attributeName="opacity" values="0;0;.55;0;.35;0" keyTimes="0;.9;.92;.94;.96;1" dur="9s" repeatCount="indefinite"/></rect>')
    if fog:
        for i, y in enumerate((150, 210, 265)):
            out.append(f'<rect x="-200" y="{y}" width="1200" height="44" rx="22" fill="#e6e9ee" opacity=".35">'
                       f'<animateTransform attributeName="transform" type="translate" values="0 0;120 0;0 0" '
                       f'dur="{40 + i * 12}s" repeatCount="indefinite"/></rect>')

    # labels
    hour = now.strftime("%I").lstrip("0") + now.strftime(":%M %p")
    temp = round(wx["temp"])
    band_text = "#5b6675" if snowy else mix(ground, "#ffffff", 0.75)
    out.append(
        f'<text x="26" y="32" font-family="{MONO}" font-size="12" font-weight="700" letter-spacing="1.6" '
        f'fill="#ffffff" fill-opacity=".92">{escape(CITY)} · {temp}°C · {label} · {hour}</text>'
        f'<text x="26" y="362" font-family="{MONO}" font-size="10" fill="{band_text}">'
        f'{"demo data" if demo else "live · redrawn every 30 min"}</text>'
        f'<text x="774" y="362" text-anchor="end" font-family="{MONO}" font-size="10" fill="{band_text}">'
        f'each plant is a week of contributions · {year_total} this year</text>'
    )
    return svg(W, 380, "".join(out))


def tree(x, base, h, season, snowy, L):
    trunk = L("#6b4a35")
    top = base - h
    parts = [f'<g stroke="{trunk}" stroke-linecap="round" fill="none">',
             f'<line x1="{x}" y1="{base}" x2="{x}" y2="{top}" stroke-width="5"/>']
    for (sx, sy, ex, ey) in ((0, .55, -18, .9), (0, .62, 17, .95), (0, .8, -9, 1.05), (0, .85, 10, 1.08)):
        parts.append(f'<line x1="{x + sx}" y1="{base - h * sy:.0f}" x2="{x + ex}" y2="{base - h * ey:.0f}" stroke-width="2.5"/>')
    parts.append('</g>')
    if season != "winter":
        color = {"spring": "#f3b7cf", "summer": "#5f9a4c", "autumn": "#d9822b"}[season]
        for dx, dy, r in ((-14, .92, 12), (12, .97, 13), (0, 1.06, 14), (-4, .85, 10)):
            parts.append(f'<circle cx="{x + dx}" cy="{base - h * dy:.0f}" r="{r}" fill="{L(color)}" opacity=".95"/>')
    if snowy:
        for dx, dy in ((-18, .9), (17, .95), (0, 1.0), (-9, 1.05), (10, 1.08)):
            parts.append(f'<circle cx="{x + dx}" cy="{base - h * dy - 2:.0f}" r="3.5" fill="#f6f9fc"/>')
    return "".join(parts)


def garden(weeks, season, snowy, wind, L, rnd):
    sums = [sum(c for _, c in w) for w in weeks]
    peak = max(sums) or 1
    nonzero = sorted(s for s in sums if s)
    bloom_at = nonzero[int(len(nonzero) * 0.75)] if nonzero else 10 ** 9
    stem = L("#7d8b8f" if season == "winter" else "#4f7f4a")
    leaf = L("#93a7ac" if season == "winter" else "#6f9a63")
    amp = 1.5 + min(wind, 40) / 40 * 4
    step = 740 / len(sums)
    out = []
    for i, s in enumerate(sums):
        x = 32 + i * step
        base = 303
        g = []
        if s == 0:  # a sprout waiting for a commit
            g.append(f'<line x1="{x:.1f}" y1="{base}" x2="{x:.1f}" y2="{base - 6}" stroke="{stem}" stroke-width="1.6"/>'
                     f'<ellipse cx="{x - 3:.1f}" cy="{base - 6}" rx="3" ry="1.5" fill="{leaf}"/>'
                     f'<ellipse cx="{x + 3:.1f}" cy="{base - 6}" rx="3" ry="1.5" fill="{leaf}"/>')
        else:
            h = 14 + 64 * math.sqrt(s / peak)
            g.append(f'<line x1="{x:.1f}" y1="{base}" x2="{x:.1f}" y2="{base - h:.0f}" stroke="{stem}" '
                     f'stroke-width="2" stroke-linecap="round"/>')
            y, side = base - 9, -1
            while y > base - h + 6:
                cx = x + side * 4
                g.append(f'<ellipse cx="{cx:.1f}" cy="{y:.0f}" rx="4.5" ry="1.8" fill="{leaf}" '
                         f'transform="rotate({-side * 30} {cx:.1f} {y:.0f})"/>')
                y -= 11
                side = -side
            ty = base - h
            if s >= bloom_at:
                petal = L(FLOWER[season])
                g.append("".join(f'<circle cx="{x + 3.2 * math.cos(a):.1f}" cy="{ty + 3.2 * math.sin(a):.1f}" r="2.6" fill="{petal}"/>'
                                 for a in (k * math.pi / 2.5 for k in range(5))))
                g.append(f'<circle cx="{x:.1f}" cy="{ty:.0f}" r="2" fill="{L("#f2c94c")}"/>')
            else:
                g.append(f'<circle cx="{x:.1f}" cy="{ty:.0f}" r="2.2" fill="{leaf}"/>')
            if snowy:
                g.append(f'<ellipse cx="{x:.1f}" cy="{ty - 2:.0f}" rx="3" ry="1.6" fill="#f6f9fc"/>')
        d = rnd.uniform(3.5, 5.5) / (1 + wind / 40)
        out.append(f'<g><animateTransform attributeName="transform" type="rotate" '
                   f'values="{-amp:.1f} {x:.1f} {base};{amp:.1f} {x:.1f} {base};{-amp:.1f} {x:.1f} {base}" '
                   f'dur="{d:.1f}s" begin="-{rnd.uniform(0, d):.1f}s" repeatCount="indefinite"/>{"".join(g)}</g>')
    return "".join(out)


def cat(x, base, phase):
    ink = "#1d1d24"
    eyes = "#ffd36b" if phase != "day" else "#9be37a"
    return (
        f'<g transform="translate({x} {base})" fill="{ink}">'
        f'<path d="M-9 -6 C-20 -8 -22 -22 -15 -27" stroke="{ink}" stroke-width="3" fill="none" stroke-linecap="round">'
        f'<animateTransform attributeName="transform" type="rotate" values="0 -9 -6;14 -9 -6;0 -9 -6" dur="2.8s" repeatCount="indefinite"/></path>'
        f'<ellipse cx="0" cy="-8" rx="11" ry="8"/>'
        f'<circle cx="9" cy="-17" r="6.5"/>'
        f'<polygon points="4,-21 5,-28 9,-23"/><polygon points="10,-23 14,-28 14,-20"/>'
        f'<g fill="{eyes}"><circle cx="8" cy="-17.5" r="1.1"/><circle cx="12" cy="-17.5" r="1.1"/>'
        f'<animate attributeName="opacity" values="1;1;0;1" keyTimes="0;.93;.96;1" dur="5s" repeatCount="indefinite"/></g>'
        f'</g>'
    )


# ───────────────────────────── cards ─────────────────────────────

def card_bg(h):
    return (f'<defs><linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0" stop-color="#1f2b3d"/><stop offset="1" stop-color="#2b4a2d"/></linearGradient></defs>'
            f'<rect width="{W}" height="{h}" fill="url(#bg)"/>')


def grass(h, seed):
    rnd = random.Random(seed)
    out = ['<g stroke="#8fbf62" stroke-width="1.5" fill="none" stroke-linecap="round" opacity=".45">']
    for x in range(14, W, 24):
        t = rnd.uniform(10, 18)
        d = rnd.uniform(3, 5)
        out.append(f'<path d="M{x} {h} C{x + 2} {h - t * .6:.0f} {x + 5} {h - t * .8:.0f} {x + 7} {h - t:.0f}">'
                   f'<animateTransform attributeName="transform" type="rotate" values="-4 {x} {h};4 {x} {h};-4 {x} {h}" '
                   f'dur="{d:.1f}s" begin="-{rnd.uniform(0, d):.1f}s" repeatCount="indefinite"/></path>')
    out.append('</g>')
    return "".join(out)


def title(text):
    return (f'<text x="30" y="40" font-family="{MONO}" font-size="11" font-weight="700" letter-spacing="2" '
            f'fill="#9ccc65">✿ {escape(text)}</text>')


def projects_card(repos):
    rows = repos[:6]
    h = 14 + len(rows) * 86
    out = [f'<rect width="{W}" height="{h}" fill="#0d1117"/>']
    for i, r in enumerate(rows):
        y = 10 + i * 86
        desc = r.get("description") or "No description yet."
        if len(desc) > 78:
            desc = desc[:76].rstrip() + "…"
        out.append(
            f'<text x="26" y="{y + 38}" font-family="{MONO}" font-size="11" fill="#6e7681">{i + 1:02d}</text>'
            f'<text x="62" y="{y + 40}" font-family="{SANS}" font-size="19" font-weight="600" fill="#e6edf3">{escape(r["name"])}</text>'
            f'<text x="62" y="{y + 64}" font-family="{MONO}" font-size="12" fill="#8b949e">{escape(desc)}</text>'
            f'<text x="776" y="{y + 64}" text-anchor="end" font-family="{MONO}" font-size="11" fill="#8b949e">★ {r["stargazerCount"]}</text>'
        )
        lang = r.get("primaryLanguage")
        if lang:
            out.append(f'<circle cx="640" cy="{y + 35}" r="4.5" fill="{lang["color"] or "#8b949e"}"/>'
                       f'<text x="652" y="{y + 39}" font-family="{MONO}" font-size="11" fill="#8b949e">{escape(lang["name"])}</text>')
        if i < len(rows) - 1:
            out.append(f'<line x1="40" y1="{y + 86}" x2="760" y2="{y + 86}" stroke="#21262d"/>')
    return svg(W, h, "".join(out))


def garden_beds_card(sizes):
    total = sum(v[0] for v in sizes.values()) or 1
    rows = sorted(sizes.items(), key=lambda kv: -kv[1][0])[:5]
    h = 86 + len(rows) * 30 + 34
    out = [card_bg(h), title("GARDEN BEDS")]
    for i, (name, (size, color)) in enumerate(rows):
        y = 88 + i * 30
        pct = size * 100 / total
        width = max(10, 430 * pct / 100)
        out.append(
            f'<rect x="30" y="{y - 12}" width="16" height="16" rx="4" fill="{color}"/>'
            f'<text x="38" y="{y}" text-anchor="middle" font-family="{SANS}" font-size="9" font-weight="700" fill="#fff">{escape(name[:1])}</text>'
            f'<text x="58" y="{y + 1}" font-family="{SANS}" font-size="13" font-weight="600" fill="#e6edf3">{escape(name)}</text>'
            f'<rect x="250" y="{y - 9}" width="430" height="10" rx="5" fill="#3a4a3e"/>'
            f'<rect x="250" y="{y - 9}" width="{width:.1f}" height="10" rx="5" fill="{color}">'
            f'<animate attributeName="width" values="0;{width:.1f}" dur="1.4s" fill="freeze"/></rect>'
            f'<text x="770" y="{y + 1}" text-anchor="end" font-family="{MONO}" font-size="11" fill="#c9d1d9">'
            f'{"&lt;1" if pct < 1 else round(pct)}%</text>'
        )
    out.append(grass(h, 1))
    return svg(W, h, "".join(out))


def streaks(days, today):
    counts = {d: c for d, c in days}
    longest = run = 0
    for d, c in sorted(days):
        run = run + 1 if c else 0
        longest = max(longest, run)
    cur, d = 0, today
    if not counts.get(d):
        d -= timedelta(days=1)  # today isn't over yet
    while counts.get(d):
        cur += 1
        d -= timedelta(days=1)
    return cur, longest


def growing_season_card(days, today, year_total):
    days = sorted(d for d in days if d[0] <= today)
    recent = days[-26 * 7:]
    # align columns to weeks (Sunday first, like GitHub)
    offset = (recent[0][0].weekday() + 1) % 7
    nonzero = sorted(c for _, c in recent if c)
    q = [nonzero[int(len(nonzero) * k)] for k in (.25, .5, .75)] if nonzero else [1, 2, 3]
    best = max((c for _, c in recent), default=0)
    best_day = max((d for d, c in recent if c == best), default=None) if best else None
    levels = ["#2b3a3a", "#3e5f33", "#5b8c3a", "#86bf4a"]
    h = 236
    out = [card_bg(h), title("GROWING SEASON · 26 WEEKS")]
    for i, (d, c) in enumerate(recent):
        k = i + offset
        col, row = k // 7, k % 7
        if c == 0:
            fill = levels[0]
        elif d == best_day:
            fill = "#f2c94c"
        else:
            fill = levels[1 + sum(c > t for t in q[:2])]
        out.append(f'<rect x="{30 + col * 15}" y="{66 + row * 15}" width="12" height="12" rx="3" fill="{fill}">'
                   f'<title>{d.isoformat()}: {c}</title></rect>')
    cur, longest = streaks(days, today)
    plural = lambda n: f"{n} day" + ("" if n == 1 else "s")
    for i, (lab, val) in enumerate((("WATERED IN A ROW", plural(cur)), ("LONGEST BLOOM", plural(longest)),
                                    ("SEEDS THIS YEAR", str(year_total)))):
        y = 78 + i * 46
        out.append(f'<text x="480" y="{y}" font-family="{MONO}" font-size="9" letter-spacing="1.5" fill="#c9d1d9">{lab}</text>'
                   f'<text x="480" y="{y + 24}" font-family="{SANS}" font-size="20" font-weight="700" fill="#ffffff">{val}</text>')
    out.append(grass(h, 2))
    return svg(W, h, "".join(out))


# ───────────────────────────── main ─────────────────────────────

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="dist")
    ap.add_argument("--demo", action="store_true", help="use made-up contribution data")
    ap.add_argument("--at", help="pretend it is this Istanbul time, e.g. 2026-12-19T22:30")
    ap.add_argument("--code", type=int, help="pretend this WMO weather code")
    ap.add_argument("--cloud", type=int, help="pretend this cloud cover %%")
    ap.add_argument("--temp", type=float)
    a = ap.parse_args()

    now = datetime.fromisoformat(a.at).replace(tzinfo=TZ) if a.at else datetime.now(TZ)
    wx = fetch_weather()
    if a.at:  # keep sunrise/sunset on the pretended day
        shift = now.date() - wx["sunrise"].date()
        wx["sunrise"] += shift
        wx["sunset"] += shift
    for key in ("code", "cloud", "temp"):
        if getattr(a, key) is not None:
            wx[key] = getattr(a, key)

    token = os.environ.get("GITHUB_TOKEN")
    if a.demo or not token:
        if not a.demo:
            print("GITHUB_TOKEN not set: using demo data")
        days, pinned, sizes = demo_github(now.date())
    else:
        days, pinned, sizes = fetch_github(token)

    days = sorted(d for d in days if d[0] <= now.date())
    weeks = [days[max(0, len(days) - 7 * (52 - i)):len(days) - 7 * (51 - i)] for i in range(52)]
    year_total = sum(c for d, c in days if d.year == now.year)

    os.makedirs(a.out, exist_ok=True)
    files = {
        "scene.svg": scene(wx, now, weeks, year_total, demo=a.demo or not token),
        "projects.svg": projects_card(pinned),
        "garden-beds.svg": garden_beds_card(sizes),
        "growing-season.svg": growing_season_card(days, now.date(), year_total),
    }
    for name, content in files.items():
        with open(os.path.join(a.out, name), "w", encoding="utf-8") as fh:
            fh.write(content)
    print(f"{now:%Y-%m-%d %H:%M} | {describe(wx['code'])[0]} | {wx['temp']} C | cloud {wx['cloud']}% | "
          f"{year_total} contributions this year -> {a.out}/")


if __name__ == "__main__":
    main()
