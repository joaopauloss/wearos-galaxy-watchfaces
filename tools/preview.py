"""Renderiza uma watchface WFF em PNG, sem relogio nem emulador.

Le o proprio watchface.xml e cobre so os elementos usados neste projeto; um
elemento desconhecido gera erro, em vez de sumir da imagem em silencio.
O texto com a fonte do sistema do relogio usa aqui outra fonte, entao a largura difere um pouco.

A arte que muda conforme o relogio (tools/art/<face>/<modelo>) vai para src/<modelo>/res.
Precisa do Pillow e do Edge ou do Chrome (ou do caminho de um deles em BROWSER).

Uso: python tools/preview.py brasa
"""
import base64
import functools
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from html import escape
from pathlib import Path

from PIL import Image, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DEVICES = json.loads((ROOT / "tools/devices.json").read_text("utf-8"))
DEFAULT = next(iter(DEVICES))  # o primeiro modelo aparece na folha de previas


@functools.cache
def find_browser():
    folders = [os.environ.get(v, "") for v in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
    places = [os.environ.get("BROWSER", "")] + [f"{d}/{app}" for app in ("Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe") for d in folders]
    found = next((p for p in places if p and Path(p).is_file()), None)
    found = found or next(filter(None, map(shutil.which, ("msedge", "microsoft-edge", "google-chrome", "chromium"))), None)
    if not found:
        raise SystemExit("Edge ou Chrome nao encontrado: ponha o caminho do programa na variavel BROWSER")
    return found


DATA = {
    "HOUR": 10, "MINUTE": 8, "SECOND": 36,
    "DAY_OF_WEEK": 5, "DAY_OF_WEEK_S": "qui.", "DAY": 17, "MONTH_S": "dez.",
    "HOUR_0_23_Z": "10", "HOUR_1_12_Z": "10", "MINUTE_Z": "08", "SECOND_Z": "36",
    "DAY_Z": "17", "MONTH_Z": "12", "IS_24_HOUR_MODE": True, "AMPM_STRING_ENG": "AM",
    "WEATHER.IS_AVAILABLE": True, "WEATHER.TEMPERATURE": 27, "WEATHER.DAY_TEMPERATURE_LOW": 19, "WEATHER.DAY_TEMPERATURE_HIGH": 31, "WEATHER.CHANCE_OF_PRECIPITATION": 40,
    "BATTERY_PERCENT": 82, "STEP_COUNT": 7432, "STEP_PERCENT": 74, "HEART_RATE": 68,
}
# nome do ComplicationSlot -> (tipo, dados) de exemplo
SLOTS = {
    "feels": ("SHORT_TEXT", {"COMPLICATION.TEXT": "29\u00b0"}),
    "stress": ("MONOCHROMATIC_IMAGE", {"COMPLICATION.MONOCHROMATIC_IMAGE": "ic_stress"}),
    "sleep": ("SHORT_TEXT", {"COMPLICATION.TEXT": "7h 12m"}),
}
# Pior caso: textos longos, 12 horas e dados ausentes
EXTREME = {
    "HEART_RATE": 0, "STEP_COUNT": 23456, "STEP_PERCENT": 234, "BATTERY_PERCENT": 100, "HOUR": 20, "SECOND": 0,
    "HOUR_0_23_Z": "20", "HOUR_1_12_Z": "08", "MINUTE_Z": "58", "SECOND_Z": "00", "IS_24_HOUR_MODE": False,
    "AMPM_STRING_ENG": "PM", "DAY_OF_WEEK": 1, "WEATHER.TEMPERATURE": -12, "WEATHER.CHANCE_OF_PRECIPITATION": 100,
    "SLOTS": {"feels": ("SHORT_TEXT", {"COMPLICATION.TEXT": "-15\u00b0"}), "stress": ("EMPTY", {}),
              "sleep": ("SHORT_TEXT", {"COMPLICATION.TEXT": "10h 48m"})},
}
NO_DATA = {"WEATHER.IS_AVAILABLE": False, "WEATHER.CHANCE_OF_PRECIPITATION": 0, "WEATHER.TEMPERATURE": 0, "WEATHER.DAY_TEMPERATURE_LOW": 0, "WEATHER.DAY_TEMPERATURE_HIGH": 0, "HEART_RATE": 0, "STEP_COUNT": 0, "STEP_PERCENT": 0, "DAY_OF_WEEK": 7, "BATTERY_PERCENT": 4,
           "SLOTS": {"feels": ("EMPTY", {}), "stress": ("SHORT_TEXT", {"COMPLICATION.TEXT": "M\u00e9dio"}),
                     "sleep": ("SHORT_TEXT", {"COMPLICATION.TEXT": "--h --m"})}}
WEIGHT = {"THIN": 100, "LIGHT": 300, "NORMAL": 400, "MEDIUM": 500, "SEMI_BOLD": 600, "BOLD": 700}
ANCHOR = {"START": "start", "CENTER": "middle", "END": "end"}
IGNORED = {"Variant", "Launch", "Transform"}  # tratados no elemento pai


def art(face, name, device=DEFAULT):
    """SVG de origem: arte do modelo de relogio, da watchface ou icone compartilhado."""
    own = ROOT / "tools/art" / face
    return next((f for f in (own / device / f"{name}.svg", own / f"{name}.svg") if f.exists()), ROOT / "tools/icons" / f"{name}.svg")


def font_css(face):
    return "".join(f'@font-face{{font-family:"{f.stem}";src:url(data:font/ttf;base64,{base64.b64encode(f.read_bytes()).decode()})}}'
                   for f in (ROOT / face / "src/main/res/font").glob("*.ttf"))


@functools.lru_cache
def load_font(face, family):
    return ImageFont.truetype(str(ROOT / face / f"src/main/res/font/{family}.ttf"), 1000, layout_engine=ImageFont.Layout.BASIC)


def measure(face, family, text):
    """Largura do texto em em, para imitar o isAutoSize."""
    return load_font(face, family).getlength(text) / 1000


class Renderer:
    def __init__(self, face, device, option, ambient, data, bitmap_fonts):
        self.face, self.device = face, device
        self.bitmap_fonts = bitmap_fonts
        choice, self.colors = option
        self.ambient, self.data = ambient, {**data, **choice}
        self.used = 0

    def value(self, expr):
        def sub(m):
            if m[1] not in self.data:
                raise KeyError(f"fonte de dados sem valor de exemplo: {m[1]}")
            return repr(self.data[m[1]])
        code = re.sub(r"\[([A-Za-z_.0-9]+)\]", sub, expr).replace("&&", " and ").replace("||", " or ")
        return eval(code, {"__builtins__": {}}, {
            "clamp": lambda v, lo, hi: max(lo, min(hi, v)), "round": round,
            "floor": math.floor, "ceil": math.ceil, "abs": abs,
            "subText": lambda s, a, b: s[a:b]})

    def attr(self, el, name, default=None):
        val = el.get(name, default)
        for t in el.findall("Transform"):
            if t.get("target") == name:
                val = self.value(t.get("value"))
        if self.ambient:
            for v in el.findall("Variant"):
                if v.get("target") == name:
                    val = self.value(v.get("value"))
        return val

    def color(self, text):
        m = re.fullmatch(r"\[CONFIGURATION\.themeColor\.(\d+)\]", text)
        if m:
            text = self.colors[int(m[1])]
        h = text.lstrip("#")
        a, rgb = (int(h[:2], 16) / 255, h[2:]) if len(h) == 8 else (1, h)
        return f"#{rgb}", a

    def wrap(self, el, inner):
        alpha = float(self.attr(el, "alpha", 255)) / 255
        if alpha == 0:
            return ""
        turn = ""
        if el.get("angle"):  # gira em torno do centro, o pivo padrao do WFF
            turn = f' rotate({el.get("angle")} {float(el.get("width")) / 2} {float(el.get("height")) / 2})'
        return f'<g transform="translate({el.get("x")} {el.get("y")}){turn}" opacity="{alpha:.3f}">{inner}</g>'

    def children(self, el):
        return "".join(self.node(c) for c in el if c.tag not in IGNORED)

    def text(self, el, font, align, content):
        col, a = self.color(font.get("color", "#FFFFFFFF"))
        w, h, size = float(el.get("width")), float(el.get("height")), float(font.get("size"))
        family, custom = font.get("family"), ""
        if family != "SYNC_TO_DEVICE":
            custom = f'font-family="{family}" '
            needed = measure(self.face, family, content) * size
            if needed > w:
                auto = el.find("Text") is not None and el.find("Text").get("isAutoSize") == "TRUE"
                print(f"aviso: '{content}' pede {needed:.0f}px em {w:.0f}px" + (", sera reduzido" if auto else ", SERA CORTADO"))
                size *= w / needed if auto else 1
        x = {"START": 0, "CENTER": w / 2, "END": w}[align]
        return (f'<text x="{x}" y="{h / 2 + size * 0.355:.1f}" font-size="{size}" '
                f'{custom}font-weight="{WEIGHT[font.get("weight", "NORMAL")]}" text-anchor="{ANCHOR[align]}" '
                f'letter-spacing="{font.get("letterSpacing", 0)}em" fill="{col}" fill-opacity="{a}">{escape(content)}</text>')

    def image(self, name, w, h, x=0, y=0):
        svg = art(self.face, name, self.device).read_text("utf-8")
        return re.sub(r'width="\d+" height="\d+"', f'x="{x}" y="{y}" width="{w}" height="{h}"', svg, count=1)

    def bitmap_text(self, el, text):
        font = el.find("BitmapFont")
        chars = [self.bitmap_fonts[font.get("family")][c] for c in text]
        sizes = [float(c.get("width")) * float(font.get("size")) / float(c.get("height")) for c in chars]
        w, size = float(el.get("width")), float(font.get("size"))
        x = {"START": 0, "CENTER": (w - sum(sizes)) / 2, "END": w - sum(sizes)}[el.get("align", "CENTER")]
        y, out = (float(el.get("height")) - size) / 2, ""
        for c, cw in zip(chars, sizes):
            out += self.image(c.get("resource"), cw, size, x, y)
            x += cw
        return out

    def content(self, font):
        tpl = font.find(".//Template")
        if tpl is None:
            upper = font.find("Upper")
            return (font.text or "").strip() if upper is None else upper.text.strip().upper()
        args = tuple(self.value(p.get("expression")) for p in tpl.findall("Parameter"))
        out = (tpl.text or "").strip() % args
        return out.upper() if font.find("Upper") is not None else out

    def arc(self, el):
        cx, cy = float(el.get("centerX")), float(el.get("centerY"))
        rx, ry = float(el.get("width")) / 2, float(el.get("height")) / 2
        a0, a1 = float(self.attr(el, "startAngle")), float(self.attr(el, "endAngle"))
        st = el.find("Stroke")
        col, a = self.color(st.get("color"))
        style = (f'fill="none" stroke="{col}" stroke-opacity="{a}" stroke-width="{st.get("thickness")}" '
                 f'stroke-linecap="{st.get("cap", "BUTT").lower()}"')
        if a1 - a0 >= 360:
            return f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" {style}/>'
        if a1 <= a0:
            return ""
        pt = lambda d: (cx + rx * math.sin(math.radians(d)), cy - ry * math.cos(math.radians(d)))
        (x0, y0), (x1, y1) = pt(a0), pt(a1)
        return f'<path d="M{x0:.2f} {y0:.2f}A{rx} {ry} 0 {int(a1 - a0 > 180)} 1 {x1:.2f} {y1:.2f}" {style}/>'

    def node(self, el):
        tag = el.tag
        if tag in ("Group", "PartDraw", "DigitalClock"):
            return self.wrap(el, self.children(el))
        if tag == "Arc":
            return self.arc(el)
        if tag == "Rectangle":
            col, a = self.color(el.find("Fill").get("color"))
            return (f'<rect x="{self.attr(el, "x")}" y="{el.get("y")}" width="{self.attr(el, "width")}" '
                    f'height="{self.attr(el, "height")}" fill="{col}" fill-opacity="{a}"/>')
        if tag == "ComplicationSlot":
            kind, data = self.data.get("SLOTS", SLOTS)[el.get("name")]
            comp = next(c for c in el.findall("Complication") if c.get("type") == kind)
            saved, self.data = self.data, {**self.data, **data}
            inner = self.children(comp)
            self.data = saved
            return self.wrap(el, inner)
        if tag == "PartText":
            t = el.find("Text")
            font = t.find("Font")
            return self.wrap(el, self.text(el, font, t.get("align", "CENTER"), self.content(font)))
        if tag == "TimeText":
            hour = self.data["HOUR_0_23_Z" if self.data["IS_24_HOUR_MODE"] else "HOUR_1_12_Z"]
            time = {"hh:mm": f'{self.data["HOUR"]:02d}:{self.data["MINUTE"]:02d}', "hh": hour, "mm": self.data["MINUTE_Z"]}[el.get("format")]
            if el.find("BitmapFont") is not None:
                return self.wrap(el, self.bitmap_text(el, time))
            return self.wrap(el, self.text(el, el.find("Font"), el.get("align", "CENTER"), time))
        if tag == "PartImage":
            name = el.find("Image").get("resource")
            if name.startswith("["):
                name = self.data[name.strip("[]")]
            svg = self.image(name, el.get("width"), el.get("height"))
            if el.get("tintColor"):
                svg = svg.replace("#fff", self.color(el.get("tintColor"))[0])
            return self.wrap(el, svg)
        if tag == "Condition":
            exprs = {e.get("name"): e.text for e in el.find("Expressions")}
            for c in el.findall("Compare"):
                if self.value(exprs[c.get("expression")]):
                    return self.children(c)
            default = el.find("Default")
            return "" if default is None else self.children(default)
        raise NotImplementedError(f"elemento WFF nao suportado na previa: {tag}")

    def svg(self, root):
        w, h = root.get("width"), root.get("height")
        scene = root.find("Scene")
        bg, _ = self.color(scene.get("backgroundColor", "#FF000000"))
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
                f'font-family="Roboto, Segoe UI, sans-serif"><clipPath id="c"><circle cx="{int(w) // 2}" cy="{int(h) // 2}" '
                f'r="{int(w) // 2}"/></clipPath><g clip-path="url(#c)"><rect width="{w}" height="{h}" fill="{bg}"/>'
                f'{self.children(scene)}</g></svg>')


