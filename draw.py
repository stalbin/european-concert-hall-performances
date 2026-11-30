"""Förenklad teckning av ett modernt konserthus (eget, generiskt hus, inget särskilt): ett svängt tak över en
glasad foajé, scentornet bakom och breda trappor framför. Bara fyllda former, så att den syns även i små storlekar.
Genererar SVG (för Play-grafik) och Android VectorDrawable (appikon)."""
P = "#1B4D3E"   # mörkgrön
S = []          # (pathdata, mode) mode: "fill" eller ("stroke", bredd)


def rect(x, y, w, h, mode="fill"):
    S.append((f"M{x:.2f},{y:.2f}h{w:.2f}v{h:.2f}h{-w:.2f}z", mode))


def line(d, w=1.0):
    S.append((d, ("stroke", w)))


def roof_under(x: float) -> float:
    """Takets undersida (kvadratisk Bézier från (9, 50) via (50, 29) till (91, 50)) vid x."""
    t = (x - 9) / 82
    return 50 - 42 * t * (1 - t)


# --- scenhuset: en bred, låg volym som reser sig ur taket (nederkanten följer takbandets mitt, så att inget
# sticker ut under taket), med en smal list nära överkanten
def roof_mid(x: float) -> float:
    def y_at(x0, x1, y_end, y_ctrl, xx):
        t = (xx - x0) / (x1 - x0)
        return y_end - 2 * (y_end - y_ctrl) * t * (1 - t)
    return (y_at(3, 97, 46, 19, x) + y_at(9, 91, 50, 29, x)) / 2


SX0, SX1 = 19.0, 81.0  # symmetriskt kring entrén (x = 50)
rect(SX0 - 1.0, 21.0, SX1 - SX0 + 2.0, 2.2)               # takfoten på scenhuset
bottom = " ".join(f"L{x:.2f},{roof_mid(x):.2f}" for x in [SX1 - i * (SX1 - SX0) / 8 for i in range(9)])
S.append((f"M{SX0:.2f},24.2H{SX1:.2f}{bottom}z", "fill"))
# --- det svängda taket: ett tjockt band med utskjutande ändar
S.append(("M3,46.0Q50,19.0 97,46.0L91,50.0Q50,29.0 9,50.0z", "fill"))
# --- glasfoajén: hörnpelare, spröjsar upp till taket och en tvärslå
FLOOR = 62.0
N = 8
for i in range(N + 1):
    x = 17 + i * (66 / N)
    w = 2.0 if i in (0, N) else 1.2
    top = roof_under(x) - 0.5
    rect(x - w / 2, top, w, FLOOR - top)
rect(17, 53.0, 66, 1.1)
# entrén mitt i foajén: två dörrar
rect(44.2, 55.6, 4.6, FLOOR - 55.6)
rect(51.2, 55.6, 4.6, FLOOR - 55.6)
# --- golvplattan och trapporna
rect(11, FLOOR, 78, 2.6)
rect(7, 66.4, 86, 2.0)
rect(3, 70.2, 94, 2.0)

BOUNDS = (3, 21, 97, 72.2)  # x0,y0,x1,y1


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
            '<!-- Förenklad teckning av ett modernt konserthus (generiskt). 108×108 dp med säker zon i mitten. -->\n'
            '<vector xmlns:android="http://schemas.android.com/apk/res/android"\n'
            '    android:width="108dp" android:height="108dp" android:viewportWidth="108" android:viewportHeight="108">\n'
            f'    <group android:translateX="{tx:.2f}" android:translateY="{ty:.2f}" android:scaleX="{scale}" android:scaleY="{scale}">\n'
            + drawing_group(None) + '\n    </group>\n</vector>\n')


if __name__ == "__main__":
    # Kör från gen_icon/: skriver icon.svg och ic_launcher_foreground.xml (kopiera till android/app/src/main/res/drawable/)
    open("icon.svg", "w").write(svg(512, pad=0.10))
    open("ic_launcher_foreground.xml", "w").write(vector(0.62))
    print(len(S), "former")
