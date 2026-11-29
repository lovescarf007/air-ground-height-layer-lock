#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R3+R10 稿① · L3 图像级回流脚本（供 4090 执行）。

把 L2 双盲细胞从**几何判定**升级为**图像级渲染复核**：
  - 几何 L2（ours）：走 feasibility_gate 限高硬边界 + 死区闭式（本机已验证，L1）。
  - 图像 L2（4090）：在 CarlaAir / 3DGS 渲染同一场景，取语义遮挡图，
    判定每个细胞在成像上是否真的不可见；与几何 L2 对齐，封死
    "几何可见但成像不可见"的漏洞 —— 这是 C4「Δ 双机制」升 [图像级] 的关键。

运行环境：需 4090 侧已部署渲染后端 carlaair_render（本机无 GPU，仅语法/逻辑校验）。
占位归还：<<NEED-L3-02>>(图像级Δ) / <<NEED-L3-13>>(envelope 图像级) / <<NEED-L3-01>>(Abstract 数字)。
"""
from __future__ import annotations
import os, sys, json, csv, math
import numpy as np

def _D(*parts):
    """Release-tree data root (the development tree uses a different folder name)."""
    _root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for _c in (os.path.join(_root, "results", *parts),
               os.path.join(_root, "results", "provenance", *parts),
               os.path.join(_root, *parts)):
        if os.path.exists(_c):
            return _c
    return os.path.join(_root, "results", *parts)


HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from feasibility_gate import GateParams, judge   # 限高硬边界 truth source

# ---- L3 渲染后端（4090 侧提供；本机为占位 import）----
try:
    from carlaair_render import render_scene, semantic_occlusion_map  # type: ignore
    L3_AVAILABLE = True
except Exception:
    L3_AVAILABLE = False

# 包络最小判别集（对应 <<NEED-L3-15>>：3 格独立 40 场景）
SCENARIOS = [
    dict(tag="L3-15-a", ceiling=8.0,  density="medium", z_t=5.0,  n=40),
    dict(tag="L3-15-b", ceiling=20.0, density="medium", z_t=10.0, n=40),
    dict(tag="L3-15-c", ceiling=20.0, density="medium", z_t=15.0, n=40),
]

DEAD_MARGIN = 2.0      # B7 死区半宽
FOV_HALF = 30.0
UAV_H_MIN = 1.0
OUT = _D("l3_render")
os.makedirs(OUT, exist_ok=True)


def _find_env():
    for p in [_D("multiscene_envelope.json"),
              _D("multiscene_envelope.json")]:
        if os.path.isfile(p):
            return p
    return None


# --------------------------------------------------------------------------- #
def bar_cells(xt, yt, zt, n_cells=None):
    """竖向条带目标细胞（与 L1 envelope 同形）。"""
    if n_cells is None:
        n_cells = max(3, int(zt / 1.5) + 1)
    return [(xt, yt, float(z)) for z in
            [0.3 + (zt - 0.3) * i / (n_cells - 1) for i in range(n_cells)]]


def geometric_L2(ceiling, z_t, density="medium"):
    """几何 L2 双盲占比——直接查金标准 envelope（与 L1 证据同源，避免重算玩具模型）。

    ★ 口径铁律（2026-09-21 勘误，防混淆关键）：L2 ≡ 1 − U，U = 最优可行站位并集覆盖率 C_B。
    故 geom_L2 = 1 − C_B_stats.mean（精确恒等式，无需任何独立性假设）。
    历史上写过的 (1−C_bar_A)(1−C_bar_B) 乘积、Fréchet 下界均已作废，禁止复用。
    三格金标准自检值：ceil8/z5→0.3986, ceil20/z10→0.0462, ceil20/z15→0.8851。"""
    env = _find_env()
    if not env:
        return None
    d = json.load(open(env, encoding="utf-8"))
    R = d["results"]
    key = "ceil%d_%s" % (int(ceiling) if ceiling > 0 else 0, density)
    if key not in R:
        key = "ceil0_%s" % density          # 回退开放空域
    by_z = R[key]["by_z"]
    zk = str(float(z_t))
    if zk not in by_z:
        zk = min(by_z.keys(), key=lambda k: abs(float(k) - z_t))
    cB = by_z[zk]["L1"]["C_B_stats"]["mean"]   # 最优可行站位并集覆盖率（best feasible U）
    return float(1.0 - cB)


def rendered_L2(scene):
    """图像级 L2：渲染场景 → 语义遮挡图 → 逐细胞成像可见性。
    仅 4090 侧（L3_AVAILABLE=True）可调。本机返回 None 以示待回填。"""
    if not L3_AVAILABLE:
        return None
    rows = []
    for i in range(scene["n"]):
        # ★ 站位对齐（见 doc §1.4）：渲染必须来自「几何最优可行站位」h_u*，
        # 否则 render_L2 不可与 geom_L2 = 1 - C_B 直接比。后端可忽略此参改用
        # 自身从 envelope 读出的 per-scene best feasible h_u；此处给解析下界
        # h_u* = z_t / β，β 取 [0.50,0.75) 中点 0.625。
        hu_star = scene["z_t"] / 0.625
        img = render_scene(ceiling=scene["ceiling"], density=scene["density"],
                           z_t=scene["z_t"], scene_idx=i, h_u=hu_star)
        occ = semantic_occlusion_map(img)          # dict: cell_idx -> visible(bool)
        cells = bar_cells(0.0, 0.0, scene["z_t"])
        gL2 = geometric_L2(scene["ceiling"], scene["z_t"], scene["density"])
        rL2 = 1.0 - sum(1 for v in occ.values() if v) / max(1, len(occ))
        rows.append(dict(scene_idx=i, geom_L2=round(gL2, 4),
                         render_L2=round(rL2, 4), diff=round(rL2 - gL2, 4)))
    return rows


def main():
    if not L3_AVAILABLE:
        print("=== L3 渲染后端未检测到（本机无 GPU，仅规格校验通过）===")
        print("本脚本在 4090 侧运行步骤：")
        print("  1) 部署 carlaair_render.render_scene / semantic_occlusion_map；")
        print("  2) 对 SCENARIOS 三格每格独立渲染 n=40 场景；")
        print("  3) 逐细胞取成像可见性，算 render_L2，与 geometric_L2 对齐；")
        print("  4) 产出 blind_band_<tag>.png 热力图 + l3_vs_geom.csv；")
        print("  5) 回填 <<NEED-L3-02>>(图像级Δ) / <<NEED-L3-13>> / <<NEED-L3-01>>。")
        print("几何 L2 自检（不需 GPU）：")
        for s in SCENARIOS:
            g = geometric_L2(s["ceiling"], s["z_t"])
            print("  %-8s ceiling=%.0f z_t=%.1f → 几何 L2=%.3f"
                  % (s["tag"], s["ceiling"], s["z_t"], g if g is not None else float('nan')))
        return 0

    all_rows = []
    for s in SCENARIOS:
        rows = rendered_L2(s)
        if rows is None:
            continue
        with open(os.path.join(OUT, "l3_vs_geom_%s.csv" % s["tag"]), "w",
                  newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["scene_idx", "geom_L2", "render_L2", "diff"])
            w.writerows([[r["scene_idx"], r["geom_L2"], r["render_L2"], r["diff"]]
                         for r in rows])
        all_rows.extend(rows)
    summary = dict(kind="R3+R10_L3_render", n_scenes=len(all_rows),
                   scenarios=[s["tag"] for s in SCENARIOS],
                   mean_diff=round(sum(r["diff"] for r in all_rows) / max(1, len(all_rows)), 4))
    with open(os.path.join(OUT, "l3_render_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    print("L3 渲染回流完成：", os.path.abspath(OUT), "mean_diff=", summary["mean_diff"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