def complete(png):
    try:
        return png.read_bytes().endswith(b"IEND\xaeB`\x82")
    except OSError:  # ainda nao existe, ou o navegador esta gravando
        return False


def shoot(svg, out, w, h, css=""):
    """SVG -> PNG transparente, com o navegador em modo headless."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        page, shot = Path(tmp) / "p.html", Path(tmp) / "shot.png"
        page.write_text(f'<!doctype html><meta charset="utf-8"><style>*{{margin:0}}body{{overflow:hidden}}svg{{display:block}}{css}</style>{svg}', "utf-8")
        subprocess.run([find_browser(), "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars",
                        f"--user-data-dir={tmp}/profile", "--default-background-color=00000000",
                        f"--window-size={w},{h}", f"--screenshot={shot}", page.as_uri()],
                       check=True, capture_output=True, timeout=60)
        limit = time.monotonic() + 60  # o Edge pode voltar antes de gravar: espera o fim do PNG
        while not complete(shot):
            if time.monotonic() > limit:
                raise RuntimeError(f"o navegador nao gerou {out}")
            time.sleep(0.05)
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(shot, out)


def shoot_all(items):
    """Varios SVGs de uma vez, numa pagina so, recortada depois: [(svg, destino)]."""
    body, boxes, x, y, row, limit = "", [], 0, 0, 0, 2400
    for svg, out in items:
        w, h = map(int, re.search(r'width="(\d+)" height="(\d+)"', svg).groups())
        if x + w > limit:
            x, y, row = 0, y + row, 0
        # como <img>, os ids de um SVG nao se misturam com os de outro
        data = base64.b64encode(svg.encode()).decode()
        body += f'<img style="position:absolute;left:{x}px;top:{y}px" width="{w}" height="{h}" src="data:image/svg+xml;base64,{data}">'
        boxes.append(((x, y, x + w, y + h), out))
        x, row = x + w, max(row, h)
    with tempfile.TemporaryDirectory() as tmp:
        sheet = Path(tmp) / "sheet.png"
        shoot(body, sheet, limit, y + row)
        with Image.open(sheet) as image:
            for box, out in boxes:
                out.parent.mkdir(parents=True, exist_ok=True)
                image.crop(box).save(out, optimize=True)


def main(face):
    res = ROOT / face / "src/main/res"
    root = ET.parse(res / "raw/watchface.xml").getroot()
    w, h = int(root.get("width")), int(root.get("height"))
    options = [({f"CONFIGURATION.{c.get('id')}": o.get("id")}, o.get("colors", "").split())
               for c in root.findall("UserConfigurations/*") for o in c] or [({}, [])]
    fonts = {f.get("name"): {c.get("name"): c for c in f} for f in root.findall("BitmapFonts/BitmapFont")}
    render = lambda option, ambient=False, data=DATA, device=DEFAULT: Renderer(face, device, option, ambient, data, fonts).svg(root)
    out = ROOT / "previews"
    out.mkdir(exist_ok=True)
    css = font_css(face)
    pool = ThreadPoolExecutor(4)  # cada captura abre um navegador
    jobs, exports = [], []
    queue = lambda *args: jobs.append(pool.submit(shoot, *args))

    def export(name, folder, device=DEFAULT):
        exports.append((art(face, name, device).read_text("utf-8"), folder / f"{name}.png"))

    def sheet(shots, name, cols):
        # ids de clipPath repetidos sao identicos, entao nao ha conflito na folha
        cells = "".join(f'<div style="padding:12px">{s}</div>' for s in shots)
        queue(f'<div style="display:flex;flex-wrap:wrap;width:{cols * (w + 24)}px;background:#3a3a3a">{cells}</div>',
              out / name, cols * (w + 24), math.ceil(len(shots) / cols) * (h + 24), css)

    # arte que muda conforme o modelo de relogio; uma face pode nao ter nenhuma
    own = ROOT / "tools/art" / face
    per_device = {d: sorted(f.stem for f in (own / d).glob("*.svg")) for d in DEVICES}
    special = {n for names in per_device.values() for n in names}
    icons = {o.get("icon") for o in root.iter("ListOption")}
    for name in sorted(icons | {i.get("resource") for tag in ("Image", "Character") for i in root.iter(tag)}):
        if not name.startswith("[") and name not in special:
            export(name, res / "drawable-nodpi")
    if special:
        for device, names in per_device.items():
            folder = ROOT / face / "src" / device / "res/drawable-nodpi"
            for name in names:
                export(name, folder, device)
            queue(render(options[0], device=device), folder / "preview.png", w, h, css)
        sheet([render(options[0], device=d) for d in DEVICES], f"{face}-models.png", len(DEVICES))
    else:
        queue(render(options[0]), res / "drawable-nodpi/preview.png", w, h, css)

    ambient = render(options[0], True)
    shots = [render(options[0]), ambient] + [render(o) for o in options[1:]]
    shots += [render(options[0], data={**DATA, **d}) for d in (EXTREME, NO_DATA)]
    queue(ambient, out / f"{face}-ambient.png", w, h, css)
    sheet(shots, f"{face}-sheet.png", 4)

    jobs.append(pool.submit(shoot_all, exports))
    for job in jobs:
        job.result()
    px = Image.open(out / f"{face}-ambient.png").convert("L").tobytes()
    lit = sum(p > 8 for p in px) / (math.pi * (w / 2) ** 2)
    print(f"AOD: {lit:.1%} dos pixels acesos (limite da Play Store: 15%)")
    print(f"Previas em {out}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "brasa")
