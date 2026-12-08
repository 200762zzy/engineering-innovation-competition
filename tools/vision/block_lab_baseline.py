#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""物块 LAB 分割 + 底面圆心定位基线（PC 端原型）

用途
----
物料/相机到货前，用合成图把「背景差分分割 → 剪影 → 台面圆心」这条链跑通，
并量化不同颜色、俯角、分辨率、照度下能到多少精度；到货后同一份代码
用 --image 直接跑真实照片。

输出什么
--------
**底面圆心**（回转体轴线与台面的交点），不是顶面 Ø30 的圆心。
抓取时机械臂要落到台面坐标系里，而顶面比台面高 76 mm，斜视下顶面圆心
投影会有 76·tanθ 的系统偏移（30° 时约 44 mm），必须用底面圆心。

两种定位模式
------------
A circle  （俯角不可观测，θ≲10°）：剪影近似为一个圆，直接取外接框中心。
B geometry（θ≳10°）：用剪影上下极值 D + 已知 Ø30/Ø50/76 mm 反解俯角 θ，
  再由 `底面圆心 = 轮廓底端 − b₂·cosθ` 求 y。只用剪影几何，不看亮度，
  所以对反光、黑色件、明暗过渡都稳。

判色
----
在剪影内取最亮 30% 的像素，取 LAB 的 a/b 均值，与 6 个参考色做最近邻；
`--color` 可把候选色限定为一个子集（用于现场已知当前批次颜色的场景）。

用法
----
    python block_lab_baseline.py --bench --save-png bench.png
    python block_lab_baseline.py --image a.jpg --probe
    python block_lab_baseline.py --image a.jpg --color red --mm-per-px 0.35 --save-png out.png

依赖
----
    numpy, opencv-python（或 MaixPy 内置 cv2）
对照
----
    docs/21-物块识别-工作距离与视场核算.md
