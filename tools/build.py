"""Generate the zine/collage SVGs for the GitHub profile README.

Run:  python tools/build.py      (writes into assets/)
Fonts: Poppins (SIL OFL), subset and embedded into each SVG so it renders
the same everywhere GitHub shows an <img>.
"""
import base64, io, math, os, random
from xml.sax.saxutils import escape
from fontTools.ttLib import TTFont
from fontTools import subset

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets")
FONT_DIRS = ["C:/Windows/Fonts", os.path.expandvars("$LOCALAPPDATA/Microsoft/Windows/Fonts")]
FONTS = {"PB": "Poppins-Black.ttf", "PS": "Poppins-SemiBold.ttf"}

YEL, BLK, RED, BLU, PAPER, WHT = "#F5C518", "#111111", "#E23B2E", "#2F4BD8", "#F3EEE2", "#FFFFFF"


def font_path(name):
    for d in FONT_DIRS:
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
    raise FileNotFoundError(name)


_tt = {k: TTFont(font_path(v)) for k, v in FONTS.items()}


def measure(text, fam, size, spacing=0):
    f = _tt[fam]
    cmap, hmtx, upm = f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm
    w = sum(hmtx[cmap.get(ord(c), cmap[32])][0] for c in text)
    return w * size / upm + spacing * max(len(text) - 1, 0)


def wrap(text, fam, size, maxw):
    lines, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if measure(t, fam, size) <= maxw:
            cur = t
        else:
            lines.append(cur)
            cur = word
    lines.append(cur)
    return lines


class SVG:
    def __init__(self, w, h, title):
        self.w, self.h, self.title, self.parts, self.used = w, h, title, [], {}

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, fam, size, fill, anchor="start", spacing=0, extra=""):
        self.used.setdefault(fam, set()).update(s)
        ls = f' letter-spacing="{spacing}"' if spacing else ""
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{fam}" font-size="{size}" '
                 f'fill="{fill}" text-anchor="{anchor}"{ls}{extra}>{escape(s)}</text>')

    def fontface(self):
        css = []
        for fam, chars in self.used.items():
            opts = subset.Options()
            opts.flavor = "woff"
            opts.layout_features = ["kern", "liga"]
            sub = subset.Subsetter(opts)
            sub.populate(text="".join(chars) + " ")
            f = TTFont(font_path(FONTS[fam]))
            sub.subset(f)
            buf = io.BytesIO()
            f.flavor = "woff"
            f.save(buf)
            b64 = base64.b64encode(buf.getvalue()).decode()
            css.append(f"@font-face{{font-family:{fam};src:url(data:font/woff;base64,{b64}) format('woff')}}")
        return "".join(css)

    def save(self, name):
        body = "\n".join(self.parts)
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
               f'viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{escape(self.title)}">'
               f"<title>{escape(self.title)}</title><style>{self.fontface()}</style>"
               f"<defs>{DEFS}</defs>\n{body}\n</svg>")
        os.makedirs(OUT, exist_ok=True)
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as fh:
            fh.write(svg)
        print(f"{name:28s} {len(svg)/1024:6.1f} KB")


DEFS = (
    f'<pattern id="dots" width="8" height="8" patternUnits="userSpaceOnUse">'
    f'<circle cx="4" cy="4" r="1.4" fill="#D9A400"/></pattern>'
    '<filter id="grain" x="0" y="0" width="100%" height="100%">'
    '<feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" stitchTiles="stitch"/>'
    '<feColorMatrix values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 0.55 0"/></filter>'
)


def star(cx, cy, r, fill, rot=0, stroke=None, sw=0):
    pts = []
    for i in range(10):
        rr = r if i % 2 == 0 else r * 0.45
        a = math.radians(rot - 90 + i * 36)
        pts.append(f"{cx + rr * math.cos(a):.1f},{cy + rr * math.sin(a):.1f}")
    st = f' stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round"' if stroke else ""
    return f'<polygon points="{" ".join(pts)}" fill="{fill}"{st}/>'


def sparkle(cx, cy, r, fill):
    k = r * 0.18
    return (f'<path d="M{cx},{cy-r} Q{cx+k},{cy-k} {cx+r},{cy} Q{cx+k},{cy+k} {cx},{cy+r} '
            f'Q{cx-k},{cy+k} {cx-r},{cy} Q{cx-k},{cy-k} {cx},{cy-r}Z" fill="{fill}"/>')


