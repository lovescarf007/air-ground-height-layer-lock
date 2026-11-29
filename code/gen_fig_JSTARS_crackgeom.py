# -*- coding: utf-8 -*-
r"""
gen_fig_JSTARS_crackgeom.py —— 稿① JSTARS 双栏单栏宽版「裂缝几何剖面」

与 03_structcrack/gen_fig_J1_crackgeom.py 的分工
----------------------------------------------
  旧脚本 → figures/fig_crack_geometry.pdf   49 页骨架用，画布 7.6x5.0 in
  本脚本 → figures/fig_jstars_crackgeom.pdf JSTARS 压缩版用，画布 3.455x3.60 in

  两版并存，互不覆盖。旧图 4.75 in 物理宽塞进 3.455 in 单栏 ⇒ 缩放 0.73
  ⇒ 8.6 pt 印成 6.3 pt，低于 IEEE 8 pt 下限。

★ 本图必须保持等比例
--------------------
这是几何剖面：两个视锥的**角度**是图的语义核心（37° 上视锥、
60° 下视锥），拉伸会把角度画错 ⇒ 保留 set_aspect("equal")。
代价是画布高度被数据纵横比锁死：
  x 跨度 34 单位、y 跨度 35.4 单位 ⇒ 3.455 in 宽对应 3.60 in 高。

★ 图内文字的处理（本图改动最大的地方）
--------------------------------------
旧脚本挂了 4 条长 annotate（如 "visible to at least one platform\n
(L0/L1 split is schematic)"）。在 3.455 in 宽、字号 >=8 pt 的约束下，
这些长句会互相压字。故一律压成不超过 12 个字符的短标签，
完整解释移入 caption。

★ 口径红线（沿用旧脚本）
------------------------
全图 schematic，不画实测曲线；图内出现的 37° / 7.44 m / 8 m /
20-30 m / 15 m 全部在正文有登记（A3 / A4(i) / A5 / §1 路灯例）；
不引入任何新数字。A3 几何自检保留：0.6 + 9.08*tan(37°) = 7.44。
"""
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, Wedge, FancyArrowPatch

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
OUT = os.path.join(HERE, "..", "figures")
OUT_PKG = _D("figures")
os.makedirs(OUT, exist_ok=True)
os.makedirs(OUT_PKG, exist_ok=True)

# ---- 常量：与 gen_fig_J1_crackgeom.py 逐字一致，一个都不改 ----
X_T = 9.08          # 目标水平位置，scene scale
CAM_H = 0.6         # UGV 相机高
THETA_MAX = 37.0    # UGV 仰视锥上边界（pitch 7 + FOV/2 × 30）
Z_MAX = 7.44        # A3: UGV rescue ceiling
H_CIEL = 8.0        # 限高
Z_T = 15.0          # 本示意用的目标高度（§1 的 15 m 路灯例）
HU_LO, HU_HI = 20.0, 30.0   # h_u* = z_t/beta, beta ∈ [0.50, 0.75)
X_UAV = 16.0        # UAV 站位（示意）

C_VIS = "#C0DD97"
C_CRACK = "#F09595"
C_UGV_CONE = "#85B7EB"
C_UAV_CONE = "#EF9F27"
C_CIEL = "#A32D2D"
C_HU = "#AFA9EC"
AX_TXT = "#2C2C2A"
AX_SUB = "#5F5E5A"

R_UGV = math.hypot(X_T, Z_MAX - CAM_H)
R_UAV = (H_CIEL - 0.0) / math.sin(math.radians(60))

FIG_W, FIG_H = 3.455, 3.30
FS   = 8.5
FS_S = 8.0


def _check():
    z = CAM_H + X_T * math.tan(math.radians(THETA_MAX))
    if abs(z - Z_MAX) > 5e-3:
        raise AssertionError("A3 几何自检失败: %.4f != %.4f" % (z, Z_MAX))
    if not (Z_T / 0.75 <= HU_LO + 1e-9 and Z_T / 0.50 >= HU_HI - 1e-9):
        raise AssertionError("h_u* 区间与 z_t/beta 不自洽")


