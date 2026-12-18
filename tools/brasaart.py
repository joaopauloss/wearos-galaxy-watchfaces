"""Gera a fonte, a arte e o layout da watchface `brasa`, sem dependencias externas.

A fonte (brasa_text.ttf) e os numeros grandes em degrade saem dos mesmos tracos.
Escreve os SVGs em tools/art/brasa; o preview.py os transforma em PNG. O mostrador leva o nome
do relogio, entao sai um por modelo de tools/devices.json, em tools/art/brasa/<modelo>.
O layout sai de tools/brasa.xml, com uma copia de cada parte colorida por tema.

Uso: python tools/brasaart.py
"""
import json
import math
import re
from pathlib import Path

import fontlib
from fontlib import H, area, box

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / "tools/art/brasa"
DEVICES = json.loads((ROOT / "tools/devices.json").read_text("utf-8"))  # modelos de relogio


def mix(stops, f):
    """Cor em f (0 a 1) num degrade de paradas igualmente espacadas."""
    i = min(int(f * (len(stops) - 1)), len(stops) - 2)
    f = f * (len(stops) - 1) - i
    return "#" + "".join(f"{round(a + (b - a) * f):02x}" for a, b in zip(stops[i], stops[i + 1]))


# partes escuras do fundo: centro, fim dos brilhos, canto direito de cima e esquerdo de baixo
GRAPHITE = ("#16181b", "#15181c", ("#131416", "#1d1f22"), ("#1e2023", "#121315"))


def theme(accent, shade, light, mid, deep, edge, glow, panel, band, base=GRAPHITE):
    """Tema derivado de tres cores de destaque e dos tons do fundo."""
    ramp = (light, mid, deep)
    return {"accent": accent, "shade": shade, "bar": (deep, mid, light), "ring": ramp, "seconds": ramp, "digit": [mix(ramp, f) for f in (0, 0.38, 0.72, 1)],
            "edge": edge, "glow": (glow, glow), "panel": (panel, panel[::-1]), "band": band, "base": base}


# accent: textos e icones; shade: sombra da parte que falta nos aneis;
# bar: barra da bateria; ring/seconds: aneis; digit/edge: minutos; glow/panel/band/base: fundo.
ORANGE, EMBER, RED = (247, 160, 94), (243, 104, 66), (236, 48, 58)
THEMES = {
    "ember": {"accent": "F79E5E", "shade": "321114", "bar": (RED, EMBER, ORANGE), "ring": (ORANGE, (245, 138, 80), EMBER, RED, (226, 42, 54)),
              "seconds": (ORANGE, (246, 140, 82), (244, 112, 66), RED, (226, 42, 54)),
              "digit": ("#f7a35e", "#f5834f", "#f04a40", "#ee343b"), "edge": "#ffc08a",
              "glow": (("#1f4968", "#1a384f"), ("#194263", "#16344d")),
              "panel": (("#1f425c", "#14222e"), ("#14202c", "#183c5a")), "band": ("#66352b", "#4a2822", "#552c25"), "base": GRAPHITE},
    "ice": theme("84DCF8", "0E2036", (132, 224, 250), (66, 164, 242), (44, 100, 230), "#c4f1ff",
                 ("#1a4a7a", "#17375a"), ("#1a4268", "#122131"), ("#2c3a49", "#1f2933", "#26323e")),
    "forest": theme("BCE660", "122A18", (194, 234, 92), (110, 206, 86), (32, 160, 94), "#e4ffa8",
                    ("#1d5a3c", "#194331"), ("#1d4d36", "#13271d"), ("#303d33", "#222b25", "#29342c")),
    "violet": theme("F594D4", "28143A", (252, 146, 212), (204, 94, 224), (130, 70, 228), "#ffcdec",
                    ("#482a70", "#352252"), ("#3f2764", "#211732"), ("#3d3148", "#2b2334", "#34293e")),
    "mono": theme("EDEFF1", "1C1E20", (250, 251, 252), (212, 215, 218), (150, 154, 158), "#ffffff",
                  ("#2d3135", "#232629"), ("#292c30", "#16181a"), ("#2d2f32", "#1f2123", "#26282a")),
    "aurora": theme("B9F75A", "16262A", (180, 250, 70), (138, 228, 136), (90, 199, 214), "#dcff9c",
                    ("#14425f", "#12334a"), ("#15405c", "#091c2a"), ("#2a5d6a", "#1a3c47", "#16363f"),
                    ("#08141c", "#08141c", ("#06111a", "#0b1c27"), ("#0b1b26", "#06111a"))),
}


