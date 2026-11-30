#!/usr/bin/env python3
"""
Lohitha Damisetti — GitHub profile, rendered as a set of animated SVG panels.

Each panel is a standalone SVG (CSS keyframes + SMIL, fonts embedded as subset
WOFF data URIs), because GitHub shows README images in a sandbox with no JS.

  python profile/render.py          # render every panel into profile/cards/
  STATIC=1 python profile/render.py # no animation (final frame) for checks

With GITHUB_TOKEN set (the Action does this) it pulls your real avatar,
contribution calendar, stats and GitHub achievements.
Optional: PROFILE_EMAIL shows your address on the contact panel.
"""
import base64, calendar, io, json, math, os, random, re, sys, urllib.request, datetime as dt
from pathlib import Path

from fontTools import subset as ftsubset
from fontTools.ttLib import TTFont
from PIL import Image, ImageOps, ImageFilter

USER = "lohithadamisetti123"
CONTACT_LINE = os.environ.get("PROFILE_EMAIL", "Open to internships, roles & collaborations")
ROOT = Path(__file__).resolve().parent
OUT = ROOT / "cards"
FONTS = ROOT / "fonts"
STATIC = os.environ.get("STATIC") == "1"
OUT.mkdir(exist_ok=True)
W = 1280

# ─────────────── palette: paper, ink, vermilion, acid lime ───────────────
BONE, PAPER, INK, INK2 = "#ECE6DA", "#E1D9C9", "#15120E", "#211D17"
VERM, LIME, CLAY = "#FF4F1F", "#C9F04A", "#8C8273"
GREY = "#6E665A"          # muted text on paper
FOG = "#9A9183"           # muted text on ink

FONT_FILES = {
    "b4": ("Brico", "bricolage-grotesque-latin-400-normal.woff", 400, "normal"),
    "b5": ("Brico", "bricolage-grotesque-latin-500-normal.woff", 500, "normal"),
    "b7": ("Brico", "bricolage-grotesque-latin-700-normal.woff", 700, "normal"),
    "b8": ("Brico", "bricolage-grotesque-latin-800-normal.woff", 800, "normal"),
    "mo": ("Frag", "fragment-mono-latin-400-normal.woff", 400, "normal"),
    "si": ("Serif", "instrument-serif-latin-400-italic.woff", 400, "italic"),
    "sr": ("Serif", "instrument-serif-latin-400-normal.woff", 400, "normal"),
}
_tt, _faces = {}, {}


def tt(key):
    if key not in _tt:
        _tt[key] = TTFont(FONTS / FONT_FILES[key][1])
    return _tt[key]


def tw(key, s, size, ls=0.0):
    """exact advance width of s set in font `key` at `size` px"""
    f = tt(key)
    cmap, hmtx, upm = f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm
    w = sum(hmtx[cmap.get(ord(c), cmap.get(32))][0] for c in s)
    return w / upm * size + ls * max(0, len(s) - 1)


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
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


BASE_CSS = """
.b{font-family:'Brico',system-ui,sans-serif}.m{font-family:'Frag',ui-monospace,monospace}
.s{font-family:'Serif',Georgia,serif;font-style:italic}.sr{font-family:'Serif',Georgia,serif}
.up{animation:up 1.1s cubic-bezier(.16,1,.3,1) both}@keyframes up{from{transform:translateY(105%)}}
.rise{animation:rise 1s cubic-bezier(.16,1,.3,1) both}@keyframes rise{from{opacity:0;transform:translateY(22px)}}
.fade{animation:fade 1.2s ease both}@keyframes fade{from{opacity:0}}
.blink{animation:blink 1.6s ease-in-out infinite}@keyframes blink{50%{opacity:.2}}
.spin{transform-box:fill-box;transform-origin:center;animation:spin 24s linear infinite}@keyframes spin{to{transform:rotate(360deg)}}
.line{transform-box:fill-box;transform-origin:left;animation:line 1.4s cubic-bezier(.16,1,.3,1) both}@keyframes line{from{transform:scaleX(0)}}
"""
REDUCED = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
STATIC_CSS = "*{animation:none!important}"


def doc(name, h, body, css="", fonts=("b4", "mo")):
    text = "".join(re.findall(r">([^<>]+)<", body))
    text = text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    style = "".join(face(k, text) for k in fonts) + BASE_CSS + css + REDUCED + (STATIC_CSS if STATIC else "")
    if STATIC:
        body = re.sub(r"<(animate|animateTransform|animateMotion|set)\b[^>]*/>", "", body)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{W}" height="{h}" '
           f'viewBox="0 0 {W} {h}" fill="none"><style>{style}</style>{body}</svg>')
    (OUT / name).write_text(svg, encoding="utf-8")
    print(f"  {name:<26} {len(svg) / 1024:7.1f} KB")


def panel(h, fill, rx=22, top=True, bottom=True):
    a, b = (rx if top else 0), (rx if bottom else 0)
    return (f'<path d="M0 {a}A{a} {a} 0 0 1 {a} 0H{W - a}A{a} {a} 0 0 1 {W} {a}V{h - b}A{b} {b} 0 0 1 {W - b} {h}'
            f'H{b}A{b} {b} 0 0 1 0 {h - b}Z" fill="{fill}"/>')


def grain(h, uid, opacity=0.06):
    """paper grain via feTurbulence — gives the panels a printed feel"""
    return (f'<filter id="{uid}" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" seed="4"/>'
            f'<feColorMatrix values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1.6 -.55"/></filter>'
            f'<rect width="{W}" height="{h}" rx="22" filter="url(#{uid})" opacity="{opacity}"/>')


def star(cx, cy, r, fill, cls="", n=8, inner=.42):
    pts = []
    for k in range(2 * n):
        a = math.pi * k / n - math.pi / 2
        rr = r if k % 2 == 0 else r * inner
        pts.append(f"{cx + rr * math.cos(a):.1f} {cy + rr * math.sin(a):.1f}")
    c = f' class="{cls}"' if cls else ""
    return f'<path{c} d="M{"L".join(pts)}Z" fill="{fill}"/>'


