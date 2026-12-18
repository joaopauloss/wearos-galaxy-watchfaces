"""Gera a fonte, a arte e o layout da watchface `faisca`, sem dependencias externas.

Usa a fonte, os icones e os temas da `brasa` (THEMES no brasaart.py), em outro desenho:
hora larga na horizontal, faixas de medidas em cima e embaixo, segundos num anel.
Escreve os SVGs em tools/art/faisca; o preview.py os transforma em PNG.
O layout sai de tools/faisca.xml, com uma copia de cada parte colorida por tema.

Uso: python tools/faiscaart.py
"""
import math
import re

import brasaart
import fontlib
from brasaart import FONTS, THEMES, fit, glyphs, mix, path, stroke, svg, tag, word
from fontlib import H

ROOT = brasaart.ROOT
ART = ROOT / "tools/art/faisca"

# --- Trilhas dos medidores ----------------------------------------------------
# Cada trilha sai da placa do meio, corre reta junto a borda da faixa, faz uma curva
# e desce (ou sobe) pela borda do circulo. Acende a partir da placa.
RC, RF, HALF = 205.5, 22, 4.5   # raio da borda, raio da curva, meia espessura
START_X = 186                   # ponta junto da placa (lado esquerdo)
# faixa -> (linha da reta, fim da trilha, borda da faixa do lado da hora, +1 em cima / -1 embaixo)
BANDS = {"top": (80, 163, 168, 1), "bottom": (384.5, 308, 303, -1)}
# medidor -> (faixa, lado), em que lado e +1 para a direita
GAUGES = {"temp": ("top", -1), "heart": ("top", 1), "rain": ("bottom", -1), "sleep": ("bottom", 1)}
PITCH, TICK, SHEAR = 5, 1.25, 2.6


def wff_angle(px, py, cx, cy):
    """Angulo do WFF: 0 = 12 horas, sentido horario."""
    return math.degrees(math.atan2(px - cx, -(py - cy)))


class Track:
    """Linha central da trilha do lado esquerdo; o direito e o espelho."""

    def __init__(self, band):
        self.yc, end_y, self.edge_y, self.sign = BANDS[band]
        s = self.sign
        self.fy = self.yc + s * RF  # centro da curva fica do lado de dentro da faixa
        self.fx = 240 - math.sqrt((RC - RF) ** 2 - (self.fy - 240) ** 2)
        k = RC / (RC - RF)
        jx, jy = 240 + (self.fx - 240) * k, 240 + (self.fy - 240) * k
        self.aT = 0 if s > 0 else 180
        self.aJ = wff_angle(jx, jy, self.fx, self.fy) % 360
        if s > 0:
            self.aJ -= 360  # em cima os angulos ficam negativos, a esquerda das 12 horas
        self.aE = self.angle_at(end_y)
        self.Ls = START_X - self.fx
        self.Lf = RF * math.radians(abs(self.aJ - self.aT))
        self.La = RC * math.radians(abs(self.aE - self.aJ))
        self.L = self.Ls + self.Lf + self.La

    def angle_at(self, y):
        a = wff_angle(240 - math.sqrt(RC ** 2 - (y - 240) ** 2), y, 240, 240) % 360
        return a - 360 if self.sign > 0 else a

    def at(self, s):
        """Ponto, tangente (no sentido em que acende) e normal para fora, em s."""
        if s <= self.Ls:
            return (START_X - s, self.yc), (-1, 0), (0, -self.sign)
        if s <= self.Ls + self.Lf:
            cx, cy, r, a0, a1, d = self.fx, self.fy, RF, self.aT, self.aJ, s - self.Ls
        else:
            cx, cy, r, a0, a1, d = 240, 240, RC, self.aJ, self.aE, s - self.Ls - self.Lf
        turn = math.copysign(1, a1 - a0)
        a = math.radians(a0 + turn * math.degrees(d / r))
        n = (math.sin(a), -math.cos(a))
        return (cx + r * n[0], cy + r * n[1]), (turn * math.cos(a), turn * math.sin(a)), n

    def outline(self):
        """Borda externa, da placa ate a borda da faixa do lado da hora."""
        end = self.Ls + self.Lf + RC * math.radians(abs(self.angle_at(self.edge_y) - self.aJ))
        out = []
        for i in range(int(end) + 1):
            (x, y), _, n = self.at(min(i, end))
            out.append((x + n[0] * HALF, y + n[1] * HALF))
        out[-1] = (out[-1][0], self.edge_y)
        return out


