"""Gera as fontes de segmentos da watchface `lcd`, sem dependencias externas.

Os numeros seguem um mostrador de 7 segmentos e as letras um de 14.
Minusculas e acentos viram maiusculas simples, menos `h` e `m` (ex.: 7h 12m).

Uso: python tools/lcdfont.py
"""
from pathlib import Path

from fontlib import EM, H, box, build, with_fallback

OUT = Path(__file__).resolve().parent.parent / "lcd/src/main/res/font"

DIGITS = dict(zip("0123456789", "abcdef bc abged abgcd fgbc afgcd afgedc abc abcdefg abcdfg".split()))
# Letras minusculas a-g: aro externo e barra. GL/GR: metades da barra.
# H I J / K L M: diagonais e verticais internas, em cima e embaixo.
LETTERS = {
    "A": "abcefg", "B": "a b c d I L GR", "C": "adef", "D": "a b c d I L", "E": "adefg", "F": "aefg",
    "G": "a c d e f GR", "H": "bcefg", "I": "a d I L", "J": "bcde", "K": "e f GL J M", "L": "def",
    "M": "b c e f H J", "N": "b c e f H M", "O": "abcdef", "P": "abefg", "Q": "a b c d e f M",
    "R": "a b e f g M", "S": "acdfg", "T": "a I L", "U": "bcdef", "V": "b f VL VR", "W": "b c e f K M",
    "X": "H J K M", "Y": "H J L", "Z": "a d J K", "-": "g", "+": "GL GR I L", "/": "J K",
    "h": "cefg", "m": "c e L GL GR",
}


def segments(w, t, g):
    """Poligonos de cada segmento num digito de largura w, traco t e folga g."""
    m, c, k = H / 2, w / 2, g * 0.6
    bar = lambda x0, x1: [(x0, m), (x0 + t / 2, m + t / 2), (x1 - t / 2, m + t / 2),
                          (x1, m), (x1 - t / 2, m - t / 2), (x0 + t / 2, m - t / 2)]
    s = {
        "a": [(g, H), (w - g, H), (w - t - g, H - t), (t + g, H - t)],
        "f": [(0, H - g), (t, H - t - g), (t, m + t / 2 + k), (t / 2, m + k), (0, m + k)],
        "g": bar(t / 2 + g, w - t / 2 - g),
        "GL": bar(t / 2 + g, c - g / 2), "GR": bar(c + g / 2, w - t / 2 - g),
        "I": [(c - t / 2, H - t - g), (c + t / 2, H - t - g), (c + t / 2, m + t / 2 + g), (c, m + k), (c - t / 2, m + t / 2 + g)],
    }
    x0, x1, y0, y1 = t + g, c - t / 2 - g, m + t / 2 + g, H - t - g
    dx, dy = min(t * 0.8, (x1 - x0) * 0.75), t * 1.5
    s["H"] = [(x0, y1), (x0 + dx, y1), (x1, y0 + dy), (x1, y0), (x1 - dx, y0), (x0, y1 - dy)]
    flip_x = lambda p: [(w - x, y) for x, y in p]
    flip_y = lambda p: [(x, H - y) for x, y in p]
    s["b"], s["J"] = flip_x(s["f"]), flip_x(s["H"])
    # base em diagonal so para o V, ilegivel com os 14 segmentos comuns
    s["VL"] = [(0, m - k), (t / 2, m - k), (t, m - t / 2 - k), (c - g / 2, t * 0.9), (c - g / 2, 0), (c - t * 0.55, 0)]
    s["VR"] = flip_x(s["VL"])
    for top, bottom in {"a": "d", "f": "e", "b": "c", "I": "L", "H": "K", "J": "M"}.items():
        s[bottom] = flip_y(s[top])
    return s


def glyphs(w, t, g, bearing, narrow):
    """caractere -> (avanco, poligonos)."""
    seg, full = segments(w, t, g), w + 2 * bearing
    out = {" ": (narrow, [])}
    for ch, names in {**DIGITS, **LETTERS}.items():
        parts = names.split() if " " in names else ([names] if names in seg else list(names))
        out[ch] = (full, [[(x + bearing, y) for x, y in seg[n]] for n in parts])
    dot = t * 1.15
    mid = (narrow - dot) / 2
    out[":"] = (narrow, [box(mid, H * 0.24, dot, dot), box(mid, H * 0.76 - dot, dot, dot)])
    out["."] = (dot + 2 * bearing, [box(bearing, 0, dot, dot)])
    out[","] = out["."]
    r, q = w * 0.5, t * 0.8  # anel do grau e do porcento

    def ring(x, y):
        return [box(x, y, r, q), box(x, y + r - q, r, q), box(x, y + q, q, r - 2 * q), box(x + r - q, y + q, q, r - 2 * q)]
    out["°"] = (r + 2 * bearing, ring(bearing, H - r))
    s = t * 1.1
    out["%"] = (full, [box(bearing, H - 1.9 * s, 1.6 * s, 1.9 * s), box(bearing + w - 1.6 * s, 0, 1.6 * s, 1.9 * s),
                       [(bearing, 0), (bearing, t * 0.7), (bearing + w - t * 0.8, H), (bearing + w, H),
                        (bearing + w, H - t * 0.7), (bearing + t * 0.8, 0)]])
    for dash in "–—−":
        out[dash] = out["-"]
    for sp in "   ":
        out[sp] = out[" "]
    return with_fallback(out)


# familia -> largura, traco, folga, respiro lateral, avanco dos estreitos (espaco e dois-pontos)
FONTS = {
    "lcd_time": (404, 100, 11, 33, 200),
    "lcd_text": (400, 70, 12, 38, 190),
}


def measure(family, text):
    """Largura do texto em em; serve para a previa imitar o isAutoSize."""
    chars = glyphs(*FONTS[family])
    return sum(chars[c][0] if c in chars else 500 for c in text) / EM


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for family, spec in FONTS.items():
        data = build(family.replace("_", " ").upper(), glyphs(*spec))
        (OUT / f"{family}.ttf").write_bytes(data)
        print(f"{family}.ttf: {len(data)} bytes")
