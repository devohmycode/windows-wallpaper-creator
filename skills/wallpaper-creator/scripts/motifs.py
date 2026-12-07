"""Desktop wallpapers matching the icon styles: one drawing per style, as SVG at any size.

Every motif is drawn in fractions of the width and height, so that each screen gets its own
native rendering (no scaling). Composition rule: the left fifth, where the desktop icons and
their white labels sit, stays calm and mid-dark; the focal point sits on the right third.
Colors come from the style's palette, the series' category colors and the cursors' accent.
"""
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "icon-creator" / "scripts"))
from engine import from_oklch, mix, oklch, tone  # noqa: E402

PIXEL = {"retro"}            # drawn on a 640 x 360 grid, enlarged by a whole factor, no dithering


def f(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".")


def hue(c, dh, L=None, chroma=1.0):
    l0, c0, h0 = oklch(c)
    return from_oklch(L if L is not None else l0, min(0.37, c0 * chroma), (h0 + dh) % 360)


class Canvas:
    """An SVG under construction: defs and layers, sizes W x H, a seeded random generator."""

    def __init__(self, w, h, seed):
        self.w, self.h, self.defs, self.layers = w, h, [], []
        self.rnd = random.Random(seed)
        self.n = 0

    def id(self, stem):
        self.n += 1
        return f"{stem}{self.n}"

    def linear(self, stops, x1=0, y1=0, x2=0, y2=1):
        gid = self.id("g")
        s = "".join(f'<stop offset="{f(o)}" stop-color="{c}"' + (f' stop-opacity="{f(a)}"' if a < 1 else "") + "/>"
                    for o, c, a in [(t[0], t[1], t[2] if len(t) > 2 else 1) for t in stops])
        self.defs.append(f'<linearGradient id="{gid}" x1="{f(x1)}" y1="{f(y1)}" x2="{f(x2)}" y2="{f(y2)}">{s}</linearGradient>')
        return f"url(#{gid})"

    def radial(self, stops):
        gid = self.id("r")
        s = "".join(f'<stop offset="{f(o)}" stop-color="{c}" stop-opacity="{f(a)}"/>' for o, c, a in stops)
        self.defs.append(f'<radialGradient id="{gid}">{s}</radialGradient>')
        return f"url(#{gid})"

    def blur(self, std):
        fid = self.id("b")
        self.defs.append(f'<filter id="{fid}" x="-50%" y="-50%" width="200%" height="200%">'
                         f'<feGaussianBlur stdDeviation="{f(std)}"/></filter>')
        return f'filter="url(#{fid})"'

    def shadow(self, dx, dy, std, opacity, color="#000000"):
        fid = self.id("s")
        self.defs.append(f'<filter id="{fid}" x="-30%" y="-30%" width="160%" height="160%">'
                         f'<feDropShadow dx="{f(dx)}" dy="{f(dy)}" stdDeviation="{f(std)}" '
                         f'flood-color="{color}" flood-opacity="{f(opacity)}"/></filter>')
        return f'filter="url(#{fid})"'

    def add(self, s):
        self.layers.append(s)

    def rect(self, fill, opacity=1, extra=""):
        self.add(f'<rect width="{self.w}" height="{self.h}" fill="{fill}" opacity="{f(opacity)}" {extra}/>')

    def glow(self, cx, cy, r, color, opacity):
        """A soft round light: radial gradient, no filter (cheap at any size)."""
        g = self.radial([(0, color, opacity), (0.55, color, opacity * 0.35), (1, color, 0)])
        self.add(f'<circle cx="{f(cx)}" cy="{f(cy)}" r="{f(r)}" fill="{g}"/>')

    def grain(self, opacity, freq=0.9, seed=4):
        fid = self.id("n")
        self.defs.append(f'<filter id="{fid}" x="0" y="0" width="100%" height="100%">'
                         f'<feTurbulence type="fractalNoise" baseFrequency="{f(freq)}" numOctaves="2" seed="{seed}"/>'
                         f'<feColorMatrix values="0 0 0 0 0.5  0 0 0 0 0.5  0 0 0 0 0.5  0 0 0 1.2 -0.1"/></filter>')
        self.add(f'<rect width="{self.w}" height="{self.h}" filter="url(#{fid})" opacity="{f(opacity)}"/>')

    def veil(self, opacity, reach=0.24):
        """Darkens the icon column (left), fading out at `reach` of the width."""
        if opacity > 0:
            g = self.linear([(0, "#000000", opacity), (1, "#000000", 0)], 0, 0, 1, 0)
            self.add(f'<rect width="{f(self.w * reach)}" height="{self.h}" fill="{g}"/>')

    def svg(self, crisp=False):
        attr = ' shape-rendering="crispEdges"' if crisp else ""
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}"{attr}><defs>{"".join(self.defs)}</defs>{"".join(self.layers)}</svg>')