def mirror(points):
    return [(480 - x, y) for x, y in points]


def poly(points):
    return "M" + "L".join(f"{x:.2f} {y:.2f}" for x, y in points) + "Z"


def ticks(track, side, stops):
    """Tracos inclinados da trilha, acesos por inteiro."""
    count = int(track.L / PITCH)
    out = ""
    for i in range(count):
        s = (i + 0.5) * track.L / count
        (x, y), u, n = track.at(s)
        sh = SHEAR * side * -1  # inclinacao igual nos dois lados
        pts = [(x - n[0] * HALF - u[0] * TICK, y - n[1] * HALF - u[1] * TICK),
               (x - n[0] * HALF + u[0] * TICK, y - n[1] * HALF + u[1] * TICK),
               (x + n[0] * HALF + u[0] * (TICK + sh), y + n[1] * HALF + u[1] * (TICK + sh)),
               (x + n[0] * HALF - u[0] * (TICK - sh), y + n[1] * HALF - u[1] * (TICK - sh))]
        if side > 0:
            pts = mirror(pts)
        f = 0.72 - 0.22 * math.sin(math.pi * s / track.L)  # pontas mais vermelhas, meio mais laranja
        out += f'<path d="{poly(pts)}" fill="{mix(stops, f)}"/>'
    return out


def cover(name, num, den, indent):
    """Arcos e retangulo escuros que cobrem a parte apagada de um medidor."""
    band, side = GAUGES[name]
    t = Track(band)
    lit = f"clamp(({num}) * {t.L:.2f} / ({den}), 0, {t.L:.2f})"
    q_s = f"clamp({lit}, 0, {t.Ls:.2f})"
    rect_w = t.Ls + 1
    y0 = t.yc - HALF - 1.5
    if side < 0:
        rect = (f'<Rectangle x="{t.fx - 1:.2f}" y="{y0:.2f}" width="{rect_w:.2f}" height="{2 * HALF + 3}"><Fill color="{{shade}}"/>'
                f'<Transform target="width" value="{rect_w:.2f} - {q_s}"/></Rectangle>')
    else:
        rect = (f'<Rectangle x="{480 - START_X:.2f}" y="{y0:.2f}" width="{rect_w:.2f}" height="{2 * HALF + 3}"><Fill color="{{shade}}"/>'
                f'<Transform target="x" value="{480 - START_X} + {q_s}"/>'
                f'<Transform target="width" value="{rect_w:.2f} - {q_s}"/></Rectangle>')

    def arc(cx, r, a0, a1, q):
        if side > 0:
            cx, a0, a1 = 480 - cx, -a0, -a1
        moving = f"({a0:.2f} + ({a1 - a0:.2f}) * {q})"
        start, end = (f"{a1:.2f}", moving) if a1 < a0 else (moving, f"{a1:.2f}")
        lo, hi = min(a0, a1), max(a0, a1)
        target = "endAngle" if a1 < a0 else "startAngle"
        value = end if a1 < a0 else start
        return (f'<Arc centerX="{cx:.2f}" centerY="{240 if r == RC else t.fy:.2f}" width="{2 * r}" height="{2 * r}" startAngle="{lo:.2f}" endAngle="{hi:.2f}">'
                f'<Stroke color="{{shade}}" thickness="{2 * HALF + 3}"/><Transform target="{target}" value="{value}"/></Arc>')

    q_f = f"clamp({lit} - {t.Ls:.2f}, 0, {t.Lf:.2f}) / {t.Lf:.2f}"
    q_a = f"clamp({lit} - {t.Ls + t.Lf:.2f}, 0, {t.La:.2f}) / {t.La:.2f}"
    parts = [rect, arc(t.fx, RF, t.aT, t.aJ, q_f), arc(240, RC, t.aJ, t.aE, q_a)]
    return "".join(f"{indent}{p}\n" for p in parts)