def arrow(x, y, s, color, sw=2.4):
    return (f'<path d="M{x},{y} h{s} m{-s*0.38},{-s*0.38} l{s*0.38},{s*0.38} l{-s*0.38},{s*0.38}" '
            f'fill="none" stroke="{color}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"/>')


def label(svg, x, y, text, size, fg, bg, rot=0, fam="PB", padx=12, pady=7, border=None,
          shadow=None, spacing=0.5):
    """Paper label; (x, y) = top-left before rotation. Returns (w, h)."""
    w = measure(text, fam, size, spacing) + padx * 2
    h = size + pady * 2
    cx, cy = x + w / 2, y + h / 2
    g = [f'<g transform="rotate({rot} {cx:.1f} {cy:.1f})">']
    if shadow:
        g.append(f'<rect x="{x+5:.1f}" y="{y+5:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{shadow}"/>')
    bd = f' stroke="{border}" stroke-width="2.5"' if border else ""
    g.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{bg}"{bd}/>')
    svg.add("".join(g))
    svg.text(x + padx, y + pady + size * 0.80, text, fam, size, fg, spacing=spacing)
    svg.add("</g>")
    return w, h


def tape(x, y, w, rot):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="22" fill="#FFF4B0" opacity="0.78" '
            f'transform="rotate({rot} {x + w/2} {y + 11})"/>')


# ---------------------------------------------------------------- banner
def banner():
    W, H = 830, 300
    s = SVG(W, H, "Azzura — mobile & web developer, intern at BRI RO 2 Pekanbaru")
    s.add(f'<rect width="{W}" height="{H}" fill="{YEL}"/><rect width="{W}" height="{H}" fill="url(#dots)"/>')
    # right black strip (cut paper)
    s.add(f'<polygon points="560,-10 840,-10 840,310 520,310" fill="{BLK}"/>')
    s.add(f'<polygon points="548,-10 560,-10 520,310 508,310" fill="{WHT}"/>')
    s.add(star(70, 52, 40, RED, rot=-12))
    s.add(star(488, 258, 28, BLU, rot=10))
    s.add(sparkle(505, 40, 16, BLK))
    # "hi, i'm" sticker
    label(s, 110, 30, "HI, I'M", 17, BLK, WHT, rot=-6, border=BLK)
    # AZZURA cut-out tiles
    tiles = [(BLK, YEL), (WHT, BLK), (RED, WHT), (BLK, WHT), (BLU, WHT), (WHT, RED)]
    rots = [-5, 3, -2, 5, -4, 3]
    x = 40
    for ch, (bg, fg), r in zip("AZZURA", tiles, rots):
        tw, th, ty = 70, 92, 88 + (6 if r > 0 else 0)
        cx, cy = x + tw / 2, ty + th / 2
        s.add(f'<g transform="rotate({r} {cx} {cy})"><rect x="{x}" y="{ty}" width="{tw}" height="{th}" '
              f'fill="{bg}" stroke="{BLK}" stroke-width="2.5"/>')
        s.text(cx, ty + th / 2 + 25, ch, "PB", 70, fg, anchor="middle")
        s.add("</g>")
        x += tw + 6
    label(s, 44, 205, "MOBILE & WEB DEVELOPER", 18, WHT, BLK, rot=-2, shadow=RED)
    label(s, 92, 246, "INTERN @ BRI RO 2 PEKANBARU", 16, WHT, BLU, rot=1.5, border=BLK)
    # right side typography stack
    for i, (word, col) in enumerate([("BUILD", YEL), ("SHIP", WHT), ("REPEAT", RED)]):
        s.text(800, 92 + i * 66, word, "PB", 58, col, anchor="end",
               extra=f' transform="rotate(-4 800 {92 + i*66})"')
    s.add(arrow(578, 277, 22, YEL, 3))
    s.text(800, 282, "PEKANBARU · INDONESIA", "PS", 11, PAPER, anchor="end", spacing=3)
    s.add(f'<rect width="{W}" height="{H}" filter="url(#grain)" opacity="0.18"/>')
    s.add(f'<rect x="2" y="2" width="{W-4}" height="{H-4}" fill="none" stroke="{BLK}" stroke-width="4"/>')
    s.save("banner.svg")