def arrow(x, y, s, col, w=2):
    """north-east arrow drawn as a path (no glyph needed)"""
    return f'<path d="M{x} {y + s}L{x + s} {y}M{x + s * .28:.1f} {y}H{x + s}V{y + s * .72:.1f}" stroke="{col}" stroke-width="{w}" stroke-linecap="square"/>'


def masked(x, y_base, size, inner, delay, uid, h_ratio=1.0):
    """text that slides up out of an invisible slot (classic editorial reveal)"""
    top = y_base - size * h_ratio
    return (f'<clipPath id="{uid}"><rect x="0" y="{top:.0f}" width="{W}" height="{size * (h_ratio + .32):.0f}"/></clipPath>'
            f'<g clip-path="url(#{uid})"><g class="up" style="animation-delay:{delay}s">{inner}</g></g>')


def ring_text(cx, cy, r, text, size, col, uid, cls="m", ls=3):
    return (f'<path id="{uid}" d="M{cx - r} {cy}a{r} {r} 0 1 1 {2 * r} 0a{r} {r} 0 1 1 {-2 * r} 0" fill="none"/>'
            f'<text class="{cls}" font-size="{size}" letter-spacing="{ls}" fill="{col}"><textPath href="#{uid}" xlink:href="#{uid}" '
            f'textLength="{2 * math.pi * r - ls:.1f}" lengthAdjust="spacing">{esc(text)}</textPath></text>')


# ─────────────── data ───────────────
def gql(query, variables):
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not tok:
        raise RuntimeError("no token")
    req = urllib.request.Request("https://api.github.com/graphql", data=json.dumps({"query": query, "variables": variables}).encode(),
                                 headers={"Authorization": f"bearer {tok}", "Content-Type": "application/json", "User-Agent": "profile-render"})
    out = json.load(urllib.request.urlopen(req, timeout=25))
    if "errors" in out:
        raise RuntimeError(out["errors"])
    return out["data"]


def load_stats():
    q = """query($u:String!){user(login:$u){
      followers{totalCount}
      repositories(ownerAffiliations:OWNER,first:100,privacy:PUBLIC){totalCount nodes{stargazerCount}}
      contributionsCollection{totalCommitContributions totalPullRequestContributions totalIssueContributions
        totalPullRequestReviewContributions restrictedContributionsCount
        contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}"""
    try:
        u = gql(q, {"u": USER})["user"]
        cc = u["contributionsCollection"]
        days = [(d["date"], d["contributionCount"]) for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
        print("  stats: live GraphQL")
        return dict(days=days, total=cc["contributionCalendar"]["totalContributions"], commits=cc["totalCommitContributions"] + cc["restrictedContributionsCount"],
                    prs=cc["totalPullRequestContributions"], issues=cc["totalIssueContributions"], reviews=cc["totalPullRequestReviewContributions"],
                    repos=u["repositories"]["totalCount"], stars=sum(n["stargazerCount"] for n in u["repositories"]["nodes"]),
                    followers=u["followers"]["totalCount"], sample=False)
    except Exception as e:
        print(f"  stats: SAMPLE ({type(e).__name__}) — set GITHUB_TOKEN for real data")
        rnd = random.Random(5)
        today = dt.date.today()
        days = []
        for k in range(370, -1, -1):
            d = today - dt.timedelta(days=k)
            p = .5 + .35 * math.sin(k / 40) + (.15 if d.weekday() < 5 else -.2)
            days.append((d.isoformat(), rnd.randint(1, 4) + (rnd.randint(0, 18) if rnd.random() < .25 else 0) if rnd.random() < p else 0))
        tot = sum(c for _, c in days[-365:])
        return dict(days=days, total=tot, commits=int(tot * .8), prs=64, issues=21, reviews=18, repos=71, stars=58, followers=120, sample=True)


ACH_NAMES = {"pull-shark": "Pull Shark", "yolo": "YOLO", "quickdraw": "Quickdraw", "pair-extraordinaire": "Pair Extraordinaire",
             "starstruck": "Starstruck", "galaxy-brain": "Galaxy Brain", "arctic-code-vault-contributor": "Arctic Code Vault",
             "public-sponsor": "Public Sponsor", "heart-on-your-sleeve": "Heart On Your Sleeve", "open-sourcerer": "Open Sourcerer",
             "mars-2020-contributor": "Mars 2020"}


def load_achievements():
    try:
        req = urllib.request.Request(f"https://github.com/{USER}?tab=achievements", headers={"User-Agent": "Mozilla/5.0 profile-render"})
        html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "ignore")
        found = []
        for m in re.finditer(r"achievement=([a-z0-9-]+)&amp;tab=achievements", html):
            slug = m.group(1)
            if slug in [f[0] for f in found]:
                continue
            window = html[m.end(): m.end() + 1500]
            tier = re.search(r">\s*x(\d)\s*<", window)
            found.append((slug, int(tier.group(1)) if tier else 1))
        if not found:
            raise RuntimeError("none parsed")
        print(f"  achievements: live ({len(found)})")
        return found, False
    except Exception as e:
        print(f"  achievements: SAMPLE ({type(e).__name__})")
        return [("pull-shark", 2), ("yolo", 1), ("quickdraw", 1), ("pair-extraordinaire", 1)], True


def load_portrait():
    try:
        req = urllib.request.Request(f"https://avatars.githubusercontent.com/{USER}?size=480", headers={"User-Agent": "profile-render"})
        im = Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=15).read()))
        print("  portrait: live avatar")
    except Exception as e:
        im = Image.open(ROOT / "portrait_fallback.png")
        im = im.resize((im.width, im.width))
        print(f"  portrait: fallback ({type(e).__name__})")
    im = ImageOps.exif_transpose(im).convert("L")
    s = min(im.size)
    return ImageOps.autocontrast(ImageOps.fit(im, (s, s)), cutoff=1)


