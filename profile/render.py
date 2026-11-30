#!/usr/bin/env python3
"""
Renders Lohitha's GitHub profile cards into profile/cards/.

Every card is a standalone animated SVG (CSS keyframes + SMIL only, fonts
embedded as subset WOFF data URIs) so it works inside GitHub's <img> sandbox.

  python profile/render.py            # render all cards
  STATIC=1 python profile/render.py   # final frame only (for screenshots)

Live data: set GITHUB_TOKEN (the Action does this) to pull contributions.
"""
import base64, io, json, math, os, random, re, sys, urllib.request, datetime as dt
from pathlib import Path

from fontTools import subset as ftsubset
from fontTools.ttLib import TTFont
from PIL import Image, ImageOps, ImageFilter

USER = "lohithadamisetti123"
ROOT = Path(__file__).resolve().parent
OUT = ROOT / "cards"
FONTS = ROOT / "fonts"
STATIC = os.environ.get("STATIC") == "1"
OUT.mkdir(exist_ok=True)

# ───────────────────────── palette ─────────────────────────
BG0, BG1 = "#04050A", "#0A0D18"
TEXT, MUTED, DIM = "#EEF1F7", "#8A93A8", "#454C5E"
CYAN, TEAL, VIOLET, PINK, GOLD = "#67E8F9", "#2DD4BF", "#A78BFA", "#F472B6", "#FCD34D"
LINE = "rgba(255,255,255,0.08)"

FONT_FILES = {
    "g3": ("Grotesk", "space-grotesk-latin-300-normal.woff", 300),
    "g4": ("Grotesk", "space-grotesk-latin-400-normal.woff", 400),
    "g5": ("Grotesk", "space-grotesk-latin-500-normal.woff", 500),
    "g6": ("Grotesk", "space-grotesk-latin-600-normal.woff", 600),
    "m4": ("Mono", "jetbrains-mono-latin-400-normal.woff", 400),
    "m5": ("Mono", "jetbrains-mono-latin-500-normal.woff", 500),
    "si": ("Serif", "instrument-serif-latin-400-italic.woff", 400),
}
_font_cache = {}


def font_face(key, chars):
    family, fname, weight = FONT_FILES[key]
    chars = "".join(sorted(set(chars + " ")))
    ck = (key, chars)
    if ck not in _font_cache:
        f = TTFont(FONTS / fname)
        opts = ftsubset.Options()
        opts.flavor = "woff"
        opts.layout_features = ["kern", "liga"]
        opts.name_IDs = []
        opts.notdef_outline = True
        s = ftsubset.Subsetter(opts)
        s.populate(text=chars)
        s.subset(f)
        buf = io.BytesIO()
        f.flavor = "woff"
        f.save(buf)
        b64 = base64.b64encode(buf.getvalue()).decode()
        style = "italic" if key == "si" else "normal"
        _font_cache[ck] = (
            f"@font-face{{font-family:'{family}';font-weight:{weight};font-style:{style};"
            f"src:url(data:font/woff;base64,{b64}) format('woff')}}"
        )
    return _font_cache[ck]


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


BASE_CSS = """
.g{font-family:'Grotesk',system-ui,sans-serif}
.m{font-family:'Mono',ui-monospace,monospace}
.s{font-family:'Serif',Georgia,serif;font-style:italic}
.rise{animation:rise 1.1s cubic-bezier(.2,.8,.2,1) both}
@keyframes rise{from{opacity:0;transform:translateY(26px)}to{opacity:1;transform:none}}
.fade{animation:fade 1.2s ease both}
@keyframes fade{from{opacity:0}to{opacity:1}}
.tw{animation:tw 3.2s ease-in-out infinite}
@keyframes tw{0%,100%{opacity:.15}50%{opacity:.9}}
.pulse{animation:pulse 1.8s ease-in-out infinite}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.25}}
"""
REDUCED = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
STATIC_CSS = "*{animation-duration:0s!important;animation-delay:0s!important;animation-iteration-count:1!important}"


def svg_doc(w, h, body, css="", fonts=("g4", "m4")):
    # collect visible text so each font is subset to exactly what the card uses
    text = "".join(re.findall(r">([^<>]+)<", body))
    text = text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    faces = "".join(font_face(k, text) for k in fonts)
    style = faces + BASE_CSS + css + REDUCED + (STATIC_CSS if STATIC else "")
    if STATIC:  # freeze SMIL on its first frame for layout checks
        body = re.sub(r"<animate[^>]*/>|<animateTransform[^>]*/>|<animateMotion[^>]*/>|<set[^>]*/>", "", body)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none">'
        f"<style>{style}</style>{body}</svg>"
    )


def stars(w, h, n, seed, colors=(TEXT, CYAN, VIOLET), avoid=None):
    rnd = random.Random(seed)
    out = []
    while len(out) < n:
        x, y = rnd.uniform(0, w), rnd.uniform(0, h)
        if avoid and avoid[0] < x < avoid[2] and avoid[1] < y < avoid[3]:
            continue
        r = rnd.choice([0.6, 0.8, 1.0, 1.3])
        out.append(
            f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r}" fill="{rnd.choice(colors)}" class="tw" '
            f'style="animation-delay:-{rnd.uniform(0, 3.2):.2f}s;animation-duration:{rnd.uniform(2.4, 5):.1f}s"/>'
        )
    return "".join(out)


def frame(w, h, pad=22, label_l="", label_r="", color=MUTED):
    """HUD corner brackets + tiny mono labels: the 'viewport' look."""
    L = 18
    p = []
    for (x, y, dx, dy) in [(pad, pad, 1, 1), (w - pad, pad, -1, 1), (pad, h - pad, 1, -1), (w - pad, h - pad, -1, -1)]:
        p.append(f"M{x} {y + dy * L}V{y}H{x + dx * L}")
    s = f'<path d="{"".join(p)}" stroke="{color}" stroke-opacity=".55" stroke-width="1.2"/>'
    if label_l:
        s += f'<text x="{pad + 28}" y="{pad + 4}" class="m" font-size="11" letter-spacing="2.2" fill="{DIM}" dominant-baseline="middle">{esc(label_l)}</text>'
    if label_r:
        s += f'<text x="{w - pad - 28}" y="{pad + 4}" class="m" font-size="11" letter-spacing="2.2" fill="{DIM}" text-anchor="end" dominant-baseline="middle">{esc(label_r)}</text>'
    return s


def card_bg(w, h, glow1=(0.75, 0.45, VIOLET, 0.22), glow2=(0.15, 0.2, CYAN, 0.10), rx=28, uid="c"):
    gx1, gy1, gc1, go1 = glow1
    gx2, gy2, gc2, go2 = glow2
    return (
        f'<defs><radialGradient id="{uid}g1" cx="{gx1}" cy="{gy1}" r="0.6">'
        f'<stop offset="0" stop-color="{gc1}" stop-opacity="{go1}"/><stop offset="1" stop-color="{gc1}" stop-opacity="0"/></radialGradient>'
        f'<radialGradient id="{uid}g2" cx="{gx2}" cy="{gy2}" r="0.55">'
        f'<stop offset="0" stop-color="{gc2}" stop-opacity="{go2}"/><stop offset="1" stop-color="{gc2}" stop-opacity="0"/></radialGradient>'
        f'<linearGradient id="{uid}bd" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".16"/>'
        f'<stop offset=".5" stop-color="#fff" stop-opacity=".03"/><stop offset="1" stop-color="{VIOLET}" stop-opacity=".18"/></linearGradient>'
        f'<clipPath id="{uid}clip"><rect width="{w}" height="{h}" rx="{rx}"/></clipPath></defs>'
        f'<rect width="{w}" height="{h}" rx="{rx}" fill="{BG0}"/>'
        f'<g clip-path="url(#{uid}clip)"><rect width="{w}" height="{h}" fill="url(#{uid}g1)"/>'
        f'<rect width="{w}" height="{h}" fill="url(#{uid}g2)"/>'
    )


