# -*- coding: utf-8 -*-
"""
J-1 · 结构裂缝几何构型剖面图  ->  §3.2 (Problem 章首)

一幅剖面，把三样东西画在同一张图上：
  (i)   UGV 仰视锥（上边界 theta_max = 37deg，其射线在 x = 9.08 m 处恰好到 7.44 m，A3）
  (ii)  UAV 下视锥（被限高按在 8 m，锥打向目标**下方**）
  (iii) 两者都够不到的高度段 —— the structural crack (L2)

与 Fig.1 (`fig_overview_model`) 的分工：
  Fig.1  = 高度层坐标图（站位层 vs 目标层、h_u^*、Delta gap）
  J-1    = 视锥几何剖面（裂缝在空间中长什么样、为什么是 cov 型）

红线遵守：
  - 全图 schematic：不画实测曲线；
  - 图内出现的 37deg / 7.44 m / 8 m / 20-30 m / 15 m 全部在正文有登记（A3 / A5 / §1 路灯例）；
  - **不引入任何新数字**：目标条只按"可见 / 双盲"两段着色，L0/L1 的细分位置取决站位、
    故只作示意，不在图中标数值边界。
  - 内置常量自检：0.6 + 9.08*tan(37deg) = 7.44（A3 的几何来源）。
"""
import os
import math
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, Wedge, FancyArrowPatch

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "figures")
os.makedirs(OUT, exist_ok=True)

# ---- 正文登记常量 -----------------------------------------------------------
X_T = 9.08          # 目标（竖条）水平位置，scene scale
CAM_H = 0.6         # UGV 相机高
THETA_MAX = 37.0    # UGV 仰视锥上边界（pitch 7 + FOV/2 30）
Z_MAX = 7.44        # A3: UGV rescue ceiling = CAM_H + X_T*tan(THETA_MAX)
H_CIEL = 8.0        # 限高
Z_T = 15.0          # 本示意用的目标高度（§1 的 15 m 路灯例）
HU_LO, HU_HI = 20.0, 30.0   # h_u^* = z_t/beta, beta in [0.50, 0.75)
X_UAV = 16.0        # UAV 站位（示意，位于限高高度；放远些，使其下视锥对目标完全无覆盖）

C_VIS = "#C0DD97"
C_CRACK = "#F09595"
C_UGV_CONE = "#85B7EB"
C_UAV_CONE = "#EF9F27"
C_CIEL = "#A32D2D"
C_HU = "#AFA9EC"
AX_TXT = "#2C2C2A"
AX_SUB = "#5F5E5A"

# UGV 锥半径：让 37deg 射线终点正好落在 (X_T, Z_MAX)
R_UGV = math.hypot(X_T, Z_MAX - CAM_H)
# UAV 下视锥半径：让 -120deg 射线终点正好落到地面 y=0
R_UAV = (H_CIEL - 0.0) / math.sin(math.radians(60))


def _check():
    """A3 的几何来源必须成立：cam_h + x_t * tan(theta_max) == z_max。"""
    z = CAM_H + X_T * math.tan(math.radians(THETA_MAX))
    if abs(z - Z_MAX) > 5e-3:
        raise AssertionError("A3 几何自检失败: %.4f != %.4f" % (z, Z_MAX))
    if not (Z_T / 0.75 <= HU_LO + 1e-9 and Z_T / 0.50 >= HU_HI - 1e-9):
        raise AssertionError("h_u^* 区间与 z_t/beta 不自洽")