def wave(w, h, base, amp, freq, phase, steps=48):
    """Closed path: a sine wave across the width at height `base`, filled down to the bottom."""
    pts = [(w * k / steps, base + amp * math.sin(freq * 2 * math.pi * k / steps + phase)) for k in range(steps + 1)]
    return "M0," + f(h) + " " + " ".join(f"L{f(x)},{f(y)}" for x, y in pts) + f" L{f(w)},{f(h)} Z"


# ── motifs ─────────────────────────────────────────────────────────────────

def m_obsidian(c, pal, accent):
    W, H = c.w, c.h
    c.rect(c.linear([(0, "#24242A"), (1, "#111114")]))
    for k, col in enumerate(["#7B61FF", accent, "#FF5FA8", "#7B61FF"]):   # the style's luminous emblem colors
        c.glow(W * (0.62 + 0.12 * k), H * (0.3 + 0.18 * (k % 3)), H * (0.42 - 0.05 * k), col, 0.4)
    c.rect(c.linear([(0, "#FFFFFF", 0), (0.5, "#FFFFFF", 0.05), (1, "#FFFFFF", 0)], 0, 0, 1, 1))
    c.grain(0.05)


def m_neon(c, pal, accent):
    W, H = c.w, c.h
    c.rect(c.linear([(0, "#0D0C16"), (1, "#05050A")]))
    cols = [accent, "#FF3EA5", "#8E6CFF", accent, "#FF3EA5"]
    glow = c.blur(H * 0.006)
    for k, col in enumerate(cols):
        y0 = H * (0.25 + 0.12 * k)
        d = (f"M{f(W * 0.3)},{f(y0 + H * 0.4)} C{f(W * 0.55)},{f(y0 - H * 0.25)} {f(W * 0.75)},{f(y0 + H * 0.35)} "
             f"{f(W * 1.05)},{f(y0 - H * 0.1)}")
        sw = H * (0.004 + 0.002 * (k % 2))
        c.add(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{f(sw * 3)}" opacity="0.6" {glow}/>')
        c.add(f'<path d="{d}" fill="none" stroke="{mix(col, "#FFFFFF", 0.55)}" stroke-width="{f(sw)}"/>')
    c.glow(W * 0.8, H * 0.45, H * 0.5, "#8E6CFF", 0.18)


def m_retro(c, pal, accent):
    """640 x 360 pixel grid (the canvas is that size; it is enlarged by a whole factor)."""
    W, H = c.w, c.h
    bands = ["#006E6E", "#007878", "#008080", "#088888"]
    for k, col in enumerate(bands):
        c.add(f'<rect y="{f(H * k / len(bands))}" width="{W}" height="{f(H / len(bands) + 1)}" fill="{col}"/>')
    sx, sy, r = int(W * 0.74), int(H * 0.30), int(H * 0.11)
    for y in range(-r, r + 1, 2):
        half = int(math.sqrt(max(0, r * r - y * y)))
        c.add(f'<rect x="{sx - half}" y="{sy + y}" width="{2 * half}" height="2" fill="#FFD54A"/>')
    for layer, (col, base, amp) in enumerate((("#2E7D32", 0.72, 0.06), ("#1B5E20", 0.82, 0.05))):
        for x in range(0, W, 4):
            t = x / W
            drop = 0.16 * max(0.0, 1 - t / 0.45)          # the hills sink towards the icon column
            y = int(H * (base + drop + amp * math.sin(t * 7 + layer * 2) * (0.3 + t)))
            c.add(f'<rect x="{x}" y="{min(y, H - 4)}" width="4" height="{H - min(y, H - 4)}" fill="{col}"/>')
    for cx, cy in ((0.55, 0.18), (0.88, 0.12)):
        for dx, dy, w in ((0, 0, 40), (8, -8, 24), (-8, 4, 20)):
            c.add(f'<rect x="{int(W * cx) + dx}" y="{int(H * cy) + dy}" width="{w}" height="8" fill="#E8F4F4"/>')


def m_aqua(c, pal, accent):
    W, H = c.w, c.h
    c.rect(c.linear([(0, "#2C79D6"), (1, "#0B2D63")]))
    stripe = c.id("p")
    c.defs.append(f'<pattern id="{stripe}" width="4" height="4" patternUnits="userSpaceOnUse">'
                  f'<rect width="4" height="2" fill="#FFFFFF" opacity="0.05"/></pattern>')
    c.rect(f"url(#{stripe})")
    c.add(f'<path d="{wave(W, H, H * 0.62, H * 0.06, 1.2, 0.8)}" fill="{c.linear([(0, "#5FB6FF", 0.55), (1, "#0B2D63", 0)])}"/>')
    for k in range(6):
        x, y, r = W * (0.6 + 0.07 * k), H * (0.3 + 0.1 * math.sin(k * 1.7)), H * (0.05 + 0.025 * (k % 3))
        g = c.linear([(0, "#BFE4FF"), (1, "#2C79D6")])
        c.add(f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r)}" fill="{g}" opacity="0.85"/>')
        c.add(f'<ellipse cx="{f(x - r * 0.25)}" cy="{f(y - r * 0.45)}" rx="{f(r * 0.55)}" ry="{f(r * 0.3)}" '
              f'fill="#FFFFFF" opacity="0.6"/>')
    c.veil(0.25)