def card_end(w, h, rx=28, uid="c"):
    return f'</g><rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="{rx}" stroke="url(#{uid}bd)"/>'


def write(name, svg):
    (OUT / name).write_text(svg, encoding="utf-8")
    print(f"  {name:<28} {len(svg) / 1024:7.1f} KB")


# ───────────────────────── portrait source ─────────────────────────
def load_portrait():
    try:
        req = urllib.request.Request(
            f"https://avatars.githubusercontent.com/{USER}?size=460", headers={"User-Agent": "profile-render"}
        )
        data = urllib.request.urlopen(req, timeout=15).read()
        im = Image.open(io.BytesIO(data))
        print("  portrait: live GitHub avatar")
    except Exception as e:
        im = Image.open(ROOT / "portrait_fallback.png")
        im = im.resize((im.width, im.width))  # fallback was stored at 100x53 (char aspect)
        print(f"  portrait: fallback ({type(e).__name__})")
    im = ImageOps.exif_transpose(im).convert("L")
    side = min(im.size)
    im = ImageOps.fit(im, (side, side))
    im = ImageOps.autocontrast(im, cutoff=1)
    return im.point(lambda v: int(255 * (v / 255) ** 1.15))


# ───────────────────────── 01 HERO ─────────────────────────
def hero():
    W, H = 1280, 700
    cx, cy, R = 935, 318, 228
    N = 92  # grid columns across the portrait diameter
    img = load_portrait().resize((N, N), Image.LANCZOS).filter(ImageFilter.SHARPEN)
    step = 2 * R / N
    LAYERS = 9
    layers = [[[] for _ in range(4)] for _ in range(LAYERS)]
    npts = 0
    for j in range(N):
        for i in range(N):
            u, v = (i + 0.5) / N * 2 - 1, (j + 0.5) / N * 2 - 1
            r2 = u * u + v * v
            if r2 > 0.97:
                continue
            lum = img.getpixel((i, j)) / 255
            if lum < 0.08:
                continue
            # depth: a soft dome + brightness pushes the subject forward
            z = 0.55 * (1 - r2) + 0.45 * lum
            li = min(LAYERS - 1, int(z * LAYERS))
            b = min(3, int(lum * 4))
            x = cx - R + (i + 0.5) * step
            y = cy - R + (j + 0.5) * step
            layers[li][b].append((x, y))
            npts += 1

    # colour by depth: far = violet, near = icy cyan/white
    def mix(c1, c2, t):
        a = [int(c1[k:k + 2], 16) for k in (1, 3, 5)]
        b = [int(c2[k:k + 2], 16) for k in (1, 3, 5)]
        return "#" + "".join(f"{round(a[k] + (b[k] - a[k]) * t):02X}" for k in range(3))

    sizes = [1.3, 2.0, 2.75, 3.5]
    opac = [0.38, 0.62, 0.85, 1.0]
    AMP = 17  # sway amplitude in degrees
    css = ""
    pc = ""
    for li in range(LAYERS):
        t = li / (LAYERS - 1)
        col = mix("#7C5CFA", "#C9FBFF", t) if t < 1 else "#E9FEFF"
        zpx = (t - 0.35) * 110  # px of depth for parallax
        # per-layer sway keyframes: x' = x·cosθ + z·sinθ
        kf = []
        for k in range(0, 101, 5):
            th = math.radians(AMP * math.sin(2 * math.pi * k / 100))
            kf.append(f"{k}%{{transform:translateX({zpx * math.sin(th):.1f}px) scaleX({math.cos(th):.4f})}}")
        css += f"@keyframes sw{li}{{{''.join(kf)}}}.sw{li}{{transform-box:view-box;transform-origin:{cx}px {cy}px;animation:sw{li} 11s linear infinite}}"
        s = 1 + (t - 0.35) * 0.06
        paths = ""
        for b in range(4):
            pts = layers[li][b]
            if not pts:
                continue
            d = "".join(f"M{x:.1f} {y:.1f}h0" for x, y in pts)
            paths += f'<path d="{d}" stroke="{col}" stroke-opacity="{opac[b]}" stroke-width="{sizes[b] * (0.9 + 0.2 * t):.2f}" stroke-linecap="round"/>'
        delay = 0.5 + (LAYERS - li) * 0.11
        pc += (
            f'<g class="asm" style="animation-delay:{delay:.2f}s"><g class="sw{li}">'
            f'<g transform="translate({cx} {cy}) scale({s:.3f}) translate({-cx} {-cy})">{paths}</g></g></g>'
        )
    css += (
        f".asm{{transform-box:view-box;transform-origin:{cx}px {cy}px}}.asm{{animation:asm 1.6s cubic-bezier(.2,.9,.2,1) both}}"
        "@keyframes asm{from{opacity:0;transform:translateY(40px) scale(.96)}to{opacity:1;transform:none}}"
        ".scan{animation:scan 4.6s cubic-bezier(.45,0,.55,1) infinite;animation-delay:2s}"
        f"@keyframes scan{{0%{{transform:translateY(0);opacity:0}}8%{{opacity:1}}92%{{opacity:1}}100%{{transform:translateY({2 * R}px);opacity:0}}}}"
        ".ring{transform-box:fill-box;transform-origin:center;animation:ring 3.6s ease-out infinite}"
        "@keyframes ring{from{transform:scale(.35);opacity:.9}to{transform:scale(1.25);opacity:0}}"
        ".cone{animation:cone 5s ease-in-out infinite}@keyframes cone{0%,100%{opacity:.75}50%{opacity:1}}"
        ".flick{animation:flick 7s steps(1) infinite}"
        "@keyframes flick{0%,100%{opacity:1}61%{opacity:.4}62%{opacity:1}64%{opacity:.6}65%{opacity:1}}"
        ".float{animation:float 7s ease-in-out infinite}@keyframes float{0%,100%{transform:translateY(0)}50%{transform:translateY(-8px)}}"
    )

    # orbit ring around the hologram (back half behind, front half in front)
    ORX, ORY, ORT = R + 70, 62, -14
    def ring_part(front):
        clip = f"orb{'f' if front else 'b'}"
        y0 = cy if front else cy - ORY - 20
        hgt = ORY + 20
        nodes = ""
        for ph, col, rr in [(0, CYAN, 4.5), (0.5, PINK, 3.5)]:
            vals = []
            for k in range(49):
                a = 2 * math.pi * (k / 48 + ph)
                vals.append(f"{cx + ORX * math.cos(a):.1f} {cy + ORY * math.sin(a):.1f}")
            nodes += (
                f'<circle r="{rr}" fill="{col}" filter="url(#hglow)"><animateTransform attributeName="transform" type="translate" '
                f'values="{";".join(vals)}" dur="9s" repeatCount="indefinite"/></circle>'
            )
        return (
            f'<clipPath id="{clip}"><rect x="{cx - ORX - 30}" y="{y0}" width="{2 * ORX + 60}" height="{hgt}"/></clipPath>'
            f'<g transform="rotate({ORT} {cx} {cy})" clip-path="url(#{clip})">'
            f'<ellipse cx="{cx}" cy="{cy}" rx="{ORX}" ry="{ORY}" stroke="url(#orbg)" stroke-width="{1.4 if front else 1}" '
            f'stroke-opacity="{1 if front else .45}"/>'
            f'<ellipse cx="{cx}" cy="{cy}" rx="{ORX + 16}" ry="{ORY + 4}" stroke="{TEXT}" stroke-opacity=".08" stroke-dasharray="2 6"/>'
            f"{nodes}</g>"
        )

    defs = (
        f'<defs><clipPath id="pclip"><circle cx="{cx}" cy="{cy}" r="{R}"/></clipPath>'
        f'<linearGradient id="scang" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{CYAN}" stop-opacity="0"/>'
        f'<stop offset=".85" stop-color="{CYAN}" stop-opacity=".22"/><stop offset="1" stop-color="#fff" stop-opacity=".9"/></linearGradient>'
        f'<linearGradient id="coneg" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="{CYAN}" stop-opacity=".30"/>'
        f'<stop offset=".5" stop-color="{VIOLET}" stop-opacity=".07"/><stop offset="1" stop-color="{VIOLET}" stop-opacity="0"/></linearGradient>'
        f'<linearGradient id="orbg" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{VIOLET}" stop-opacity=".1"/>'
        f'<stop offset=".5" stop-color="{CYAN}"/><stop offset="1" stop-color="{PINK}" stop-opacity=".2"/></linearGradient>'
        f'<radialGradient id="padg"><stop offset="0" stop-color="{CYAN}" stop-opacity=".55"/><stop offset="1" stop-color="{CYAN}" stop-opacity="0"/></radialGradient>'
        f'<filter id="hglow" x="-200%" y="-200%" width="500%" height="500%"><feGaussianBlur stdDeviation="3" result="b"/>'
        f'<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
        f'<linearGradient id="shine" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="520" y2="0">'
        f'<stop offset="0" stop-color="{VIOLET}"/><stop offset=".42" stop-color="#C4B5FD"/><stop offset=".5" stop-color="#FFFFFF"/>'
        f'<stop offset=".58" stop-color="{CYAN}"/><stop offset="1" stop-color="{VIOLET}"/>'
        f'<animateTransform attributeName="gradientTransform" type="translate" values="-420 0;640 0;640 0" keyTimes="0;.55;1" dur="6s" begin="1.6s" repeatCount="indefinite"/>'
        f"</linearGradient></defs>"
    )

    # projector pedestal + light cone
    by = 628
    pedestal = (
        f'<path class="cone" d="M{cx - 70} {by}L{cx - R} {cy}H{cx + R}L{cx + 70} {by}Z" fill="url(#coneg)"/>'
        f'<ellipse cx="{cx}" cy="{by}" rx="190" ry="30" fill="url(#padg)" opacity=".5"/>'
        f'<ellipse cx="{cx}" cy="{by}" rx="150" ry="22" stroke="{CYAN}" stroke-opacity=".35"/>'
        f'<ellipse cx="{cx}" cy="{by}" rx="104" ry="15" stroke="{CYAN}" stroke-opacity=".55" stroke-dasharray="3 5"/>'
        f'<ellipse cx="{cx}" cy="{by}" rx="62" ry="9" stroke="{TEXT}" stroke-opacity=".7"/>'
        f'<ellipse cx="{cx}" cy="{by}" rx="22" ry="3.4" fill="#fff" filter="url(#hglow)"/>'
        f'<ellipse class="ring" cx="{cx}" cy="{by}" rx="160" ry="24" stroke="{CYAN}" stroke-width="1.2"/>'
        f'<ellipse class="ring" style="animation-delay:-1.8s" cx="{cx}" cy="{by}" rx="160" ry="24" stroke="{VIOLET}" stroke-width="1.2"/>'
    )
    # floor grid in perspective, very subtle
    grid = ""
    for k in range(-9, 10):
        grid += f'<path d="M{cx + k * 22} {by - 10}L{cx + k * 120} {H + 30}" stroke="{TEXT}" stroke-opacity=".05"/>'
    for k, yy in enumerate([640, 655, 675, 700]):
        grid += f'<path d="M{cx - 520} {yy}H{cx + 520}" stroke="{TEXT}" stroke-opacity="{.06 - k * .01:.2f}"/>'

    scan = (
        f'<g clip-path="url(#pclip)"><g class="scan" style="mix-blend-mode:screen">'
        f'<rect x="{cx - R}" y="{cy - R - 60}" width="{2 * R}" height="60" fill="url(#scang)"/>'
        f'<rect x="{cx - R}" y="{cy - R - 1}" width="{2 * R}" height="1.2" fill="#fff" opacity=".9"/></g></g>'
    )

    # HUD callouts
    def callout(px, py, lx, ly, k, v, anchor="start", d=2.6):
        tx = lx + (8 if anchor == "start" else -8)
        return (
            f'<g class="fade" style="animation-delay:{d}s">'
            f'<circle cx="{px}" cy="{py}" r="3" fill="none" stroke="{CYAN}"/><circle cx="{px}" cy="{py}" r="1.2" fill="{CYAN}"/>'
            f'<path d="M{px} {py}L{lx - (14 if anchor == "start" else -14)} {ly}H{lx}" stroke="{CYAN}" stroke-opacity=".5"/>'
            f'<text x="{tx}" y="{ly - 6}" text-anchor="{anchor}" class="m" font-size="10" letter-spacing="1.8" fill="{DIM}">{k}</text>'
            f'<text x="{tx}" y="{ly + 10}" text-anchor="{anchor}" class="m" font-size="12" letter-spacing=".6" fill="{TEXT}">{v}</text></g>'
        )

    hud = (
        callout(cx + 110, cy - 150, 1205, 118, "DEPTH-SCAN", f"{npts:,} points", "end", 2.4)
        + callout(cx - 175, cy - 120, 655, 120, "LAYERS", f"{LAYERS} z-planes", "start", 2.8)
        + callout(cx + 150, cy + 165, 1205, 560, "SOURCE", "github/avatar.png", "end", 3.2)
    )

    # left column
    lx = 84
    left = (
        f'<g class="rise" style="animation-delay:.2s">'
        f'<circle cx="{lx + 5}" cy="186" r="4" fill="{TEAL}" class="pulse"/>'
        f'<circle cx="{lx + 5}" cy="186" r="9" stroke="{TEAL}" stroke-opacity=".35"/>'
        f'<text x="{lx + 24}" y="190" class="m" font-size="12.5" letter-spacing="2.6" fill="{MUTED}">BUILDING AI × BACKEND SYSTEMS</text></g>'
        f'<text x="{lx - 4}" y="292" class="g rise" font-weight="300" font-size="98" letter-spacing="-3" fill="{TEXT}" style="animation-delay:.35s">Lohitha</text>'
        f'<text x="{lx - 4}" y="392" class="g rise" font-weight="600" font-size="98" letter-spacing="-3.5" fill="url(#shine)" style="animation-delay:.5s">Damisetti</text>'
        f'<text x="{lx}" y="452" class="s rise" font-size="34" fill="#D9DDF0" style="animation-delay:.7s">full-stack &amp; backend engineer</text>'
        f'<text x="{lx}" y="486" class="g rise" font-size="17.5" fill="{MUTED}" style="animation-delay:.8s">Scalable APIs, distributed systems and LLM-powered products.</text>'
    )
    chips = ""
    for k, (num, lab, col) in enumerate([("480+", "LEETCODE SOLVED", CYAN), ("40+", "PROJECTS SHIPPED", VIOLET), ("Top 100", "MYNTRA HACKERRAMP", PINK)]):
        x = lx + k * 172
        chips += (
            f'<g class="rise" style="animation-delay:{1.0 + k * .12:.2f}s">'
            f'<rect x="{x}" y="534" width="158" height="74" rx="16" fill="#fff" fill-opacity=".035" stroke="#fff" stroke-opacity=".09"/>'
            f'<rect x="{x + 16}" y="534" width="26" height="2" fill="{col}"/>'
            f'<text x="{x + 16}" y="572" class="g" font-weight="500" font-size="25" letter-spacing="-.5" fill="{TEXT}">{num}</text>'
            f'<text x="{x + 16}" y="593" class="m" font-size="9.5" letter-spacing="1.6" fill="{MUTED}">{lab}</text></g>'
        )

    body = (
        card_bg(W, H, glow1=(0.73, 0.42, VIOLET, 0.30), glow2=(0.08, 0.15, CYAN, 0.10), uid="h")
        + defs
        + stars(W, H, 80, 7, avoid=(60, 150, 700, 630))
        + grid
        + frame(W, H, label_l="LD / PORTFOLIO.SYS", label_r="17.08°N  82.06°E  ·  BUILD 2026")
        + pedestal
        + f'<g class="flick">{ring_part(False)}<g class="float">{pc}</g>{scan}{ring_part(True)}</g>'
        + hud
        + left
        + chips
        + card_end(W, H, uid="h")
    )
    write("01-hero.svg", svg_doc(W, H, body, css, fonts=("g3", "g4", "g5", "g6", "m4", "si")))