# ---------------------------------------------------------------- section headers
def header(name, text, rot):
    size = 22
    w = measure(text, "PB", size, 1) + 24 + 30
    s = SVG(int(w + 40), 70, text.lower())
    x, y = 14, 14
    cx = x + w / 2
    s.add(f'<g transform="rotate({rot} {cx} 35)">')
    s.add(f'<rect x="{x+5}" y="{y+5}" width="{w:.1f}" height="38" fill="{RED}"/>')
    s.add(f'<rect x="{x}" y="{y}" width="{w:.1f}" height="38" fill="{YEL}" stroke="{BLK}" stroke-width="2.5"/>')
    s.add(sparkle(x + 20, y + 19, 9, BLK))
    s.text(x + 38, y + 27, text, "PB", size, BLK, spacing=1)
    s.add("</g>")
    s.save(f"h-{name}.svg")


# ---------------------------------------------------------------- link buttons
def button(name, text, bg, fg, rot):
    size = 15
    w = measure(text, "PB", size, 1) + 28 + 26
    s = SVG(int(w + 22), 56, text.lower())
    x, y = 8, 9
    s.add(f'<g transform="rotate({rot} {x + w/2} 28)">')
    s.add(f'<rect x="{x+4}" y="{y+4}" width="{w:.1f}" height="34" fill="{BLK}"/>')
    s.add(f'<rect x="{x}" y="{y}" width="{w:.1f}" height="34" fill="{bg}" stroke="{BLK}" stroke-width="2.5"/>')
    s.text(x + 14, y + 23, text, "PB", size, fg, spacing=1)
    s.add(arrow(x + w - 32, y + 17, 16, fg, 2.6))
    s.add("</g>")
    s.save(f"btn-{name}.svg")


# ---------------------------------------------------------------- about card
def about():
    W, H = 830, 250
    s = SVG(W, H, "about me")
    s.add(f'<g transform="rotate(-0.8 415 125)">')
    s.add(f'<rect x="12" y="16" width="806" height="218" fill="{BLK}"/>')
    s.add(f'<rect x="8" y="12" width="806" height="218" fill="{PAPER}" stroke="{BLK}" stroke-width="2.5"/>')
    for i in range(6):
        s.add(f'<line x1="20" x2="802" y1="{58 + i*34}" y2="{58 + i*34}" stroke="#D8CFBC" stroke-width="1"/>')
    rows = [
        ("CURRENTLY", "intern @ bank rakyat indonesia — BRI RO 2 Pekanbaru", RED),
        ("BUILDING", "mora (personal finance app) & tsa pemeliharaan mobile", BLK),
        ("GRADUATED", "informatics engineering, politeknik caltex riau", BLU),
        ("ALSO DOES", "web stuff (laravel, php, tailwind) & deep learning (python)", BLK),
    ]
    for i, (k, v, c) in enumerate(rows):
        y = 40 + i * 46
        label(s, 30, y, k, 12, WHT, c, padx=10, pady=6, spacing=1.5)
        s.text(170, y + 19, v, "PS", 16, BLK)
    s.add("</g>")
    s.add(tape(30, 2, 90, -8))
    s.add(tape(712, 4, 90, 6))
    s.add(f'<rect width="{W}" height="{H}" filter="url(#grain)" opacity="0.08"/>')
    s.save("about.svg")


# ---------------------------------------------------------------- stack strip
def stack():
    items = [("FLUTTER", BLU, WHT), ("DART", BLK, WHT), ("KOTLIN", BLK, WHT), ("LARAVEL", RED, WHT),
             ("PHP", BLK, WHT), ("PYTHON", YEL, BLK), ("JAVASCRIPT", BLK, WHT), ("HTML", BLK, WHT),
             ("TAILWIND", BLU, WHT), ("MYSQL", BLK, WHT), ("GIT", RED, WHT)]
    W = 830
    size, gap, maxw = 15, 10, W - 60
    rows, cur, cw = [], [], 0
    for it in items:
        w = measure(it[0], "PB", size, 1) + 24
        if cur and cw + gap + w > maxw:
            rows.append((cur, cw)); cur, cw = [], 0
        cw += (gap if cur else 0) + w
        cur.append((it, w))
    rows.append((cur, cw))
    H = 40 + len(rows) * 50
    s = SVG(W, H, "tech stack: " + ", ".join(i[0].lower() for i in items))
    s.add(f'<rect x="12" y="12" width="{W-20}" height="{H-20}" fill="{BLK}"/>')
    s.add(f'<rect x="6" y="6" width="{W-20}" height="{H-20}" fill="{PAPER}" stroke="{BLK}" stroke-width="2.5"/>')
    rnd = random.Random(7)
    for ri, (row, rw) in enumerate(rows):
        x = (W - rw) / 2
        for (txt, bg, fg), w in row:
            label(s, x, 26 + ri * 50, txt, size, fg, bg, rot=rnd.choice([-3, -2, -1, 1, 2, 3]),
                  border=BLK, padx=12, pady=7, spacing=1)
            x += w + gap
    s.add(tape(W / 2 - 45, -4, 90, -3))
    s.save("stack.svg")


