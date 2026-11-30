"""Förenklad teckning av en konsertorgel ovanför ett konsertpodium (egen teckning, inget särskilt hus).
Genererar SVG (för Play-grafik) och Android VectorDrawable (appikon)."""
P = "#1F3A5F"   # konsertblå
S = []          # (pathdata, mode) mode: "fill" eller ("stroke", bredd)


def rect(x, y, w, h, mode="fill"):
    S.append((f"M{x:.2f},{y:.2f}h{w:.2f}v{h:.2f}h{-w:.2f}z", mode))


def line(d, w=1.0):
    S.append((d, ("stroke", w)))


def pipe(x, top, bottom, w):
    """En orgelpipa: rak kropp, spetsig fot och ett litet munstycke (öppning) en bit upp."""
    mouth = bottom - 4.2
    foot = bottom - 2.2
    # kropp ovanför munnen
    S.append((f"M{x:.2f},{top + w / 2:.2f}A{w / 2:.2f},{w / 4:.2f} 0 0 1 {x + w:.2f},{top + w / 2:.2f}"
              f"V{mouth - 0.9:.2f}H{x:.2f}z", "fill"))
    # under munnen: kort bit och fot som smalnar av
    S.append((f"M{x:.2f},{mouth:.2f}H{x + w:.2f}V{foot:.2f}L{x + w / 2 + 0.35:.2f},{bottom:.2f}"
              f"H{x + w / 2 - 0.35:.2f}L{x:.2f},{foot:.2f}z", "fill"))


# --- orgelhuset: tre torn (högst i mitten) med låga pipfält emellan
CX = 50.0
for i, dh in enumerate([0, 3, 5, 6.5, 5, 3, 0]):          # mitttornet
    pipe(CX - 11.2 + i * 3.2 + 0.3, 26.0 - dh, 52, 2.6)
for side in (-1, 1):
    for i, dh in enumerate([0, 2.5, 3.5, 2.5, 0]):        # sidotornen
        pipe(CX + side * 25.5 - 7.5 + i * 3.0 + 0.3, 31.0 - dh, 52, 2.4)
    for i in range(2):                                    # pipfälten mellan tornen
        x = CX + 12.3 + i * 2.8 if side > 0 else CX - 12.3 - (i + 1) * 2.8 + 0.6
        pipe(x, 37.0 + i * 2.0, 52, 2.2)
# bröstningen under piporna (fyllda former, så att de syns i alla storlekar)
rect(16, 52, 68, 2.2)
rect(18, 54.2, 64, 1.0)
rect(18, 58.4, 64, 1.0)
for i in range(7):
    rect(19.5 + i * 10.0, 55.2, 1.0, 3.2)                 # speldörrarnas lister

# --- podiet med räcke och trappsteg
rect(12, 62, 76, 1.6)
for i in range(14):
    rect(14.2 + i * 5.45, 63.6, 0.9, 3.8)                 # balusterräcke
rect(12, 67.4, 76, 1.4)
rect(9, 72.2, 82, 1.8)
rect(6, 75.6, 88, 1.6)

BOUNDS = (6, 18, 94, 78)  # x0,y0,x1,y1


def svg(size, bg="#FFFFFF", pad=0.12, extra=""):
    x0, y0, x1, y1 = BOUNDS
    w, h = x1 - x0, y1 - y0
    s = size * (1 - 2 * pad) / max(w, h)
    tx = (size - w * s) / 2 - x0 * s
    ty = (size - h * s) / 2 - y0 * s
    body = []
    for d, mode in S:
        if mode == "fill":
            body.append(f'<path d="{d}" fill="{P}"/>')
        else:
            body.append(f'<path d="{d}" fill="none" stroke="{P}" stroke-width="{mode[1]}" stroke-linejoin="round" stroke-linecap="round"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 {size} {size}">'
            f'<rect width="{size}" height="{size}" fill="{bg}"/>'
            f'<g transform="translate({tx:.2f},{ty:.2f}) scale({s:.4f})">{"".join(body)}</g>{extra}</svg>')


def drawing_group(_):
    out = []
    for d, mode in S:
        if mode == "fill":
            out.append(f'        <path android:fillColor="{P}" android:pathData="{d}" />')
        else:
            out.append(f'        <path android:strokeColor="{P}" android:strokeWidth="{mode[1]}" android:strokeLineJoin="round" '
                       f'android:strokeLineCap="round" android:fillColor="#00000000" android:pathData="{d}" />')
    return "\n".join(out)


def vector(scale):
    x0, y0, x1, y1 = BOUNDS
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    tx, ty = 54 - cx * scale, 54 - cy * scale
    return ('<?xml version="1.0" encoding="utf-8"?>\n'
            '<!-- Förenklad teckning av en konsertorgel ovanför ett podium. 108×108 dp med säker zon i mitten. -->\n'
            '<vector xmlns:android="http://schemas.android.com/apk/res/android"\n'
            '    android:width="108dp" android:height="108dp" android:viewportWidth="108" android:viewportHeight="108">\n'
            f'    <group android:translateX="{tx:.2f}" android:translateY="{ty:.2f}" android:scaleX="{scale}" android:scaleY="{scale}">\n'
            + drawing_group(None) + '\n    </group>\n</vector>\n')


if __name__ == "__main__":
    # Kör från gen_icon/: skriver icon.svg och ic_launcher_foreground.xml (kopiera till android/app/src/main/res/drawable/)
    open("icon.svg", "w").write(svg(512, pad=0.10))
    open("ic_launcher_foreground.xml", "w").write(vector(0.70))
    print(len(S), "former")