# ───────────────────────── shared bits ─────────────────────────
def text_w(s, size, k=0.56):
    """rough advance width for Space Grotesk / JetBrains Mono layout"""
    return len(s) * size * k


def section_head(name, idx, kicker, title, accent, sub=""):
    W, H = 1280, 150
    body = (
        f'<defs><linearGradient id="sl" x1="0" x2="1"><stop offset="0" stop-color="{accent}"/>'
        f'<stop offset="1" stop-color="{accent}" stop-opacity="0"/></linearGradient></defs>'
        f'<g class="rise"><text x="40" y="58" class="m" font-size="12.5" letter-spacing="3" fill="{accent}">{idx}</text>'
        f'<text x="84" y="58" class="m" font-size="12.5" letter-spacing="3" fill="{MUTED}">{esc(kicker)}</text></g>'
        f'<g class="rise" style="animation-delay:.15s"><text x="38" y="118" class="g" font-weight="300" font-size="50" letter-spacing="-1.6" fill="{TEXT}">{esc(title)} '
        f'<tspan class="s" font-size="54" letter-spacing="-.5" fill="{accent}">{esc(sub)}</tspan></text></g>'
        f'<rect x="40" y="140" width="1200" height="1" fill="url(#sl)" opacity=".5" class="grow"/>'
    )
    css = ".grow{transform-box:fill-box;transform-origin:left;animation:grow 1.6s .3s cubic-bezier(.2,.8,.2,1) both}@keyframes grow{from{transform:scaleX(0)}}"
    write(name, svg_doc(W, H, body, css, fonts=("g3", "m4", "si")))


