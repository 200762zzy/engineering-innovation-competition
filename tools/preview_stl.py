"""把 STL 渲染成等轴测预览图，用于肉眼确认几何是否合理。"""
import math
import os
import sys
from PIL import Image, ImageDraw

STL = sys.argv[1] if len(sys.argv) > 1 else r"F:\Engineering Innovation Competition\cad\jig_corner_clamp.stl"
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.splitext(STL)[0] + "_preview.png"

tris = []
cur = []
with open(STL, "r", encoding="ascii") as f:
    for line in f:
        s = line.strip()
        if s.startswith("vertex"):
            _, x, y, z = s.split()
            cur.append((float(x), float(y), float(z)))
            if len(cur) == 3:
                tris.append(tuple(cur))
                cur = []

print("triangles:", len(tris))
xs = [v[0] for t in tris for v in t]
ys = [v[1] for t in tris for v in t]
zs = [v[2] for t in tris for v in t]
print("bbox: x %.1f..%.1f  y %.1f..%.1f  z %.1f..%.1f" % (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)))

W = H = 900
c30, s30 = math.cos(math.radians(30)), math.sin(math.radians(30))

def project(p):
    x, y, z = p
    return ((x - y) * c30, (x + y) * s30 - z)

proj = [tuple(project(v) for v in t) for t in tris]
px = [p[0] for t in proj for p in t]
py = [p[1] for t in proj for p in t]
sx = (W - 80) / (max(px) - min(px))
sy = (H - 80) / (max(py) - min(py))
s = min(sx, sy)
ox = W / 2 - (max(px) + min(px)) / 2 * s
oy = H / 2 + (max(py) + min(py)) / 2 * s

def to_screen(p):
    return (p[0] * s + ox, -p[1] * s + oy)

light = (-0.4, 0.55, 0.75)
ln = math.sqrt(sum(c * c for c in light))
light = tuple(c / ln for c in light)

order = []
for i, t in enumerate(tris):
    a, b, c = t
    u = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    v = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
    n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    nl = math.sqrt(sum(c2 * c2 for c2 in n)) or 1.0
    n = tuple(c2 / nl for c2 in n)
    shade = max(0.0, sum(n[k] * light[k] for k in range(3)))
    depth = (a[0] + b[0] + c[0]) + (a[1] + b[1] + c[1]) + (a[2] + b[2] + c[2])
    order.append((depth, i, shade))

order.sort()
img = Image.new("RGB", (W, H), (250, 250, 252))
d = ImageDraw.Draw(img)
for _, i, shade in order:
    pts = [to_screen(p) for p in proj[i]]
    c = int(60 + 175 * shade)
    d.polygon(pts, fill=(c, int(c * 0.97), int(c * 0.9)), outline=(40, 40, 45))
d.text((14, 12), os.path.basename(STL) + "   bbox %dx%dx%d mm" % (max(xs)-min(xs), max(ys)-min(ys), max(zs)-min(zs)), fill=(20, 20, 20))
img.save(OUT)
print("saved", OUT)