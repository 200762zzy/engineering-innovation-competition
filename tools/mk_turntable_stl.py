"""原料区转盘 STL 生成器（按 21-…pdf p.4 的官方尺寸）。

官方要求：Φ300 圆盘、总高 80–100 mm、6–10 s/圈、转向随机、到位有误差。

本设计（直连 42 步进，最省事）：
  盘面  : Φ300 × 8 mm，中心凸台 Φ60 × 16，轴孔 Φ8.4
  底座  : 圆筒 Φ160 外 / Φ150 内，高 78 mm，顶部法兰 Φ190
  总高  : 78 + 8 = 86 mm  ✔ 落在 80–100 区间

转速换算：6–10 s/圈 → 6–10 RPM → F6 速度参数 = RPM×10 = 60–100

用法：python tools/mk_turntable_stl.py
"""

import math
import os

OUT = r"cad\turntable"
SEG = 96

R_DISK = 150.0        # 盘面半径 Φ300
T_DISK = 8.0          # 盘面厚
R_BOSS = 30.0         # 中心凸台 Φ60
H_BOSS = 16.0
R_BORE = 4.2          # 轴孔半径 Φ8.4

R_BASE_OUT = 80.0     # 底座外径 Φ160
R_BASE_IN = 75.0      # 底座内径 Φ150
H_BASE = 78.0
R_FLANGE = 95.0       # 顶部法兰 Φ190
T_FLANGE = 6.0


def ring_mesh(r_in, r_out, z0, z1, seg=SEG):
    """圆环柱（可带内孔）：外壁 + 内壁 + 上下环面。"""
    tris = []
    a_out = [(r_out*math.cos(2*math.pi*i/seg), r_out*math.sin(2*math.pi*i/seg)) for i in range(seg)]
    a_in  = [(r_in *math.cos(2*math.pi*i/seg), r_in *math.sin(2*math.pi*i/seg)) for i in range(seg)]

    for i in range(seg):
        j = (i+1) % seg
        ox0, oy0 = a_out[i]; ox1, oy1 = a_out[j]
        ix0, iy0 = a_in[i];  ix1, iy1 = a_in[j]

        # 外壁
        tris.append(((ox0, oy0, z0), (ox1, oy1, z0), (ox1, oy1, z1)))
        tris.append(((ox0, oy0, z0), (ox1, oy1, z1), (ox0, oy0, z1)))
        # 内壁（法线朝内）
        tris.append(((ix0, iy0, z0), (ix1, iy1, z1), (ix1, iy1, z0)))
        tris.append(((ix0, iy0, z0), (ix0, iy0, z1), (ix1, iy1, z1)))
        # 顶环面
        tris.append(((ox0, oy0, z1), (ix0, iy0, z1), (ix1, iy1, z1)))
        tris.append(((ox0, oy0, z1), (ix1, iy1, z1), (ox1, oy1, z1)))
        # 底环面
        tris.append(((ox0, oy0, z0), (ix1, iy1, z0), (ix0, iy0, z0)))
        tris.append(((ox0, oy0, z0), (ox1, oy1, z0), (ix1, iy1, z0)))
    return tris


def disk_solid(r_out, r_in, z0, z1):
    """实心圆盘（中心留孔）：内径填成实心 → 用 r_in=0 时退化为扇形，这里只用于带孔件。"""
    return ring_mesh(r_in, r_out, z0, z1)


def cap_disk(r, z, up=True, seg=SEG):
    """补一个实心圆面（用于封住内孔以外的区域或纯圆盘）。"""
    tris = []
    c = (0.0, 0.0, z)
    pts = [(r*math.cos(2*math.pi*i/seg), r*math.sin(2*math.pi*i/seg)) for i in range(seg)]
    for i in range(seg):
        j = (i+1) % seg
        p0 = (pts[i][0], pts[i][1], z)
        p1 = (pts[j][0], pts[j][1], z)
        tris.append((c, p0, p1) if up else (c, p1, p0))
    return tris


def write_stl(path, tris, name):
    with open(path, "w", encoding="ascii") as f:
        f.write("solid %s\n" % name)
        for t in tris:
            f.write("facet normal 0 0 0\n  outer loop\n")
            for v in t:
                f.write("    vertex %.4f %.4f %.4f\n" % v)
            f.write("  endloop\nendfacet\n")
        f.write("endsolid %s\n" % name)


def build_disk():
    """Φ300 盘面 + 中心凸台，中心留 Φ8.4 轴孔。"""
    tris = []
    tris += ring_mesh(R_BORE, R_DISK, 0.0, T_DISK)              # 盘面环形（带轴孔）
    tris += ring_mesh(R_BORE, R_BOSS, T_DISK, T_DISK + H_BOSS)  # 中心凸台
    return tris


def build_base():
    """底座圆筒 + 顶部法兰（法兰中心留 Φ8.4 让轴穿过）。"""
    tris = []
    tris += ring_mesh(R_BASE_IN, R_BASE_OUT, 0.0, H_BASE - T_FLANGE)
    tris += ring_mesh(R_BORE, R_FLANGE, H_BASE - T_FLANGE, H_BASE)
    tris += ring_mesh(R_BORE, R_BASE_IN, H_BASE - T_FLANGE, H_BASE)   # 法兰内圈补齐
    return tris


def main():
    os.makedirs(OUT, exist_ok=True)
    parts = [
        ("turntable_disk_D300.stl", build_disk(),
         "盘面 Φ300 × %g，凸台 Φ60 × %g，轴孔 Φ8.4" % (T_DISK, H_BOSS)),
        ("turntable_base_H78.stl", build_base(),
         "底座 Φ160 外 / 高 %g，法兰 Φ190" % H_BASE),
    ]
    for name, tris, desc in parts:
        write_stl(os.path.join(OUT, name), tris, name.split('.')[0])
        print("%-28s tris=%5d  %s" % (name, len(tris), desc))

    print()
    print("总高 = %g（底座）+ %g（盘面）= %g mm  → 官方 80–100 mm ✔" % (H_BASE, T_DISK, H_BASE + T_DISK))
    print("转速：6–10 s/圈 = 6–10 RPM，F6 速度参数 = RPM×10 = 60–100（0x003C–0x0064）")


if __name__ == "__main__":
    main()