def m_glass(c, pal, accent, clear=False):
    W, H = c.w, c.h
    c.rect(c.linear([(0, "#1F2838" if not clear else "#1B3340"), (1, "#0E131B" if not clear else "#0D1A21")]))
    blur = c.blur(H * 0.06)
    for k, col in enumerate([accent, "#8E6CFF", "#FF5FA8", "#22D3EE"]):
        c.add(f'<circle cx="{f(W * (0.6 + 0.12 * k))}" cy="{f(H * (0.35 + 0.2 * (k % 2)))}" r="{f(H * 0.22)}" '
              f'fill="{col}" opacity="{0.55 if not clear else 0.4}" {blur}/>')
    for k in range(3):
        x, y, w, h = W * (0.56 + 0.1 * k), H * (0.22 + 0.12 * k), W * 0.2, H * 0.36
        fill = "#FFFFFF" if not clear else "none"
        c.add(f'<rect x="{f(x)}" y="{f(y)}" width="{f(w)}" height="{f(h)}" rx="{f(H * 0.03)}" fill="{fill}" '
              f'fill-opacity="0.07" stroke="#FFFFFF" stroke-opacity="{0.28 if not clear else 0.45}" stroke-width="{f(H * 0.0015)}"/>')
    c.grain(0.04)


def m_flat(c, pal, accent):
    W, H = c.w, c.h
    c.rect("#22304A")
    shapes = [(0.72, 0.42, 0.30, pal[0]), (0.86, 0.72, 0.18, pal[2]), (0.58, 0.78, 0.12, pal[4]), (0.92, 0.25, 0.10, pal[5])]
    for x, y, r, col in shapes:
        c.add(f'<circle cx="{f(W * x)}" cy="{f(H * y)}" r="{f(H * r)}" fill="{col}"/>')
    c.add(f'<rect x="{f(W * 0.62)}" y="{f(H * 0.6)}" width="{f(W * 0.14)}" height="{f(H * 0.4)}" fill="{pal[3]}"/>')


def m_brutalist(c, pal, accent):
    W, H = c.w, c.h
    c.rect("#3E63DD")
    ink, o = "#141414", H * 0.012
    blocks = [(0.6, 0.2, 0.22, 0.34, "#FFD23F"), (0.74, 0.5, 0.2, 0.3, "#FF6FB5"), (0.58, 0.62, 0.12, 0.22, "#7CF2C3"),
              (0.84, 0.18, 0.1, 0.18, "#FFFFFF")]
    for x, y, w, h, col in blocks:
        c.add(f'<rect x="{f(W * x + o)}" y="{f(H * y + o)}" width="{f(W * w)}" height="{f(H * h)}" fill="{ink}"/>')
        c.add(f'<rect x="{f(W * x)}" y="{f(H * y)}" width="{f(W * w)}" height="{f(H * h)}" fill="{col}" '
              f'stroke="{ink}" stroke-width="{f(H * 0.006)}"/>')


