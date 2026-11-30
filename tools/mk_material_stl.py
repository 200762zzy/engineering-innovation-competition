"""搬运物料 STL 生成器（按官方图 5 尺寸）。

官方规定（21-2027智能+赛道-命题与运行 p.5–6）：
  - 材料：3D 打印 ABS / PLA；尺寸 ≤80 mm；重量 ≤100 g
  - 初赛 6 色各 2 个，同批次三种颜色同形
  - 图 5「初赛的物料形状」标注：顶 Ø30（高 8）、锥台段高 60、底 Ø50（高 8）
    → 总高 76 mm，最大直径 50 mm

剖面（回转体，绕 Z 轴）：
      z=0   r=25   （底面 Ø50）
      z=8   r=25   → 底部圆柱，高 8
      z=68  r=15   → 锥台段，高 60
      z=76  r=15   → 顶部圆柱，高 8

用法：
  python tools/mk_material_stl.py            # 生成官方件
  python tools/mk_material_stl.py --bezier   # 生成直圆柱对照件
"""

import math
import os
import sys

OUT_DIR = r"cad\materials"
SEG = 96

# 官方图 5 尺寸（mm）
D_BOTTOM = 50.0
D_TOP = 30.0
H_CYL = 8.0
H_TAPER = 60.0


def official_profile():
    r0 = D_BOTTOM / 2.0
    r1 = D_TOP / 2.0
    z1 = H_CYL
    z2 = H_CYL + H_TAPER
    z3 = z2 + H_CYL
    return [(0.0, 0.0), (r0, 0.0), (r0, z1), (r1, z2), (r1, z3), (0.0, z3)]


def cylinder_profile(d=50.0, h=76.0):
    r = d / 2.0
    return [(0.0, 0.0), (r, 0.0), (r, h), (0.0, h)]


def revolve(profile, seg=SEG):
    rings = []
    for r, z in profile:
        if r <= 1e-9:
            rings.append([(0.0, 0.0, z)])
        else:
            rings.append([
                (r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z)
                for i in range(seg)
            ])
    tris = []
    for k in range(len(rings) - 1):
        a, b = rings[k], rings[k + 1]
        if len(a) == 1 and len(b) == 1:
            continue
        if len(a) == 1:
            for i in range(seg):
                tris.append((a[0], b[(i + 1) % seg], b[i]))
        elif len(b) == 1:
            for i in range(seg):
                tris.append((a[i], a[(i + 1) % seg], b[0]))
        else:
            for i in range(seg):
                j = (i + 1) % seg
                tris.append((a[i], a[j], b[j]))
                tris.append((a[i], b[j], b[i]))
    return tris


def solid_volume_cm3():
    vb = math.pi * (D_BOTTOM / 2) ** 2 * H_CYL
    vt = math.pi * (D_TOP / 2) ** 2 * H_CYL
    vf = math.pi * H_TAPER / 3.0 * ((D_BOTTOM / 2) ** 2 + (D_BOTTOM / 2) * (D_TOP / 2) + (D_TOP / 2) ** 2)
    return (vb + vt + vf) / 1000.0


def write_stl(path, tris, name):
    with open(path, "w", encoding="ascii") as f:
        f.write("solid %s\n" % name)
        for t in tris:
            f.write("facet normal 0 0 0\n  outer loop\n")
            for v in t:
                f.write("    vertex %.4f %.4f %.4f\n" % v)
            f.write("  endloop\nendfacet\n")
        f.write("endsolid %s\n" % name)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    use_cyl = "--bezier" in sys.argv
    prof = cylinder_profile() if use_cyl else official_profile()
    name = "material_cylinder_D50H76.stl" if use_cyl else "material_official_D50-30_H76.stl"
    tris = revolve(prof)
    write_stl(os.path.join(OUT_DIR, name), tris, "material")
    print("%s  tris=%d" % (name, len(tris)))

    vol = solid_volume_cm3()
    print("实心体积 ≈ %.1f cm3，实心重 ≈ %.0f g（PLA 1.24 g/cm3）" % (vol, vol * 1.24))
    print()
    print("按 2 圈壁厚估算成品重量：")
    for infill in (15, 30, 50, 70):
        shell = 12.0          # 外壳约 12 g
        g = shell + (vol - 9.7) * infill / 100.0 * 1.24
        print("  填充 %2d%% → ≈ %3.0f g" % (infill, g))
    print()
    print("官方上限 100 g；建议 50%%—70%%，落在 60—90 g，接近真品手感。")


if __name__ == "__main__":
    main()