# --- Letras: tracos com cantos arredondados ---------------------------------

def stroke(points, t, r, closed=False):
    """Contorno de uma linha de espessura t; cada quina vira um arco de raio r."""
    n, left, right = len(points), [], []
    for i, p in enumerate(points):
        if not closed and i in (0, n - 1):
            a, b = (points[0], points[1]) if i == 0 else (points[-2], points[-1])
            d = math.dist(a, b)
            nx, ny = -(b[1] - a[1]) / d, (b[0] - a[0]) / d
            left.append((p[0] + nx * t / 2, p[1] + ny * t / 2))
            right.append((p[0] - nx * t / 2, p[1] - ny * t / 2))
            continue
        a, b = points[i - 1], points[(i + 1) % n]
        da, db = math.dist(a, p), math.dist(p, b)
        u, v = ((p[0] - a[0]) / da, (p[1] - a[1]) / da), ((b[0] - p[0]) / db, (b[1] - p[1]) / db)
        turn = math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1])
        side, cut = math.copysign(1, turn), r * math.tan(abs(turn) / 2)
        start = (p[0] - u[0] * cut, p[1] - u[1] * cut)
        cx, cy = start[0] - u[1] * r * side, start[1] + u[0] * r * side
        base = math.atan2(start[1] - cy, start[0] - cx)
        steps = max(2, round(abs(turn) / math.radians(12)))
        for k in range(steps + 1):
            ang = base + turn * k / steps
            inner, outer = max(r - t / 2, 0), r + t / 2
            pi, po = [(cx + q * math.cos(ang), cy + q * math.sin(ang)) for q in (inner, outer)]
            left.append(pi if side > 0 else po)
            right.append(po if side > 0 else pi)
    if closed:  # dois aneis ligados por uma emenda de largura zero
        return left + left[:1] + right[:1] + right[:0:-1] + right[:1]
    return left + right[::-1]


def trim(p):
    """Corta o poligono na base e no topo da letra, para diagonais terminarem retas."""
    for edge, sign in ((0, 1), (H, -1)):
        out = []
        for a, b in zip(p[-1:] + p[:-1], p):
            ina, inb = (a[1] - edge) * sign >= 0, (b[1] - edge) * sign >= 0
            if ina != inb:
                out.append((a[0] + (b[0] - a[0]) * (edge - a[1]) / (b[1] - a[1]), edge))
            if inb:
                out.append(b)
        p = out
    return p