def m_clay(c, pal, accent):
    W, H = c.w, c.h
    c.rect(c.linear([(0, "#6B6690"), (1, "#4A4669")]))
    sh = c.shadow(0, H * 0.02, H * 0.025, 0.3)
    for k, col in enumerate(["#F7B6C8", "#B9E3C6", "#BFD3FF", "#FFE0A3"]):
        x, y, r = W * (0.62 + 0.1 * k), H * (0.4 + 0.18 * math.sin(k * 2.1)), H * (0.12 + 0.03 * (k % 2))
        g = c.radial([(0, mix(col, "#FFFFFF", 0.5), 1), (0.7, col, 1), (1, mix(col, "#000000", 0.25), 1)])
        c.add(f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r)}" fill="{g}" {sh}/>')
    c.veil(0.15)


def m_duotone(c, pal, accent):
    W, H = c.w, c.h
    dark, light = tone(accent, L=0.30, chroma=0.8), tone(accent, L=0.55, chroma=0.9)
    c.rect(dark)
    for k in range(5):
        c.add(f'<path d="{wave(W, H, H * (0.45 + 0.1 * k), H * 0.05, 1.4, k * 0.9)}" fill="{light}" '
              f'opacity="{f(0.18 + 0.1 * k)}"/>')
    c.veil(0.2)


def m_tinted(c, pal, accent):
    W, H = c.w, c.h
    c.rect(c.linear([(0, tone(accent, L=0.36, chroma=0.7)), (1, tone(accent, L=0.24, chroma=0.7))]))
    for k in range(9):
        c.add(f'<circle cx="{f(W * 0.78)}" cy="{f(H * 0.5)}" r="{f(H * (0.08 + 0.07 * k))}" fill="none" '
              f'stroke="{tone(accent, L=0.5, chroma=0.7)}" stroke-width="{f(H * 0.004)}" opacity="{f(0.5 - 0.04 * k)}"/>')


def m_engraved(c, pal, accent):
    W, H = c.w, c.h
    base = tone(accent, L=0.42, chroma=0.5)
    c.rect(base)
    for k in range(7):
        s = H * (0.12 + 0.08 * k)
        x, y = W * 0.76 - s / 2, H * 0.5 - s / 2
        c.add(f'<rect x="{f(x + 2)}" y="{f(y + 2)}" width="{f(s)}" height="{f(s)}" rx="{f(s * 0.12)}" fill="none" '
              f'stroke="#FFFFFF" stroke-opacity="0.14" stroke-width="{f(H * 0.004)}"/>')
        c.add(f'<rect x="{f(x)}" y="{f(y)}" width="{f(s)}" height="{f(s)}" rx="{f(s * 0.12)}" fill="none" '
              f'stroke="#000000" stroke-opacity="0.25" stroke-width="{f(H * 0.004)}"/>')
    c.veil(0.2)


def m_fluent(c, pal, accent):
    W, H = c.w, c.h
    c.rect(c.linear([(0, "#101A3A"), (1, "#070B1C")]))
    for k, (a, b) in enumerate((("#3E7BFA", "#7B61FF"), ("#4CC2FF", "#3E7BFA"), ("#B57CFF", "#3E63DD"))):
        g = c.linear([(0, a, 0.9), (1, b, 0.2)], 0, 0, 1, 1)
        x0 = W * (0.5 + 0.08 * k)
        d = (f"M{f(x0)},{f(H)} C{f(x0 + W * 0.1)},{f(H * 0.55)} {f(x0 + W * 0.25)},{f(H * (0.2 + 0.1 * k))} "
             f"{f(W * 1.02)},{f(H * (0.1 + 0.15 * k))} L{f(W * 1.02)},{f(H)} Z")
        c.add(f'<path d="{d}" fill="{g}" opacity="0.75"/>')
    c.glow(W * 0.85, H * 0.2, H * 0.4, "#FFFFFF", 0.1)