# ───────────────────────── 02 STACK IN ORBIT ─────────────────────────
def orbit():
    W, H = 1280, 600
    cx, cy = 820, 306
    rings = [
        ("Backend & Cloud", CYAN, 225, 66, -16, 26, ["Node.js", "Spring Boot", "FastAPI", "PostgreSQL", "Redis", "Docker", "AWS"]),
        ("AI & LLMs", VIOLET, 318, 98, 10, 34, ["OpenAI", "Gemini", "Llama 3.2", "Ollama", "AI Agents", "NLP"]),
        ("Data · Chain · UI", PINK, 405, 126, -5, 44, ["Kafka", "Flink", "Delta Lake", "RabbitMQ", "Solidity", "Chainlink", "React", "Next.js"]),
    ]
    S = 48  # samples per revolution

    def pills(ri, front):
        name, col, rx, ry, rot, dur, items = rings[ri]
        clip = f"r{ri}{'f' if front else 'b'}"
        out = (
            f'<clipPath id="{clip}"><rect x="{-rx - 120}" y="{0 if front else -ry - 80}" width="{2 * rx + 240}" height="{ry + 80}"/></clipPath>'
            f'<g transform="translate({cx} {cy}) rotate({rot})"><g clip-path="url(#{clip})">'
            f'<ellipse rx="{rx}" ry="{ry}" stroke="{col}" stroke-opacity="{.55 if front else .22}" stroke-width="{1.3 if front else 1}"/>'
        )
        if front:
            out += f'<ellipse rx="{rx}" ry="{ry}" stroke="{col}" stroke-width="2.4" stroke-dasharray="40 {int(2 * math.pi * rx)}" class="dash" style="animation-duration:{dur / 3:.1f}s"/>'
        n = len(items)
        for k, label in enumerate(items):
            ph = k / n
            tv, sv, ov = [], [], []
            for j in range(S + 1):
                a = 2 * math.pi * (j / S + ph)
                tv.append(f"{rx * math.cos(a):.1f} {ry * math.sin(a):.1f}")
                d = (math.sin(a) + 1) / 2  # 0 back … 1 front
                sv.append(f"{0.72 + 0.36 * d:.3f}")
                ov.append(f"{0.35 + 0.65 * d:.2f}")
            pw = text_w(label, 13, 0.6) + 34
            out += (
                f'<g><animateTransform attributeName="transform" type="translate" values="{";".join(tv)}" dur="{dur}s" repeatCount="indefinite"/>'
                f'<g transform="rotate({-rot})"><g><animateTransform attributeName="transform" type="scale" values="{";".join(sv)}" dur="{dur}s" repeatCount="indefinite"/>'
                f'<animate attributeName="opacity" values="{";".join(ov)}" dur="{dur}s" repeatCount="indefinite"/>'
                f'<rect x="{-pw / 2}" y="-15" width="{pw}" height="30" rx="15" fill="#0B0E1A" fill-opacity=".92" stroke="{col}" stroke-opacity=".55"/>'
                f'<circle cx="{-pw / 2 + 14}" cy="0" r="3.2" fill="{col}"/>'
                f'<text x="{-pw / 2 + 24}" y="4.6" class="g" font-weight="500" font-size="13" fill="{TEXT}">{esc(label)}</text>'
                f"</g></g></g>"
            )
        return out + "</g></g>"

    # spinning wireframe core
    Rc = 62
    mer = ""
    for k in range(6):
        vals = ";".join(f"{abs(Rc * math.cos(math.pi * (j / 24 + k / 6))):.1f}" for j in range(25))
        mer += f'<ellipse cx="{cx}" cy="{cy}" rx="{Rc}" ry="{Rc}" stroke="{CYAN}" stroke-opacity=".38"><animate attributeName="rx" values="{vals}" dur="8s" repeatCount="indefinite"/></ellipse>'
    lat = "".join(
        f'<ellipse cx="{cx}" cy="{cy + Rc * math.sin(a):.1f}" rx="{Rc * math.cos(a):.1f}" ry="{Rc * math.cos(a) * 0.18:.1f}" stroke="{VIOLET}" stroke-opacity=".35"/>'
        for a in [math.radians(d) for d in (-55, -28, 0, 28, 55)]
    )
    core = (
        f'<circle cx="{cx}" cy="{cy}" r="{Rc + 70}" fill="url(#halo)"/>'
        f'<circle cx="{cx}" cy="{cy}" r="{Rc}" fill="url(#sph)"/>{lat}{mer}'
        f'<circle cx="{cx}" cy="{cy}" r="{Rc}" stroke="#fff" stroke-opacity=".25"/>'
        f'<text x="{cx}" y="{cy + 9}" text-anchor="middle" class="g" font-weight="600" font-size="26" letter-spacing="-1" fill="#fff">LD</text>'
        f'<circle cx="{cx}" cy="{cy}" r="{Rc + 14}" stroke="{TEXT}" stroke-opacity=".12" stroke-dasharray="1 5" class="spin"/>'
    )
    defs = (
        f'<defs><radialGradient id="sph" cx=".38" cy=".32" r=".75"><stop offset="0" stop-color="#fff" stop-opacity=".95"/>'
        f'<stop offset=".25" stop-color="{CYAN}" stop-opacity=".55"/><stop offset=".7" stop-color="{VIOLET}" stop-opacity=".35"/>'
        f'<stop offset="1" stop-color="#1B1440" stop-opacity=".9"/></radialGradient>'
        f'<radialGradient id="halo"><stop offset="0" stop-color="{VIOLET}" stop-opacity=".35"/><stop offset="1" stop-color="{VIOLET}" stop-opacity="0"/></radialGradient></defs>'
    )
    css = (
        ".dash{animation:dash 9s linear infinite}@keyframes dash{to{stroke-dashoffset:-2600}}"
        f".spin{{transform-box:fill-box;transform-origin:center;animation:spin 40s linear infinite}}@keyframes spin{{to{{transform:rotate(360deg)}}}}"
        ".ent{transform-box:view-box;transform-origin:820px 306px;animation:ent 1.8s cubic-bezier(.2,.9,.2,1) both}"
        "@keyframes ent{from{opacity:0;transform:scale(.6) rotate(-8deg)}to{opacity:1;transform:none}}"
    )
    # left column
    lx = 56
    left = (
        f'<text x="{lx}" y="90" class="m rise" font-size="12.5" letter-spacing="3" fill="{CYAN}">02 <tspan fill="{MUTED}">/ STACK</tspan></text>'
        f'<text x="{lx - 3}" y="168" class="g rise" font-weight="300" font-size="54" letter-spacing="-2" fill="{TEXT}" style="animation-delay:.1s">A whole stack,</text>'
        f'<text x="{lx}" y="226" class="s rise" font-size="58" fill="{VIOLET}" style="animation-delay:.2s">in orbit.</text>'
    )
    y = 290
    for k, (name, col, *_r, items) in enumerate(rings):
        left += (
            f'<g class="rise" style="animation-delay:{.35 + k * .1:.2f}s">'
            f'<rect x="{lx}" y="{y - 5}" width="26" height="2" fill="{col}"/>'
            f'<text x="{lx + 40}" y="{y}" class="g" font-weight="500" font-size="17" fill="{TEXT}">{esc(name)}</text>'
            f'<text x="{lx + 300}" y="{y}" class="m" font-size="12" fill="{MUTED}" text-anchor="end">{len(items):02d}</text>'
            f'<text x="{lx + 40}" y="{y + 22}" class="m" font-size="11" letter-spacing=".4" fill="{DIM}">ring {k + 1} · {rings[k][5]}s orbit</text></g>'
        )
        y += 64
    left += (
        f'<g class="rise" style="animation-delay:.7s"><text x="{lx}" y="496" class="m" font-size="10.5" letter-spacing="2.4" fill="{DIM}">CORE LANGUAGES</text>'
        f'<text x="{lx}" y="522" class="g" font-size="15.5" fill="{MUTED}">C++ · Java · Python · Go · JavaScript · Solidity</text></g>'
    )
    body = (
        card_bg(W, H, glow1=(0.64, 0.5, VIOLET, 0.24), glow2=(0.05, 0.1, CYAN, 0.08), uid="o")
        + defs + stars(W, H, 60, 11, avoid=(40, 60, 380, 560))
        + frame(W, H, label_r="GYRO-STACK · 21 NODES")
        + left
        + '<g class="ent">'
        + "".join(pills(i, False) for i in range(3))
        + core
        + "".join(pills(i, True) for i in range(3))
        + "</g>"
        + card_end(W, H, uid="o")
    )
    write("02-orbit.svg", svg_doc(W, H, body, css, fonts=("g3", "g4", "g5", "g6", "m4", "si")))