def glyphs(w, t, bearing):
    """caractere -> (avanco, poligonos)."""
    r, m = t * 0.72, H / 2
    L, R, T, B, c = t / 2, w - t / 2, H - t / 2, t / 2, w / 2
    S = lambda *p, closed=False: stroke(list(p), t, r, closed)
    # diagonal cortada na horizontal, com a largura corrigida pela inclinacao
    def D(x0, y0, x1, y1, k=1.0):
        h = t / 2 * k * math.hypot(x1 - x0, y1 - y0) / abs(y1 - y0)
        return [(x0 - h, y0), (x0 + h, y0), (x1 + h, y1), (x1 - h, y1)]
    bar = lambda x0, x1, y=m: box(x0, y - t / 2, x1 - x0, t)
    loop = S((L, B), (R, B), (R, T), (L, T), closed=True)
    lower = S((L, B), (R, B), (R, m + t * 0.35), (L, m + t * 0.35), closed=True)
    upper = S((L, m - t * 0.35), (R, m - t * 0.35), (R, T), (L, T), closed=True)
    q = w * 0.42  # meio do 1, um pouco a esquerda
    g = {
        "0": [loop],
        "1": [S((w * 0.08, T), (q + t * 0.3, T), (q + t * 0.3, 0)), bar(0, w * 0.92, B)],
        "2": [S((L, H * 0.76), (L, T), (R, T), (R, H * 0.5), (L, H * 0.27), (L, B), (w, B))],
        "3": [S((0, T), (R, T), (R, B), (0, B)), bar(w * 0.22, w - t * 0.5)],
        "4": [trim(S((w * 0.5 + (w * 0.5 - L) * 0.2, H * 1.146), (L, H * 0.27), (w, H * 0.27))), box(w * 0.66, 0, t, H * 0.62)],
        "5": [S((w * 0.95, T), (L, T), (L, m + t * 0.35), (R, m + t * 0.35), (R, B), (0, B))],
        "6": [lower, S((w * 0.92, T), (L, T), (L, m - t))],
        "7": [trim(S((0, T), (R, T), (R, H * 0.68), (w * 0.36 - (R - w * 0.36) * 0.2, -H * 0.136)))],
        "8": [loop, bar(t * 0.5, w - t * 0.5)],
        "9": [upper, S((R, m + t), (R, B), (w * 0.08, B))],
        "A": [S((L, 0), (L + w * 0.1, T), (R - w * 0.1, T), (R, 0)), bar(t, w - t, H * 0.3)],
        "B": [loop, bar(t * 0.5, w - t * 0.5), box(0, 0, t, H)],
        "C": [S((w, T), (L, T), (L, B), (w, B))],
        "D": [loop, box(0, 0, t, H)],
        "E": [S((w * 0.95, T), (L, T), (L, B), (w * 0.95, B)), bar(t * 0.5, w * 0.86)],
        "F": [S((w * 0.95, T), (L, T), (L, 0)), bar(t * 0.5, w * 0.84)],
        "G": [S((w * 0.96, T), (L, T), (L, B), (R, B), (R, m), (w * 0.5, m))],
        "H": [box(0, 0, t, H), box(w - t, 0, t, H), bar(t * 0.5, w - t * 0.5)],
        "J": [S((R, H), (R, B), (L, B), (L, H * 0.3))],
        "K": [box(0, 0, t, H), D(t * 0.9, m * 0.9, w - t * 0.55, H), D(w * 0.38, m * 1.05, w - t * 0.5, 0)],
        "L": [S((L, H), (L, B), (w * 0.94, B))],
        "M": [box(0, 0, t, H), box(w - t, 0, t, H), D(t * 0.55, H, c, H * 0.38, 0.9), D(w - t * 0.55, H, c, H * 0.38, 0.9)],
        "N": [box(0, 0, t, H), box(w - t, 0, t, H), D(t * 0.6, H, w - t * 0.6, 0)],
        "O": [loop],
        "P": [upper, box(0, 0, t, H)],
        "Q": [loop, D(w * 0.55, H * 0.26, w - t * 0.1, -H * 0.04)],
        "R": [upper, box(0, 0, t, H), D(c, m - t * 0.4, w - t * 0.55, 0)],
        "S": [S((w * 0.96, T), (L, T), (L, m), (R, m), (R, B), (w * 0.04, B))],
        "T": [bar(0, w, T), box(c - t / 2, 0, t, H)],
        "U": [S((L, H), (L, B), (R, B), (R, H))],
        "V": [D(L, H, c, 0), D(R, H, c, 0)],
        "W": [D(L, H, w * 0.27, 0, 0.9), D(c, H * 0.8, w * 0.27, 0, 0.8), D(c, H * 0.8, w * 0.73, 0, 0.8), D(R, H, w * 0.73, 0, 0.9)],
        "X": [D(L * 1.1, H, R, 0), D(R, H, L * 1.1, 0)],
        "Y": [D(L, H, c, m * 0.9), D(R, H, c, m * 0.9), box(c - t / 2, 0, t, m)],
        "Z": [bar(0, w, T), bar(0, w, B), D(R - t * 0.15, H - t, L + t * 0.15, t)],
        "-": [bar(w * 0.14, w * 0.86)],
        "+": [bar(w * 0.08, w * 0.92), box(c - t / 2, m - w * 0.42, t, w * 0.84)],
        "/": [D(w * 0.1, 0, w * 0.9, H)],
        "h": [box(0, 0, t, H), S((L, H * 0.62), (R * 0.9, H * 0.62), (R * 0.9, 0))],
        "m": [S((L, 0), (L, H * 0.62), (w * 1.35, H * 0.62), (w * 1.35, 0)), box(w * 0.67, 0, t, H * 0.6)],
        "k": [box(0, 0, t, H), D(t * 0.9, H * 0.26, w * 0.78, H * 0.68), D(w * 0.34, H * 0.38, w * 0.82, 0)],
        "a": [S((L, H * 0.62), (R * 0.9, H * 0.62), (R * 0.9, B), (L, B), (L, H * 0.34), (R * 0.9, H * 0.34))],
    }
    full = w + 2 * bearing
    shift = lambda polys, dx: [[(x + dx, y) for x, y in p] for p in polys]
    out = {ch: (full, shift(polys, bearing)) for ch, polys in g.items()}
    out["m"] = (w * 1.35 + t / 2 + 2 * bearing, out["m"][1])
    dot = t * 1.15
    narrow = dot + 2 * bearing
    out["I"] = (t + 2 * bearing, [box(bearing, 0, t, H)])
    out["."] = (narrow, [box(bearing, 0, dot, dot)])
    out[","] = (narrow, [box(bearing, 0, dot, dot), D(bearing + dot * 0.62, t * 0.3, bearing + dot * 0.2, -t * 0.9, 0.7)])
    out[":"] = (narrow, [box(bearing, H * 0.2, dot, dot), box(bearing, H * 0.8 - dot, dot, dot)])
    out[" "] = (w * 0.45, [])
    s = w * 0.5
    ring = lambda x, y: stroke([(x, y), (x + s - t * 0.8, y), (x + s - t * 0.8, y + s - t * 0.8), (x, y + s - t * 0.8)], t * 0.8, t * 0.5, True)
    out["°"] = (s + 2 * bearing, [ring(bearing + t * 0.4, H - s + t * 0.4)])
    out["%"] = (w * 1.2 + 2 * bearing, [ring(bearing + t * 0.4, H - s + t * 0.4), ring(bearing + w * 1.2 - s + t * 0.4, t * 0.4),
                                        D(bearing + w * 0.2, 0, bearing + w, H, 0.8)])
    for dash in "–—−":
        out[dash] = out["-"]
    for sp in "   ":
        out[sp] = out[" "]
    return fontlib.with_fallback(out)