def m_vivid(c, pal, accent):
    W, H = c.w, c.h
    c.rect("#120B2A")
    blur = c.blur(H * 0.08)
    for k, dh in enumerate((-35, 0, 35, 70)):
        c.add(f'<circle cx="{f(W * (0.58 + 0.12 * k))}" cy="{f(H * (0.3 + 0.25 * (k % 2)))}" r="{f(H * 0.3)}" '
              f'fill="{hue(accent, dh, L=0.62, chroma=1.4)}" opacity="0.8" {blur}/>')
    c.veil(0.3)


def m_sticker(c, pal, accent):
    W, H = c.w, c.h
    c.rect("#2D3A64")
    sh = c.shadow(0, H * 0.008, H * 0.01, 0.35)
    for k in range(9):
        x, y = W * (0.55 + 0.42 * c.rnd.random()), H * (0.12 + 0.76 * c.rnd.random())
        r = H * (0.04 + 0.05 * c.rnd.random())
        c.add(f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r)}" fill="{pal[k % len(pal)]}" stroke="#FFFFFF" '
              f'stroke-width="{f(H * 0.008)}" {sh}/>')


def m_outline(c, pal, accent):
    W, H = c.w, c.h
    c.rect("#121722")
    for k in range(18):
        rx, ry = W * (0.04 + 0.03 * k), H * (0.05 + 0.045 * k)
        wob = 1 + 0.06 * math.sin(k)
        c.add(f'<ellipse cx="{f(W * 0.78)}" cy="{f(H * 0.52)}" rx="{f(rx * wob)}" ry="{f(ry)}" fill="none" '
              f'stroke="{accent}" stroke-width="{f(H * 0.0016)}" opacity="{f(0.55 - 0.025 * k)}"/>')


def m_skeuo(c, pal, accent):
    W, H = c.w, c.h
    c.rect(c.linear([(0, "#5B5650"), (1, "#3A3632")]))
    c.grain(0.10, freq=1.6)
    sh = c.shadow(0, H * 0.01, H * 0.014, 0.45)
    for k, col in enumerate(["#F4F1EA", "#E8E2D6", "#FFFFFF"]):
        x, y = W * (0.6 + 0.08 * k), H * (0.22 + 0.1 * k)
        c.add(f'<rect x="{f(x)}" y="{f(y)}" width="{f(W * 0.18)}" height="{f(H * 0.42)}" rx="{f(H * 0.01)}" '
              f'fill="{col}" transform="rotate({-6 + 6 * k} {f(x)} {f(y)})" {sh}/>')
    c.veil(0.15)


def m_papercut(c, pal, accent):
    W, H = c.w, c.h
    c.rect(tone(accent, L=0.30, chroma=0.6))
    sh = c.shadow(0, -H * 0.006, H * 0.008, 0.35)
    c.add(f'<circle cx="{f(W * 0.78)}" cy="{f(H * 0.32)}" r="{f(H * 0.12)}" fill="{tone(accent, L=0.85, chroma=0.4)}"/>')
    for k in range(5):
        col = tone(accent, L=0.36 + 0.09 * k, chroma=0.7)
        c.add(f'<path d="{wave(W, H, H * (0.5 + 0.1 * k), H * (0.07 - 0.008 * k), 1.1 + 0.2 * k, k * 1.3)}" '
              f'fill="{col}" {sh}/>')
    c.veil(0.15)


def m_enamel(c, pal, accent):
    W, H = c.w, c.h
    c.rect(c.linear([(0, tone(accent, L=0.36, chroma=1.1)), (1, tone(accent, L=0.24, chroma=1.1))]))
    gold = c.linear([(0, "#FFF1B8"), (0.5, "#C99A2E"), (1, "#F5D77A")])
    cx, cy = W * 0.76, H * 0.5
    for k in range(6):
        c.add(f'<circle cx="{f(cx)}" cy="{f(cy)}" r="{f(H * (0.1 + 0.07 * k))}" fill="none" stroke="{gold}" '
              f'stroke-width="{f(H * 0.004)}" opacity="0.8"/>')
    for k in range(24):
        a = 2 * math.pi * k / 24
        c.add(f'<line x1="{f(cx + H * 0.1 * math.cos(a))}" y1="{f(cy + H * 0.1 * math.sin(a))}" '
              f'x2="{f(cx + H * 0.45 * math.cos(a))}" y2="{f(cy + H * 0.45 * math.sin(a))}" stroke="{gold}" '
              f'stroke-width="{f(H * 0.002)}" opacity="0.55"/>')
    c.rect(c.linear([(0, "#FFFFFF", 0), (0.45, "#FFFFFF", 0.06), (0.5, "#FFFFFF", 0), (1, "#FFFFFF", 0)], 0, 0, 1, 1))