# --- Numeros da hora ------------------------------------------------------------
DIGIT_W, DIGIT_H, BEARING = 86, 78, 4
WIDE = (700, 126, 0)  # largos e grossos, quase quadrados


def digit_polys(ch):
    w, t, _ = WIDE
    if ch == "1":  # so haste e bandeira, sem pe
        k = DIGIT_H / H
        flag, stem = (21 - BEARING) / k, (45.5 - BEARING) / k
        return [stroke([(flag, H - t / 2), (stem, H - t / 2), (stem, 0)], t, t * 0.72)]
    return glyphs(*WIDE)[ch][1]


def digit(ch, stops, gid):
    d = path(digit_polys(ch), DIGIT_H / H, BEARING, DIGIT_H)
    grad = "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in stops)
    return svg(DIGIT_W, DIGIT_H, f'<defs><linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="{DIGIT_H}">{grad}</linearGradient></defs>'
               f'<path d="{d}" fill="url(#{gid})"/>')


def hour_stops(t):
    return list(zip((0, 0.38, 0.72, 1), t["digit"]))


def colon(t):
    """Dois pontos entre hora e minutos, na cor da hora."""
    grad = "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in hour_stops(t))
    dots = "".join(f'<rect x="11" y="{y}" width="14" height="18" rx="3" fill="url(#fc)"/>' for y in (8, 53))
    return svg(36, DIGIT_H, f'<defs><linearGradient id="fc" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="{DIGIT_H}">{grad}</linearGradient></defs>{dots}')


# --- Mostrador --------------------------------------------------------------------

def shade(t, k):
    """Tom escuro puxado para a cor de destaque do tema."""
    a = t["accent"]
    return "#" + "".join(f"{round(int(a[i:i + 2], 16) * k):02x}" for i in (0, 2, 4))


def bezel(brand):
    """Escala da brasa, com as marcas das horas vazadas."""
    out = brasaart.bezel(glyphs(540, 135, 40), brand)
    return out.replace('<rect x="230" y="5" width="20" height="5" rx="0.8" fill="#5f6266"',
                       '<rect x="230.5" y="4.5" width="19" height="6" rx="1" fill="none" stroke="#7c8084" stroke-width="1.3"')


def band_shape(band):
    t = Track(band)
    s = t.sign
    left = t.outline()
    if s > 0:  # degrau para a placa da marca, celula da bateria com chanfros embaixo
        inner = [(176, 168), (190, 154), (240, 154)]
        head = [(240, 88), (194, 88)]
    else:
        inner = [(172, 303), (186, 317), (240, 317)]
        head = [(240, 376), (194, 376)]
    half = head + left + inner
    right = mirror(half)[::-1]
    return poly(half + right)


