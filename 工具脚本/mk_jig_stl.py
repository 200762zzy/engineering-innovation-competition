"""尺寸检具角接头 STL 生成器。

产出 `三维设计/jig_corner_clamp.stl`：三通套（沿 X/Y/Z 三个方向的方管交汇），
内腔 20.6 mm 见方，配 20 mm 见方的木条或 2020 铝型材。

纯盒子拼合，不做布尔运算；各臂在角部相互重叠，切片软件会当作一体。
用法：python 工具脚本/mk_jig_stl.py
"""

O = 24.6   # 外套外形（mm）
W = 2.0    # 壁厚
I = O - 2 * W
L = 60.0   # 单臂长


def box(x0, y0, z0, dx, dy, dz):
    x1, y1, z1 = x0 + dx, y0 + dy, z0 + dz
    p000 = (x0, y0, z0); p100 = (x1, y0, z0); p110 = (x1, y1, z0); p010 = (x0, y1, z0)
    p001 = (x0, y0, z1); p101 = (x1, y0, z1); p111 = (x1, y1, z1); p011 = (x0, y1, z1)
    return [
        (p000, p010, p110), (p000, p110, p100),   # -Z
        (p001, p101, p111), (p001, p111, p011),   # +Z
        (p000, p100, p101), (p000, p101, p001),   # -Y
        (p010, p011, p111), (p010, p111, p110),   # +Y
        (p000, p001, p011), (p000, p011, p010),   # -X
        (p100, p110, p111), (p100, p111, p101),   # +X
    ]


parts = []
# 沿 X 的方管
parts.extend(box(0, 0, 0, L, W, O))
parts.extend(box(0, O - W, 0, L, W, O))
parts.extend(box(0, W, 0, L, I, W))
parts.extend(box(0, W, O - W, L, I, W))
# 沿 Y 的方管
parts.extend(box(0, 0, 0, W, L, O))
parts.extend(box(O - W, 0, 0, W, L, O))
parts.extend(box(W, 0, 0, I, L, W))
parts.extend(box(W, 0, O - W, I, L, W))
# 沿 Z 的方管
parts.extend(box(0, 0, 0, W, O, L))
parts.extend(box(O - W, 0, 0, W, O, L))
parts.extend(box(W, 0, 0, I, W, L))
parts.extend(box(W, O - W, 0, I, W, L))

out = r"三维设计\jig_corner_clamp.stl"
with open(out, "w", encoding="ascii") as f:
    f.write("solid jig_corner\n")
    for tri in parts:
        f.write("facet normal 0 0 0\n  outer loop\n")
        for v in tri:
            f.write("    vertex %.4f %.4f %.4f\n" % v)
        f.write("  endloop\nendfacet\n")
    f.write("endsolid jig_corner\n")

print("triangles:", len(parts))
print("outer size: %.1f x %.1f x %.1f mm" % (L, O, O))
print("inner bore: %.1f mm square" % I)
print("wrote", out)