def m_chrome(c, pal, accent):
    W, H = c.w, c.h
    c.rect(c.linear([(0, "#E9EDF2"), (0.47, "#9AA1AB"), (0.5, "#2E333A"), (0.56, "#5C626B"), (1, "#C9CED6")]))
    for k in range(4):
        x, y, r = W * (0.62 + 0.1 * k), H * (0.3 + 0.2 * (k % 2)), H * (0.08 + 0.03 * k)
        g = c.linear([(0, "#FFFFFF"), (0.45, "#B8BEC7"), (0.5, "#30353C"), (0.6, "#6B717A"), (1, "#F0F2F5")])
        c.add(f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r)}" fill="{g}"/>')
    c.veil(0.45, reach=0.3)


def m_holo(c, pal, accent):
    W, H = c.w, c.h
    c.rect(c.linear([(0, "#C9A8F5"), (0.33, "#9FE3F7"), (0.66, "#F7B3E2"), (1, "#FFE9A8")], 0, 0, 1, 1))
    c.rect(c.linear([(0, "#FFFFFF", 0), (0.5, "#FFFFFF", 0.35), (1, "#FFFFFF", 0)], 1, 0, 0, 1))
    c.glow(W * 0.78, H * 0.45, H * 0.45, "#FFFFFF", 0.25)
    # the foil is pastel: the light falls on the right, the icon column stays in a deep violet shade
    c.rect(c.linear([(0, "#251A47", 0.88), (0.35, "#251A47", 0.55), (0.62, "#251A47", 0)], 0, 0, 1, 0))


def m_halftone(c, pal, accent):
    W, H = c.w, c.h
    c.rect("#1B2140")
    step = H * 0.022
    cx, cy, R = W * 0.74, H * 0.5, H * 0.48
    dots = []
    y = 0.0
    while y < H:
        x = W * 0.4
        while x < W:
            dist = math.hypot(x - cx, y - cy) / R
            if dist < 1:
                dots.append(f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(step * 0.45 * (1 - dist))}"/>')
            x += step
        y += step
    c.add(f'<g fill="{accent}" opacity="0.9">{"".join(dots)}</g>')
    c.add(f'<g fill="#FF3EA5" opacity="0.5" transform="translate({f(step * 0.3)} {f(step * 0.3)})">{"".join(dots[::3])}</g>')


def m_lowpoly(c, pal, accent):
    W, H = c.w, c.h
    cols, rows = 16, 9
    pts = {}
    for a in range(cols + 1):
        for b in range(rows + 1):
            jx = (c.rnd.random() - 0.5) * 0.7 if 0 < a < cols else 0
            jy = (c.rnd.random() - 0.5) * 0.7 if 0 < b < rows else 0
            pts[a, b] = (W * (a + jx) / cols, H * (b + jy) / rows)
    polys = []
    for a in range(cols):
        for b in range(rows):
            p, q, s, t = pts[a, b], pts[a + 1, b], pts[a + 1, b + 1], pts[a, b + 1]
            for tri in ((p, q, s), (p, s, t)):
                cx = sum(v[0] for v in tri) / 3 / W
                cy = sum(v[1] for v in tri) / 3 / H
                L = 0.24 + 0.32 * cx * (1.1 - cy) + 0.03 * c.rnd.random()
                polys.append(f'<polygon points="{" ".join(f"{f(x)},{f(y)}" for x, y in tri)}" '
                             f'fill="{tone(accent, L=L, chroma=0.5)}"/>')
    c.add("".join(polys))