def dial(t, device):
    grad = lambda i, y0, y1, *stops: (f'<linearGradient id="fd{i}" gradientUnits="userSpaceOnUse" x1="0" y1="{y0}" x2="0" y2="{y1}">'
                                      + "".join(f'<stop offset="{o}" stop-color="{c}" stop-opacity="{a}"/>' for o, c, a in stops) + "</linearGradient>")
    plate = ((0, "#1b1c1b", 1), (1, "#0f100f", 1))
    defs = (grad("top", 75, 168, (0, shade(t, 0.06), 1), (0.45, shade(t, 0.095), 1), (1, shade(t, 0.115), 1))
            + grad("bot", 389, 303, (0, shade(t, 0.06), 1), (0.45, shade(t, 0.095), 1), (1, shade(t, 0.115), 1))
            + grad("cell", 88, 154, (0, shade(t, 0.115), 1), (1, shade(t, 0.14), 1))
            + grad("ptop", 40, 89, (0, "#000", 1), (0.35, "#0d0e0d", 1), (1, "#1c1d1c", 1))
            + grad("pbot", 380, 432, (0, "#1c1d1c", 1), (0.65, "#0d0e0d", 1), (1, "#000", 1)))
    top_plate = "M188 40H292V77L283 89H197L188 77Z"
    bottom_plate = "M181 380H299L308 391V432H172V391Z"
    cell = "M190 88H290V154H190Z"
    body = (f'<path d="{band_shape("top")}" fill="url(#fdtop)"/><path d="{band_shape("bottom")}" fill="url(#fdbot)"/>'
            f'<path d="{cell}" fill="url(#fdcell)"/>'
            '<path d="M190.5 88V154M289.5 88V154" stroke="#fff" stroke-opacity="0.07" stroke-width="1"/>'
            f'<path d="{top_plate}" fill="url(#fdptop)"/><path d="{bottom_plate}" fill="url(#fdpbot)"/>'
            '<path d="M188 77L197 89H283L292 77" fill="none" stroke="#fff" stroke-opacity="0.08" stroke-width="1"/>'
            '<path d="M172 391L181 380H299L308 391" fill="none" stroke="#fff" stroke-opacity="0.08" stroke-width="1"/>')
    gauges = "".join(ticks(Track(band), side, t["ring"]) for band, side in GAUGES.values())
    label, bold = device["label"], glyphs(600, 150, 48)
    name = f'<path transform="translate(240 60)" fill="#cfd0d1" d="{word(label, fit(label, 13, bold, 88), bold)}"/>'
    return svg(480, 480, f'<rect width="480" height="480" fill="#000"/><defs>{defs}</defs>{body}{gauges}{bezel(device["brand"])}{name}')


def seconds(t):
    """Anel dos segundos, 116x116: 60 tracos acesos, a watchface escurece os que faltam."""
    ticks = "".join(f'<path d="M58 1.5V10.5" stroke="{mix(t["seconds"], 0.15 + 0.7 * i / 59)}" stroke-width="2.8" transform="rotate({i * 6 + 3} 58 58)"/>'
                    for i in range(60))
    return svg(116, 116, f'<circle cx="58" cy="58" r="58" fill="#000"/>{ticks}')


def expand_gauges(source):
    """Troca cada <Gauge id num den/> do modelo pelos arcos que escurecem o medidor."""
    pattern = r'^( *)<Gauge id="(\w+)" num="([^"]+)" den="([^"]+)"/>\n'
    return re.sub(pattern, lambda m: cover(m[2], m[3], m[4], m[1]), source, flags=re.M)


if __name__ == "__main__":
    out = ROOT / "faisca/src/main/res/font"
    out.mkdir(parents=True, exist_ok=True)
    for family, spec in FONTS.items():
        (out / f"{family}.ttf").write_bytes(fontlib.build(family.replace("_", " ").upper(), glyphs(*spec)))
    art = {f"faisca_m{d}": digit(d, ((0, "#ffffff"), (1, "#ffffff")), f"fm{d}") for d in "0123456789"}
    for name, t in THEMES.items():
        own = {"seconds": seconds(t), "colon": colon(t)} | {f"h{d}": digit(d, hour_stops(t), f"fh{d}") for d in "0123456789"}
        art |= {f"faisca_{k}_{name}": tag(v, name) for k, v in own.items()}
        art[f"theme_{name}"] = brasaart.swatch(t).replace("sw", f"{name}-sw")
    count = brasaart.write_art(ART, art, lambda device: {f"faisca_dial_{name}": tag(dial(t, device), name) for name, t in THEMES.items()})
    layout = brasaart.layout(expand_gauges((ROOT / "tools/faisca.xml").read_text("utf-8")), "faisca")
    (ROOT / "faisca/src/main/res/raw").mkdir(parents=True, exist_ok=True)
    (ROOT / "faisca/src/main/res/raw/watchface.xml").write_text(layout, "utf-8", newline="\n")
    print(f"layout, {len(FONTS)} fonte e {count} SVGs gerados")