# ─────────────── 01 · HERO ───────────────
def hero():
    H = 780
    ax, ay, aw, ah = 892, 118, 300, 392
    img = load_portrait()
    step = 7.0
    cols, rows = int(aw / step), int(ah / step)
    sw = img.width
    shh = min(img.height, int(sw * ah / aw))
    src = img.crop((0, 0, sw, shh)) if shh < img.height else img
    src = src.resize((cols, rows), Image.LANCZOS).filter(ImageFilter.SHARPEN)

    def in_arch(x, y):
        r = aw / 2
        cx, cy = ax + r, ay + r
        if y < cy:
            return (x - cx) ** 2 + (y - cy) ** 2 <= (r - 3) ** 2
        return ax + 3 <= x <= ax + aw - 3 and y <= ay + ah - 3

    RINGS = 7
    acx, acy = ax + aw / 2, ay + ah * .42
    maxd = math.hypot(aw / 2, ah * .6)
    ink = [[[] for _ in range(6)] for _ in range(RINGS)]
    red = [[[] for _ in range(6)] for _ in range(RINGS)]
    for j in range(rows):
        for i in range(cols):
            x, y = ax + (i + .5) * step, ay + (j + .5) * step
            if not in_arch(x, y):
                continue
            dark = 1 - src.getpixel((i, j)) / 255
            ri = min(RINGS - 1, int(math.hypot(x - acx, y - acy) / maxd * RINGS))
            b = min(5, int(dark ** 1.1 * 6.2))
            if b > 0:
                ink[ri][b].append((x, y))
            mid = 1 - abs(dark - .45) * 2.2  # vermilion plate picks up mid-tones
            rb = min(5, int(max(0, mid) * 5))
            if rb > 0 and (i + j) % 2 == 0:
                red[ri][rb].append((x + step / 2, y + step / 2))

    def plate(groups, col, scale, cls):
        out = ""
        for ri in range(RINGS):
            ps = ""
            for b in range(1, 6):
                pts = groups[ri][b]
                if pts:
                    d = "".join(f"M{x:.1f} {y:.1f}h0" for x, y in pts)
                    ps += f'<path d="{d}" stroke="{col}" stroke-width="{b * scale:.2f}" stroke-linecap="round"/>'
            out += f'<g class="{cls}" style="animation-delay:{.9 + ri * .09:.2f}s">{ps}</g>'
        return out

    arch_d = f"M{ax} {ay + ah}V{ay + aw / 2}A{aw / 2} {aw / 2} 0 0 1 {ax + aw} {ay + aw / 2}V{ay + ah}Z"
    portrait = (
        f'<clipPath id="arch"><path d="{arch_d}"/></clipPath>'
        f'<g class="archin"><path d="{arch_d}" fill="{PAPER}"/>'
        f'<g clip-path="url(#arch)"><g class="misreg" style="mix-blend-mode:multiply">{plate(red, VERM, 1.25, "dot")}</g>'
        f'<g style="mix-blend-mode:multiply">{plate(ink, INK, 1.32, "dot")}</g></g>'
        f'<path d="{arch_d}" stroke="{INK}" stroke-width="1.5"/></g>'
    )
    bx, by = ax + aw - 4, ay + 44
    badge = (
        f'<g class="fade" style="animation-delay:1.6s"><circle cx="{bx}" cy="{by}" r="74" fill="{VERM}"/>'
        f'<g class="spin" style="animation-duration:18s;transform-box:view-box;transform-origin:{bx}px {by}px">{ring_text(bx, by, 56, "FULL-STACK • BACKEND • AI • ", 12, INK, "rt1", ls=2)}</g>'
        f'<g class="spin" style="transform-box:view-box;transform-origin:{bx}px {by}px">{star(bx, by, 24, INK, n=10, inner=.5)}</g></g>'
    )
    nav = (
        f'<g class="fade" style="animation-delay:.1s">'
        f'<text x="48" y="58" class="b" font-weight="800" font-size="20" letter-spacing="-.5" fill="{INK}">Lohitha D.</text>'
        f'<text x="{52 + tw("b8", "Lohitha D.", 20, -.5):.0f}" y="50" class="m" font-size="10" fill="{GREY}">©26</text>'
    )
    nx = 470
    for k, lab in enumerate(["Index", "Work", "Stack", "Record", "Contact"]):
        nav += f'<text x="{nx}" y="58" class="m" font-size="12.5" fill="{INK}"><tspan fill="{GREY}" font-size="9.5" dy="-5">0{k + 1}</tspan><tspan dy="5"> {lab}</tspan></text>'
        nx += tw("mo", f"0{k + 1} {lab}", 12.5) + 30
    pill_w = tw("mo", "Building in public", 12.5) + 52
    nav += (
        f'<rect x="{W - 48 - pill_w:.0f}" y="36" width="{pill_w:.0f}" height="32" rx="16" stroke="{INK}"/>'
        f'<circle cx="{W - 48 - pill_w + 20:.0f}" cy="52" r="4.5" fill="{VERM}" class="blink"/>'
        f'<text x="{W - 48 - pill_w + 34:.0f}" y="56.5" class="m" font-size="12.5" fill="{INK}">Building in public</text></g>'
        f'<rect x="48" y="90" width="{W - 96}" height="1" fill="{INK}" opacity=".85" class="line"/>'
    )
    s1, s2 = 236, 252
    l1 = f'<text x="40" y="330" class="b" font-weight="800" font-size="{s1}" letter-spacing="-13" fill="{INK}">Lohitha</text>'
    w2 = tw("si", "Damisetti", s2, -4)
    x2 = W - 44 - w2
    l2 = f'<text x="{x2:.0f}" y="560" class="s" font-size="{s2}" letter-spacing="-4" fill="{INK}">Damisetti</text>'
    intro = (
        f'<g class="rise" style="animation-delay:1.1s">'
        f'<text x="48" y="404" class="m" font-size="11" letter-spacing="1.6" fill="{GREY}">(ABOUT)</text>'
        f'<text x="48" y="436" class="b" font-weight="500" font-size="19" fill="{INK}">Full-stack &amp; backend engineer</text>'
        f'<text x="48" y="462" class="b" font-size="19" fill="{GREY}">building scalable systems</text>'
        f'<text x="48" y="488" class="b" font-size="19" fill="{GREY}">and AI-powered products.</text></g>'
    )
    foot = f'<rect x="48" y="636" width="{W - 96}" height="1" fill="{INK}" opacity=".85" class="line" style="animation-delay:.4s"/>'
    cols4 = [("(01) ROLE", "Full-stack & backend"), ("(02) STUDY", "B.Tech Data Science, ’27"), ("(03) BASE", "Andhra Pradesh, India"), ("(04) NOW", "AI agents & system design")]
    for k, (a, b) in enumerate(cols4):
        x = 48 + k * 268
        foot += (f'<g class="rise" style="animation-delay:{1.2 + k * .08:.2f}s"><text x="{x}" y="676" class="m" font-size="11" letter-spacing="1.4" fill="{GREY}">{esc(a)}</text>'
                 f'<text x="{x}" y="706" class="b" font-weight="500" font-size="18" fill="{INK}">{esc(b)}</text></g>')
    foot += (
        f'<g class="rise" style="animation-delay:1.6s"><circle cx="{W - 88}" cy="690" r="38" stroke="{INK}"/>'
        f'<g class="bob"><path d="M{W - 88} 674V704M{W - 98} 694L{W - 88} 704L{W - 78} 694" stroke="{INK}" stroke-width="2"/></g></g>'
        f'<text x="{W - 140}" y="695" text-anchor="end" class="m" font-size="11" letter-spacing="1.4" fill="{GREY}">SCROLL</text>'
    )
    css = (
        f".dot{{transform-box:view-box;transform-origin:{acx:.0f}px {acy:.0f}px;animation:dot 1.2s cubic-bezier(.16,1,.3,1) both}}"
        "@keyframes dot{from{opacity:0;transform:scale(.82)}}"
        ".misreg{animation:mis 6s steps(1) infinite 2.5s}"
        "@keyframes mis{0%,100%{transform:translate(0,0)}30%{transform:translate(2px,-1px)}31%{transform:translate(-1px,1px)}33%{transform:translate(0,0)}70%{transform:translate(-2px,0)}71%{transform:translate(0,0)}}"
        ".archin{animation:archin 1.3s .6s cubic-bezier(.16,1,.3,1) both}@keyframes archin{from{clip-path:inset(100% 0 0 0)}to{clip-path:inset(0 0 0 0)}}"
        ".bob{animation:bob 1.8s ease-in-out infinite}@keyframes bob{50%{transform:translateY(5px)}}"
    )
    body = (panel(H, BONE) + grain(H, "gr1", .07) + nav
            + masked(0, 330, s1, l1, .25, "m1", .76) + portrait + masked(0, 560, s2, l2, .5, "m2", .72)
            + badge + intro + foot)
    doc("01-hero.svg", H, body, css, fonts=("b5", "b8", "mo", "si"))