# ───────────────────────── 03 PROJECTS: exploded architecture ─────────────────────────
PROJECTS = [
    dict(slug="policyguard", name="PolicyGuard AI", col=CYAN,
         desc=["AI privacy-risk analyzer that reads", "Privacy Policies and T&Cs across", "desktop, web and mobile."],
         tags=["React", "Electron", "Node.js", "OpenAI", "Docker"],
         layers=[("CLIENT", "React · RN", "ui"), ("API", "Node.js", "api"),
                 ("AI", "OpenAI", "ai"), ("DATA", "MongoDB", "db")]),
    dict(slug="saas", name="Multi-Tenant SaaS", col=VIOLET,
         desc=["Org-isolated SaaS with granular", "RBAC, teams and real-time", "task tracking."],
         tags=["Node.js", "Express", "React", "PostgreSQL", "JWT"],
         layers=[("UI", "React", "ui"), ("AUTH", "JWT · RBAC", "lock"),
                 ("API", "Express", "api"), ("DATA", "Postgres", "db")]),
    dict(slug="payments", name="Payment Gateway", col=PINK,
         desc=["Hosted checkout, merchant", "dashboard and UPI + card", "payment flows."],
         tags=["Spring Boot", "Node.js", "React", "PostgreSQL"],
         layers=[("CHECKOUT", "React", "ui"), ("GATEWAY", "Spring Boot", "api"),
                 ("WORKER", "Node.js", "ai"), ("LEDGER", "Postgres", "db")]),
    dict(slug="tech360", name="Tech360 Portal", col=TEAL,
         desc=["Built with a team of six: live", "contest tracker, DSA track,", "resume builder and job drives."],
         tags=["HTML5", "CSS3", "JavaScript", "Bootstrap"],
         layers=[("UI", "Bootstrap", "ui"), ("LOGIC", "JS", "api"),
                 ("FEED", "Contest API", "ai")]),
]


