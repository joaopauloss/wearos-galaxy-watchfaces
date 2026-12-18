"""Monta fontes TTF a partir de poligonos, sem dependencias externas.

Cada watchface desenha as proprias letras (ver glyphs() no brasaart.py) e chama build().
"""
import struct
import unicodedata

EM, H, ASCENT, DESCENT = 1000, 700, 850, 150  # centro da linha = centro do digito


def box(x, y, w, h):
    return [(x, y), (x, y + h), (x + w, y + h), (x + w, y)]


def with_fallback(out):
    """Minusculas e acentos sem desenho proprio usam a maiuscula simples."""
    for code in [*range(0x61, 0x7B), *range(0xC0, 0x180)]:
        ch = chr(code)
        base = unicodedata.normalize("NFD", ch)[0].upper()
        if ch not in out and base in out:
            out[ch] = out[base]
    return out


def area(p):
    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(p, p[1:] + p[:1]))


def glyph_data(polys):
    if not polys:
        return b""
    polys = [[(round(x), round(y)) for x, y in (p if area(p) < 0 else p[::-1])] for p in polys]
    pts = [pt for p in polys for pt in p]
    xs, ys = [x for x, _ in pts], [y for _, y in pts]
    ends, n = [], 0
    for p in polys:
        n += len(p)
        ends.append(n - 1)
    delta = lambda v: [b - a for a, b in zip([0] + v, v)]
    data = (struct.pack(">hhhhh", len(polys), min(xs), min(ys), max(xs), max(ys))
            + struct.pack(f">{len(ends)}HH", *ends, 0) + b"\x01" * n
            + struct.pack(f">{n}h", *delta(xs)) + struct.pack(f">{n}h", *delta(ys)))
    return data + b"\0" * (-len(data) % 4)


def build(name, chars):
    order = sorted(chars)
    items = [(500, [box(50, 0, 400, H)])] + [chars[c] for c in order]
    datas = [glyph_data(p) for _, p in items]
    loca, pos = [0], 0
    for d in datas:
        pos += len(d)
        loca.append(pos)
    adv = [round(a) for a, _ in items]
    xmins = [min((round(x) for p in ps for x, _ in p), default=0) for _, ps in items]
    xmax = max(round(x) for _, ps in items for p in ps for x, _ in p)

    codes = [ord(c) for c in order]
    seg_count = len(codes) + 1
    search = 2 ** (seg_count.bit_length() - 1) * 2
    deltas = [(i + 1 - c) % 65536 for i, c in enumerate(codes)] + [1]
    sub = struct.pack(">HHHH", seg_count * 2, search, seg_count.bit_length() - 1, seg_count * 2 - search)
    sub += struct.pack(f">{seg_count}H", *codes, 0xFFFF) + b"\0\0" + struct.pack(f">{seg_count}H", *codes, 0xFFFF)
    sub += struct.pack(f">{seg_count}H", *deltas) + b"\0\0" * seg_count
    cmap = struct.pack(">HHHHI", 0, 1, 3, 1, 12) + struct.pack(">HHH", 4, len(sub) + 6, 0) + sub

    strings = {1: name, 2: "Regular", 3: name, 4: name, 5: "Version 1.000", 6: name.replace(" ", "")}
    recs, blob = b"", b""
    for i, s in strings.items():
        e = s.encode("utf-16-be")
        recs += struct.pack(">HHHHHH", 3, 1, 0x409, i, len(e), len(blob))
        blob += e

    max_pts = max(sum(map(len, p)) for _, p in items)
    max_cnt = max(len(p) for _, p in items)
    tables = {
        b"OS/2": struct.pack(">HhHHHhhhhhhhhhhh10sIIII4sHHHhhhHHIIhhHHH", 4, sum(adv) // len(adv), 400, 5, 0,
                             650, 600, 0, 75, 650, 600, 0, 350, 50, 300, 0, b"\0" * 10, 3, 0, 0, 0, b"LCD ", 0x40,
                             codes[0], codes[-1], ASCENT, -DESCENT, 0, ASCENT, DESCENT, 1, 0, H, H, 0, 32, 1),
        b"cmap": cmap,
        b"glyf": b"".join(datas),
        b"head": struct.pack(">IIIIHHqqhhhhHHhhh", 0x10000, 0x10000, 0, 0x5F0F3CF5, 3, EM, 0, 0,
                             0, 0, xmax, H, 0, 8, 2, 1, 0),
        b"hhea": struct.pack(">IhhhHhhhhhhhhhhhH", 0x10000, ASCENT, -DESCENT, 0, max(adv), min(xmins), 0, xmax,
                             1, 0, 0, 0, 0, 0, 0, 0, len(items)),
        b"hmtx": b"".join(struct.pack(">Hh", a, x) for a, x in zip(adv, xmins)),
        b"loca": struct.pack(f">{len(loca)}I", *loca),
        b"maxp": struct.pack(">IHHHHHHHHHHHHHH", 0x10000, len(items), max_pts, max_cnt, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0),
        b"name": struct.pack(">HHH", 0, len(strings), 6 + 12 * len(strings)) + recs + blob,
        b"post": struct.pack(">IIhhIIIII", 0x30000, 0, -75, 50, 0, 0, 0, 0, 0),
    }

    def checksum(d):
        d += b"\0" * (-len(d) % 4)
        return sum(struct.unpack(f">{len(d) // 4}I", d)) & 0xFFFFFFFF
    n = len(tables)
    s = 2 ** (n.bit_length() - 1) * 16
    head = struct.pack(">IHHHH", 0x10000, n, s, n.bit_length() - 1, n * 16 - s)
    body, offset, head_at = b"", 12 + 16 * n, 0
    for tag, d in sorted(tables.items()):
        if tag == b"head":
            head_at = offset + len(body)
        head += tag + struct.pack(">III", checksum(d), offset + len(body), len(d))
        body += d + b"\0" * (-len(d) % 4)
    font = bytearray(head + body)
    struct.pack_into(">I", font, head_at + 8, (0xB1B0AFBA - checksum(bytes(font))) & 0xFFFFFFFF)
    return bytes(font)