# ---------------------------------------------------------------- project cards
def card(name, num, title, desc, tags, bg, rot):
    W, H = 410, 230
    s = SVG(W, H, f"{title.lower()} — {desc}")
    x, y, w, h = 16, 18, 376, 194
    s.add(f'<g transform="rotate({rot} {W/2} {H/2})">')
    s.add(f'<rect x="{x+6}" y="{y+6}" width="{w}" height="{h}" fill="{BLK}"/>')
    s.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{bg}" stroke="{BLK}" stroke-width="2.5"/>')
    numcol = WHT if bg == RED else (RED if bg != YEL else BLK)
    s.text(x + w - 16, y + 48, num, "PB", 40, numcol, anchor="end", extra=' opacity="0.9"')
    tsize = 26
    while measure(title, "PB", tsize) > w - 110:
        tsize -= 1
    s.text(x + 18, y + 46, title, "PB", tsize, BLK)
    for i, line in enumerate(wrap(desc, "PS", 14, w - 40)[:3]):
        s.text(x + 18, y + 80 + i * 22, line, "PS", 14, "#2A2A2A")
    tx = x + 18
    for t, c in tags:
        tw, _ = label(s, tx, y + h - 40, t, 11, WHT, c, padx=8, pady=5, spacing=1.2)
        tx += tw + 6
    s.add(arrow(x + w - 44, y + h - 26, 24, BLK, 3))
    s.add("</g>")
    s.add(tape(W / 2 - 40, 4, 80, rot * -3))
    s.save(f"card-{name}.svg")


# ---------------------------------------------------------------- footer
def footer():
    W, H = 830, 90
    s = SVG(W, H, "always learning, always shipping")
    s.add(f'<polygon points="0,30 830,14 830,70 0,82" fill="{BLK}"/>')
    s.add(f'<polygon points="0,36 830,20 830,64 0,76" fill="{YEL}"/>')
    s.add(f'<polygon points="0,36 830,20 830,64 0,76" fill="url(#dots)" opacity="0.6"/>')
    s.text(415, 58, "ALWAYS LEARNING  ·  ALWAYS SHIPPING", "PB", 22, BLK, anchor="middle", spacing=2,
           extra=' transform="rotate(-1 415 50)"')
    s.add(star(70, 50, 20, RED, rot=8))
    s.add(star(760, 42, 20, BLU, rot=-8))
    s.save("footer.svg")


if __name__ == "__main__":
    banner()
    for n, t, r in [("about", "ABOUT ME", -2), ("stack", "MY STACK", 1.5),
                    ("work", "SELECTED WORK", -1.5), ("activity", "ACTIVITY", 2)]:
        header(n, t, r)
    button("portfolio", "PORTFOLIO", YEL, BLK, -3)
    button("linkedin", "LINKEDIN", BLU, WHT, 2)
    button("instagram", "INSTAGRAM", RED, WHT, -2)
    about()
    stack()
    card("mora", "01", "MORA", "offline-first personal finance app — type “bakso 15rb gopay” and it's logged",
         [("FLUTTER", BLU)], PAPER, -1.5)
    card("tsa", "02", "TSA PEMELIHARAAN", "maintenance management app — my final project, still evolving",
         [("FLUTTER", BLU)], YEL, 1.2)
    card("kinerja", "03", "DASHBOARD KINERJA", "merchant performance dashboard built from 4 daily PDF reports",
         [("LARAVEL", RED), ("PYTHON", BLK)], WHT, 1)
    card("deeplearning", "04", "DEEPLEARNING WEB", "deep learning model served through a web app",
         [("PYTHON", BLK)], PAPER, -1.2)
    footer()