"""
from __future__ import annotations

import argparse
import math
import sys
from collections import defaultdict

import cv2
import numpy as np

MM_TOP_D, MM_BOT_D, MM_H = 30.0, 50.0, 76.0   # 21 p.5 图 5

PALETTE = {
    "red": (40, 40, 200),
    "yellow": (40, 210, 240),
    "blue": (200, 60, 40),
    "green": (60, 170, 60),
    "black": (28, 28, 28),
    "lightblue": (235, 190, 150),
}
COLOR_ID = {"red": 1, "yellow": 2, "blue": 3, "green": 4, "black": 5, "lightblue": 6}
REF_LAB = {n: cv2.cvtColor(np.uint8([[c]]), cv2.COLOR_BGR2LAB)[0, 0].astype(np.float32)
           for n, c in PALETTE.items()}


# ============================== 合成渲染 ==============================
def _ellipse_pts(cx, cy, a, b, n=72):
    t = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return np.stack([cx + a * np.cos(t), cy + b * np.sin(t)], axis=1)


def render(color, cx, cy, mm_per_px, tilt_deg, gain=1.0,
           size=(640, 480), bg_lum=205, seed=0):
    """渲染 76mm 回转体，返回 (img, gt)。gt = 顶面圆心。"""
    rng = np.random.default_rng(seed)
    W, H = size
    k = mm_per_px
    th = math.radians(tilt_deg)
    c, s = max(math.cos(th), 0.02), math.sin(th)

    a1 = (MM_TOP_D / 2) / k
    a2 = (MM_BOT_D / 2) / k
    dy = (MM_H / k) * s

    yy = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None, None]
    img = np.full((H, W, 3), float(bg_lum), np.float32) * (1.0 - 0.06 * yy)

    # 轮廓 = 上下两个椭圆的凸包（= 回转体真实剪影）
    pts = np.vstack([_ellipse_pts(cx, cy, a1, a1 * c),
                     _ellipse_pts(cx, cy + dy, a2, a2 * c)])
    body = np.zeros((H, W), np.uint8)
    cv2.fillPoly(body, [cv2.convexHull(pts.astype(np.int32))], 255)

    col = np.array(color, np.float32)
    grad = np.linspace(1.0, 0.62, H, dtype=np.float32)[:, None, None]
    img = np.where(body[..., None] > 0,
                   np.broadcast_to(col[None, None, :] * grad, (H, W, 3)), img)

    # 顶面：水平面受顶光更强（黑色件主要靠这点反光）
    topm = np.zeros((H, W), np.uint8)
    cv2.fillPoly(topm, [cv2.convexHull(
        _ellipse_pts(cx, cy, a1, a1 * c).astype(np.int32))], 255)
    fac = 1.9 if float(col.max()) < 60 else 1.15
    img = np.where(topm[..., None] > 0,
                   np.broadcast_to(col[None, None, :] * fac, (H, W, 3)), img)

    img = cv2.GaussianBlur(img, (0, 0), 0.6) * gain
    img = img + rng.normal(0.0, 1.6, img.shape)
    return np.clip(img, 0, 255).astype(np.uint8), (float(cx), float(cy + dy))


# ============================== 分割 ==============================
def _bg_lab(lab, band=0.08):
    """用画面四周一圈像素估计背景色（物体在中间时成立）。"""
    H, W = lab.shape[:2]
    b = max(4, int(min(H, W) * band))
    border = np.concatenate([lab[:b].reshape(-1, 3), lab[-b:].reshape(-1, 3),
                             lab[:, :b].reshape(-1, 3), lab[:, -b:].reshape(-1, 3)])
    return np.median(border, axis=0)


def segment(img, thr=20.0):
    """剪影 = 与背景色差 > thr 的像素（对黑色件同样有效）。"""
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
    bg = _bg_lab(lab)
    d = lab - bg[None, None, :]
    d[..., 0] *= 0.8                     # L 权重降一点，避免阴影/反光主导
    dist = np.linalg.norm(d, axis=2)
    return (dist > thr).astype(np.uint8) * 255, lab


def classify(lab, mask, allowed_colors=None):
    """在给定区域内取顶面(最亮 30%)的 a/b 均值判色。"""
    refs = ({n: r for n, r in REF_LAB.items() if n in allowed_colors}
            if allowed_colors else REF_LAB)
    L = lab[..., 0]
    v = L[mask > 0]
    if v.size == 0:
        return None, 1e9, 0.0
    thr = np.percentile(v, 70)
    sel = (mask > 0) & (L >= thr)
    a = float(lab[..., 1][sel].mean()) - 128.0
    b = float(lab[..., 2][sel].mean()) - 128.0
    lm = float(L[sel].mean())
    chroma = math.hypot(a, b)
    best_n, best_d = None, 1e9
    for n, r in refs.items():
        d = math.hypot(a - (r[1] - 128.0), b - (r[2] - 128.0))
        if d < best_d:
            best_n, best_d = n, d
    if chroma < 8.0 and lm > 120.0:      # 发白/过曝，判不出颜色
        best_n = "unknown"
    return best_n, best_d, chroma


def _fit_tilt(D, a1, a2, h):
    """由轮廓极值 D 反解俯角 θ 与顶面圆心相对轮廓顶端的偏移。

    前向模型：D(θ) = (dy + a2·cosθ) - min(-a1·cosθ, dy - a2·cosθ),  dy = h·sinθ
    注意：θ 在 0~10° 之间 D 几乎不变（正对时看到的就是底面圆），
    这一带单靠剪影无法定出顶面圆心，返回 degenerate=True 交给亮面法。
    """
    th = np.radians(np.arange(0.0, 70.0001, 0.25))
    dy = h * np.sin(th)
    c = np.cos(th)
    Dm = (dy + a2 * c) - np.minimum(-a1 * c, dy - a2 * c)
    dmin = float(Dm.min())
    degenerate = bool(D <= dmin * 1.015)
    if degenerate:
        i = 0
    else:
        i = int(np.argmin(np.abs(Dm - D)))
    t, d, cc = float(th[i]), float(dy[i]), float(c[i])
    return t, min(-a1 * cc, d - a2 * cc), degenerate


def detect(img, mm_per_px, allowed_colors=None, min_area_mm2=120.0):
    """返回台面(底面圆)中心 —— 抓取要用的就是物料在台面上的 XY。

    allowed_colors: None 表示六色全开；给列表（如 ["red"]）时只在候选色里判，
    用于现场已知批次的场合。注意它不是面积参数，面积用 min_area_mm2。
    """
    H, W = img.shape[:2]
    min_area_px = min_area_mm2 / (mm_per_px ** 2)
    ko, kc = np.ones((3, 3), np.uint8), np.ones((7, 7), np.uint8)

    mask, lab = segment(img)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, ko)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kc)
    cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    cand = [c for c in cnts if cv2.contourArea(c) >= min_area_px]
    if not cand:
        return None

    # 按面积从大到小，取第一个「判色落在允许集合内」的连通域
    cand.sort(key=cv2.contourArea, reverse=True)
    c = comp = None
    name = cdist = chroma = None
    for cc_ in cand[:4]:
        m = np.zeros((H, W), np.uint8)
        cv2.drawContours(m, [cc_], -1, 255, -1)
        n_, d_, ch_ = classify(lab, m, allowed_colors)
        # 给了候选集时还要看"像不像"：最近色距离 > 45 就当没认出来，
        # 否则把蓝色块限定成只认红色时会被硬判成红色。
        if (not allowed_colors
                or (n_ in allowed_colors and d_ <= 45.0)):
            c, comp, name, cdist, chroma = cc_, m, n_, d_, ch_
            break
    if c is None:
        return None

    k = mm_per_px
    a1, a2 = (MM_TOP_D / 2) / k, (MM_BOT_D / 2) / k
    x, y, w, hb = cv2.boundingRect(c)
    y_min, y_max = float(y), float(y + hb - 1)
    D = max(y_max - y_min, 1.0)

    tilt, _, degenerate = _fit_tilt(D, a1, a2, MM_H / k)
    cx = x + (w - 1) / 2.0
    if degenerate:
        cy = (y_min + y_max) / 2.0          # 正对时看到的是底面圆，取其圆心
    else:
        cy = y_max - a2 * math.cos(tilt)    # 底面圆心 = 轮廓底端 - 短半轴

    return {
        "color": name, "id": COLOR_ID.get(name, 0),
        "color_dist": cdist, "chroma": chroma,
        "cx": cx, "cy": cy, "tilt_deg": math.degrees(tilt),
        "method": "circle" if degenerate else "geometry",
        "bbox": (x, y, w, hb), "area_px": float(cv2.contourArea(c)),
    }


# ============================== 基准 ==============================
def _extent_mm(tilt_deg):
    """76mm 回转体在图像中的竖直投影高度（mm）。

    剪影上端 = 顶面椭圆的远侧边缘  -a1·cosθ
    剪影下端 = 底面椭圆的近侧边缘   h·sinθ + a2·cosθ
    （θ>7.5° 时上端由顶面椭圆决定；θ≈0 时就是底面直径 50mm）
    """
    th = math.radians(tilt_deg)
    if tilt_deg < 7.5:
        return MM_BOT_D
    return MM_H * math.sin(th) + (MM_TOP_D + MM_BOT_D) / 2.0 * math.cos(th)


def _place_cy(height, k, tilt_deg):
    """把剪影竖直居中时的「顶面圆心」行坐标，保证上下都不裁切。"""
    th = math.radians(tilt_deg)
    dy = MM_H * math.sin(th) / k
    a1, a2 = (MM_TOP_D / 2) / k, (MM_BOT_D / 2) / k
    top_off = -a1 * math.cos(th)
    bot_off = dy + a2 * math.cos(th)
    return height / 2.0 - (top_off + bot_off) / 2.0


def bench(width=640, height=480, tilts=(0, 15, 30, 45),
          scales=(0.25, 0.35, 0.45), gains=(1.0, 0.75, 0.55),
          label="", margin=0.92, verbose=True):
    """合成基准。装不进画面的组合记为 skip，不算 miss（诚实统计）。"""
    size = (width, height)
    rows = []
    for name in PALETTE:
        for t in tilts:
            for k in scales:
                for g in gains:
                    need_px = _extent_mm(t) / k
                    if need_px > height * margin:
                        rows.append(dict(c=name, t=t, k=k, g=g, hit=False,
                                         ok=False, e=np.nan, mm=np.nan,
                                         m="skip", skip=True))
                        continue
                    img, gt = render(PALETTE[name], width / 2.0,
                                     _place_cy(height, k, t), k, t, g,
                                     size=size,
                                     seed=int(t * 10 + k * 100 + g * 1000))
                    r = detect(img, k)
                    if r is None:
                        rows.append(dict(c=name, t=t, k=k, g=g, hit=False,
                                         ok=False, e=np.nan, mm=np.nan, m="-",
                                         skip=False))
                        continue
                    e = math.hypot(r["cx"] - gt[0], r["cy"] - gt[1])
                    rows.append(dict(c=name, t=t, k=k, g=g, hit=True,
                                     ok=(r["color"] == name), e=e, mm=e * k,
                                     m=r["method"], skip=False))

    run = [r for r in rows if not r["skip"]]
    n = len(run)
    hit = [r for r in run if r["hit"]]
    e = np.array([r["e"] for r in hit]) if hit else np.array([np.nan])
    mm = np.array([r["mm"] for r in hit]) if hit else np.array([np.nan])
    colok = sum(1 for r in hit if r["ok"])

    if verbose:
        print(f"\n=== 合成基准 {label}：{n} 张可容纳"
              f"（6 色 × 俯角{list(tilts)} × {list(scales)} mm/px × 照度{list(gains)}）"
              f"，另有 {len(rows)-n} 张因画面装不下跳过 ===")
        print(f"  真值 = 物料在台面上的底面圆心（抓取要用的点）")
        print(f"检出率        {len(hit)/max(n,1):6.1%}")
        print(f"颜色正确率    {colok/len(hit):6.1%}" if hit else "颜色正确率      n/a")
        print(f"圆心误差      均值 {e.mean():5.2f}px = {mm.mean():4.2f}mm   "
              f"P95 {np.percentile(e,95):5.2f}px = "
              f"{np.percentile(mm,95):4.2f}mm   最大 {mm.max():4.2f}mm\n")
        print("按俯角：      检出    均值(px)   标准差   P95(px)   P95(mm)   均值(mm)")
        for t in tilts:
            sub = [r for r in run if r["t"] == t]
            s_ = [r for r in sub if r["hit"]]
            if not s_:
                print(f"  {t:>3}°   跳过（{width}x{height} 装不下）"); continue
            ee = np.array([r["e"] for r in s_])
            mom = np.array([r["mm"] for r in s_])
            print(f"  {t:>3}° {len(s_)/len(sub):7.1%}  {ee.mean():7.2f}  {ee.std():6.2f}"
                  f"  {np.percentile(ee,95):7.2f}  {np.percentile(mom,95):8.2f}"
                  f"  {mom.mean():8.2f}")
        print("\n按颜色：      检出   色准   均值(px)  P95(px)")
        for name in PALETTE:
            sub = [r for r in run if r["c"] == name]
            s_ = [r for r in sub if r["hit"]]
            if not s_:
                print(f"  {name:<10} 全灭"); continue
            ee = np.array([r["e"] for r in s_])
            print(f"  {name:<10} {len(s_)/len(sub):5.1%}  "
                  f"{sum(1 for r in s_ if r['ok'])/len(s_):5.1%}  "
                  f"{ee.mean():7.2f}  {np.percentile(ee,95):7.2f}")

    return rows


def bench_all(save_png=None, json_path=None, verbose=True):
    """两套分辨率各跑一遍：部署用的 320x240 和对照用的 640x480。"""
    presets = [
        ("320x240（部署分辨率）", 320, 240, (0, 15, 30)),
        ("640x480（对照分辨率）", 640, 480, (0, 15, 30, 45)),
    ]
    out = {}
    for label, w, h, tilts in presets:
        rows = bench(w, h, tilts, label=label, verbose=verbose)
        out[f"{w}x{h}"] = rows
        if verbose:
            _dump_failed_colors(rows, label)

    if save_png:
        tiles = []
        for name in PALETTE:
            row = []
            for t in (0, 15, 30):
                img, gt = render(PALETTE[name], 160, _place_cy(240, 0.35, t),
                                 0.35, t, 1.0, size=(320, 240), seed=7)
                r = detect(img, 0.35)
                vis = img.copy()
                cv2.drawMarker(vis, (int(gt[0]), int(gt[1])), (0, 255, 255),
                               cv2.MARKER_CROSS, 14, 1)
                if r:
                    x, y, w_, h_ = r["bbox"]
                    cv2.rectangle(vis, (x, y), (x + w_, y + h_), (140, 140, 140), 1)
                    cv2.drawMarker(vis, (int(r["cx"]), int(r["cy"])), (255, 0, 0),
                                   cv2.MARKER_CROSS, 9, 2)
                    ee = math.hypot(r["cx"] - gt[0], r["cy"] - gt[1])
                    cv2.putText(vis, f'{r["color"]} {ee:.1f}px', (5, 16),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 0, 0), 1)
                else:
                    cv2.putText(vis, "MISS", (5, 16), cv2.FONT_HERSHEY_SIMPLEX,
                                0.55, (0, 0, 255), 1)
                row.append(vis)
            tiles.append(np.hstack(row))
        cv2.imwrite(save_png, np.vstack(tiles))
        if verbose:
            print(f"\n可视化已保存：{save_png}")

    if json_path:
        import json
        clean = {k: [{kk: (None if isinstance(vv, float) and math.isnan(vv) else vv)
                      for kk, vv in r.items()} for r in v]
                 for k, v in out.items()}
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(clean, f, ensure_ascii=False, indent=1)
        if verbose:
            print(f"原始结果已保存：{json_path}")
    return out


def _dump_failed_colors(rows, label=""):
    hit = [r for r in rows if r["hit"]]
    bad = [r for r in hit if not r["ok"]]
    if not bad:
        print(f"  （{label} 无判色错误）")
        return
    print(f"\n判色错误 {len(bad)} 张（{label}）：")
    for r in bad[:10]:
        print(f"  真值={r['c']:<10} 俯角={r['t']:>2}° mm/px={r['k']} 照度=×{r['g']}")


def probe(path):
    img = cv2.imread(path)
    if img is None:
        sys.exit(f"读不到图片：{path}")
    h, w = img.shape[:2]
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    sub = lab[h // 3:2 * h // 3, w // 3:2 * w // 3]
    print(f"{path}  {w}x{h}")
    print(f"中心 1/3 区域均值：L={sub[...,0].mean():.1f} "
          f"A={sub[...,1].mean():.1f} B={sub[...,2].mean():.1f}")
    print("（MaixPy find_blobs 的 thresholds 用 L/A/B 区间，不是 HSV）")
    for name, r in REF_LAB.items():
        print(f"  参考 {name:<10} L={r[0]:5.1f} A={r[1]:5.1f} B={r[2]:5.1f}")


def main():
    ap = argparse.ArgumentParser(description="物块 LAB 分割 + 底面圆心定位基线")
    ap.add_argument("--bench", action="store_true",
                    help="跑合成基准（默认 320x240 与 640x480 两套）")
    ap.add_argument("--bench-w", type=int, default=None)
    ap.add_argument("--bench-h", type=int, default=None)
    ap.add_argument("--tilts", default=None, help="如 0,15,30")
    ap.add_argument("--scales", default=None, help="如 0.25,0.35,0.45")
    ap.add_argument("--gains", default=None, help="如 1.0,0.75,0.55")
    ap.add_argument("--json", help="把逐张原始结果写成 json")
    ap.add_argument("--image")
    ap.add_argument("--color")
    ap.add_argument("--mm-per-px", type=float, default=0.35)
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--save-png")
    a = ap.parse_args()

    if a.bench:
        if a.bench_w:
            kw = {}
            if a.tilts:
                kw["tilts"] = tuple(float(x) for x in a.tilts.split(","))
            if a.scales:
                kw["scales"] = tuple(float(x) for x in a.scales.split(","))
            if a.gains:
                kw["gains"] = tuple(float(x) for x in a.gains.split(","))
            bench(a.bench_w, a.bench_h or 240, label="自定义", **kw)
        else:
            bench_all(a.save_png, a.json)
    elif a.image:
        if a.probe:
            probe(a.image); return
        img = cv2.imread(a.image)
        if img is None:
            sys.exit(f"读不到图片：{a.image}")
        r = detect(img, a.mm_per_px, allowed_colors=([a.color] if a.color else None))
        if not r:
            print("未检出"); return
        print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()})
        vis = img.copy()
        cv2.drawMarker(vis, (int(r["cx"]), int(r["cy"])), (255, 0, 0),
                       cv2.MARKER_CROSS, 12, 2)
        if a.save_png:
            cv2.imwrite(a.save_png, vis); print(f"已保存 {a.save_png}")
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
