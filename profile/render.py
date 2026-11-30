#!/usr/bin/env python3
"""
Lohitha Damisetti — GitHub profile README cards (v3).

Every card is a standalone animated SVG (CSS keyframes + SMIL, fonts embedded
as subset WOFF data URIs) so it plays inside GitHub's <img> sandbox.

  python profile/render.py          # render all cards into profile/cards/
  STATIC=1 python profile/render.py # final frame only

With GITHUB_TOKEN set (the Action does this) it pulls the real avatar,
contribution calendar, stats, languages and GitHub achievements.
"""
import base64, io, json, math, os, random, re, urllib.request, datetime as dt
from pathlib import Path

from fontTools import subset as ftsubset
from fontTools.ttLib import TTFont
from PIL import Image, ImageOps, ImageFilter

USER = "lohithadamisetti123"
NAME = "Lohitha Damisetti"
ROOT = Path(__file__).resolve().parent
OUT = ROOT / "cards"
FONTS = ROOT / "fonts"
STATIC = os.environ.get("STATIC") == "1"
OUT.mkdir(exist_ok=True)
ICONS = json.loads((ROOT / "icons.json").read_text())

# ─────────── palette: charcoal + tangerine / butter / sage / blush ───────────
BG, BG2, LINE = "#0F1012", "#17191C", "#26292E"
TEXT, MUTE, DIM = "#F3EEE6", "#A29C94", "#5E5A55"
TANG, BUTTER, SAGE, BLUSH = "#FF8A3D", "#FFD45C", "#8FD694", "#FF9EB1"
HEAT = ["#1C1E22", "#2E4429", "#4C7A38", "#8FD694", "#FFD45C", "#FF8A3D"]

FONT_FILES = {
    "b5": ("Brico", "bricolage-grotesque-latin-500-normal.woff", 500, "normal"),
    "b7": ("Brico", "bricolage-grotesque-latin-700-normal.woff", 700, "normal"),
    "b8": ("Brico", "bricolage-grotesque-latin-800-normal.woff", 800, "normal"),
    "mo": ("Frag", "fragment-mono-latin-400-normal.woff", 400, "normal"),
}
_tt, _faces = {}, {}


def tw(key, s, size, ls=0.0):
    if key not in _tt:
        _tt[key] = TTFont(FONTS / FONT_FILES[key][1])
    f = _tt[key]
    cmap, hmtx, upm = f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm
    return sum(hmtx[cmap.get(ord(c), cmap.get(32))][0] for c in s) / upm * size + ls * max(0, len(s) - 1)


def face(key, chars):
    fam, fn, wt, st = FONT_FILES[key]
    chars = "".join(sorted(set(chars + " ")))
    if (key, chars) not in _faces:
        f = TTFont(FONTS / fn)
        o = ftsubset.Options()
        o.flavor, o.layout_features, o.name_IDs, o.notdef_outline = "woff", ["kern", "liga"], [], True
        s = ftsubset.Subsetter(o)
        s.populate(text=chars)
        s.subset(f)
        b = io.BytesIO()
        f.flavor = "woff"
        f.save(b)
        _faces[(key, chars)] = (f"@font-face{{font-family:'{fam}';font-weight:{wt};font-style:{st};"
                                f"src:url(data:font/woff;base64,{base64.b64encode(b.getvalue()).decode()}) format('woff')}}")
    return _faces[(key, chars)]


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


BASE_CSS = """
.b{font-family:'Brico',system-ui,sans-serif}.m{font-family:'Frag',ui-monospace,monospace}
.rise{animation:rise .9s cubic-bezier(.16,1,.3,1) both}@keyframes rise{from{opacity:0;transform:translateY(16px)}}
.fade{animation:fade 1s ease both}@keyframes fade{from{opacity:0}}
.pop{transform-box:fill-box;transform-origin:center;animation:pop .7s cubic-bezier(.34,1.56,.64,1) both}@keyframes pop{from{opacity:0;transform:scale(.3)}}
.blink{animation:blink 1.1s steps(1) infinite}@keyframes blink{50%{opacity:0}}
.breathe{animation:breathe 2.4s ease-in-out infinite}@keyframes breathe{50%{opacity:.35}}
"""
REDUCED = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"


def doc(name, w, h, body, css="", fonts=("b7", "mo")):
    text = "".join(re.findall(r">([^<>]+)<", body)).replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    style = "".join(face(k, text) for k in fonts) + BASE_CSS + css + REDUCED + ("*{animation:none!important}" if STATIC else "")
    if STATIC:
        body = re.sub(r"<(animate|animateTransform|animateMotion|set)\b[^>]*/>", "", body)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w}" height="{h}" '
           f'viewBox="0 0 {w} {h}" fill="none"><style>{style}</style>{body}</svg>')
    (OUT / name).write_text(svg, encoding="utf-8")
    print(f"  {name:<28} {len(svg) / 1024:7.1f} KB")


def card(w, h, title=None, sub=None, rx=18):
    s = (f'<defs><linearGradient id="topglow" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".045"/>'
         f'<stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient></defs>'
         f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="{rx}" fill="{BG}" stroke="{LINE}"/>'
         f'<rect x="1" y="1" width="{w - 2}" height="80" rx="{rx}" fill="url(#topglow)" opacity=".5"/>')
    if title:
        s += f'<text x="32" y="48" class="b fade" font-weight="700" font-size="21" fill="{TEXT}">{esc(title)}</text>'
    if sub:
        s += f'<text x="{w - 32}" y="47" text-anchor="end" class="m fade" font-size="11.5" letter-spacing="1" fill="{DIM}">{esc(sub)}</text>'
    return s