# ─────────────── 02 · STACK marquee (two crossing bands) ───────────────
def marquee():
    H = 300
    a = ["Node.js", "Spring Boot", "FastAPI", "PostgreSQL", "Redis", "Kafka", "Docker", "AWS", "React", "Next.js"]
    b = ["LLM Engineering", "AI Agents", "Llama 3.2", "OpenAI", "Gemini", "Flink", "Delta Lake", "Solidity", "Chainlink", "System Design"]

    def band(items, y, rot, bg, fg, sc, direction, size=50, font="b8"):
        x, out, unit = 0, "", 0
        ls = -1.5 if font == "b8" else 0
        for k, it in enumerate(items * 2):
            if k == len(items):
                unit = x
            out += f'<text x="{x:.0f}" y="{size * .36:.0f}" class="{"b" if font == "b8" else "s"}" font-weight="800" font-size="{size}" letter-spacing="{ls}" fill="{fg}">{esc(it)}</text>'
            x += tw(font, it, size, ls) + 34
            out += star(x, 0, 14, sc, n=8, inner=.38)
            x += 48
        return (f'<g transform="translate(640 {y}) rotate({rot})"><rect x="-900" y="-46" width="1800" height="92" fill="{bg}"/>'
                f'<g transform="translate(-640 0)"><g class="mq" style="--u:{-unit:.0f}px;animation-duration:{unit / 70:.1f}s;animation-direction:{direction}">{out}</g></g></g>')

    body = (panel(H, BONE) + grain(H, "gr2", .07)
            + f'<clipPath id="pc"><rect width="{W}" height="{H}" rx="22"/></clipPath><g clip-path="url(#pc)">'
            + band(b, 168, 4, INK, BONE, LIME, "reverse", 46, "si")
            + band(a, 140, -5, VERM, INK, INK, "normal", 50)
            + "</g>")
    css = ".mq{animation:mq linear infinite}@keyframes mq{to{transform:translateX(var(--u))}}"
    doc("02-stack.svg", H, body, css, fonts=("b8", "si"))