def m_patch(c, pal, accent):
    W, H = c.w, c.h
    base = tone(accent, L=0.30, chroma=0.8)
    c.rect(base)
    s = H * 0.006
    tw = c.id("t")
    c.defs.append(f'<pattern id="{tw}" width="{f(s * 2)}" height="{f(s * 2)}" patternUnits="userSpaceOnUse" '
                  f'patternTransform="rotate(45)"><rect width="{f(s)}" height="{f(s * 2)}" fill="#FFFFFF" opacity="0.06"/></pattern>')
    c.rect(f"url(#{tw})")
    cx, cy, r = W * 0.76, H * 0.5, H * 0.3
    pts = " ".join(f"{f(cx + r * math.cos(math.pi / 3 * k + math.pi / 6))},{f(cy + r * math.sin(math.pi / 3 * k + math.pi / 6))}"
                   for k in range(6))
    sh = c.shadow(0, H * 0.008, H * 0.01, 0.4)
    c.add(f'<polygon points="{pts}" fill="{tone(accent, L=0.55, chroma=0.9)}" stroke="{tone(accent, L=0.22)}" '
          f'stroke-width="{f(H * 0.02)}" stroke-linejoin="round" {sh}/>')
    inner = " ".join(f"{f(cx + r * 0.82 * math.cos(math.pi / 3 * k + math.pi / 6))},{f(cy + r * 0.82 * math.sin(math.pi / 3 * k + math.pi / 6))}"
                     for k in range(6))
    c.add(f'<polygon points="{inner}" fill="none" stroke="{tone(accent, L=0.92, chroma=0.3)}" stroke-width="{f(H * 0.004)}" '
          f'stroke-dasharray="{f(H * 0.012)} {f(H * 0.008)}" stroke-linejoin="round"/>')
    c.add(f'<circle cx="{f(cx)}" cy="{f(cy)}" r="{f(r * 0.32)}" fill="{tone(accent, L=0.92, chroma=0.3)}"/>')


def m_captiva(c, pal, accent):
    """Captiva-like tiles (round squares with a darker lip and a soft shadow) floating on the
    right, the largest one in the accent; a calm slate gradient on the left."""
    W, H = c.w, c.h
    c.rect(c.linear([(0, "#2E3440"), (1, "#1E222A")], 0, 0, 1, 1))
    c.glow(W * 0.78, H * 0.42, H * 0.6, tone(accent, L=0.55), 0.18)
    sh = c.shadow(0, H * 0.012, H * 0.012, 0.45)
    tiles = [(0.74, 0.30, 0.20, accent), (0.60, 0.58, 0.13, pal[0]), (0.88, 0.62, 0.11, pal[3]),
             (0.66, 0.20, 0.08, pal[4]), (0.84, 0.16, 0.07, pal[2]), (0.53, 0.30, 0.06, pal[5])]
    for fx, fy, fs, col in tiles:
        side = H * fs * 2
        x, y = W * fx - side / 2, H * fy - side / 2
        r, lip = side * 0.36, side * 0.085
        face, rim, seam = tone(col, L=0.63), tone(col, L=0.56), tone(col, L=0.45)
        cid = c.id("t")
        c.defs.append(f'<clipPath id="{cid}"><rect x="{f(x)}" y="{f(y)}" width="{f(side)}" height="{f(side)}" rx="{f(r)}"/></clipPath>')
        c.add(f'<g {sh}><rect x="{f(x)}" y="{f(y)}" width="{f(side)}" height="{f(side)}" rx="{f(r)}" fill="{rim}"/>'
              f'<g clip-path="url(#{cid})"><rect x="{f(x)}" y="{f(y - lip + side / 110)}" width="{f(side)}" height="{f(side)}" rx="{f(r)}" fill="{seam}"/>'
              f'<rect x="{f(x)}" y="{f(y - lip)}" width="{f(side)}" height="{f(side)}" rx="{f(r)}" fill="{face}"/></g>'
              f'<rect x="{f(x)}" y="{f(y)}" width="{f(side)}" height="{f(side)}" rx="{f(r)}" fill="none" stroke="#FFFFFF" '
              f'stroke-opacity="0.25" stroke-width="{f(max(1.0, side / 120))}"/></g>')
    c.veil(0.2)