def main():
    _check()
    fig, ax = plt.subplots(figsize=(7.6, 5.0))
    ax.set_xlim(-7, 27)
    ax.set_ylim(-1.4, 34)
    ax.set_aspect("equal", adjustable="box")
    ax.axis("off")

    ax.text(-6.6, 33.4, "schematic", fontsize=9.5, color=AX_SUB,
            style="italic", va="top")

    # ---------------- 地面与平台 ----------------
    ax.plot([-7, 27], [0, 0], color="#5F5E5A", linewidth=1.6)
    for x in range(-6, 27, 2):
        ax.plot([x, x], [0, -0.28], color="#B4B2A9", linewidth=0.7)

    # UGV
    ax.add_patch(Rectangle((-0.9, 0.18), 1.8, 0.62, facecolor="#F1EFE8",
                           edgecolor=AX_TXT, linewidth=0.8, zorder=6))
    ax.add_patch(Circle((-0.5, 0.18), 0.18, facecolor="#5F5E5A",
                        edgecolor=AX_TXT, linewidth=0.5, zorder=6))
    ax.add_patch(Circle((0.5, 0.18), 0.18, facecolor="#5F5E5A",
                        edgecolor=AX_TXT, linewidth=0.5, zorder=6))
    ax.text(0, -0.95, "UGV", ha="center", va="center", fontsize=10, color=AX_TXT)

    # UAV（被限高按在 H_CIEL）
    ax.add_patch(Rectangle((X_UAV - 0.45, H_CIEL - 0.12), 0.9, 0.24,
                           facecolor="#F1EFE8", edgecolor=AX_TXT,
                           linewidth=0.8, zorder=6))
    for dx in (-0.62, 0.62):
        ax.plot([X_UAV + dx * 0.72, X_UAV + dx * 1.35],
                [H_CIEL + 0.06, H_CIEL + 0.26], color=AX_TXT, linewidth=1.0, zorder=6)
        ax.add_patch(Circle((X_UAV + dx * 1.35, H_CIEL + 0.26), 0.16,
                            facecolor="#E6F1FB", edgecolor=AX_TXT,
                            linewidth=0.7, zorder=6))
    ax.text(X_UAV, H_CIEL + 1.15, "UAV", ha="center", va="center",
            fontsize=10, color=AX_TXT)

    # ---------------- 两个视锥 ----------------
    ax.add_patch(Wedge((0, CAM_H), R_UGV, 0, THETA_MAX, facecolor=C_UGV_CONE,
                       edgecolor="none", alpha=0.40, zorder=1))
    ax.add_patch(Wedge((X_UAV, H_CIEL), R_UAV, -120, -60, facecolor=C_UAV_CONE,
                       edgecolor="none", alpha=0.40, zorder=2))

    # ---------------- 目标竖条 ----------------
    bx = X_T - 0.36
    ax.add_patch(Rectangle((bx, 0), 0.72, Z_MAX, facecolor=C_VIS,
                           edgecolor=AX_TXT, linewidth=0.8, zorder=5))
    ax.add_patch(Rectangle((bx, Z_MAX), 0.72, Z_T - Z_MAX, facecolor=C_CRACK,
                           edgecolor=AX_TXT, linewidth=0.8, zorder=5))
    ax.text(X_T, -0.95, r"target ($z_t=15$ m)", ha="center", va="center",
            fontsize=9.5, color=AX_TXT)

    # 两段标注
    ax.annotate("visible to at least\none platform\n($L_0$/$L_1$ split is schematic)",
                xy=(X_T + 0.36, 3.2), xytext=(21.4, 5.0),
                fontsize=8.6, color="#3B6D11", va="center",
                arrowprops=dict(arrowstyle="->", color="#3B6D11", linewidth=0.8))
    ax.annotate("structural crack  $L_2$\n(neither platform sees)",
                xy=(X_T + 0.36, 11.6), xytext=(10.4, 17.6),
                fontsize=9.5, color="#A32D2D", va="center",
                arrowprops=dict(arrowstyle="->", color="#A32D2D", linewidth=0.9))

    # ---------------- 限高线 ----------------
    ax.plot([-7, 27], [H_CIEL, H_CIEL], color=C_CIEL, linewidth=1.3,
            linestyle=(0, (5, 3)), zorder=4)
    ax.text(-6.6, H_CIEL + 0.6, r"over-head limit $h_{\rm ciel}=8$ m",
            ha="left", va="bottom", fontsize=9.5, color=C_CIEL)

    # ---------------- 临界站带 h_u^* ----------------
    ax.add_patch(Rectangle((-7, HU_LO), 34, HU_HI - HU_LO, facecolor=C_HU,
                           edgecolor="#534AB7", linewidth=0.8, alpha=0.40, zorder=1))
    ax.text(-6.4, (HU_LO + HU_HI) / 2,
            r"critical station $h_u^*=z_t/\beta\in[20,30]$ m" "\n"
            r"(required to close the crack, and entirely above the ceiling)",
            ha="left", va="center", fontsize=9.3, color="#26215C")
    ax.add_patch(FancyArrowPatch((25.6, H_CIEL + 0.4), (25.6, HU_LO - 0.4),
                                 arrowstyle="<->", mutation_scale=9,
                                 color="#534AB7", linewidth=0.9, zorder=5))

    # ---------------- 两条关键几何事实 ----------------
    ax.annotate(r"UGV cone reaches only $7.44$ m" "\n" r"(scene-scale bound, A3)",
                xy=(X_T - 0.36, Z_MAX), xytext=(-0.4, 18.9),
                fontsize=8.8, color="#185FA5",
                arrowprops=dict(arrowstyle="->", color="#185FA5", linewidth=0.8))
    ax.annotate(r"$\theta_{\max}=37^\circ$", xy=(4.9, 4.35), xytext=(1.0, 11.4),
                fontsize=9.3, color="#185FA5",
                arrowprops=dict(arrowstyle="->", color="#185FA5", linewidth=0.8))
    ax.annotate("down-looking cone:\naimed below the top",
                xy=(X_UAV - 2.1, H_CIEL + 0.5), xytext=(17.4, 12.4),
                fontsize=8.6, color="#854F0B", va="center",
                arrowprops=dict(arrowstyle="->", color="#854F0B", linewidth=0.8))

    pdf = os.path.join(OUT, "fig_crack_geometry.pdf")
    png = os.path.join(OUT, "fig_crack_geometry.png")
    fig.savefig(pdf, bbox_inches="tight")
    fig.savefig(png, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print("[J-1] A3 自检通过: 0.6 + 9.08*tan37 = %.3f m；R_UGV=%.2f R_UAV=%.2f"
          % (Z_MAX, R_UGV, R_UAV))
    print("[J-1] -> %s" % pdf)
    print("[J-1] -> %s" % png)


if __name__ == "__main__":
    main()