# ─────────────── 03 · CONTRIBUTIONS pressed to vinyl ───────────────
def contributions(st):
    H = 820
    days = st["days"][-365:]
    nz = sorted(c for _, c in days if c)
    q = [nz[min(len(nz) - 1, int(len(nz) * p))] for p in (.25, .5, .75, .95)] if nz else [1, 2, 3, 4]

    def level(c):
        return 0 if c == 0 else 1 + sum(c > t for t in q)  # 1..5

    cx, cy = 360, 430
    R0, R1 = 92, 318
    first = dt.date.fromisoformat(days[0][0])
    buckets = [[] for _ in range(6)]
    month_starts = []
    for k, (ds, c) in enumerate(days):
        d = dt.date.fromisoformat(ds)
        mi = (d.year - first.year) * 12 + d.month - first.month
        if d.day == 1 or k == 0:
            month_starts.append((mi, d))
        t = (d.day - 1) / calendar.monthrange(d.year, d.month)[1]
        r = R0 + (R1 - R0) * (mi + t) / 13
        a = -math.pi / 2 + 2 * math.pi * t
        buckets[level(c)].append((cx + r * math.cos(a), cy + r * math.sin(a)))
    cols = ["#4A4338", "#5F7A2B", "#86A834", "#AACD3E", LIME, VERM]
    sizes = [2.8, 4.2, 5.4, 6.6, 7.8, 9.2]
    dots = ""
    for lv in range(6):
        if buckets[lv]:
            d = "".join(f"M{x:.1f} {y:.1f}h0" for x, y in buckets[lv])
            dots += f'<path d="{d}" stroke="{cols[lv]}" stroke-width="{sizes[lv]}" stroke-linecap="round"/>'
    grooves = "".join(f'<circle cx="{cx}" cy="{cy}" r="{R0 + (R1 - R0) * (k + .5) / 13:.1f}" stroke="#fff" stroke-opacity=".045"/>' for k in range(13))
    MN = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()
    labels = ""
    for mi, d in month_starts:
        r = R0 + (R1 - R0) * (mi + .5) / 13
        labels += f'<text x="{cx - 6}" y="{cy - r + 3:.1f}" text-anchor="end" class="m" font-size="7.5" fill="{FOG}" letter-spacing=".8">{MN[d.month - 1]}</text>'
    record = (
        f'<circle cx="{cx}" cy="{cy}" r="{R1 + 34}" fill="#0C0A08"/>'
        f'<circle cx="{cx}" cy="{cy}" r="{R1 + 34}" fill="url(#sheen)"/>{grooves}'
        f'<g mask="url(#sweep)"><g class="spin" style="animation-duration:90s;transform-origin:{cx}px {cy}px;transform-box:view-box">{dots}{labels}'
        f'<circle cx="{cx}" cy="{cy}" r="{R0 - 18}" fill="{VERM}"/>'
        f'{ring_text(cx, cy, R0 - 34, "LOHITHA DAMISETTI • SIDE A • " + str(dt.date.today().year) + " • ", 9, INK, "lab", ls=2.4)}'
        f'<circle cx="{cx}" cy="{cy}" r="5" fill="#0C0A08"/></g></g>'
    )
    px, py = cx + R1 + 14, cy + R1 - 6
    tx, ty = cx + (R1 - 12) * math.cos(math.radians(28)), cy + (R1 - 12) * math.sin(math.radians(28))
    arm = (
        f'<g class="arm" style="transform-origin:{px}px {py}px">'
        f'<circle cx="{px}" cy="{py}" r="26" fill="{INK2}" stroke="#3A342B"/><circle cx="{px}" cy="{py}" r="9" fill="#5A5246"/>'
        f'<path d="M{px} {py}L{tx + 34:.0f} {ty + 26:.0f}L{tx:.0f} {ty:.0f}" stroke="#B8AE9C" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>'
        f'<rect x="{tx - 10:.0f}" y="{ty - 6:.0f}" width="22" height="14" rx="3" fill="#B8AE9C" transform="rotate(40 {tx:.0f} {ty:.0f})"/></g>'
    )
    C = math.pi * (R1 + 40)
    defs = (
        f'<defs><radialGradient id="sheen" cx=".3" cy=".25" r=".9"><stop offset="0" stop-color="#fff" stop-opacity=".07"/>'
        f'<stop offset=".5" stop-color="#fff" stop-opacity="0"/></radialGradient>'
        f'<mask id="sweep"><circle cx="{cx}" cy="{cy}" r="{(R1 + 40) / 2:.0f}" stroke="#fff" stroke-width="{R1 + 40}" fill="none" '
        f'stroke-dasharray="{C:.0f} {C:.0f}" transform="rotate(-90 {cx} {cy})" class="wipe" style="--c:{C:.0f}"/></mask></defs>'
    )
    longest = run = 0
    for _, c in days:
        run = run + 1 if c else 0
        longest = max(longest, run)
    cur = 0
    for i, (_, c) in enumerate(reversed(days)):
        if c == 0 and i == 0:
            continue
        if c == 0:
            break
        cur += 1
    busy = max(days, key=lambda x: x[1])
    bd = dt.date.fromisoformat(busy[0])
    rx = 760
    right = (
        f'<text x="{rx}" y="118" class="m rise" font-size="11.5" letter-spacing="1.6" fill="{FOG}">(03) CONTRIBUTIONS</text>'
        + masked(0, 196, 68, f'<text x="{rx - 3}" y="196" class="b" font-weight="800" font-size="68" letter-spacing="-3" fill="{BONE}">A year,</text>', .2, "c1", .8)
        + masked(0, 262, 72, f'<text x="{rx}" y="262" class="s" font-size="72" fill="{LIME}">pressed to vinyl.</text>', .35, "c2", .8)
        + f'<text x="{rx}" y="300" class="b rise" font-size="16" fill="{FOG}" style="animation-delay:.5s">Every groove is a month, every dot a day of code.</text>'
        + f'<text x="{rx - 6}" y="420" class="b rise" font-weight="800" font-size="112" letter-spacing="-6" fill="{BONE}" style="animation-delay:.6s">{st["total"]:,}</text>'
        + f'<text x="{rx}" y="448" class="m rise" font-size="11.5" letter-spacing="1.6" fill="{FOG}" style="animation-delay:.65s">CONTRIBUTIONS · LAST 12 MONTHS</text>'
    )
    cells = [(f"{st['commits']:,}", "Commits"), (f"{st['prs']:,}", "Pull requests"), (f"{st['repos']:,}", "Repositories"),
             (f"{longest}d", "Longest streak"), (f"{cur}d", "Current streak"), (f"{bd:%d %b}", f"Busiest · {busy[1]}")]
    for k, (v, lab) in enumerate(cells):
        x, y = rx + (k % 3) * 158, 500 + (k // 3) * 104
        right += (f'<g class="rise" style="animation-delay:{.75 + k * .06:.2f}s"><rect x="{x}" y="{y}" width="146" height="1" fill="{BONE}" opacity=".25"/>'
                  f'<text x="{x}" y="{y + 48}" class="b" font-weight="700" font-size="34" letter-spacing="-1.2" fill="{BONE}">{v}</text>'
                  f'<text x="{x}" y="{y + 74}" class="m" font-size="10.5" letter-spacing="1" fill="{FOG}">{lab.upper()}</text></g>')
    lg = f'<g class="rise" style="animation-delay:1.2s"><text x="{rx}" y="{H - 70}" class="m" font-size="10.5" letter-spacing="1" fill="{FOG}">LESS</text>'
    for k in range(6):
        lg += f'<circle cx="{rx + 52 + k * 20}" cy="{H - 74}" r="{sizes[k] / 2 + 1:.1f}" fill="{cols[k]}"/>'
    lg += f'<text x="{rx + 52 + 6 * 20}" y="{H - 70}" class="m" font-size="10.5" letter-spacing="1" fill="{FOG}">MORE</text></g>'
    if st["sample"]:
        lg += f'<text x="{W - 48}" y="{H - 70}" text-anchor="end" class="m" font-size="9" fill="#4A443A">sample data</text>'
    css = (
        ".wipe{animation:wipe 2.6s .3s cubic-bezier(.65,0,.35,1) both}@keyframes wipe{from{stroke-dashoffset:var(--c)}to{stroke-dashoffset:0}}"
        ".arm{animation:arm 2.2s .2s cubic-bezier(.16,1,.3,1) both,armw 4s 2.4s ease-in-out infinite}"
        "@keyframes arm{from{transform:rotate(30deg)}}@keyframes armw{50%{transform:rotate(.8deg)}}"
    )
    body = panel(H, INK) + defs + grain(H, "gr3", .09) + record + arm + right + lg
    doc("03-contributions.svg", H, body, css, fonts=("b4", "b7", "b8", "mo", "si"))


# ─────────────── 04 · WORK index ───────────────
PROJECTS = [
    ("PolicyGuard AI", "AI privacy-risk analyzer for Privacy Policies and T&Cs", ["React", "Electron", "Node.js", "OpenAI"]),
    ("Multi-Tenant SaaS", "Tenant isolation, granular RBAC and team management", ["Node.js", "PostgreSQL", "JWT", "Docker"]),
    ("Payment Gateway", "Hosted checkout, merchant dashboard, UPI and cards", ["Spring Boot", "React", "PostgreSQL"]),
    ("Tech360 Portal", "Live contests, DSA track, resume builder, job drives", ["JavaScript", "Bootstrap", "APIs"]),
]


def work():
    H = 190
    body = (panel(H, BONE, bottom=False) + grain(H, "gr4", .07)
            + f'<text x="48" y="64" class="m rise" font-size="11.5" letter-spacing="1.6" fill="{GREY}">(04) SELECTED WORK</text>'
            + masked(0, 160, 110, f'<text x="40" y="160" class="b" font-weight="800" font-size="110" letter-spacing="-6" fill="{INK}">Work</text>', .1, "w1", .78)
            + masked(0, 160, 110, f'<text x="{48 + tw("b8", "Work", 110, -6):.0f}" y="160" class="s" font-size="110" fill="{VERM}"> index</text>', .2, "w2", .78)
            + f'<text x="{W - 48}" y="160" text-anchor="end" class="b rise" font-weight="800" font-size="52" letter-spacing="-2" fill="{INK}">(04)</text>')
    doc("04-work.svg", H, body, fonts=("b8", "mo", "si"))
    for i, (name, desc, tags) in enumerate(PROJECTS):
        H = 150
        tg, tx = "", 1080
        for t in reversed(tags):
            w_ = tw("mo", t, 11.5) + 22
            tx -= w_ + 8
            tg = f'<rect x="{tx:.0f}" y="60" width="{w_:.0f}" height="28" rx="14" stroke="{INK}" stroke-opacity=".35"/><text x="{tx + 11:.0f}" y="78.5" class="m" font-size="11.5" fill="{INK}">{esc(t)}</text>' + tg
        body = (
            panel(H, BONE, top=False, bottom=(i == len(PROJECTS) - 1)) + grain(H, f"g{i}", .07)
            + f'<rect y="0" width="{W}" height="{H}" fill="{VERM}" class="wipeR" rx="{22 if i == len(PROJECTS) - 1 else 0}" style="animation-delay:{.15 + i * .12:.2f}s"/>'
            + (f'<rect x="48" y="{H - 1}" width="{W - 96}" height="1" fill="{INK}" class="line" style="animation-delay:{.2 + i * .12:.2f}s"/>' if i < len(PROJECTS) - 1 else "")
            + f'<text x="48" y="58" class="m" font-size="12" fill="{GREY}">0{i + 1}</text>'
            + masked(0, 92, 56, f'<text x="96" y="92" class="b" font-weight="800" font-size="56" letter-spacing="-2.4" fill="{INK}">{esc(name)}</text>', .3 + i * .12, f"r{i}", .8)
            + f'<text x="98" y="124" class="s rise" font-size="20" fill="{GREY}" style="animation-delay:{.45 + i * .12:.2f}s">{esc(desc)}</text>'
            + f'<g class="rise" style="animation-delay:{.5 + i * .12:.2f}s">{tg}</g>'
            + f'<g class="rise" style="animation-delay:{.55 + i * .12:.2f}s"><circle cx="{W - 90}" cy="74" r="34" fill="{INK}"/>'
            + f'<g class="nudge" style="animation-delay:{i * .6:.1f}s">{arrow(W - 101, 63, 22, LIME, 2.4)}</g></g>'
        )
        css = (".wipeR{transform-box:fill-box;transform-origin:right;animation:wr 1s cubic-bezier(.76,0,.24,1) both}@keyframes wr{from{transform:scaleX(1)}to{transform:scaleX(0)}}"
               ".nudge{animation:ng 2.4s ease-in-out infinite}@keyframes ng{0%,60%,100%{transform:none}30%{transform:translate(4px,-4px)}}")
        doc(f"04-work-{i + 1}.svg", H, body, css, fonts=("b8", "mo", "si"))


# ─────────────── 05 · RECORD: GitHub achievements + problem solving + honours ───────────────
def glyph(slug, cx, cy, col):
    if slug == "pull-shark":
        return f'<path d="M{cx - 22} {cy + 10}Q{cx - 4} {cy - 4} {cx + 4} {cy - 22}Q{cx + 8} {cy - 2} {cx + 22} {cy + 10}Z" fill="{col}"/><path d="M{cx - 26} {cy + 16}q6 -5 12 0t12 0t12 0t12 0" stroke="{col}" stroke-width="2.4"/>'
    if slug == "yolo":
        return f'<path d="M{cx + 4} {cy - 24}L{cx - 12} {cy + 3}H{cx}L{cx - 5} {cy + 24}L{cx + 13} {cy - 4}H{cx + 1}Z" fill="{col}"/>'
    if slug == "quickdraw":
        return f'<circle cx="{cx}" cy="{cy}" r="16" stroke="{col}" stroke-width="2.4"/><circle cx="{cx}" cy="{cy}" r="4" fill="{col}"/><path d="M{cx} {cy - 26}V{cy - 12}M{cx} {cy + 12}V{cy + 26}M{cx - 26} {cy}H{cx - 12}M{cx + 12} {cy}H{cx + 26}" stroke="{col}" stroke-width="2.4"/>'
    if slug == "pair-extraordinaire":
        return f'<circle cx="{cx - 8}" cy="{cy}" r="15" stroke="{col}" stroke-width="2.4"/><circle cx="{cx + 8}" cy="{cy}" r="15" fill="{col}" fill-opacity=".85"/>'
    if slug in ("starstruck", "open-sourcerer"):
        return star(cx, cy, 24, col, n=5, inner=.45)
    if slug == "galaxy-brain":
        return f'<path d="M{cx} {cy}m-3 0a3 3 0 1 1 6 0a8 8 0 1 1 -16 0a13 13 0 1 1 26 0a18 18 0 1 1 -36 0" stroke="{col}" stroke-width="2.4"/>'
    if slug.startswith("arctic"):
        return "".join(f'<path d="M{cx} {cy}L{cx + 24 * math.cos(math.radians(a)):.1f} {cy + 24 * math.sin(math.radians(a)):.1f}" stroke="{col}" stroke-width="2.4"/>' for a in range(0, 360, 60))
    if slug in ("public-sponsor", "heart-on-your-sleeve"):
        return f'<path d="M{cx} {cy + 18}C{cx - 30} {cy - 2} {cx - 14} {cy - 26} {cx} {cy - 10}C{cx + 14} {cy - 26} {cx + 30} {cy - 2} {cx} {cy + 18}Z" fill="{col}"/>'
    return f'<path d="M{cx} {cy - 20}L{cx + 17} {cy - 10}V{cy + 10}L{cx} {cy + 20}L{cx - 17} {cy + 10}V{cy - 10}Z" stroke="{col}" stroke-width="2.4"/>'


def record(achs, ach_sample, st):
    H = 700
    body = panel(H, PAPER) + grain(H, "gr5", .08)
    body += (f'<text x="48" y="74" class="m rise" font-size="11.5" letter-spacing="1.6" fill="{GREY}">(05) RECORD</text>'
             + masked(0, 160, 84, f'<text x="42" y="160" class="b" font-weight="800" font-size="84" letter-spacing="-4" fill="{INK}">Proof of</text>', .1, "rc1", .8)
             + masked(0, 160, 88, f'<text x="{60 + tw("b8", "Proof of", 84, -4):.0f}" y="160" class="s" font-size="88" fill="{VERM}">work.</text>', .25, "rc2", .8)
             + f'<rect x="48" y="196" width="{W - 96}" height="1" fill="{INK}" class="line" style="animation-delay:.3s"/>')
    body += f'<text x="48" y="238" class="m" font-size="11" letter-spacing="1.4" fill="{GREY}">GITHUB ACHIEVEMENTS</text>'
    for k, (slug, tier) in enumerate(achs[:8]):
        cx = 112 + (k % 4) * 142
        cy = 330 + (k // 4) * 178
        ring = {2: "#B08D57", 3: "#9AA3AD", 4: "#D4AF37"}.get(min(tier, 4), VERM)
        coin = (
            f'<circle cx="{cx}" cy="{cy}" r="58" fill="{INK}"/>'
            f'<circle cx="{cx}" cy="{cy}" r="56" stroke="{ring}" stroke-width="4"/>'
            f'<circle cx="{cx}" cy="{cy}" r="46" stroke="{BONE}" stroke-opacity=".18" stroke-dasharray="2 4"/>'
            f'{glyph(slug, cx, cy - 2, LIME if k % 2 == 0 else VERM)}'
        )
        if tier > 1:
            coin += (f'<rect x="{cx + 26}" y="{cy - 60}" width="36" height="24" rx="12" fill="{VERM}"/>'
                     f'<text x="{cx + 44}" y="{cy - 43}" text-anchor="middle" class="m" font-size="12" fill="{INK}">x{tier}</text>')
        name = ACH_NAMES.get(slug, slug.replace("-", " ").title())
        body += (f'<g class="coin" style="animation-delay:{.5 + k * .12:.2f}s,{3 + k * 1.7:.1f}s;transform-origin:{cx}px {cy}px">{coin}</g>'
                 f'<text x="{cx}" y="{cy + 84}" text-anchor="middle" class="b rise" font-weight="500" font-size="15" fill="{INK}" style="animation-delay:{.6 + k * .12:.2f}s">{esc(name)}</text>')
    gy = 470 if len(achs) <= 4 else 650
    if len(achs) <= 4:
        for k, (v, lab) in enumerate([(st["stars"], "Stars earned"), (st["followers"], "Followers"), (st["issues"], "Issues opened"), (st["reviews"], "PR reviews")]):
            x = 48 + k * 150
            body += (f'<g class="rise" style="animation-delay:{1 + k * .07:.2f}s"><rect x="{x}" y="{gy}" width="134" height="1" fill="{INK}" opacity=".3"/>'
                     f'<text x="{x}" y="{gy + 50}" class="b" font-weight="800" font-size="40" letter-spacing="-1.8" fill="{INK}">{v:,}</text>'
                     f'<text x="{x}" y="{gy + 76}" class="m" font-size="10.5" letter-spacing="1" fill="{GREY}">{lab.upper()}</text></g>')
    if ach_sample:
        body += f'<text x="48" y="{H - 30}" class="m" font-size="9" fill="{CLAY}">sample achievements — real ones load in the GitHub Action</text>'
    rx = 690
    body += (f'<rect x="{rx - 30}" y="226" width="1" height="{H - 270}" fill="{INK}" opacity=".25"/>'
             f'<text x="{rx}" y="238" class="m" font-size="11" letter-spacing="1.4" fill="{GREY}">PROBLEM SOLVING</text>')
    rows = [("480+", "LeetCode", "solved"), ("500+", "CodeChef", "solved"), ("200+", "GeeksforGeeks", "solved"), ("7", "HackerRank", "badges · 20 stars")]
    for k, (n, p, s) in enumerate(rows):
        y = 300 + k * 74
        body += (f'<g class="rise" style="animation-delay:{.4 + k * .08:.2f}s">'
                 f'<text x="{rx}" y="{y}" class="b" font-weight="800" font-size="52" letter-spacing="-2.5" fill="{INK}">{n}</text>'
                 f'<text x="{rx + 170}" y="{y - 22}" class="b" font-weight="500" font-size="18" fill="{INK}">{p}</text>'
                 f'<text x="{rx + 170}" y="{y}" class="s" font-size="18" fill="{GREY}">{s}</text>'
                 f'<rect x="{rx}" y="{y + 20}" width="{W - 48 - rx}" height="1" fill="{INK}" opacity=".2"/></g>')
    hon = ["Top 100 — Myntra HackerRamp WeForShe ’26", "Semi-finalist — Adobe Hackathon", "ATF Fellowship · Department Topper"]
    for k, hname in enumerate(hon):
        body += (f'<g class="rise" style="animation-delay:{.8 + k * .08:.2f}s">{star(rx + 8, 612 + k * 28 - 5, 7, VERM, n=8, inner=.4)}'
                 f'<text x="{rx + 26}" y="{612 + k * 28}" class="b" font-size="16" fill="{INK}">{esc(hname)}</text></g>')
    css = (".coin{animation:coin 1s cubic-bezier(.16,1,.3,1) both,flip 14s ease-in-out infinite}"
           "@keyframes coin{from{opacity:0;transform:scale(.4) rotate(-30deg)}}"
           "@keyframes flip{0%,92%,100%{transform:scaleX(1)}95%{transform:scaleX(-.05)}96%{transform:scaleX(.05)}}")
    doc("05-record.svg", H, body, css, fonts=("b4", "b5", "b8", "mo", "si"))


# ─────────────── 06 · CONTACT ───────────────
LINKS = ["Email", "LinkedIn", "GitHub", "LeetCode", "CodeChef", "GFG", "HackerRank"]


def contact():
    H = 500
    body = panel(H, VERM) + grain(H, "gr6", .1)
    body += (f'<text x="48" y="74" class="m rise" font-size="11.5" letter-spacing="1.6" fill="{INK}">(06) CONTACT</text>'
             + masked(0, 250, 170, f'<text x="38" y="250" class="b" font-weight="800" font-size="170" letter-spacing="-10" fill="{INK}">Let’s build</text>', .1, "k1", .76)
             + masked(0, 400, 176, f'<text x="44" y="400" class="s" font-size="176" fill="{BONE}">something real.</text>', .3, "k2", .74))
    bx, by = W - 170, 150
    body += (f'<g class="fade" style="animation-delay:.9s"><circle cx="{bx}" cy="{by}" r="92" fill="{INK}"/>'
             f'<g class="spin" style="animation-duration:16s;transform-box:view-box;transform-origin:{bx}px {by}px">{ring_text(bx, by, 70, "SAY HELLO • SAY HELLO • SAY HELLO • ", 13, BONE, "rt2", ls=3.4)}</g>'
             f'<g class="nudge">{arrow(bx - 20, by - 20, 40, LIME, 3)}</g></g>')
    body += (f'<text x="48" y="{H - 40}" class="m rise" font-size="13" fill="{INK}" style="animation-delay:.7s">{esc(CONTACT_LINE)}</text>'
             f'<text x="{W - 48}" y="{H - 40}" text-anchor="end" class="m rise" font-size="13" fill="{INK}" style="animation-delay:.7s">© {dt.date.today().year} Lohitha Damisetti — rendered daily by GitHub Actions</text>')
    css = ".nudge{animation:ng 2.4s ease-in-out infinite}@keyframes ng{0%,60%,100%{transform:none}30%{transform:translate(5px,-5px)}}"
    doc("06-contact.svg", H, body, css, fonts=("b8", "mo", "si"))
    for i, lab in enumerate(LINKS):  # each pill is its own image so each is clickable
        w, h = 180, 64
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none"><style>'
               + face("b5", lab) + BASE_CSS + ".nudge{animation:ng 2.4s ease-in-out infinite}@keyframes ng{0%,60%,100%{transform:none}30%{transform:translate(3px,-3px)}}" + REDUCED
               + f'</style><rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="31" fill="{INK}"/>'
               f'<text x="26" y="38.5" class="b" font-weight="500" font-size="17" fill="{BONE}">{esc(lab)}</text>'
               f'<circle cx="{w - 33}" cy="32" r="17" fill="{LIME if i % 2 else VERM}"/>'
               f'<g class="nudge" style="animation-delay:{i * .25:.2f}s">{arrow(w - 39, 26, 12, INK, 2)}</g></svg>')
        (OUT / f"06-link-{i + 1}-{lab.lower()}.svg").write_text(svg, encoding="utf-8")
    print(f"  06-link-*.svg              {len(LINKS)} pills")


if __name__ == "__main__":
    print("rendering →", OUT)
    only = set(sys.argv[1:])
    st = load_stats() if (not only or {"contributions", "record"} & only) else None
    achs = load_achievements() if (not only or "record" in only) else (None, None)
    jobs = {"hero": hero, "marquee": marquee, "contributions": lambda: contributions(st), "work": work,
            "record": lambda: record(*achs, st), "contact": contact}
    for k, fn in jobs.items():
        if not only or k in only:
            fn()