# familia -> largura, traco, respiro lateral
FONTS = {"brasa_text": (470, 98, 62)}
BIG = (464, 97, 0)  # numeros grandes da hora


# --- SVG --------------------------------------------------------------------

def path(polys, scale=1.0, dx=0.0, dy=0.0):
    """Poligonos da fonte (y para cima) -> dados de um <path>."""
    out = ""
    for p in polys:
        p = p if area(p) < 0 else p[::-1]
        out += "M" + "L".join(f"{x * scale + dx:.2f} {dy - y * scale:.2f}" for x, y in p) + "Z"
    return out


def word(text, cap, chars):
    """Texto centrado na origem, com altura de maiuscula `cap` em pixels."""
    k = cap / H
    # L seguido de T abre um buraco: aproxima o par
    steps = [chars[c][0] * k * (0.78 if text[i:i + 2] == "LT" else 1) for i, c in enumerate(text)]
    x, out = -sum(steps) / 2, ""
    for c, step in zip(text, steps):
        out += path(chars[c][1], k, x, cap / 2)
        x += step
    return out


def fit(text, cap, chars, width):
    """Altura de maiuscula para o texto caber em `width` pixels, no maximo `cap`."""
    return min(cap, width * H / max(sum(chars[c][0] for c in text), 1))


def polar(cx, cy, r, deg):
    a = math.radians(deg)
    return cx + r * math.sin(a), cy - r * math.cos(a)


def sector(cx, cy, r0, r1, a0, a1, fill):
    """Fatia de anel entre os raios r0 e r1."""
    p = [polar(cx, cy, r, a) for r, a in ((r1, a0), (r1, a1), (r0, a1), (r0, a0))]
    q = [f"{x:.2f} {y:.2f}" for x, y in p]
    return f'<path fill="{fill}" d="M{q[0]}A{r1} {r1} 0 0 1 {q[1]}L{q[2]}A{r0} {r0} 0 0 0 {q[3]}Z"/>'