def project(i, p):
    W, H = 640, 440
    col = p["col"]
    sx, w, h, t = 418, 112, 56, 12
    n = len(p["layers"])
    gap = 74 if n == 4 else 90
    top = 120 if n == 4 else 140

    def P(u, v, cy):
        return (sx + (u - v) * w / 2, cy + (u + v) * h / 2)

    def poly(pts):
        return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in pts) + "Z"

    def deco(kind, cy):
        g = ""
        if kind == "ui":
            for (u0, v0, u1, v1, o) in [(-.8, -.8, .8, -.55, .9), (-.8, -.4, -.05, .75, .5), (.05, -.4, .8, .15, .35), (.05, .25, .8, .75, .35)]:
                g += f'<path d="{poly([P(u0, v0, cy), P(u1, v0, cy), P(u1, v1, cy), P(u0, v1, cy)])}" fill="{col}" fill-opacity="{o * .35:.2f}" stroke="{col}" stroke-opacity="{o:.2f}" stroke-width=".8"/>'
        elif kind == "api":
            for k in range(4):
                v = -.6 + k * .4
                a, b = P(-.75, v, cy), P(.75, v, cy)
                g += f'<path d="M{a[0]:.1f} {a[1]:.1f}L{b[0]:.1f} {b[1]:.1f}" stroke="{col}" stroke-opacity=".7" stroke-dasharray="4 4" class="dash"/>'
                g += f'<circle cx="{a[0]:.1f}" cy="{a[1]:.1f}" r="2.2" fill="{col}"/>'
        elif kind == "ai":
            rnd = random.Random(i * 7 + int(cy))
            pts = [P(rnd.uniform(-.75, .75), rnd.uniform(-.75, .75), cy) for _ in range(9)]
            for a in range(len(pts)):
                for b in range(a + 1, len(pts)):
                    if math.dist(pts[a], pts[b]) < 62:
                        g += f'<path d="M{pts[a][0]:.1f} {pts[a][1]:.1f}L{pts[b][0]:.1f} {pts[b][1]:.1f}" stroke="{col}" stroke-opacity=".45"/>'
            for k, (x, y) in enumerate(pts):
                g += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.4" fill="#fff" class="pulse" style="animation-delay:-{k * .3:.1f}s"/>'
        elif kind == "lock":
            for k in range(3):
                for m in range(3):
                    x, y = P(-.6 + k * .6, -.6 + m * .6, cy)
                    g += f'<path d="M{x - 6:.1f} {y:.1f}l6 -3l6 3l-6 3z" fill="{col}" fill-opacity="{.25 + .25 * ((k + m) % 2):.2f}" stroke="{col}" stroke-opacity=".7"/>'
        elif kind == "db":
            for k in range(3):
                x, y = P(-.45 + k * .45, .0 + (k - 1) * .0, cy)
                for z in range(3):
                    g += f'<ellipse cx="{x:.1f}" cy="{y - z * 6:.1f}" rx="13" ry="5" fill="#0B0E1A" stroke="{col}" stroke-opacity="{.4 + z * .2:.1f}"/>'
        return g

    stack = ""
    for k, (lab, tech, kind) in enumerate(p["layers"]):
        cy = top + k * gap
        fill_top = f"url(#tp{i})"
        T = [P(-1, -1, cy), P(1, -1, cy), P(1, 1, cy), P(-1, 1, cy)]  # top, right, bottom, left corners
        right = [T[1], T[2], (T[2][0], T[2][1] + t), (T[1][0], T[1][1] + t)]
        leftf = [T[3], T[2], (T[2][0], T[2][1] + t), (T[3][0], T[3][1] + t)]
        lx_ = T[1][0] + 18
        collapse = (n - 1) * gap / 2 - k * gap + (top + (n - 1) * gap / 2 - cy) * 0  # move all to centre
        dy = (top + (n - 1) * gap / 2) - cy
        stack += (
            f'<g class="ex" style="--dy:{dy:.0f}px;animation-delay:{.2 + k * .06:.2f}s">'
            f'<g class="br" style="animation-delay:-{k * .5:.1f}s">'
            f'<ellipse cx="{sx}" cy="{cy + h + 18}" rx="{w * .9:.0f}" ry="{h * .35:.0f}" fill="#000" opacity=".35"/>'
            f'<path d="{poly(leftf)}" fill="{col}" fill-opacity=".10" stroke="{col}" stroke-opacity=".35" stroke-width=".8"/>'
            f'<path d="{poly(right)}" fill="{col}" fill-opacity=".22" stroke="{col}" stroke-opacity=".45" stroke-width=".8"/>'
            f'<path d="{poly(T)}" fill="{fill_top}" stroke="{col}" stroke-opacity=".85" stroke-width="1"/>'
            f"{deco(kind, cy)}"
            f'<path d="M{T[1][0] + 4:.1f} {T[1][1]:.1f}H{lx_ + 8:.1f}" stroke="{col}" stroke-opacity=".4"/>'
            f'<text x="{lx_ + 12:.1f}" y="{T[1][1] - 3:.1f}" class="m" font-size="9.5" letter-spacing="1.6" fill="{col}">{lab}</text>'
            f'<text x="{lx_ + 12:.1f}" y="{T[1][1] + 11:.1f}" class="m" font-size="9.5" fill="{MUTED}">{esc(tech)}</text>'
            f"</g></g>"
        )
    # packets travelling down the stack
    pk = ""
    y0, y1 = top + h, top + (n - 1) * gap
    for k in range(3):
        xo = (-18, 0, 18)[k]
        pk += (
            f'<circle cx="{sx + xo}" r="2.6" fill="#fff" filter="url(#pg{i})" opacity="0">'
            f'<animate attributeName="cy" values="{top};{y1 + h}" dur="2.4s" begin="{2.2 + k * .8:.1f}s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.1;.85;1" dur="2.4s" begin="{2.2 + k * .8:.1f}s" repeatCount="indefinite"/></circle>'
        )
    beam = f'<path d="M{sx} {top - 30}V{y1 + h + 10}" stroke="url(#bm{i})" stroke-width="1.2"/>'

    defs = (
        f'<defs><linearGradient id="tp{i}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{col}" stop-opacity=".30"/>'
        f'<stop offset="1" stop-color="{col}" stop-opacity=".06"/></linearGradient>'
        f'<linearGradient id="bm{i}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{col}" stop-opacity="0"/>'
        f'<stop offset=".5" stop-color="{col}" stop-opacity=".7"/><stop offset="1" stop-color="{col}" stop-opacity="0"/></linearGradient>'
        f'<filter id="pg{i}" x="-300%" y="-300%" width="700%" height="700%"><feGaussianBlur stdDeviation="2.5" result="b"/>'
        f'<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>'
    )
    lx = 36
    left = (
        f'<text x="{lx}" y="64" class="m rise" font-size="12" letter-spacing="2.6" fill="{col}">{i + 1:02d}'
        f'<tspan fill="{DIM}">  /  0{len(PROJECTS)}</tspan></text>'
        f'<text x="{lx - 1}" y="118" class="g rise" font-weight="500" font-size="31" letter-spacing="-1" fill="{TEXT}" style="animation-delay:.1s">{esc(p["name"])}</text>'
    )
    for k, line in enumerate(p["desc"]):
        left += f'<text x="{lx}" y="{156 + k * 22}" class="g rise" font-size="15" fill="{MUTED}" style="animation-delay:{.2 + k * .05:.2f}s">{esc(line)}</text>'
    tx, ty = lx, 262
    for k, tg in enumerate(p["tags"]):
        tw_ = text_w(tg, 11, 0.6) + 20
        if tx + tw_ > 300:
            tx, ty = lx, ty + 32
        left += (
            f'<g class="rise" style="animation-delay:{.4 + k * .05:.2f}s"><rect x="{tx}" y="{ty}" width="{tw_:.0f}" height="24" rx="12" fill="#fff" fill-opacity=".04" stroke="#fff" stroke-opacity=".1"/>'
            f'<text x="{tx + 10}" y="{ty + 16}" class="m" font-size="11" fill="{TEXT}" fill-opacity=".85">{esc(tg)}</text></g>'
        )
        tx += tw_ + 8
    left += (
        f'<g class="rise" style="animation-delay:.8s"><text x="{lx}" y="{H - 44}" class="m" font-size="11" letter-spacing="2" fill="{DIM}">EXPLODED VIEW</text>'
        f'<text x="{lx + 128}" y="{H - 44}" class="m" font-size="11" letter-spacing="2" fill="{col}">VIEW REPO</text>'
        f'<path d="M{lx + 214} {H - 52}l6 -6m-5 0h5v5" stroke="{col}" stroke-width="1.3"/></g>'
    )
    css = (
        ".ex{animation:ex 1.6s cubic-bezier(.2,.9,.25,1.15) both}"
        "@keyframes ex{0%{opacity:0;transform:translateY(var(--dy)) scale(.9)}25%{opacity:1;transform:translateY(var(--dy))}100%{opacity:1;transform:none}}"
        f".ex{{transform-box:view-box;transform-origin:{sx}px 250px}}"
        ".br{animation:br 5s ease-in-out infinite}@keyframes br{0%,100%{transform:translateY(0)}50%{transform:translateY(-5px)}}"
        ".dash{animation:dash 1.2s linear infinite}@keyframes dash{to{stroke-dashoffset:-16}}"
    )
    body = (
        card_bg(W, H, glow1=(0.72, 0.5, col, 0.20), glow2=(0.0, 0.0, VIOLET, 0.08), uid=f"p{i}", rx=24)
        + defs + stars(W, H, 22, 30 + i, avoid=(20, 30, 320, 420))
        + frame(W, H, pad=18)
        + left + beam + stack + pk
        + card_end(W, H, rx=24, uid=f"p{i}")
    )
    write(f"03-project-{i + 1}-{p['slug']}.svg", svg_doc(W, H, body, css, fonts=("g4", "g5", "m4")))


def projects():
    section_head("03-head.svg", "03", "/ SELECTED WORK", "Systems,", PINK, "exploded.")
    for i, p in enumerate(PROJECTS):
        project(i, p)


