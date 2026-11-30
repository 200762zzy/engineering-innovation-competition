"""搬运物料 STL 生成器（回转体版）。

官方约束（21-2027智能+赛道-命题与运行 p.5）：
  - 材料：3D 打印 ABS / PLA
  - 尺寸：≤80 mm；重量：≤100 g（备赛资料提到实际在 40—100 g 区间）
  - 初赛 6 色各 2 个，同批次三种颜色使用同一种形状

形状判断依据：
  - 色环直径以「物料最大直径 φ」为基准推算（1 环 = φ+3，2 环 = φ1+5 …），
    说明物料是回转体；
  - 备赛资料明确表述为「六种颜色的回转体物料」。

本脚本按回转体建模：圆柱 + 上下倒角（便于夹爪导向），生成三种候选：
  revolved  带 3 mm 倒角的圆柱（推荐，最接近"回转体"）
  cylinder  直角圆柱
  cube      正方体（备用对照）

用法：
  python tools/mk_material_stl.py           # 默认 D60 × H60
  python tools/mk_material_stl.py 70 70 4   # 直径 70、高 70、倒角 4
"""

import math
import os
import sys

OUT_DIR = r"cad\materials"
SEG = 64


def revolve(profile, seg=SEG):
    """把 (r, z) 折线绕 Z 轴回转成实体。首尾点 r=0 时自动生成三角扇。"""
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


def profile_chamfered(d, h, c):
    r = d / 2.0
    c = min(c, h / 2.0 - 0.1, r - 0.1)
    return [(0.0, 0.0), (r - c, 0.0), (r, c), (r, h - c), (r - c, h), (0.0, h)]


def profile_straight(d, h):
    r = d / 2.0
    return [(0.0, 0.0), (r, 0.0), (r, h), (0.0, h)]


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
    d = float(sys.argv[1]) if len(sys.argv) > 1 else 60.0
    h = float(sys.argv[2]) if len(sys.argv) > 2 else 60.0
    c = float(sys.argv[3]) if len(sys.argv) > 3 else 3.0
    if max(d, h) > 80:
        print("警告：超过 80 mm 上限")
    os.makedirs(OUT_DIR, exist_ok=True)

    vol_rev = math.pi * (d / 2.0) ** 2 * h / 1000.0          # cm3
    jobs = [
        ("material_revolved_D%gH%g_c%g.stl" % (d, h, c), revolve(profile_chamfered(d, h, c)), vol_rev),
        ("material_cylinder_D%gH%g.stl" % (d, h), revolve(profile_straight(d, h)), vol_rev),
    ]
    for name, tris, vol in jobs:
        write_stl(os.path.join(OUT_DIR, name), tris, "material")
        print("%-38s tris=%4d  实心体积≈%5.0f cm3  实心≈%4.0f g  10%%填充≈%3.0f g"
              % (name, len(tris), vol, vol * 1.24, vol * 0.22 * 1.24))

    print()
    print("重量目标 40—100 g：0.2 mm 层高、2 圈壁厚、填充 15%%—50%%。")
    print("打完务必称重；偏轻就把填充提到 30%%—50%%，偏重降回 15%。")


if __name__ == "__main__":
    main()