def _lum(hx):
    hx = hx.lstrip("#")
    r, g, b = (int(hx[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return .2126 * r + .7152 * g + .0722 * b


def icon(slug, x, y, size, color=None):
    ic = ICONS[slug]
    col = color or "#" + ic["hex"]
    if _lum(col) < 0.18:
        col = TEXT
    return f'<g transform="translate({x} {y}) scale({size / 24:.4f})"><path d="{ic["d"]}" fill="{col}"/></g>'


def star(cx, cy, r, fill, n=5, inner=.45):
    pts = []
    for k in range(2 * n):
        a = math.pi * k / n - math.pi / 2
        rr = r if k % 2 == 0 else r * inner
        pts.append(f"{cx + rr * math.cos(a):.1f} {cy + rr * math.sin(a):.1f}")
    return f'<path d="M{"L".join(pts)}Z" fill="{fill}"/>'


# ─────────── data ───────────
def gql(q, v):
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not tok:
        raise RuntimeError("no token")
    req = urllib.request.Request("https://api.github.com/graphql", data=json.dumps({"query": q, "variables": v}).encode(),
                                 headers={"Authorization": f"bearer {tok}", "Content-Type": "application/json", "User-Agent": "profile-render"})
    out = json.load(urllib.request.urlopen(req, timeout=30))
    if "errors" in out:
        raise RuntimeError(out["errors"])
    return out["data"]


def load_stats():
    q = """query($u:String!){user(login:$u){createdAt followers{totalCount}
      repositoriesContributedTo(contributionTypes:[COMMIT,PULL_REQUEST,ISSUE]){totalCount}
      pullRequests{totalCount} issues{totalCount}
      repositories(ownerAffiliations:OWNER,first:100,isFork:false,privacy:PUBLIC,orderBy:{field:PUSHED_AT,direction:DESC}){totalCount
        nodes{stargazerCount languages(first:8,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}
      contributionsCollection{totalCommitContributions restrictedContributionsCount
        contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}"""
    try:
        u = gql(q, {"u": USER})["user"]
        cc = u["contributionsCollection"]
        days = [(d["date"], d["contributionCount"]) for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
        langs = {}
        for n in u["repositories"]["nodes"]:
            for e in n["languages"]["edges"]:
                k = e["node"]["name"]
                langs.setdefault(k, [0, e["node"]["color"] or "#888888"])
                langs[k][0] += e["size"]
        print("  stats: live GraphQL")
        return dict(days=days, total=cc["contributionCalendar"]["totalContributions"],
                    commits=cc["totalCommitContributions"] + cc["restrictedContributionsCount"],
                    prs=u["pullRequests"]["totalCount"], issues=u["issues"]["totalCount"],
                    repos=u["repositories"]["totalCount"], stars=sum(n["stargazerCount"] for n in u["repositories"]["nodes"]),
                    followers=u["followers"]["totalCount"], contributed=u["repositoriesContributedTo"]["totalCount"],
                    years=max(1, (dt.date.today() - dt.date.fromisoformat(u["createdAt"][:10])).days // 365),
                    langs=sorted(((k, v[0], v[1]) for k, v in langs.items()), key=lambda x: -x[1]), sample=False)
    except Exception as e:
        print(f"  stats: SAMPLE ({type(e).__name__}) — set GITHUB_TOKEN for real data")
        rnd = random.Random(5)
        today = dt.date.today()
        days = []
        for k in range(370, -1, -1):
            d = today - dt.timedelta(days=k)
            p = .55 + .3 * math.sin(k / 38) + (.12 if d.weekday() < 5 else -.25)
            days.append((d.isoformat(), (rnd.randint(1, 5) + (rnd.randint(0, 16) if rnd.random() < .22 else 0)) if rnd.random() < p else 0))
        tot = sum(c for _, c in days[-365:])
        langs = [("Java", 9e5, "#b07219"), ("Python", 7e5, "#3572A5"), ("JavaScript", 6e5, "#f1e05a"), ("TypeScript", 3e5, "#3178c6"),
                 ("Solidity", 2e5, "#AA6746"), ("Go", 1e5, "#00ADD8"), ("HTML", 9e4, "#e34c26")]
        return dict(days=days, total=tot, commits=int(tot * .82), prs=64, issues=21, repos=71, stars=58, followers=120,
                    contributed=12, years=2, langs=langs, sample=True)


ACH_NAMES = {"pull-shark": "Pull Shark", "yolo": "YOLO", "quickdraw": "Quickdraw", "pair-extraordinaire": "Pair Extraordinaire",
             "starstruck": "Starstruck", "galaxy-brain": "Galaxy Brain", "arctic-code-vault-contributor": "Arctic Code Vault",
             "public-sponsor": "Public Sponsor", "heart-on-your-sleeve": "Heart On Your Sleeve", "open-sourcerer": "Open Sourcerer"}


def load_achievements():
    try:
        req = urllib.request.Request(f"https://github.com/{USER}?tab=achievements", headers={"User-Agent": "Mozilla/5.0 profile-render"})
        html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "ignore")
        found = []
        for m in re.finditer(r"achievement=([a-z0-9-]+)&amp;tab=achievements", html):
            slug = m.group(1)
            if slug in [f[0] for f in found]:
                continue
            tier = re.search(r">\s*x(\d)\s*<", html[m.end(): m.end() + 1500])
            found.append((slug, int(tier.group(1)) if tier else 1))
        if not found:
            raise RuntimeError("none parsed")
        print(f"  achievements: live ({len(found)})")
        return found, False
    except Exception as e:
        print(f"  achievements: SAMPLE ({type(e).__name__})")
        return [("pull-shark", 2), ("yolo", 1), ("quickdraw", 1), ("pair-extraordinaire", 1)], True


def load_avatar():
    try:
        req = urllib.request.Request(f"https://avatars.githubusercontent.com/{USER}?size=520", headers={"User-Agent": "profile-render"})
        im = Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=15).read())).convert("RGB")
        print("  avatar: live")
        live = True
    except Exception as e:
        im = Image.open(ROOT / "portrait_fallback.png").convert("RGB")
        im = im.resize((im.width * 4, im.width * 4), Image.LANCZOS).filter(ImageFilter.SMOOTH_MORE)
        print(f"  avatar: fallback ({type(e).__name__})")
        live = False
    s = min(im.size)
    im = ImageOps.fit(im, (s, s)).resize((440, 440), Image.LANCZOS)
    b = io.BytesIO()
    im.save(b, "JPEG", quality=86, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode(), live


def streaks(days):
    longest = run = 0
    ls = le = start = None
    for d, c in days:
        if c:
            run += 1
            start = start or d
            if run > longest:
                longest, ls, le = run, start, d
        else:
            run, start = 0, None
    cur, cs, ce = 0, None, None
    for i, (d, c) in enumerate(reversed(days)):
        if c == 0 and i == 0:
            continue
        if c == 0:
            break
        cur += 1
        cs = d
        ce = ce or d
    return cur, cs, ce, longest, ls, le


def fmt(d):
    return dt.date.fromisoformat(d).strftime("%b %d") if d else "—"


# ─────────── 01 · HEADER: portrait with a contribution halo ───────────
def header(st):
    W, H = 1280, 560
    src, live = load_avatar()
    cx, cy, R = 300, 288, 150
    days = st["days"][-364:]
    weeks = [sum(c for _, c in days[k * 7:(k + 1) * 7]) for k in range(52)]
    mx = max(weeks) or 1
    halo = ""
    for k, v in enumerate(weeks):
        a = -90 + k * 360 / 52
        lvl = 0 if v == 0 else min(5, 1 + int(v / mx * 4.999))
        hgt = 8 + 30 * v / mx
        halo += (f'<g transform="rotate({a:.2f} {cx} {cy})"><rect class="bar" x="{cx + R + 20}" y="{cy - 4}" width="{hgt:.1f}" height="8" rx="3" '
                 f'fill="{HEAT[lvl] if lvl else "#2A2D32"}" style="animation-delay:{.6 + k * .02:.2f}s"/></g>')
    orbit_icons = ["react", "nodedotjs", "springboot", "python", "docker", "postgresql", "apachekafka", "googlegemini"]
    RO = R + 82
    orb = ""
    for k, slug in enumerate(orbit_icons):
        a = math.radians(-90 + k * 360 / len(orbit_icons) + 22)
        x, y = cx + RO * math.cos(a), cy + RO * math.sin(a)
        orb += (f'<g transform="translate({x:.1f} {y:.1f})"><g><animateTransform attributeName="transform" type="rotate" from="0" to="-360" dur="60s" repeatCount="indefinite"/>'
                f'<circle r="23" fill="{BG2}" stroke="{LINE}"/>{icon(slug, -11, -11, 22)}</g></g>')
    sx, sy = cx + R * .72, cy + R * .72
    portrait = (
        f'<defs><clipPath id="pc"><circle cx="{cx}" cy="{cy}" r="{R}"/></clipPath>'
        f'<linearGradient id="ring" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{TANG}"/><stop offset=".5" stop-color="{BUTTER}"/><stop offset="1" stop-color="{SAGE}"/></linearGradient>'
        f'<radialGradient id="glow"><stop offset="0" stop-color="{TANG}" stop-opacity=".28"/><stop offset="1" stop-color="{TANG}" stop-opacity="0"/></radialGradient></defs>'
        f'<circle cx="{cx}" cy="{cy}" r="{R + 120}" fill="url(#glow)"/>'
        f'<g><animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" to="360 {cx} {cy}" dur="60s" repeatCount="indefinite"/>'
        f'<circle cx="{cx}" cy="{cy}" r="{RO}" stroke="{LINE}" stroke-dasharray="2 7"/>{orb}</g>'
        f'{halo}'
        f'<g class="photo"><circle cx="{cx}" cy="{cy}" r="{R + 7}" stroke="url(#ring)" stroke-width="4"/>'
        f'<image href="{src}" xlink:href="{src}" x="{cx - R}" y="{cy - R}" width="{2 * R}" height="{2 * R}" clip-path="url(#pc)" preserveAspectRatio="xMidYMid slice"/></g>'
        f'<g class="pop" style="animation-delay:1.4s"><circle cx="{sx:.0f}" cy="{sy:.0f}" r="26" fill="{BG2}" stroke="{BG}" stroke-width="4"/>'
        f'<circle cx="{sx:.0f}" cy="{sy:.0f}" r="12" stroke="{TANG}" stroke-width="3"/><circle cx="{sx:.0f}" cy="{sy:.0f}" r="4" fill="{TANG}"/></g>'
    )
    x0 = 610
    roles = ["Full-stack & backend engineer", "Building AI-powered products", "Distributed systems nerd", "B.Tech Data Science, class of ’27"]
    D, n = 14, len(roles)
    per = 100 / n
    typing, css_type = "", ""
    for k, r in enumerate(roles):
        wpx = tw("mo", r, 22) + 4
        a0, a1 = k * per, (k + 1) * per
        t_in, t_out = a0 + per * .38, a0 + per * .97
        typing += (f'<g class="ty{k}"><clipPath id="tc{k}"><rect class="tw{k}" x="{x0}" y="236" width="{wpx:.0f}" height="36"/></clipPath>'
                   f'<text x="{x0}" y="262" class="m" font-size="22" fill="{BUTTER}" clip-path="url(#tc{k})">{esc(r)}</text>'
                   f'<rect class="cu{k}" x="{x0}" y="240" width="11" height="27" fill="{TANG}"/></g>')
        steps_w = "".join(f"{a0 + (t_in - a0) * j / len(r):.2f}%{{width:{tw('mo', r[:j], 22):.0f}px}}" for j in range(len(r) + 1))
        steps_x = "".join(f"{a0 + (t_in - a0) * j / len(r):.2f}%{{transform:translateX({tw('mo', r[:j], 22) + 2:.0f}px)}}" for j in range(len(r) + 1))
        css_type += (f".ty{k}{{opacity:0;animation:ty{k} {D}s linear infinite}}@keyframes ty{k}{{0%{{opacity:0}}{max(0, a0 - .01):.2f}%{{opacity:0}}{a0:.2f}%,{a1 - .01:.2f}%{{opacity:1}}{a1:.2f}%,100%{{opacity:0}}}}"
                     f".tw{k}{{animation:tw{k} {D}s steps(1) infinite}}@keyframes tw{k}{{0%{{width:0}}{steps_w}{t_out:.2f}%{{width:0}}}}"
                     f".cu{k}{{animation:cu{k} {D}s steps(1) infinite}}@keyframes cu{k}{{0%{{transform:translateX(0)}}{steps_x}{t_out:.2f}%{{transform:translateX(0)}}}}")
    right = (
        f'<text x="{x0}" y="132" class="m rise" font-size="15" fill="{MUTE}">~/github <tspan fill="{SAGE}">$</tspan> whoami</text>'
        f'<text x="{x0 - 3}" y="212" class="b rise" font-weight="800" font-size="70" letter-spacing="-2.5" fill="{TEXT}" style="animation-delay:.15s">{NAME}</text>'
        + typing
    )
    chips = [("pin", "Andhra Pradesh, India"), ("cap", "Aditya College of Engineering & Technology"), ("bolt", "Learning: System Design · LLMs · Kubernetes")]
    y = 322
    for k, (ic, t) in enumerate(chips):
        if ic == "pin":
            g = f'<path d="M{x0 + 9} {y - 15}a6 6 0 0 1 6 6c0 5-6 11-6 11s-6-6-6-11a6 6 0 0 1 6-6z" stroke="{TANG}" stroke-width="1.8"/><circle cx="{x0 + 9}" cy="{y - 9}" r="2" fill="{TANG}"/>'
        elif ic == "cap":
            g = f'<path d="M{x0} {y - 9}l9 -5l9 5l-9 5z" stroke="{BUTTER}" stroke-width="1.8" stroke-linejoin="round"/><path d="M{x0 + 4} {y - 6}v5c3 2 7 2 10 0v-5" stroke="{BUTTER}" stroke-width="1.8"/>'
        else:
            g = f'<path d="M{x0 + 11} {y - 16}l-7 9h5l-2 8l7 -10h-5z" fill="{SAGE}"/>'
        right += f'<g class="rise" style="animation-delay:{.4 + k * .08:.2f}s">{g}<text x="{x0 + 30}" y="{y}" class="b" font-weight="500" font-size="17" fill="{MUTE}">{esc(t)}</text></g>'
        y += 34
    right += f'<rect x="{x0}" y="420" width="{W - 60 - x0}" height="1" fill="{LINE}"/>'
    x = x0
    for k, (v, lab) in enumerate([(st["followers"], "followers"), (st["stars"], "stars"), (st["repos"], "repositories"), (st["total"], "contributions / yr")]):
        right += (f'<g class="rise" style="animation-delay:{.7 + k * .08:.2f}s"><text x="{x}" y="472" class="b" font-weight="800" font-size="34" letter-spacing="-1" fill="{TEXT}">{v:,}</text>'
                  f'<text x="{x}" y="496" class="m" font-size="12" fill="{DIM}">{lab}</text></g>')
        x += max(tw("b8", f"{v:,}", 34, -1), tw("mo", lab, 12)) + 44
    css = (css_type +
           ".bar{transform-box:fill-box;transform-origin:left center;animation:bar 1s cubic-bezier(.34,1.56,.64,1) both}@keyframes bar{from{transform:scaleX(0)}}"
           f".photo{{transform-box:view-box;transform-origin:{cx}px {cy}px;animation:photo 1.2s cubic-bezier(.34,1.3,.64,1) both}}@keyframes photo{{from{{opacity:0;transform:scale(.7)}}}}")
    body = card(W, H) + portrait + right
    if not live:
        body += f'<text x="{W - 32}" y="{H - 22}" text-anchor="end" class="m" font-size="9" fill="{DIM}">preview avatar — the GitHub Action embeds your real photo</text>'
    doc("01-header.svg", W, H, body, css, fonts=("b5", "b8", "mo"))


# ─────────── 02 · ABOUT as a code editor ───────────
def about():
    W, H = 1280, 470
    K, S, N, F, C, P = BLUSH, SAGE, BUTTER, TANG, DIM, TEXT
    lines = [
        [(C, "// about.ts")],
        [(K, "const "), (F, "lohitha"), (P, " = {")],
        [(P, "  role: "), (S, "\"Full-stack & Backend Engineer\""), (P, ",")],
        [(P, "  education: "), (S, "\"B.Tech Data Science (2023–2027)\""), (P, ",")],
        [(P, "  code: ["), (S, "\"Java\""), (P, ", "), (S, "\"Python\""), (P, ", "), (S, "\"Go\""), (P, ", "), (S, "\"TypeScript\""), (P, ", "), (S, "\"C++\""), (P, "],")],
        [(P, "  learning: ["), (S, "\"System Design\""), (P, ", "), (S, "\"AWS\""), (P, ", "), (S, "\"Kubernetes\""), (P, ", "), (S, "\"LLM Engineering\""), (P, "],")],
        [(P, "  projectsShipped: "), (N, "40"), (P, ",  "), (C, "// industry-grade, this year")],
        [(P, "  motto: "), (S, "\"I don’t just write code. I build things that scale.\""), (P, ",")],
        [(P, "};")],
    ]
    body = card(W, H)
    body += (f'<path d="M1 49V19A18 18 0 0 1 19 1H{W - 19}A18 18 0 0 1 {W - 1} 19V49Z" fill="{BG2}"/>'
             f'<circle cx="30" cy="25" r="6.5" fill="{TANG}"/><circle cx="52" cy="25" r="6.5" fill="{BUTTER}"/><circle cx="74" cy="25" r="6.5" fill="{SAGE}"/>'
             f'<path d="M104 49V20a8 8 0 0 1 8 -8h134a8 8 0 0 1 8 8v29Z" fill="{BG}"/><text x="122" y="37" class="m" font-size="13" fill="{TEXT}">about.ts</text>'
             f'<text x="{W - 30}" y="31" text-anchor="end" class="m" font-size="12" fill="{DIM}">TypeScript · UTF-8</text>'
             f'<rect x="0" y="49" width="{W}" height="1" fill="{LINE}"/>')
    y0, lh, t = 96, 38, .3
    for i, toks in enumerate(lines):
        y = y0 + i * lh
        segs = "".join(f'<tspan fill="{col}">{esc(txt)}</tspan>' for col, txt in toks)
        full = "".join(t_ for _, t_ in toks)
        wpx = tw("mo", full, 17) + 6
        dur = max(.2, len(full) * .016)
        body += (f'<text x="48" y="{y}" text-anchor="end" class="m" font-size="14" fill="{DIM}">{i + 1}</text>'
                 f'<clipPath id="ln{i}"><rect x="90" y="{y - 24}" width="{wpx:.0f}" height="34" class="ln" style="animation-duration:{dur:.2f}s;animation-delay:{t:.2f}s;animation-timing-function:steps({max(1, len(full))})"/></clipPath>'
                 f'<text x="92" y="{y}" class="m" font-size="17" clip-path="url(#ln{i})" xml:space="preserve">{segs}</text>')
        t += dur + .08
    yl = y0 + (len(lines) - 1) * lh
    body += (f'<rect x="{92 + tw("mo", "};", 17) + 4:.0f}" y="{yl - 18}" width="10" height="23" fill="{TANG}" class="blink"/>'
             f'<rect x="0" y="{H - 38}" width="{W}" height="1" fill="{LINE}"/>'
             f'<circle cx="38" cy="{H - 19}" r="4" fill="{SAGE}"/><text x="50" y="{H - 14}" class="m" font-size="12" fill="{DIM}">main   0 errors   Ln {len(lines)}, Col 3</text>'
             f'<text x="{W - 32}" y="{H - 14}" text-anchor="end" class="m" font-size="12" fill="{DIM}">Prettier: formatted</text>')
    css = ".ln{transform-box:fill-box;transform-origin:left;animation-name:ln;animation-fill-mode:both}@keyframes ln{from{transform:scaleX(0)}}"
    doc("02-about.svg", W, H, body, css, fonts=("mo",))


# ─────────── 03 · TECH STACK icon wall ───────────
STACK = [
    ("Languages", ["openjdk", "python", "javascript", "typescript", "go", "cplusplus", "solidity"]),
    ("Frontend", ["react", "nextdotjs", "vuedotjs", "electron", "tailwindcss", "vite", "bootstrap"]),
    ("Backend", ["nodedotjs", "express", "springboot", "fastapi", "githubactions"]),
    ("Data", ["postgresql", "mongodb", "mysql", "redis", "apachekafka", "rabbitmq", "apacheflink", "duckdb"]),
    ("Cloud & AI", ["docker", "kubernetes", "aws:AWS", "linux", "git", "ollama", "googlegemini", "langchain", "ethereum", "chainlink"]),
]


def stack():
    W, H = 1280, 540
    total = sum(len(i) for _, i in STACK)
    body = card(W, H, "Tech Stack", f"{total} TOOLS IN ROTATION")
    y, k = 100, 0
    for gi, (gname, items) in enumerate(STACK):
        body += f'<text x="32" y="{y + 35}" class="m fade" font-size="13" letter-spacing="1" fill="{MUTE}">{esc(gname.upper())}</text>'
        x = 200
        for it in items:
            slug, _, label = it.partition(":")
            tile = f'<rect x="{x}" y="{y}" width="58" height="58" rx="14" fill="{BG2}" stroke="{LINE}"/>'
            if slug in ICONS:
                tile += icon(slug, x + 15, y + 15, 28)
            else:
                tile += f'<text x="{x + 29}" y="{y + 35}" text-anchor="middle" class="b" font-weight="800" font-size="15" fill="{BUTTER}">{esc(label)}</text>'
            body += f'<g class="pop" style="animation-delay:{.2 + k * .035:.2f}s"><g class="wave" style="animation-delay:{-k * .18:.2f}s">{tile}</g></g>'
            x += 72
            k += 1
        y += 86
        if gi < len(STACK) - 1:
            body += f'<rect x="32" y="{y - 14}" width="{W - 64}" height="1" fill="{LINE}" opacity=".6"/>'
    css = ".wave{animation:wave 4.5s ease-in-out infinite}@keyframes wave{0%,100%{transform:translateY(0)}50%{transform:translateY(-4px)}}"
    doc("03-stack.svg", W, H, body, css, fonts=("b7", "b8", "mo"))


# ─────────── 04 · STATS + LANGUAGES ───────────
def stats_card(st):
    W, H = 630, 340
    score = min(100, st["commits"] / 10 + st["stars"] * 1.5 + st["prs"] * 2 + st["followers"] * .4 + st["contributed"] * 2)
    grade = "S" if score >= 95 else "A+" if score >= 80 else "A" if score >= 65 else "A-" if score >= 50 else "B+" if score >= 35 else "B"
    rows = [("star", "Total stars earned", st["stars"], BUTTER), ("commit", "Commits (last year)", st["commits"], TANG),
            ("pr", "Pull requests", st["prs"], SAGE), ("issue", "Issues", st["issues"], BLUSH), ("repo", "Contributed to", st["contributed"], MUTE)]
    body = card(W, H, f"{NAME.split()[0]}’s GitHub Stats")
    for k, (ic, lab, v, col) in enumerate(rows):
        y, ix = 108 + k * 44, 34
        if ic == "star":
            g = star(ix + 9, y - 6, 9, col)
        elif ic == "commit":
            g = f'<circle cx="{ix + 9}" cy="{y - 6}" r="5" stroke="{col}" stroke-width="2"/><path d="M{ix - 1} {y - 6}h5M{ix + 14} {y - 6}h5" stroke="{col}" stroke-width="2"/>'
        elif ic == "pr":
            g = f'<circle cx="{ix + 3}" cy="{y - 15}" r="3" stroke="{col}" stroke-width="2"/><circle cx="{ix + 3}" cy="{y + 2}" r="3" stroke="{col}" stroke-width="2"/><circle cx="{ix + 15}" cy="{y + 2}" r="3" stroke="{col}" stroke-width="2"/><path d="M{ix + 3} {y - 12}v11M{ix + 15} {y - 1}v-7a4 4 0 0 0 -4 -4h-3" stroke="{col}" stroke-width="2"/>'
        elif ic == "issue":
            g = f'<circle cx="{ix + 9}" cy="{y - 6}" r="8" stroke="{col}" stroke-width="2"/><circle cx="{ix + 9}" cy="{y - 6}" r="2" fill="{col}"/>'
        else:
            g = f'<rect x="{ix + 1}" y="{y - 15}" width="16" height="18" rx="2" stroke="{col}" stroke-width="2"/><path d="M{ix + 5} {y - 15}v12" stroke="{col}" stroke-width="2"/>'
        body += (f'<g class="rise" style="animation-delay:{.2 + k * .08:.2f}s">{g}<text x="{ix + 32}" y="{y}" class="b" font-weight="500" font-size="17" fill="{MUTE}">{lab}:</text>'
                 f'<text x="330" y="{y}" class="b" font-weight="800" font-size="18" fill="{TEXT}">{v:,}</text></g>')
    gx, gy, gr = 510, 190, 70
    C = 2 * math.pi * gr
    body += (f'<defs><linearGradient id="gg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{BUTTER}"/><stop offset="1" stop-color="{TANG}"/></linearGradient></defs>'
             f'<circle cx="{gx}" cy="{gy}" r="{gr}" stroke="{BG2}" stroke-width="10"/>'
             f'<circle cx="{gx}" cy="{gy}" r="{gr}" stroke="url(#gg)" stroke-width="10" stroke-linecap="round" stroke-dasharray="{C * max(score, 4) / 100:.1f} {C:.1f}" '
             f'transform="rotate(-90 {gx} {gy})" class="arc" style="--c:{C:.1f}px"/>'
             f'<text x="{gx}" y="{gy + 15}" text-anchor="middle" class="b pop" font-weight="800" font-size="46" fill="{TEXT}" style="animation-delay:1.2s">{grade}</text>'
             f'<text x="{gx}" y="{gy + gr + 34}" text-anchor="middle" class="m" font-size="11" letter-spacing="1.5" fill="{DIM}">RANK</text>')
    css = ".arc{animation:arc 1.8s .3s cubic-bezier(.16,1,.3,1) both}@keyframes arc{from{stroke-dashoffset:var(--c)}}"
    doc("04-stats.svg", W, H, body, css, fonts=("b5", "b7", "b8", "mo"))


def langs_card(st):
    W, H = 630, 340
    langs = st["langs"][:8]
    tot = sum(l[1] for l in langs) or 1
    body = card(W, H, "Most Used Languages")
    x, bw = 32, W - 64
    body += f'<clipPath id="lb"><rect x="32" y="84" width="{bw}" height="14" rx="7"/></clipPath><g clip-path="url(#lb)">'
    for k, (n, v, col) in enumerate(langs):
        w = bw * v / tot
        body += f'<rect x="{x:.1f}" y="84" width="{w + .6:.1f}" height="14" fill="{col}" class="grow" style="animation-delay:{.3 + k * .1:.2f}s"/>'
        x += w
    body += "</g>"
    for k, (n, v, col) in enumerate(langs):
        lx, ly = 40 + (k % 2) * 290, 150 + (k // 2) * 46
        body += (f'<g class="rise" style="animation-delay:{.5 + k * .07:.2f}s"><circle cx="{lx + 6}" cy="{ly - 6}" r="7" fill="{col}"/>'
                 f'<text x="{lx + 24}" y="{ly}" class="b" font-weight="500" font-size="17" fill="{TEXT}">{esc(n)}</text>'
                 f'<text x="{lx + 250}" y="{ly}" text-anchor="end" class="m" font-size="14" fill="{MUTE}">{100 * v / tot:.1f}%</text></g>')
    if st["sample"]:
        body += f'<text x="{W - 32}" y="{H - 16}" text-anchor="end" class="m" font-size="9" fill="{DIM}">sample data</text>'
    css = ".grow{transform-box:fill-box;transform-origin:left;animation:grow 1s cubic-bezier(.16,1,.3,1) both}@keyframes grow{from{transform:scaleX(0)}}"
    doc("04-languages.svg", W, H, body, css, fonts=("b5", "b7", "mo"))


# ─────────── 05 · STREAK ───────────
def streak_card(st):
    W, H = 1280, 250
    days = st["days"][-365:]
    cur, cs, ce, longest, ls, le = streaks(days)
    body = card(W, H)
    cols = [(f"{st['total']:,}", "Total Contributions", f"{fmt(days[0][0])} – Present"),
            (f"{cur}", "Current Streak", f"{fmt(cs)} – {fmt(ce)}" if cur else "start one today"),
            (f"{longest}", "Longest Streak", f"{fmt(ls)} – {fmt(le)}")]
    for k, (v, lab, sub) in enumerate(cols):
        cx = 213 + k * 427
        if k == 1:
            C = 2 * math.pi * 60
            body += (f'<circle cx="{cx}" cy="114" r="60" stroke="{BG2}" stroke-width="7"/>'
                     f'<circle cx="{cx}" cy="114" r="60" stroke="{TANG}" stroke-width="7" stroke-linecap="round" stroke-dasharray="{C * max(.03, min(1, cur / max(longest, 1))):.1f} {C:.1f}" '
                     f'transform="rotate(-90 {cx} 114)" class="arc" style="--c:{C:.1f}px"/>'
                     f'<g class="flame"><path d="M{cx} 30c10 12 18 20 18 32a18 18 0 0 1 -36 0c0 -8 5 -12 8 -18c2 6 5 8 8 8c0 -8 0 -14 2 -22z" fill="{TANG}" stroke="{BG}" stroke-width="5"/>'
                     f'<path d="M{cx} 50c4 6 8 9 8 14a8 8 0 0 1 -16 0c0 -5 4 -8 8 -14z" fill="{BUTTER}"/></g>'
                     f'<text x="{cx}" y="132" text-anchor="middle" class="b pop" font-weight="800" font-size="46" fill="{TEXT}" style="animation-delay:.8s">{v}</text>'
                     f'<text x="{cx}" y="208" text-anchor="middle" class="b" font-weight="700" font-size="18" fill="{TANG}">{lab}</text>'
                     f'<text x="{cx}" y="230" text-anchor="middle" class="m" font-size="12" fill="{DIM}">{sub}</text>')
        else:
            body += (f'<g class="rise" style="animation-delay:{.2 + k * .1:.2f}s"><text x="{cx}" y="118" text-anchor="middle" class="b" font-weight="800" font-size="50" letter-spacing="-1.5" fill="{TEXT}">{v}</text>'
                     f'<text x="{cx}" y="156" text-anchor="middle" class="b" font-weight="700" font-size="18" fill="{TEXT}">{lab}</text>'
                     f'<text x="{cx}" y="180" text-anchor="middle" class="m" font-size="12" fill="{DIM}">{sub}</text></g>')
        if k < 2:
            body += f'<rect x="{cx + 213}" y="50" width="1" height="150" fill="{LINE}"/>'
    css = (".arc{animation:arc 1.6s .3s cubic-bezier(.16,1,.3,1) both}@keyframes arc{from{stroke-dashoffset:var(--c)}}"
           ".flame{transform-box:fill-box;transform-origin:bottom;animation:flame 1.2s ease-in-out infinite}@keyframes flame{50%{transform:scale(1.08,.94)}}")
    doc("05-streak.svg", W, H, body, css, fonts=("b7", "b8", "mo"))


# ─────────── 06 · CONTRIBUTION TETRIS ───────────
def contrib(st):
    W, H = 1280, 420
    days = st["days"][-371:]
    first = dt.date.fromisoformat(days[0][0])
    pad = (first.weekday() + 1) % 7  # GitHub weeks start on Sunday
    nz = sorted(c for _, c in days if c)
    q = [nz[min(len(nz) - 1, int(len(nz) * p))] for p in (.25, .5, .75, .93)] if nz else [1, 2, 3, 4]
    lvl = lambda c: 0 if c == 0 else 1 + sum(c > t for t in q)
    cs, gap = 17, 4
    ncols = (pad + len(days) + 6) // 7
    gx = round((W - ncols * (cs + gap) + gap) / 2)
    gy, D = 132, 16
    MN = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    cells, mask, labels, last_m = "", "", "", None
    busiest = max(range(len(days)), key=lambda i: days[i][1])
    bxy = None
    for i, (ds, c) in enumerate(days):
        idx = i + pad
        col, row = idx // 7, idx % 7
        x, y = gx + col * (cs + gap), gy + row * (cs + gap)
        d = dt.date.fromisoformat(ds)
        if d.day <= 7 and d.month != last_m:
            labels += f'<text x="{x}" y="{gy - 14}" class="m" font-size="12" fill="{MUTE}">{MN[d.month - 1]}</text>'
            last_m = d.month
        cells += f'<rect class="c" x="{x}" y="{y}" width="{cs}" height="{cs}" rx="4" fill="{HEAT[lvl(c)]}" style="animation-delay:{col * .045 + (6 - row) * .05:.2f}s"/>'
        mask += f'<rect x="{x}" y="{y}" width="{cs}" height="{cs}" rx="4"/>'
        if i == busiest:
            bxy = (x + cs / 2, y + cs)
        if i == len(days) - 1:
            cells += f'<rect x="{x - 2}" y="{y - 2}" width="{cs + 4}" height="{cs + 4}" rx="5" stroke="{TEXT}" stroke-width="1.5" class="breathe"/>'
    for k, lab in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        labels += f'<text x="{gx - 12}" y="{gy + k * (cs + gap) + 13}" text-anchor="end" class="m" font-size="11" fill="{DIM}">{lab}</text>'
    gh = 7 * (cs + gap)
    gw = ncols * (cs + gap)
    sweep = (f'<defs><mask id="cm"><g fill="#fff">{mask}</g></mask><linearGradient id="sw" x1="0" x2="1"><stop offset="0" stop-color="#FFF6D6" stop-opacity="0"/>'
             f'<stop offset=".5" stop-color="#FFF6D6" stop-opacity=".8"/><stop offset="1" stop-color="#FFF6D6" stop-opacity="0"/></linearGradient></defs>'
             f'<g mask="url(#cm)"><rect class="sweep" x="{gx - 160}" y="{gy}" width="160" height="{gh}" fill="url(#sw)"/></g>')
    call = ""
    if bxy and days[busiest][1]:
        bx, by = bxy
        lab = f"{days[busiest][1]} contributions on {fmt(days[busiest][0])}"
        lw = tw("mo", lab, 12) + 24
        lx = min(max(bx - lw / 2, 30), W - 30 - lw)
        ty = gy + gh + 16
        call = (f'<g class="tip"><path d="M{bx:.0f} {by + 2:.0f}V{ty}" stroke="{TEXT}" stroke-width="1.2" stroke-dasharray="2 3"/>'
                f'<rect x="{lx:.0f}" y="{ty}" width="{lw:.0f}" height="28" rx="8" fill="{TEXT}"/>'
                f'<text x="{lx + 12:.0f}" y="{ty + 18}" class="m" font-size="12" fill="{BG}">{esc(lab)}</text></g>')
    body = card(W, H, f"{st['total']:,} contributions in the last year", "CONTRIBUTION TETRIS")
    body += labels + cells + sweep + call
    lx = W - 32 - 6 * 21 - 82
    body += f'<text x="{lx}" y="{H - 26}" class="m" font-size="12" fill="{DIM}">Less</text>'
    for k in range(6):
        body += f'<rect x="{lx + 40 + k * 21}" y="{H - 39}" width="16" height="16" rx="4" fill="{HEAT[k]}"/>'
    body += f'<text x="{lx + 46 + 6 * 21}" y="{H - 26}" class="m" font-size="12" fill="{DIM}">More</text>'
    body += f'<text x="32" y="{H - 26}" class="m" font-size="12" fill="{DIM}">every day drops in like a block, then the year clears like a finished line</text>'
    css = (f".c{{transform-box:fill-box;transform-origin:center;animation:drop {D}s cubic-bezier(.3,.6,.4,1) infinite}}"
           "@keyframes drop{0%{transform:translateY(-240px);opacity:0}3%{opacity:1}7%{transform:translateY(0)}8.5%{transform:translateY(-5px)}10%{transform:translateY(0)}"
           "85%{transform:none;opacity:1}87%{transform:scale(1.3);opacity:1}91%,100%{transform:scale(0);opacity:0}}"
           f".sweep{{animation:sweep 5s 2.5s linear infinite}}@keyframes sweep{{from{{transform:translateX(0)}}to{{transform:translateX({gw + 320}px)}}}}"
           f".tip{{animation:tip {D}s infinite}}@keyframes tip{{0%,22%{{opacity:0}}27%,82%{{opacity:1}}86%,100%{{opacity:0}}}}")
    doc("06-contributions.svg", W, H, body, css, fonts=("b7", "mo"))


# ─────────── 07 · ACTIVITY GRAPH ───────────
def activity(st):
    W, H = 1280, 330
    days = st["days"][-60:]
    vals = [c for _, c in days]
    mx = max(vals) or 1
    x0, x1, y0, y1 = 70, W - 40, 96, H - 56
    pts = [(x0 + (x1 - x0) * i / (len(vals) - 1), y1 - (y1 - y0) * v / mx) for i, v in enumerate(vals)]
    d = f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"
    for i in range(1, len(pts)):
        (xa, ya), (xb, yb) = pts[i - 1], pts[i]
        m = (xa + xb) / 2
        d += f"C{m:.1f} {ya:.1f} {m:.1f} {yb:.1f} {xb:.1f} {yb:.1f}"
    area = d + f"L{x1} {y1}L{x0} {y1}Z"
    body = card(W, H, "Contribution Activity", "LAST 60 DAYS")
    for k in range(5):
        y = y1 - (y1 - y0) * k / 4
        body += (f'<path d="M{x0} {y:.0f}H{x1}" stroke="{LINE}"{"" if k == 0 else " stroke-dasharray=\"3 5\""}/>'
                 f'<text x="{x0 - 12}" y="{y + 4:.0f}" text-anchor="end" class="m" font-size="11" fill="{DIM}">{round(mx * k / 4)}</text>')
    for i in range(0, len(days), 7):
        body += f'<text x="{pts[i][0]:.0f}" y="{y1 + 24}" text-anchor="middle" class="m" font-size="11" fill="{DIM}">{dt.date.fromisoformat(days[i][0]):%d %b}</text>'
    body += (f'<defs><linearGradient id="ar" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{TANG}" stop-opacity=".42"/>'
             f'<stop offset="1" stop-color="{TANG}" stop-opacity="0"/></linearGradient>'
             f'<linearGradient id="lnf" x1="0" x2="1"><stop offset="0" stop-color="{SAGE}"/><stop offset=".5" stop-color="{BUTTER}"/><stop offset="1" stop-color="{TANG}"/></linearGradient></defs>'
             f'<path d="{area}" fill="url(#ar)" class="fade" style="animation-delay:1.4s"/>'
             f'<path d="{d}" stroke="url(#lnf)" stroke-width="3" pathLength="1" stroke-dasharray="1 1" class="draw"/>')
    top = sorted(vals)[-4]
    for i, (x, y) in enumerate(pts):
        if vals[i] and vals[i] >= top:
            body += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{BG}" stroke="{BUTTER}" stroke-width="2.5" class="pop" style="animation-delay:{.4 + 1.6 * i / len(pts):.2f}s"/>'
    lx, ly = pts[-1]
    body += f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="5" fill="{TANG}"/><circle cx="{lx:.1f}" cy="{ly:.1f}" r="5" stroke="{TANG}" class="ping"/>'
    css = (".draw{stroke-dashoffset:1;animation:draw 2s .3s cubic-bezier(.65,0,.35,1) forwards}@keyframes draw{to{stroke-dashoffset:0}}"
           ".ping{transform-box:fill-box;transform-origin:center;animation:ping 1.8s ease-out infinite}@keyframes ping{from{transform:scale(1);opacity:1}to{transform:scale(3.4);opacity:0}}"
           + (".draw{stroke-dashoffset:0}" if STATIC else ""))
    doc("07-activity.svg", W, H, body, css, fonts=("b7", "mo"))


# ─────────── 08 · TROPHIES ───────────
def trophies(st):
    W, H = 1280, 300
    T = [("Commits", st["commits"], [1000, 500, 200, 100, 50, 10]), ("Stars", st["stars"], [200, 100, 50, 20, 10, 1]),
         ("Pull Requests", st["prs"], [200, 100, 50, 20, 10, 1]), ("Repositories", st["repos"], [80, 50, 30, 20, 10, 1]),
         ("Followers", st["followers"], [500, 200, 100, 50, 20, 1]), ("Issues", st["issues"], [100, 50, 30, 20, 10, 1]),
         ("Experience", st["years"], [6, 5, 4, 3, 2, 1])]
    ranks = ["SSS", "SS", "S", "AAA", "AA", "A"]
    pal = {"S": (BUTTER, "#B8860B"), "A": ("#ECE7DF", "#8D8880"), "B": ("#E6A27A", "#8C5A3C")}
    body = card(W, H, "Trophy Cabinet", "AUTO-RANKED DAILY")
    w = (W - 64) / len(T)
    for k, (name, v, th) in enumerate(T):
        r = next((ranks[i] for i, t in enumerate(th) if v >= t), "B")
        c1, c2 = pal[r[0]]
        cx = 32 + w * k + w / 2
        cup = (f'<rect x="{cx - w / 2 + 8:.0f}" y="76" width="{w - 16:.0f}" height="196" rx="14" fill="{BG2}" stroke="{LINE}"/>'
               f'<defs><linearGradient id="tg{k}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient>'
               f'<clipPath id="tc{k}"><path d="M{cx - 30:.0f} 104h60v18a30 30 0 0 1 -60 0z"/></clipPath></defs>'
               f'<path d="M{cx - 30:.0f} 104h60v18a30 30 0 0 1 -60 0z" fill="url(#tg{k})"/>'
               f'<path d="M{cx - 30:.0f} 110h-9a10 10 0 0 0 9 18M{cx + 30:.0f} 110h9a10 10 0 0 1 -9 18" stroke="url(#tg{k})" stroke-width="4"/>'
               f'<path d="M{cx - 5:.0f} 151h10v15h-10z" fill="url(#tg{k})"/><rect x="{cx - 22:.0f}" y="166" width="44" height="9" rx="2" fill="url(#tg{k})"/>'
               f'<text x="{cx:.0f}" y="132" text-anchor="middle" class="b" font-weight="800" font-size="{15 if len(r) > 2 else 18}" fill="{BG}">{r}</text>'
               f'<g clip-path="url(#tc{k})"><path class="shine" d="M{cx - 40:.0f} 100h12l-22 60h-12z" fill="#fff" opacity=".55" style="animation-delay:{k * .45:.2f}s"/></g>'
               f'<text x="{cx:.0f}" y="210" text-anchor="middle" class="b" font-weight="700" font-size="16" fill="{TEXT}">{name}</text>'
               f'<text x="{cx:.0f}" y="235" text-anchor="middle" class="m" font-size="13" fill="{MUTE}">{v:,}{" yrs" if name == "Experience" else ""}</text>'
               f'<rect x="{cx - 40:.0f}" y="250" width="80" height="4" rx="2" fill="{LINE}"/>'
               f'<rect x="{cx - 40:.0f}" y="250" width="{max(4, 80 * min(1, v / th[0])):.0f}" height="4" rx="2" fill="{c1}" class="grow" style="animation-delay:{.6 + k * .08:.2f}s"/>')
        body += f'<g class="rise" style="animation-delay:{.15 + k * .08:.2f}s">{cup}</g>'
    css = (".shine{animation:shine 4.5s ease-in-out infinite}@keyframes shine{0%,60%{transform:translateX(0)}100%{transform:translateX(90px)}}"
           ".grow{transform-box:fill-box;transform-origin:left;animation:grow 1.2s cubic-bezier(.16,1,.3,1) both}@keyframes grow{from{transform:scaleX(0)}}")
    doc("08-trophies.svg", W, H, body, css, fonts=("b7", "b8", "mo"))


# ─────────── 09 · ACHIEVEMENTS ───────────
def glyph(slug, cx, cy, col):
    if slug == "pull-shark":
        return f'<path d="M{cx - 20} {cy + 8}Q{cx - 4} {cy - 4} {cx + 3} {cy - 20}Q{cx + 7} {cy - 2} {cx + 20} {cy + 8}Z" fill="{col}"/><path d="M{cx - 24} {cy + 14}q6 -5 12 0t12 0t12 0t12 0" stroke="{col}" stroke-width="2.4"/>'
    if slug == "yolo":
        return f'<path d="M{cx + 4} {cy - 22}L{cx - 11} {cy + 3}H{cx}L{cx - 5} {cy + 22}L{cx + 12} {cy - 4}H{cx + 1}Z" fill="{col}"/>'
    if slug == "quickdraw":
        return f'<circle cx="{cx}" cy="{cy}" r="14" stroke="{col}" stroke-width="2.4"/><circle cx="{cx}" cy="{cy}" r="4" fill="{col}"/><path d="M{cx} {cy - 24}V{cy - 10}M{cx} {cy + 10}V{cy + 24}M{cx - 24} {cy}H{cx - 10}M{cx + 10} {cy}H{cx + 24}" stroke="{col}" stroke-width="2.4"/>'
    if slug == "pair-extraordinaire":
        return f'<circle cx="{cx - 8}" cy="{cy}" r="14" stroke="{col}" stroke-width="2.4"/><circle cx="{cx + 8}" cy="{cy}" r="14" fill="{col}" fill-opacity=".85"/>'
    if slug in ("starstruck", "open-sourcerer"):
        return star(cx, cy, 22, col)
    if slug == "galaxy-brain":
        return f'<path d="M{cx} {cy}m-3 0a3 3 0 1 1 6 0a8 8 0 1 1 -16 0a13 13 0 1 1 26 0a18 18 0 1 1 -36 0" stroke="{col}" stroke-width="2.4"/>'
    if slug.startswith("arctic"):
        return "".join(f'<path d="M{cx} {cy}L{cx + 22 * math.cos(math.radians(a)):.1f} {cy + 22 * math.sin(math.radians(a)):.1f}" stroke="{col}" stroke-width="2.4"/>' for a in range(0, 360, 60))
    if slug in ("public-sponsor", "heart-on-your-sleeve"):
        return f'<path d="M{cx} {cy + 16}C{cx - 28} {cy - 2} {cx - 13} {cy - 24} {cx} {cy - 9}C{cx + 13} {cy - 24} {cx + 28} {cy - 2} {cx} {cy + 16}Z" fill="{col}"/>'
    return f'<path d="M{cx} {cy - 18}L{cx + 15} {cy - 9}V{cy + 9}L{cx} {cy + 18}L{cx - 15} {cy + 9}V{cy - 9}Z" stroke="{col}" stroke-width="2.4"/>'


def achievements(achs, sample):
    W, H = 1280, 300
    body = card(W, H, "GitHub Achievements", f"{len(achs)} UNLOCKED")
    n = min(len(achs), 8)
    w = (W - 64) / max(n, 4)
    off = (W - 64 - w * n) / 2
    for k, (slug, tier) in enumerate(achs[:8]):
        cx, cy = 32 + off + w * k + w / 2, 158
        rc = {2: "#C98A5B", 3: "#D6D2CB", 4: BUTTER}.get(min(tier, 4), LINE)
        hx = lambda r: "M" + "L".join(f"{cx + r * math.cos(math.radians(a - 90)):.1f} {cy + r * math.sin(math.radians(a - 90)):.1f}" for a in range(0, 360, 60)) + "Z"
        b = (f'<path d="{hx(62)}" fill="{BG2}" stroke="{rc}" stroke-width="{3 if tier > 1 else 1.5}" stroke-linejoin="round"/>'
             f'<path d="{hx(50)}" stroke="{LINE}" stroke-dasharray="3 4"/>{glyph(slug, cx, cy, [TANG, BUTTER, SAGE, BLUSH][k % 4])}')
        if tier > 1:
            b += (f'<rect x="{cx + 26:.0f}" y="{cy - 66}" width="38" height="24" rx="12" fill="{rc}"/>'
                  f'<text x="{cx + 45:.0f}" y="{cy - 49}" text-anchor="middle" class="m" font-size="12" fill="{BG}">x{tier}</text>')
        body += (f'<g class="flip" style="animation-delay:{.3 + k * .12:.2f}s,{2.5 + k * 1.3:.1f}s;transform-origin:{cx:.0f}px {cy}px">{b}</g>'
                 f'<text x="{cx:.0f}" y="{cy + 96}" text-anchor="middle" class="b rise" font-weight="700" font-size="15" fill="{TEXT}" style="animation-delay:{.5 + k * .12:.2f}s">'
                 f'{esc(ACH_NAMES.get(slug, slug.replace("-", " ").title()))}</text>')
    if sample:
        body += f'<text x="{W - 32}" y="{H - 14}" text-anchor="end" class="m" font-size="9" fill="{DIM}">sample — real achievements load in the GitHub Action</text>'
    css = (".flip{animation:fin 1s cubic-bezier(.34,1.56,.64,1) both,spin 12s ease-in-out infinite}"
           "@keyframes fin{from{opacity:0;transform:scale(.3) rotate(-40deg)}}"
           "@keyframes spin{0%,90%,100%{transform:scaleX(1)}93%{transform:scaleX(-1)}96%{transform:scaleX(1)}}")
    doc("09-achievements.svg", W, H, body, css, fonts=("b7", "mo"))


# ─────────── 10 · COMPETITIVE PROGRAMMING ───────────
def coding():
    W, H = 1280, 270
    P = [("leetcode", "LeetCode", "480+", "problems solved", .48), ("codechef", "CodeChef", "500+", "problems solved", .5),
         ("geeksforgeeks", "GeeksforGeeks", "200+", "problems solved", .2), ("hackerrank", "HackerRank", "7", "badges · 20 stars", .7)]
    body = card(W, H, "Competitive Programming", "1,180+ PROBLEMS SOLVED")
    w = (W - 64 - 3 * 16) / 4
    for k, (slug, name, num, lab, fr) in enumerate(P):
        x = 32 + k * (w + 16)
        col = "#" + ICONS[slug]["hex"]
        body += (f'<g class="rise" style="animation-delay:{.15 + k * .1:.2f}s"><rect x="{x:.0f}" y="78" width="{w:.0f}" height="164" rx="14" fill="{BG2}" stroke="{LINE}"/>'
                 f'<rect x="{x + 20:.0f}" y="98" width="44" height="44" rx="11" fill="{BG}"/>{icon(slug, round(x + 30), 108, 24)}'
                 f'<text x="{x + 78:.0f}" y="126" class="b" font-weight="700" font-size="17" fill="{TEXT}">{name}</text>'
                 f'<text x="{x + 20:.0f}" y="196" class="b" font-weight="800" font-size="46" letter-spacing="-1.5" fill="{TEXT}">{num}</text>'
                 f'<text x="{x + w - 20:.0f}" y="196" text-anchor="end" class="m" font-size="12" fill="{MUTE}">{lab}</text>'
                 f'<rect x="{x + 20:.0f}" y="216" width="{w - 40:.0f}" height="6" rx="3" fill="{BG}"/>'
                 f'<rect x="{x + 20:.0f}" y="216" width="{(w - 40) * fr:.0f}" height="6" rx="3" fill="{col if _lum(col) > .2 else TANG}" class="grow" style="animation-delay:{.6 + k * .1:.2f}s"/></g>')
    css = ".grow{transform-box:fill-box;transform-origin:left;animation:grow 1.4s cubic-bezier(.16,1,.3,1) both}@keyframes grow{from{transform:scaleX(0)}}"
    doc("10-coding.svg", W, H, body, css, fonts=("b7", "b8", "mo"))


# ─────────── 11 · PINNED-STYLE REPO CARDS ───────────
REPOS = [
    ("PolicyGuard-AI", "AI-powered privacy-risk analyzer for Privacy Policies and T&Cs — desktop, web and mobile.", "JavaScript", "#f1e05a", ["react", "electron", "nodedotjs", "docker"]),
    ("multi-tenant-saas", "Production-ready SaaS with secure tenant isolation, granular RBAC and team management.", "TypeScript", "#3178c6", ["nodedotjs", "express", "postgresql", "docker"]),
    ("payment-gateway", "Hosted checkout, merchant dashboard, UPI and card payments with order management.", "Java", "#b07219", ["springboot", "react", "postgresql", "docker"]),
    ("tech360-portal", "Unified hub: live contest tracker, DSA learning, resume builder and job drives.", "HTML", "#e34c26", ["html5", "css", "javascript", "bootstrap"]),
]


def repos():
    for i, (name, desc, lang, lc, ics) in enumerate(REPOS):
        W, H = 630, 210
        lines, cur = [], ""
        for wd in desc.split():
            if tw("b5", (cur + " " + wd).strip(), 16) > W - 68:
                lines.append(cur.strip())
                cur = wd
            else:
                cur += " " + wd
        lines.append(cur.strip())
        body = card(W, H)
        body += (f'<path d="M34 34h14a3 3 0 0 1 3 3v19h-15a2 2 0 0 0 0 4h15M36 34v22" stroke="{MUTE}" stroke-width="1.8"/>'
                 f'<text x="64" y="52" class="b" font-weight="700" font-size="20" fill="{TANG}">{esc(name)}</text>'
                 f'<rect x="{74 + tw("b7", name, 20):.0f}" y="34" width="58" height="24" rx="12" stroke="{LINE}"/>'
                 f'<text x="{103 + tw("b7", name, 20):.0f}" y="51" text-anchor="middle" class="m" font-size="11" fill="{MUTE}">Public</text>')
        for k, ln in enumerate(lines[:2]):
            body += f'<text x="34" y="{98 + k * 24}" class="b" font-weight="500" font-size="16" fill="{MUTE}">{esc(ln)}</text>'
        body += f'<circle cx="40" cy="{H - 42}" r="7" fill="{lc}"/><text x="56" y="{H - 37}" class="m" font-size="13" fill="{MUTE}">{lang}</text>'
        x = W - 34 - len(ics) * 34 + 6
        for k, s in enumerate(ics):
            body += f'<g class="pop" style="animation-delay:{.3 + k * .08:.2f}s"><rect x="{x}" y="{H - 60}" width="28" height="28" rx="7" fill="{BG2}"/>{icon(s, x + 6, H - 54, 16)}</g>'
            x += 34
        body += f'<path d="M1 {H - 18}V{H - 18}A17 17 0 0 0 18 {H - 1}H{W - 18}A17 17 0 0 0 {W - 1} {H - 18}" stroke="{lc}" stroke-width="2.5" class="bar" opacity=".85"/>'
        css = ".bar{stroke-dasharray:1400;animation:bar 1.4s .3s cubic-bezier(.16,1,.3,1) both}@keyframes bar{from{stroke-dashoffset:1400}}"
        doc(f"11-repo-{i + 1}.svg", W, H, body, css, fonts=("b5", "b7", "mo"))


# ─────────── 12 · CONNECT buttons + footer ───────────
LINKS = [("gmail", "Email"), ("linkedin", "LinkedIn"), ("github", "GitHub"), ("leetcode", "LeetCode"),
         ("codechef", "CodeChef"), ("geeksforgeeks", "GFG"), ("hackerrank", "HackerRank")]


def connect():
    for i, (slug, lab) in enumerate(LINKS):
        w, h = 180, 56
        ic = icon(slug, 18, 16, 24) if slug in ICONS else (f'<rect x="18" y="16" width="24" height="24" rx="5" fill="#0A66C2"/>'
                                                           f'<text x="30" y="34" text-anchor="middle" class="b" font-weight="700" font-size="14" fill="#fff">in</text>')
        body = (f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="14" fill="{BG}" stroke="{LINE}"/>{ic}'
                f'<text x="54" y="34" class="b" font-weight="700" font-size="16" fill="{TEXT}">{lab}</text>'
                f'<rect x="14" y="{h - 4}" width="{w - 28}" height="3" rx="1.5" fill="{[TANG, BUTTER, SAGE, BLUSH][i % 4]}" class="glow" style="animation-delay:{i * .3:.1f}s"/>')
        css = ".glow{animation:glow 2.1s ease-in-out infinite}@keyframes glow{0%,100%{opacity:.25}50%{opacity:1}}"
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none"><style>'
               + face("b7", lab + "in") + BASE_CSS + css + REDUCED + f"</style>{body}</svg>")
        (OUT / f"12-link-{i + 1}-{lab.lower()}.svg").write_text(svg, encoding="utf-8")
    W, H = 1280, 110
    msg = "Thanks for stopping by — let’s build something that scales."
    wpx = tw("mo", msg, 18)
    x = (W - wpx) / 2
    body = (f'<clipPath id="ft"><rect x="{x - 2:.0f}" y="36" width="{wpx + 4:.0f}" height="40" class="type"/></clipPath>'
            f'<text x="{x:.0f}" y="62" class="m" font-size="18" fill="{MUTE}" clip-path="url(#ft)">{esc(msg)}</text>')
    css = f".type{{transform-box:fill-box;transform-origin:left;animation:type 4s steps({len(msg)}) infinite alternate}}@keyframes type{{from{{transform:scaleX(0)}}55%,to{{transform:scaleX(1)}}}}"
    doc("12-footer.svg", W, H, body, css, fonts=("mo",))
    print(f"  12-link-*.svg                {len(LINKS)} buttons")


if __name__ == "__main__":
    print("rendering →", OUT)
    st = load_stats()
    achs, asample = load_achievements()
    header(st); about(); stack(); stats_card(st); langs_card(st); streak_card(st); contrib(st)
    activity(st); trophies(st); achievements(achs, asample); coding(); repos(); connect()