def main():
    _check()
    fig, ax = plt.subplots(figsize=(FIG_W, FIG_H))
    # axes 吃满画布：默认边距会白吞掉 0.75 in，使 3.455 in 的画布只剩 2.7 in 可用，
    # 等于又回到"缩放 0.78 ⇒ 8.5 pt 印成 6.6 pt"的老问题。
    fig.subplots_adjust(left=0.005, right=0.995, top=0.995, bottom=0.005)
    ax.set_xlim(-7, 27)
    # y 上限由 34 收到 30.5：30.5 之上只有旧脚本的 "schematic" 字样，
    # 而 caption 首句已写明 schematic ⇒ 删字省高度，把画布从 3.60 压到 3.30 in。
    ax.set_ylim(-2.0, 30.5)
    # 几何图：角度是语义，必须等比例
    ax.set_aspect("equal", adjustable="box")
    ax.axis("off")

    # ---------------- 地面与平台 ----------------
    ax.plot([-7, 27], [0, 0], color="#5F5E5A", linewidth=1.4)
    for x in range(-6, 27, 2):
        ax.plot([x, x], [0, -0.28], color="#B4B2A9", linewidth=0.6)

    # UGV（放大到 2.4 x 0.85 单位：3.455 in 画布下 1 单位只有 0.1 in，
    # 旧脚本的 1.8x0.62 在这里会缩成一团看不清）
    ax.add_patch(Rectangle((-1.2, 0.18), 2.4, 0.85, facecolor="#F1EFE8",
                           edgecolor=AX_TXT, linewidth=0.7, zorder=6))
    for dx in (-0.65, 0.65):
        ax.add_patch(Circle((dx, 0.18), 0.22, facecolor="#5F5E5A",
                            edgecolor=AX_TXT, linewidth=0.4, zorder=6))
    ax.text(0, -1.35, "UGV", ha="center", va="center", fontsize=FS,
            color=AX_TXT)

    # UAV（被限高按在 H_CIEL）
    ax.add_patch(Rectangle((X_UAV - 0.45, H_CIEL - 0.12), 0.9, 0.24,
                           facecolor="#F1EFE8", edgecolor=AX_TXT,
                           linewidth=0.7, zorder=6))
    for dx in (-0.62, 0.62):
        ax.plot([X_UAV + dx * 0.72, X_UAV + dx * 1.35],
                [H_CIEL + 0.06, H_CIEL + 0.26], color=AX_TXT, linewidth=0.9,
                zorder=6)
        ax.add_patch(Circle((X_UAV + dx * 1.35, H_CIEL + 0.26), 0.16,
                            facecolor="#E6F1FB", edgecolor=AX_TXT,
                            linewidth=0.6, zorder=6))
    ax.text(X_UAV, H_CIEL + 1.2, "UAV", ha="center", va="center",
            fontsize=FS, color=AX_TXT)

    # ---------------- 两个视锥 ----------------
    ax.add_patch(Wedge((0, CAM_H), R_UGV, 0, THETA_MAX, facecolor=C_UGV_CONE,
                       edgecolor="none", alpha=0.40, zorder=1))
    ax.add_patch(Wedge((X_UAV, H_CIEL), R_UAV, -120, -60, facecolor=C_UAV_CONE,
                       edgecolor="none", alpha=0.40, zorder=2))

    # ---------------- 目标竖条（加宽，小画布下才看得见）----------------
    bx = X_T - 0.50
    ax.add_patch(Rectangle((bx, 0), 1.00, Z_MAX, facecolor=C_VIS,
                           edgecolor=AX_TXT, linewidth=0.7, zorder=5))
    ax.add_patch(Rectangle((bx, Z_MAX), 1.00, Z_T - Z_MAX, facecolor=C_CRACK,
                           edgecolor=AX_TXT, linewidth=0.7, zorder=5))
    ax.text(X_T, -1.35, r"$z_t=15$ m", ha="center", va="center",
            fontsize=FS_S, color=AX_TXT)

    # ---------------- 限高线 ----------------
    ax.plot([-7, 27], [H_CIEL, H_CIEL], color=C_CIEL, linewidth=1.2,
            linestyle=(0, (5, 3)), zorder=4)
    ax.text(-6.6, H_CIEL + 0.6, r"ceiling $8$ m", ha="left", va="bottom",
            fontsize=FS_S, color=C_CIEL)

    # ---------------- 临界站带 h_u* ----------------
    ax.add_patch(Rectangle((-7, HU_LO), 34, HU_HI - HU_LO, facecolor=C_HU,
                           edgecolor="#534AB7", linewidth=0.7, alpha=0.40,
                           zorder=1))
    # 带内三行而不是一行：y=20~30 这段在图里占三分之一高度，
    # 只放一行会让上半张图看起来是空的。
    ax.text(-6.4, (HU_LO + HU_HI) / 2,
            "critical station band" "\n"
            r"$h_u^\star\in[20,30]$ m" "\n"
            "entirely above the ceiling",
            ha="left", va="center", fontsize=FS_S, color="#26215C",
            linespacing=1.5)
    ax.add_patch(FancyArrowPatch((25.6, H_CIEL + 0.4), (25.6, HU_LO - 0.4),
                                 arrowstyle="<->", mutation_scale=8,
                                 color="#534AB7", linewidth=0.8, zorder=5))

    # ---------------- 短标签（长句已移入 caption）----------------
    # 布局原则：每个标签落在"没有色块、没有箭头经过"的空白带里，
    # 3.455 in 画布下 1 单位 = 0.10 in，8 pt 字高约 1.2 单位，两标签间距 >= 2 单位。
    ax.annotate("visible", xy=(X_T + 0.50, 5.4), xytext=(10.4, 5.4),
                fontsize=FS_S, color="#3B6D11", va="center", ha="left",
                arrowprops=dict(arrowstyle="->", color="#3B6D11",
                                linewidth=0.7))
    ax.annotate(r"crack $L_2$", xy=(X_T + 0.50, 11.4), xytext=(11.2, 12.4),
                fontsize=FS_S, color="#A32D2D", va="center", ha="left",
                arrowprops=dict(arrowstyle="->", color="#A32D2D",
                                linewidth=0.7))
    ax.annotate(r"$7.44$ m", xy=(X_T - 0.50, Z_MAX), xytext=(1.4, 13.2),
                fontsize=FS_S, color="#185FA5", ha="left",
                arrowprops=dict(arrowstyle="->", color="#185FA5",
                                linewidth=0.7))
    # 37° 不走箭头：与 7.44 m 的箭头会在锥顶附近交叉。
    # 直接贴在锥的上边界线内侧写（该处是 alpha=0.40 的浅蓝，黑字可读）。
    ax.text(4.0, CAM_H + 4.0 * math.tan(math.radians(THETA_MAX)) + 1.0,
            r"$37^\circ$", fontsize=FS_S, color="#185FA5", ha="left",
            va="bottom")

    for d in (OUT, OUT_PKG):
        fig.savefig(os.path.join(d, "fig_jstars_crackgeom.pdf"),
                    bbox_inches="tight", pad_inches=0.02)
        fig.savefig(os.path.join(d, "fig_jstars_crackgeom.png"), dpi=170,
                    bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)
    print("[JSTARS-crackgeom] A3 自检通过: 0.6 + 9.08*tan37 = %.3f m" % Z_MAX)
    print("[JSTARS-crackgeom] wrote fig_jstars_crackgeom.pdf (%.2f x %.2f in)"
          % (FIG_W, FIG_H))


if __name__ == "__main__":
    main()