def svg(w, h, body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{body}</svg>\n'


def big_digit(ch, t=None):
    """Numero grande em degrade, 78x104: prata (hora) ou na cor do tema t (minutos)."""
    stops = (zip((0, 0.38, 0.72, 1), t["digit"]) if t else
             ((0, "#c4c6c8"), (0.42, "#a3a5a7"), (0.66, "#77797b"), (0.86, "#808284"), (1, "#a0a2a4")))
    edge = (t["edge"], 0.4) if t else ("#eceeef", 0.55)
    gid = f'b{"m" if t else "h"}{ch}'
    d = path(glyphs(*BIG)[ch][1], 101 / H, 5.5, 102.5)
    grad = "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in stops)
    return svg(78, 104, f'<defs><linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="0" y1="1" x2="0" y2="103">{grad}</linearGradient>'
               f'<clipPath id="{gid}c"><path d="{d}"/></clipPath></defs><path d="{d}" fill="url(#{gid})"/>'
               f'<rect y="1" width="78" height="1.6" fill="{edge[0]}" opacity="{edge[1]}" clip-path="url(#{gid}c)"/>')


def bezel(chars, brand):
    """Escala da borda, com o nome `brand` embaixo; sem nome, a escala fecha o circulo."""
    out = ""
    for i in range(300):
        deg = i * 1.2
        near = abs((deg + 15) % 30 - 15)
        if near < 4.2 or (brand and abs(deg - 180) < 16):  # espaco das marcas e do nome
            continue
        long = i % 5 == 0
        (x0, y0), (x1, y1) = polar(240, 240, 236, deg), polar(240, 240, 227 if long else 231, deg)
        out += f'<path d="M{x0:.2f} {y0:.2f}L{x1:.2f} {y1:.2f}" stroke="{"#66696d" if long else "#4c4f52"}" stroke-width="{1.5 if long else 1.2}"/>'
    for k in range(12):
        if k != 6 or not brand:
            out += f'<rect x="230" y="5" width="20" height="5" rx="0.8" fill="#5f6266" transform="rotate({k * 30} 240 240)"/>'
    for label, deg in (("60", 0), ("10", 60), ("20", 120), ("40", 240), ("50", 300)):
        x, y = polar(240, 240, 220.5, deg)
        turn = deg if math.cos(math.radians(deg)) > 0 else deg - 180
        out += f'<path transform="translate({x:.2f} {y:.2f}) rotate({turn})" fill="#66696d" d="{word(label, 11, chars)}"/>'
    pitch = min(3.5, 21 / max(len(brand), 1))
    for i, ch in enumerate(brand):  # acompanha a curva, de cabeca para cima
        deg = 180 - (i - (len(brand) - 1) / 2) * pitch
        x, y = polar(240, 240, 228, deg)
        out += f'<path transform="translate({x:.2f} {y:.2f}) rotate({deg - 180:.2f})" fill="#66696d" d="{word(ch, 11, chars)}"/>'
    return out


def ring(cx, cy, stops):
    """Anel de progresso aceso por inteiro; a watchface escurece o que falta."""
    out = f'<circle cx="{cx}" cy="{cy}" r="51" fill="#000" opacity="0.28" filter="url(#dlsoft)"/><circle cx="{cx}" cy="{cy}" r="48.5" fill="#141416"/>'
    for i in range(90):
        out += sector(cx, cy, 42, 48, i * 4, i * 4 + (4.6 if i < 89 else 4), mix(stops, i / 89))
    return out + f'<circle cx="{cx}" cy="{cy}" r="42" fill="url(#dldisc)"/>'


def dial(t, device):
    (glow1, glow2), (top, bottom), band = t["glow"], t["panel"], t["band"]
    center_fill, fade, dark1, dark2 = t["base"]
    bold = glyphs(600, 150, 48)
    center = "M108 88L148 134V346L84 414V480H396V414L332 346V134L372 88V0H108Z"
    edges = "M108 88L148 134V346L84 414M396 414L332 346V134L372 88"
    grad = lambda i, kind, at, *stops: (f'<{kind}Gradient id="dl{i}" gradientUnits="userSpaceOnUse" {at}>' + "".join(
        f'<stop offset="{o}" stop-color="{c}" stop-opacity="{a}"/>' for o, c, a in stops) + f"</{kind}Gradient>")
    defs = (
        grad("tl", "radial", 'cx="150" cy="84" r="165"', (0, glow1[0], 1), (0.5, glow1[1], 0.8), (1, fade, 0))
        + grad("br", "radial", 'cx="352" cy="436" r="185"', (0, glow2[0], 1), (0.5, glow2[1], 0.8), (1, fade, 0))
        + grad("ptl", "linear", 'x1="70" y1="100" x2="120" y2="186"', (0, top[0], 1), (1, top[1], 1))
        + grad("ptr", "linear", 'x1="400" y1="90" x2="370" y2="186"', (0, dark1[0], 1), (1, dark1[1], 1))
        + grad("pbl", "linear", 'x1="120" y1="298" x2="90" y2="400"', (0, dark2[0], 1), (1, dark2[1], 1))
        + grad("pbr", "linear", 'x1="350" y1="298" x2="400" y2="400"', (0, bottom[0], 1), (1, bottom[1], 1))
        + grad("band", "linear", 'x1="0" y1="184" x2="0" y2="296"', (0, band[0], 1), (0.5, band[1], 1), (1, band[2], 1))
        + grad("bandl", "linear", 'x1="34" y1="0" x2="148" y2="0"', (0, "#000", 0.1), (0.6, "#000", 0), (1, "#000", 0.5))
        + grad("bandr", "linear", 'x1="446" y1="0" x2="332" y2="0"', (0, "#000", 0.1), (0.6, "#000", 0), (1, "#000", 0.5))
        + grad("rim", "radial", 'cx="240" cy="240" r="210"', (0.86, "#000", 0), (0.965, "#000", 0.6), (0.985, "#000", 1), (1, "#000", 1))
        + '<radialGradient id="dldisc"><stop offset="0.6" stop-color="#19191b"/><stop offset="1" stop-color="#0f0f10"/></radialGradient>'
        + '<filter id="dlsoft" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="4"/></filter>'
        + '<clipPath id="dldial"><circle cx="240" cy="240" r="210"/></clipPath>')
    panels = (
        f'<rect width="480" height="480" fill="{center_fill}"/>'
        '<rect width="240" height="183" fill="url(#dlptl)"/><rect x="240" width="240" height="183" fill="url(#dlptr)"/>'
        '<rect y="297" width="240" height="183" fill="url(#dlpbl)"/><rect x="240" y="297" width="240" height="183" fill="url(#dlpbr)"/>'
        '<rect y="182" width="480" height="116" fill="#060607"/>'
        '<rect y="184" width="240" height="112" fill="url(#dlband)"/><rect x="240" y="184" width="240" height="112" fill="url(#dlband)"/>'
        '<rect y="184" width="148" height="112" fill="url(#dlbandl)"/><rect x="332" y="184" width="148" height="112" fill="url(#dlbandr)"/>'
        f'<path d="{edges}" fill="none" stroke="#000" stroke-width="12" opacity="0.6" filter="url(#dlsoft)"/>'
        f'<path d="{center}" fill="{center_fill}"/><path d="{center}" fill="url(#dltl)"/><path d="{center}" fill="url(#dlbr)"/>'
        f'<path d="{edges}" fill="none" stroke="#050506" stroke-width="1.6" opacity="0.8"/>'
        '<circle cx="240" cy="240" r="210" fill="url(#dlrim)"/>')
    battery = "".join(sector(240, 240, 191, 207, -41.85 + i * 3.1 + 0.4, -41.85 + i * 3.1 + 2.7, mix(t["bar"], i / 26))
                      for i in range(27))
    label = device["label"]
    name = f'<path transform="translate(240 106)" fill="#bcc3ca" d="{word(label, fit(label, 16, bold, 130), bold)}"/>'
    return svg(480, 480, f'<defs>{defs}</defs><rect width="480" height="480" fill="#000"/><g clip-path="url(#dldial)">{panels}</g>'
               f'{battery}{ring(92, 240, t["ring"])}{ring(388, 240, t["ring"])}{bezel(glyphs(540, 135, 40), device["brand"])}{name}')


def seconds(t):
    ticks = "".join(f'<path d="M52 8.5V17" stroke="{mix(t["seconds"], i / 59)}" stroke-width="2.3" transform="rotate({i * 6 + 3} 52 52)"/>' for i in range(60))
    return svg(104, 104, '<defs><radialGradient id="sdisc"><stop offset="0.7" stop-color="#1a1a1c"/><stop offset="1" stop-color="#0d0d0e"/></radialGradient></defs>'
               f'<circle cx="52" cy="52" r="48" fill="#0c0c0d"/><circle cx="52" cy="52" r="34" fill="url(#sdisc)"/>{ticks}')


def swatch(t):
    """Icone do tema na tela Personalizar do relogio."""
    grad = "".join(f'<stop offset="{i / 3:.2f}" stop-color="{c}"/>' for i, c in enumerate(t["digit"]))
    return svg(48, 48, f'<defs><linearGradient id="sw" x1="0" y1="0" x2="0" y2="1">{grad}</linearGradient></defs><circle cx="24" cy="24" r="23" fill="url(#sw)"/>')


def layout(source, face="brasa"):
    """Expande <Themed> e <EachTheme> do modelo tools/<face>.xml."""
    def fill(text, name):
        t = THEMES[name]
        for key, val in {"theme": name, "accent": "#FF" + t["accent"], "dim": "#55" + t["accent"], "shade": "#D0" + t["shade"]}.items():
            text = text.replace("{" + key + "}", val)
        return text

    def themed(m):
        pad, body = m[1], re.sub(r"^  (?=.)", "      ", m[2], flags=re.M)
        first, *others = THEMES
        tests = "".join(f'{pad}    <Expression name="{n}"><![CDATA[[CONFIGURATION.theme] == "{n}"]]></Expression>\n' for n in others)
        cases = "".join(f'{pad}  <Compare expression="{n}">\n{fill(body, n)}{pad}  </Compare>\n' for n in others)
        return (f"{pad}<Condition>\n{pad}  <Expressions>\n{tests}{pad}  </Expressions>\n{cases}"
                f"{pad}  <Default>\n{fill(body, first)}{pad}  </Default>\n{pad}</Condition>\n")

    head, sep, rest = source.partition("<WatchFace ")
    rest = re.sub(r"^( *)<Themed>\n(.*?)^\1</Themed>\n", themed, rest, flags=re.M | re.S)
    rest = re.sub(r"^ *<EachTheme>\n(.*?)^ *</EachTheme>\n", lambda m: "".join(fill(m[1], n) for n in THEMES), rest, flags=re.M | re.S)
    if left := re.search(r"\{[a-z]+\}|<(Themed|EachTheme)>", rest):
        raise ValueError(f"marca de tema fora de <Themed>: {left[0]}")
    return '<?xml version="1.0" encoding="utf-8"?>\n' + f'<!-- Gerado por tools/{face}art.py a partir de tools/{face}.xml. Edite o modelo, nao este arquivo. -->\n' + sep + rest


def tag(body, name):
    """Poe o nome do tema nos ids: na folha de previas, todos dividem a mesma pagina."""
    return body.replace('id="', f'id="{name}-').replace("url(#", f"url(#{name}-")


def write_art(folder, common, per_device):
    """Grava os SVGs comuns em `folder` e os de cada modelo de relogio em `folder`/<modelo>."""
    sets = {folder: common} | {folder / key: per_device(device) for key, device in DEVICES.items()}
    for old in folder.rglob("*.svg"):  # nada antigo deve sobrar
        old.unlink()
    for path_, art in sets.items():
        path_.mkdir(parents=True, exist_ok=True)
        for name, body in art.items():
            (path_ / f"{name}.svg").write_text(body, "utf-8", newline="\n")
    return sum(map(len, sets.values()))


if __name__ == "__main__":
    out = ROOT / "brasa/src/main/res/font"
    out.mkdir(parents=True, exist_ok=True)
    for family, spec in FONTS.items():
        (out / f"{family}.ttf").write_bytes(fontlib.build(family.replace("_", " ").upper(), glyphs(*spec)))
    art = {f"brasa_h{d}": big_digit(d) for d in "0123456789"}
    for name, t in THEMES.items():
        own = {"seconds": seconds(t)} | {f"m{d}": big_digit(d, t) for d in "0123456789"}
        art |= {f"brasa_{k}_{name}": tag(v, name) for k, v in own.items()}
        art[f"theme_{name}"] = swatch(t).replace("sw", f"{name}-sw")
    count = write_art(ART, art, lambda device: {f"brasa_dial_{name}": tag(dial(t, device), name) for name, t in THEMES.items()})
    (ROOT / "brasa/src/main/res/raw/watchface.xml").write_text(layout((ROOT / "tools/brasa.xml").read_text("utf-8")), "utf-8", newline="\n")
    print(f"layout, {len(FONTS)} fonte e {count} SVGs gerados")