def _squircle(x0, y0, side, p=5.0):
    """Outline of a superellipse tile (|x|^p + |y|^p = 1) in the box (x0, y0, side, side)."""
    a, k, e = side / 2, 64, 2 / p
    pts = []
    for q in range(4 * k):
        t = 2 * math.pi * q / (4 * k)
        cs, sn = math.cos(t), math.sin(t)
        pts.append(f"{f(x0 + a + a * math.copysign(abs(cs) ** e, cs))},{f(y0 + a + a * math.copysign(abs(sn) ** e, sn))}")
    return "M" + " L".join(pts) + " Z"


def m_squircle(c, pal, accent):
    """The Captiva preview's tiles: vivid superellipse slabs (light top band, darker lip, soft
    shadow) set on a loose grid on the right, the largest one in the accent; a charcoal ground."""
    W, H = c.w, c.h
    c.rect(c.linear([(0, "#33363D"), (1, "#202227")], 0, 0, 1, 1))
    c.glow(W * 0.76, H * 0.45, H * 0.65, tone(accent, L=0.55), 0.16)
    sh = c.shadow(0, H * 0.008, H * 0.008, 0.45)
    side, gap = H * 0.15, H * 0.05
    cells = [(col, row) for row in range(4) for col in range(4)]
    big, j = (1, 1), 0
    for col, row in cells:
        if (col, row) in ((2, 1), (1, 2), (2, 2)):
            continue   # covered by the large tile
        x, y = W * 0.50 + col * (side + gap), H * 0.12 + row * (side + gap)
        s = side
        if (col, row) == big:
            s = 2 * side + gap
        if (col, row) == big:
            color = accent
        else:   # every third color: neighbors differ
            color, j = pal[(j * 3) % len(pal)], j + 1
        lt, lb = s * 0.10, s * 0.10
        whole, raised = _squircle(x, y, s), _squircle(x, y - lb, s)
        ca, cb = c.id("q"), c.id("q")
        c.defs.append(f'<clipPath id="{ca}"><path d="{whole}"/></clipPath>'
                      f'<clipPath id="{cb}"><path d="{_squircle(x, y + lt, s)}"/></clipPath>')
        face = c.linear([(0, color), (1, tone(color, dL=-0.025))])
        c.add(f'<g {sh}><path d="{whole}" fill="{tone(color, dL=-0.07)}"/>'
              f'<g clip-path="url(#{ca})"><path d="{raised}" fill="{tone(color, dL=0.035)}"/></g>'
              f'<g clip-path="url(#{cb})"><path d="{raised}" fill="{face}"/></g></g>')
    c.veil(0.2)


MOTIFS = {
    "obsidian": m_obsidian, "tinted": m_tinted, "engraved": m_engraved, "flat": m_flat,
    "glass": m_glass, "outline": m_outline, "neon": m_neon, "fluent": m_fluent, "sticker": m_sticker,
    "vivid": m_vivid, "retro": m_retro, "brutalist": m_brutalist, "duotone": m_duotone,
    "clear": lambda c, p, a: m_glass(c, p, a, clear=True), "aqua": m_aqua, "clay": m_clay, "skeuo": m_skeuo,
    "papercut": m_papercut, "enamel": m_enamel, "chrome": m_chrome, "holo": m_holo,
    "halftone": m_halftone, "lowpoly": m_lowpoly, "patch": m_patch, "captiva": m_captiva, "captivacolor": m_captiva, "captiva3d": m_captiva, "captivamono": m_captiva, "captivaink": m_captiva,
    "squircle": m_squircle,
}


def draw(style: str, w: int, h: int, palette: list, accent: str) -> str:
    """The wallpaper of a style as SVG, w x h pixels (pixel styles: on a 640 x 360 grid scaled)."""
    if style not in MOTIFS:
        raise KeyError(f"no wallpaper motif for {style}; motifs: {', '.join(MOTIFS)}")
    pal = (palette + ["#7B61FF", "#4CC2FF", "#FF5FA8", "#30A46C", "#FFB224", "#F76B15"])[:8]
    if style in PIXEL:
        c = Canvas(640, round(640 * h / w), seed=style)
        MOTIFS[style](c, pal, accent)
        return c.svg(crisp=True).replace(f'width="640" height="{c.h}"', f'width="{w}" height="{h}"', 1)
    c = Canvas(w, h, seed=style)
    MOTIFS[style](c, pal, accent)
    return c.svg()
