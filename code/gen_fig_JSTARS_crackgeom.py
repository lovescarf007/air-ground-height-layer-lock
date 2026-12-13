# -*- coding: utf-8 -*-
r"""
gen_fig_JSTARS_crackgeom.py -- the crack-geometry section of Paper I, JSTARS two-column single-column-width edition

Division of labour with 03_structcrack/gen_fig_J1_crackgeom.py
----------------------------------------------
  old script -> figures/fig_crack_geometry.pdf, for the 49-page skeleton, canvas 7.6x5.0 in
  this script -> figures/fig_jstars_crackgeom.pdf, for the compressed JSTARS edition, canvas 3.455x3.60 in

  Both editions coexist; neither overwrites the other. The old 4.75 in physical width dropped into a 3.455 in
  column scales by 0.73, so 8.6 pt prints at 6.3 pt, below the IEEE 8 pt floor.

* This figure must stay isotropic
--------------------
It is a geometric section: the **angles** of the two frusta carry the meaning (37 deg up, 60 deg down).
Stretching would draw the angles wrong, so set_aspect("equal") stays.
The cost is that the canvas height is locked to the data aspect ratio:
  an x span of 34 units and a y span of 35.4 units put 3.455 in of width at 3.60 in of height.

* Text inside the figure (the biggest change here)
--------------------------------------
The old script carried four long annotate calls (e.g. "visible to at least one platform
(L0/L1 split is schematic)"). At 3.455 in of width and >= 8 pt those long sentences would
overlap each other, so each one is compressed to a label of at most 12 characters and the
full explanation moves into the caption.

* Convention red line (inherited from the old script)
------------------------
The whole figure is schematic; no measured curve is drawn. Every number in it (37 deg / 7.44 m / 8 m /
20-30 m / 15 m) is registered in the paper (A3 / A4(i) / A5 / the §1 street-lamp example); no new number enters.
The A3 geometric self-check is kept: 0.6 + 9.08*tan(37 deg) = 7.44.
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

# constants: word for word the same as gen_fig_J1_crackgeom.py, not one changed
X_T = 9.08          # target horizontal position, in scene scale
CAM_H = 0.6         # UGV camera height
THETA_MAX = 37.0    # upper edge of the UGV upward frustum (pitch 7 + FOV/2 x 30)
Z_MAX = 7.44        # A3: UGV rescue ceiling
H_CIEL = 8.0        # height cap
Z_T = 15.0          # target height used in this schematic (the 15 m street lamp of §1)
HU_LO, HU_HI = 20.0, 30.0   # h_u* = z_t/beta, beta ∈ [0.50, 0.75)
X_UAV = 16.0        # UAV station (schematic)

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
        raise AssertionError("A3 geometric self-check failed: %.4f != %.4f" % (z, Z_MAX))
    if not (Z_T / 0.75 <= HU_LO + 1e-9 and Z_T / 0.50 >= HU_HI - 1e-9):
        raise AssertionError("the h_u* interval is inconsistent with z_t/beta")


def main():
    _check()
    fig, ax = plt.subplots(figsize=(FIG_W, FIG_H))
    # axes fill the canvas: the default margins swallow 0.75 in, leaving 2.7 of the 3.455 in usable, which is
    # the old problem again (scale 0.78, so 8.5 pt prints at 6.6 pt).
    fig.subplots_adjust(left=0.005, right=0.995, top=0.995, bottom=0.005)
    ax.set_xlim(-7, 27)
    # y upper limit trimmed from 34 to 30.5: above 30.5 the old script only had the word "schematic", and the
    # caption already says schematic in its first sentence, so the text goes and the canvas drops from 3.60 to 3.30 in.
    ax.set_ylim(-2.0, 30.5)
    # geometric figure: the angles are the meaning, so the aspect must stay equal
    ax.set_aspect("equal", adjustable="box")
    ax.axis("off")

    # ---------------- ground and platforms ----------------
    ax.plot([-7, 27], [0, 0], color="#5F5E5A", linewidth=1.4)
    for x in range(-6, 27, 2):
        ax.plot([x, x], [0, -0.28], color="#B4B2A9", linewidth=0.6)

    # UGV (enlarged to 2.4 x 0.85 units: on a 3.455 in canvas one unit is only 0.1 in, and the old
    # 1.8x0.62 would collapse into an unreadable blob)
    ax.add_patch(Rectangle((-1.2, 0.18), 2.4, 0.85, facecolor="#F1EFE8",
                           edgecolor=AX_TXT, linewidth=0.7, zorder=6))
    for dx in (-0.65, 0.65):
        ax.add_patch(Circle((dx, 0.18), 0.22, facecolor="#5F5E5A",
                            edgecolor=AX_TXT, linewidth=0.4, zorder=6))
    ax.text(0, -1.35, "UGV", ha="center", va="center", fontsize=FS,
            color=AX_TXT)

    # UAV (held at H_CIEL by the cap)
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

    # ---------------- the two frusta ----------------
    ax.add_patch(Wedge((0, CAM_H), R_UGV, 0, THETA_MAX, facecolor=C_UGV_CONE,
                       edgecolor="none", alpha=0.40, zorder=1))
    ax.add_patch(Wedge((X_UAV, H_CIEL), R_UAV, -120, -60, facecolor=C_UAV_CONE,
                       edgecolor="none", alpha=0.40, zorder=2))

    # ---------------- target bar (widened so it is visible on a small canvas) ----------------
    bx = X_T - 0.50
    ax.add_patch(Rectangle((bx, 0), 1.00, Z_MAX, facecolor=C_VIS,
                           edgecolor=AX_TXT, linewidth=0.7, zorder=5))
    ax.add_patch(Rectangle((bx, Z_MAX), 1.00, Z_T - Z_MAX, facecolor=C_CRACK,
                           edgecolor=AX_TXT, linewidth=0.7, zorder=5))
    ax.text(X_T, -1.35, r"$z_t=15$ m", ha="center", va="center",
            fontsize=FS_S, color=AX_TXT)

    # ---------------- cap line ----------------
    ax.plot([-7, 27], [H_CIEL, H_CIEL], color=C_CIEL, linewidth=1.2,
            linestyle=(0, (5, 3)), zorder=4)
    ax.text(-6.6, H_CIEL + 0.6, r"ceiling $8$ m", ha="left", va="bottom",
            fontsize=FS_S, color=C_CIEL)

    # ---------------- critical station band h_u* ----------------
    ax.add_patch(Rectangle((-7, HU_LO), 34, HU_HI - HU_LO, facecolor=C_HU,
                           edgecolor="#534AB7", linewidth=0.7, alpha=0.40,
                           zorder=1))
    # three lines in the band instead of one: y=20..30 takes a third of the height, and a single line would
    # leave the upper half of the figure looking empty.
    ax.text(-6.4, (HU_LO + HU_HI) / 2,
            "critical station band" "\n"
            r"$h_u^\star\in[20,30]$ m" "\n"
            "entirely above the ceiling",
            ha="left", va="center", fontsize=FS_S, color="#26215C",
            linespacing=1.5)
    ax.add_patch(FancyArrowPatch((25.6, H_CIEL + 0.4), (25.6, HU_LO - 0.4),
                                 arrowstyle="<->", mutation_scale=8,
                                 color="#534AB7", linewidth=0.8, zorder=5))

    # ---------------- short labels (the long sentences moved to the caption) ----------------
    # layout rule: every label sits in a blank strip crossed by no colour block and no arrow; on a 3.455 in
    # canvas one unit is 0.10 in, 8 pt type is about 1.2 units, so two labels need at least 2 units between them.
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
    # 37 deg gets no arrow: it would cross the 7.44 m arrow near the apex. It is written just inside the
    # upper edge of the frustum, where the fill is alpha=0.40 light blue and black text stays readable.
    ax.text(4.0, CAM_H + 4.0 * math.tan(math.radians(THETA_MAX)) + 1.0,
            r"$37^\circ$", fontsize=FS_S, color="#185FA5", ha="left",
            va="bottom")

    for d in (OUT, OUT_PKG):
        fig.savefig(os.path.join(d, "fig_jstars_crackgeom.pdf"),
                    bbox_inches="tight", pad_inches=0.02)
        fig.savefig(os.path.join(d, "fig_jstars_crackgeom.png"), dpi=170,
                    bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)
    print("[JSTARS-crackgeom] A3 self-check passed: 0.6 + 9.08*tan37 = %.3f m" % Z_MAX)
    print("[JSTARS-crackgeom] wrote fig_jstars_crackgeom.pdf (%.2f x %.2f in)"
          % (FIG_W, FIG_H))


if __name__ == "__main__":
    main()