# ───────────────────────── 04 TELEMETRY ─────────────────────────
def contributions():
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if tok:
        try:
            q = {"query": "query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}",
                 "variables": {"u": USER}}
            req = urllib.request.Request("https://api.github.com/graphql", data=json.dumps(q).encode(),
                                         headers={"Authorization": f"bearer {tok}", "Content-Type": "application/json"})
            cal = json.load(urllib.request.urlopen(req, timeout=20))["data"]["user"]["contributionsCollection"]["contributionCalendar"]
            days = [(d["date"], d["contributionCount"]) for w in cal["weeks"] for d in w["contributionDays"]]
            print("  contributions: live GraphQL")
            return days, False
        except Exception as e:
            print(f"  contributions: GraphQL failed ({e}); using sample")
    rnd = random.Random(3)
    today = dt.date.today()
    days = []
    for k in range(364, -1, -1):
        d = today - dt.timedelta(days=k)
        busy = 0.55 + 0.4 * math.sin(k / 50)
        days.append((d.isoformat(), 0 if rnd.random() > busy else rnd.randint(1, 14)))
    print("  contributions: SAMPLE data (set GITHUB_TOKEN for real numbers)")
    return days, True


def telemetry():
    W, H = 1280, 600
    days, sample = contributions()
    total = sum(c for _, c in days)
    # streaks
    cur = 0
    for _, c in reversed(days):
        if c == 0 and cur == 0 and _ == days[-1][0]:
            continue  # today not yet counted
        if c == 0:
            break
        cur += 1
    best = run = 0
    for _, c in days:
        run = run + 1 if c else 0
        best = max(best, run)
    active = sum(1 for _, c in days if c)
    months = {}
    for d, c in days:
        months.setdefault(d[:7], 0)
        months[d[:7]] += c
    keys = sorted(months)[-12:]
    vals = [months[k] for k in keys]
    mx = max(vals) or 1
    bi = vals.index(max(vals))
    MN = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()

    # isometric skyline: 12 towers along an iso row
    ox, oy = 165, 515
    a, b = 23, 11.5  # iso half-width / half-height of a tower footprint
    sky = ""
    floor = ""
    for k in range(13):
        x0, y0 = ox + k * 2 * a, oy - k * 2 * b
        floor += f'<path d="M{x0 - a} {y0}L{x0 - a + 3 * a} {y0 + 3 * b}" stroke="{TEXT}" stroke-opacity=".05"/>'
    for k in range(4):
        floor += f'<path d="M{ox - a + k * a} {oy + k * b}L{ox - a + k * a + 24 * a} {oy + k * b - 24 * b}" stroke="{TEXT}" stroke-opacity=".06"/>'
    for k, v in enumerate(vals):
        hgt = 16 + 160 * v / mx
        x, y = ox + k * 2 * a + a, oy - k * 2 * b + b  # footprint centre
        best_ = k == bi
        col = CYAN if best_ else VIOLET
        top = [(x, y - b - hgt), (x + a, y - hgt), (x, y + b - hgt), (x - a, y - hgt)]
        lf = [(x - a, y - hgt), (x, y + b - hgt), (x, y + b), (x - a, y)]
        rf = [(x, y + b - hgt), (x + a, y - hgt), (x + a, y), (x, y + b)]
        pth = lambda pts: "M" + "L".join(f"{px:.1f} {py:.1f}" for px, py in pts) + "Z"
        sky += (
            f'<g class="tow" style="animation-delay:{.3 + k * .07:.2f}s">'
            f'<path d="{pth(lf)}" fill="url(#lf{"b" if best_ else ""})" stroke="{col}" stroke-opacity=".35" stroke-width=".7"/>'
            f'<path d="{pth(rf)}" fill="url(#rf{"b" if best_ else ""})" stroke="{col}" stroke-opacity=".35" stroke-width=".7"/>'
            f'<path d="{pth(top)}" fill="{col}" fill-opacity="{.9 if best_ else .55}"/>'
            f"</g>"
            f'<text x="{x - 4:.1f}" y="{y + 26:.1f}" class="m" font-size="9.5" fill="{CYAN if best_ else DIM}" transform="rotate(-26.6 {x - 4:.1f} {y + 26:.1f})" letter-spacing="1">{MN[int(keys[k][5:]) - 1]}</text>'
        )
        if best_:
            sky += (
                f'<path d="M{x} {y - b - hgt - 8}V{y - b - hgt - 40}" stroke="url(#beam)" stroke-width="2" class="fade" style="animation-delay:1.6s"/>'
                f'<g class="fade" style="animation-delay:1.8s"><text x="{x}" y="{y - b - hgt - 50}" text-anchor="middle" class="g" font-weight="500" font-size="22" fill="{TEXT}">{v}</text>'
                f'<text x="{x}" y="{y - b - hgt - 74}" text-anchor="middle" class="m" font-size="9.5" letter-spacing="1.8" fill="{CYAN}">PEAK MONTH</text></g>'
            )

    # right column: gauges + stats
    rx0 = 760
    gauges = ""
    plats = [("LeetCode", "480+", .80, GOLD), ("CodeChef", "500+", .83, PINK), ("GeeksforGeeks", "200+", .55, TEAL), ("HackerRank", "7", .7, CYAN)]
    for k, (nm, val, fr, col) in enumerate(plats):
        gx, gy = rx0 + 56 + k * 116, 170
        r = 40
        C = 2 * math.pi * r
        gauges += (
            f'<circle cx="{gx}" cy="{gy}" r="{r}" stroke="#fff" stroke-opacity=".07" stroke-width="5"/>'
            f'<circle cx="{gx}" cy="{gy}" r="{r}" stroke="{col}" stroke-width="5" stroke-linecap="round" '
            f'stroke-dasharray="{C * fr:.1f} {C:.1f}" transform="rotate(-90 {gx} {gy})" class="arc" style="--c:{C:.1f}px;animation-delay:{.5 + k * .12:.2f}s"/>'
            f'<text x="{gx}" y="{gy + 6}" text-anchor="middle" class="g" font-weight="500" font-size="18" fill="{TEXT}">{val}</text>'
            f'<text x="{gx}" y="{gy + r + 26}" text-anchor="middle" class="m" font-size="9.5" letter-spacing="1.2" fill="{MUTED}">{(nm.upper() + (" BADGES" if nm == "HackerRank" else ""))}</text>'
        )
    stats = ""
    for k, (num, lab) in enumerate([(f"{total:,}", "CONTRIBUTIONS · 12 MO"), (f"{active}", "ACTIVE DAYS"), (f"{best}d", "LONGEST STREAK"), (f"{cur}d", "CURRENT STREAK")]):
        sx_, sy_ = rx0 + (k % 2) * 230, 312 + (k // 2) * 96
        stats += (
            f'<g class="rise" style="animation-delay:{.9 + k * .1:.2f}s">'
            f'<rect x="{sx_}" y="{sy_}" width="214" height="80" rx="16" fill="#fff" fill-opacity=".03" stroke="#fff" stroke-opacity=".08"/>'
            f'<text x="{sx_ + 18}" y="{sy_ + 42}" class="g" font-weight="500" font-size="28" letter-spacing="-.8" fill="{TEXT}">{num}</text>'
            f'<text x="{sx_ + 18}" y="{sy_ + 64}" class="m" font-size="9.5" letter-spacing="1.6" fill="{MUTED}">{lab}</text></g>'
        )
    # achievements ticker
    ach = ["Top 100 Team — Myntra HackerRamp WeForShe 2026", "Semi-finalist — Adobe Hackathon", "ATF Fellowship",
           "Department Topper", "Team Lead — Dream Vacation Planner", "Frontend Lead — Tech360 Portal"]
    tick = "".join(f'<tspan fill="{GOLD}">   +   </tspan>{esc(a_)}' for a_ in ach)
    tw = sum(text_w(a_, 13, 0.6) for a_ in ach) + len(ach) * 50
    ticker = (
        f'<rect x="0" y="{H - 58}" width="{W}" height="58" fill="#fff" fill-opacity=".025"/>'
        f'<path d="M0 {H - 58}H{W}" stroke="#fff" stroke-opacity=".07"/>'
        f'<g clip-path="url(#tk2)"><g class="tick" style="--tw:{-tw:.0f}px">'
        f'<text x="40" y="{H - 24}" class="m" font-size="13" fill="{MUTED}" xml:space="preserve">{tick}{tick}</text></g></g>'
    )
    defs = (
        f'<defs><clipPath id="tk2"><rect x="52" y="{H - 58}" width="{W - 104}" height="58"/></clipPath><clipPath id="tk"><rect x="0" y="{H - 58}" width="{W}" height="58"/></clipPath>'
        f'<linearGradient id="lf" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{VIOLET}" stop-opacity=".35"/><stop offset="1" stop-color="{VIOLET}" stop-opacity=".04"/></linearGradient>'
        f'<linearGradient id="rf" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{VIOLET}" stop-opacity=".18"/><stop offset="1" stop-color="{VIOLET}" stop-opacity=".02"/></linearGradient>'
        f'<linearGradient id="lfb" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{CYAN}" stop-opacity=".6"/><stop offset="1" stop-color="{CYAN}" stop-opacity=".06"/></linearGradient>'
        f'<linearGradient id="rfb" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{CYAN}" stop-opacity=".3"/><stop offset="1" stop-color="{CYAN}" stop-opacity=".03"/></linearGradient>'
        f'<linearGradient id="beam" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="{CYAN}"/><stop offset="1" stop-color="{CYAN}" stop-opacity="0"/></linearGradient></defs>'
    )
    css = (
        ".tow{transform-box:fill-box;transform-origin:bottom;animation:tow 1.2s cubic-bezier(.2,.9,.25,1.1) both}"
        "@keyframes tow{from{transform:scaleY(0);opacity:0}to{transform:none;opacity:1}}"
        ".arc{animation:arc 1.6s cubic-bezier(.3,.8,.2,1) both}@keyframes arc{from{stroke-dashoffset:var(--c)}to{stroke-dashoffset:0}}"
        ".tick{animation:tick 60s linear infinite}@keyframes tick{to{transform:translateX(var(--tw))}}"
    )
    head = (
        f'<text x="56" y="86" class="m rise" font-size="12.5" letter-spacing="3" fill="{GOLD}">04 <tspan fill="{MUTED}">/ TELEMETRY</tspan></text>'
        f'<text x="53" y="150" class="g rise" font-weight="300" font-size="50" letter-spacing="-1.8" fill="{TEXT}" style="animation-delay:.1s">Shipping, <tspan class="s" font-size="54" fill="{GOLD}">measured.</tspan></text>'
        f'<text x="{rx0}" y="86" class="m rise" font-size="10.5" letter-spacing="2.4" fill="{DIM}">PROBLEM-SOLVING · 1,200+ SOLVED</text>'
    )
    if sample:
        head += f'<text x="{W - 56}" y="{H - 76}" text-anchor="end" class="m" font-size="9" fill="{DIM}">sample data — run with GITHUB_TOKEN</text>'
    body = (
        card_bg(W, H, glow1=(0.22, 0.7, VIOLET, 0.22), glow2=(0.75, 0.2, GOLD, 0.06), uid="t")
        + defs + stars(W, H, 40, 21, avoid=(40, 40, 1240, 540)) + frame(W, H, label_r=f"LAST 12 MONTHS · UPDATED {dt.date.today():%d %b %Y}".upper())
        + head + floor + sky + gauges + stats + ticker
        + card_end(W, H, uid="t")
    )
    write("04-telemetry.svg", svg_doc(W, H, body, css, fonts=("g3", "g5", "m4", "si")))


# ───────────────────────── 05 CONNECT: 3D keycaps ─────────────────────────
KEYS = [
    ("gmail", "EMAIL", "mailto:damisettilohitha@gmail.com", PINK),
    ("linkedin", "LINKEDIN", "https://www.linkedin.com/in/lohitha-damisetti-2bb36829a/", CYAN),
    ("github", "GITHUB", "https://github.com/lohithadamisetti123", TEXT),
    ("leetcode", "LEETCODE", "https://leetcode.com/u/damisettilohitha/", GOLD),
    ("codechef", "CODECHEF", "https://www.codechef.com/users/lohitha05", VIOLET),
    ("geeksforgeeks", "GFG", "https://www.geeksforgeeks.org/user/damisetti87j6/", TEAL),
    ("hackerrank", "HACKERRANK", "https://www.hackerrank.com/damisettilohitha", "#4ADE80"),
]


def keycaps():
    icons = json.loads((ROOT / "icons.json").read_text())
    W, H = 200, 190
    n = len(KEYS)
    for k, (ic, lab, _url, col) in enumerate(KEYS):
        x, y, kw, kh, depth = 22, 26, 156, 118, 16
        if ic == "linkedin":
            glyph = f'<text x="12" y="19" text-anchor="middle" class="g" font-weight="600" font-size="20" fill="{col}">in</text>'
        else:
            glyph = f'<path d="{icons[ic]}" fill="{col}"/>'
        d = k * 0.18
        body = (
            f'<defs><linearGradient id="kt" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#232842"/><stop offset="1" stop-color="#12152A"/></linearGradient>'
            f'<linearGradient id="ks" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0D1020"/><stop offset="1" stop-color="#05060C"/></linearGradient>'
            f'<radialGradient id="kg" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="{col}" stop-opacity=".45"/><stop offset="1" stop-color="{col}" stop-opacity="0"/></radialGradient></defs>'
            f'<ellipse cx="{W / 2}" cy="{y + kh + depth + 8}" rx="{kw / 2 + 6}" ry="12" fill="url(#kg)" class="glow" style="animation-delay:{d:.2f}s"/>'
            f'<rect x="{x}" y="{y + depth}" width="{kw}" height="{kh}" rx="22" fill="url(#ks)" stroke="#fff" stroke-opacity=".06"/>'
            f'<g class="key" style="animation-delay:{d:.2f}s">'
            f'<rect x="{x}" y="{y}" width="{kw}" height="{kh}" rx="22" fill="url(#kt)" stroke="#fff" stroke-opacity=".14"/>'
            f'<rect x="{x + 10}" y="{y + 8}" width="{kw - 20}" height="{kh - 22}" rx="16" fill="#fff" fill-opacity=".03"/>'
            f'<path d="M{x + 24} {y + 1.2}H{x + kw - 24}" stroke="#fff" stroke-opacity=".35"/>'
            f'<g transform="translate({W / 2 - 15} {y + 22}) scale(1.25)">{glyph}</g>'
            f'<text x="{W / 2}" y="{y + 92}" text-anchor="middle" class="m" font-size="11" letter-spacing="2" fill="{TEXT}" fill-opacity=".8">{lab}</text>'
            f'<rect x="{W / 2 - 9}" y="{y + 102}" width="18" height="2" rx="1" fill="{col}" class="led" style="animation-delay:{d:.2f}s"/></g>'
        )
        css = (
            f".key{{animation:press {n * 0.18 + 2.4:.2f}s cubic-bezier(.3,.7,.3,1) infinite}}"
            f"@keyframes press{{0%,12%,100%{{transform:translateY(0)}}5%{{transform:translateY({depth - 4}px)}}}}"
            f".glow{{animation:gl {n * 0.18 + 2.4:.2f}s ease infinite}}@keyframes gl{{0%,14%,100%{{opacity:.35}}5%{{opacity:1}}}}"
            f".led{{animation:led {n * 0.18 + 2.4:.2f}s ease infinite}}@keyframes led{{0%,14%,100%{{opacity:.5}}5%{{opacity:1}}}}"
        )
        write(f"05-key-{k + 1}-{ic}.svg", svg_doc(W, H, body, css, fonts=("g6", "m4")))
    section_head("05-head.svg", "05", "/ CONNECT", "Let’s build", CYAN, "something that scales.")


ALL = [hero, orbit, projects, telemetry, keycaps]

if __name__ == "__main__":
    print("rendering cards →", OUT)
    only = sys.argv[1:]
    for fn in ALL:
        if not only or fn.__name__ in only:
            fn()
