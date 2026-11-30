"""Grafik för Google Play: appikon 512×512 och funktionsbild 1024×500.

Bygger på samma teckning (konsertorgel över ett podium) som appens ikon (draw.py).
Kör från projektroten:  python3 gen_icon/play_graphics.py
Skriver SVG-filer i play-store/ och gör PNG av dem med Firefox (huvudlöst) och ImageMagick.
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import draw  # noqa: E402  (fyller draw.S med teckningens former)

OUT = os.path.join(os.path.dirname(HERE), "play-store")
PURPLE = "#1F3A5F"  # konsertblå (namnet kvar från operaappen)
DEEP = "#0F2038"
GOLD = "#E6C989"
CREAM = "#FBF6EC"


def paths(color: str) -> str:
    body = []
    for d, mode in draw.S:
        if mode == "fill":
            body.append(f'<path d="{d}" fill="{color}"/>')
        else:
            body.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{mode[1]}" '
                        'stroke-linejoin="round" stroke-linecap="round"/>')
    return "".join(body)


def placed(color: str, box_x: float, box_y: float, box_w: float, box_h: float) -> str:
    """Teckningen centrerad i rutan (box_x, box_y, box_w, box_h)."""
    x0, y0, x1, y1 = draw.BOUNDS
    w, h = x1 - x0, y1 - y0
    s = min(box_w / w, box_h / h)
    tx = box_x + (box_w - w * s) / 2 - x0 * s
    ty = box_y + (box_h - h * s) / 2 - y0 * s
    return f'<g transform="translate({tx:.2f},{ty:.2f}) scale({s:.4f})">{paths(color)}</g>'


def icon_svg() -> str:
    # Samma uttryck som appikonen på telefonen: blå teckning på vitt. Play rundar själv hörnen.
    size, pad = 512, 0.14
    inner = size * (1 - 2 * pad)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 {size} {size}">'
            f'<rect width="{size}" height="{size}" fill="#FFFFFF"/>'
            + placed(PURPLE, size * pad, size * pad, inner, inner) + "</svg>")


def feature_svg() -> str:
    W, H = 1024, 500
    title_font = "'Noto Serif Display','Noto Serif','DejaVu Serif',serif"
    sub_font = "'Noto Sans','DejaVu Sans',sans-serif"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
        '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{PURPLE}"/><stop offset="1" stop-color="{DEEP}"/></linearGradient></defs>'
        f'<rect width="{W}" height="{H}" fill="url(#g)"/>'
        # ljus scen bakom orgeln
        f'<ellipse cx="270" cy="260" rx="230" ry="190" fill="{GOLD}" opacity="0.10"/>'
        + placed(CREAM, 60, 70, 420, 360)
        # text till höger, kort och språkneutral (appens namn)
        + f'<line x1="540" y1="150" x2="540" y2="350" stroke="{GOLD}" stroke-width="2" opacity="0.7"/>'
        f'<text x="575" y="215" fill="{CREAM}" font-family="{title_font}" font-size="58" font-weight="600">European</text>'
        f'<text x="575" y="285" fill="{CREAM}" font-family="{title_font}" font-size="58" font-weight="600">Concert</text>'
        f'<text x="575" y="355" fill="{CREAM}" font-family="{title_font}" font-size="58" font-weight="600">Halls</text>'
        f'<text x="578" y="400" fill="{GOLD}" font-family="{sub_font}" font-size="22" letter-spacing="2">'
        'CLASSICAL · JAZZ · FESTIVALS</text>'
        "</svg>")


def render(svg_path: str, png_path: str, w: int, h: int) -> None:
    """Firefox i huvudlöst läge ritar SVG exakt (linjer, bågar, gradient, text); ImageMagick tar sedan bort
    genomskinligheten, som Play inte tillåter i funktionsbilden. Den tillfälliga Firefox-profilen läggs i
    hemmappen, eftersom Firefox som snap-paket inte kommer åt /tmp."""
    firefox = shutil.which("firefox")
    magick = shutil.which("magick") or shutil.which("convert")
    if not firefox or not magick:
        raise SystemExit("Firefox och ImageMagick behövs för att göra PNG av SVG-filerna")
    prof = os.path.join(os.path.expanduser("~"), "Downloads", "ff-tmp-profile-play")
    shutil.rmtree(prof, ignore_errors=True)
    os.makedirs(prof)
    try:
        subprocess.run([firefox, "--headless", "--profile", prof, "--screenshot", png_path,
                        f"--window-size={w},{h}", "file://" + svg_path],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    finally:
        shutil.rmtree(prof, ignore_errors=True)
    subprocess.run([magick, png_path, "-resize", f"{w}x{h}!", "-background", "white", "-flatten",
                    "-alpha", "off", "-strip", png_path], check=True)


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    for name, svg, w, h in (("icon-512", icon_svg(), 512, 512), ("feature-1024x500", feature_svg(), 1024, 500)):
        svg_path = os.path.join(OUT, name + ".svg")
        png_path = os.path.join(OUT, name + ".png")
        open(svg_path, "w", encoding="utf-8").write(svg)
        render(svg_path, png_path, w, h)
        print("skrev", png_path)


if __name__ == "__main__":
    main()
