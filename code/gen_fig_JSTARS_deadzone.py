# -*- coding: utf-8 -*-
"""
gen_fig_JSTARS_deadzone.py -- the sign-matching dead zone and orientation lock (C2) of Paper I, JSTARS two-column edition

The original gen_fig_J3_deadzone.py had a 10.6 x 4.0 in canvas, 8.57 x 3.28 in after a tight bbox crop, and
under a full-width figure (\textwidth = 7.16 in) it scaled by 0.836, so 8.4 pt type printed at 7.0 pt.

This script uses the general fix of drawing at the target display width: figsize = (7.16, 2.60),
subplots_adjust pushed near zero so the axes fill the canvas, and savefig **without bbox_inches**,
so the output canvas is exactly 7.16 in, the scale factor is about 1.0, and in-figure type equals printed type.

Three panels side by side, changing one thing only: the observer's height relative to the target top (h2 vs z_t).
  (a) h2 > z_t  -> the downward frustum works
  (b) h2 = z_t  -> both orientations fail at once (height-layer coincident dead zone, half-width dh* = 2 m, A2)
  (c) h2 < z_t  -> the upward frustum works

Red lines honoured:
  - the whole figure is schematic (no measured curve) and carries the word "schematic";
  - no new number enters: the half-width +-2 m comes from the skeleton's A2 register (coincident dead zone,
    half-width dh* = 2 m); z_t = 10 m is a schematic choice and **not a measured value**;
  - every in-figure font size is >= 8.0 pt and the scale factor is about 1.0, so what prints is >= 8 pt (IEEE floor).
"""
import os
import math
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

import matplotlib as mpl
mpl.rcParams.update({
    "font.family": "serif",
    "font.size": 8.5,
    "mathtext.fontset": "cm",
    "figure.dpi": 150,
    "savefig.dpi": 300,
})

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "figures")
os.makedirs(OUT, exist_ok=True)

# ---------- canvas: exactly the full-width display width, so the scale factor is 1.0 ----------
FIG_W, FIG_H = 7.16, 2.60

# ---------- font sizes: all >= 8.0 pt ----------
FS_TITLE = 9.0    # (a)(b)(c) titles
FS_STAT1 = 8.5    # first line of the status stack
FS_STAT2 = 9.5    # verdict word (effective / fail)
FS_STAT3 = 8.0    # third line
FS_NOTE  = 8.0    # footnote, "schematic", z_t
FS_SUB   = 8.0    # secondary notes
FS_AXIS  = 8.0    # target height labels

# ---------- colours ----------
C_OK   = "#C0DD97"   # target visible segment
C_BAD  = "#F09595"   # target invisible segment
C_UP   = "#85B7EB"   # upward frustum
C_DOWN = "#EF9F27"   # downward frustum
C_DEAD = "#F7C1C1"   # dead-zone band
C_GREEN = "#3B6D11"
C_RED  = "#A32D2D"
AX_TXT = "#2C2C2A"
AX_SUB = "#5F5E5A"

Z_T = 10.0      # schematic target height (not measured)
DH_STAR = 2.0   # registered in A2: dead-zone half-width dh* = 2 m


def _cone(ax, apex, half_deg, length, color, up, alpha=0.45):
    """Draw the frusta by hand (triangles), so that an automatic aspect ratio cannot squash a Wedge into an ellipse."""
    x0, y0 = apex
    s = 1.0 if up else -1.0
    dx = length * math.cos(math.radians(90 - half_deg))
    dy = length * math.sin(math.radians(90 - half_deg)) * s
    ax.fill([x0, x0 + dx, x0 - dx], [y0, y0 + dy, y0 + dy],
            facecolor=color, edgecolor="none", alpha=alpha, zorder=2)


def _scene(ax, title):
    ax.set_xlim(-3.5, 3.5)
    ax.set_ylim(-2.05, 16.55)
    ax.axis("off")
    ax.plot([-3.5, 3.5], [0, 0], color="#5F5E5A", linewidth=1.2)
    ax.text(0, 15.4, title, ha="center", va="center", fontsize=FS_TITLE,
            color=AX_TXT)


def _bar(ax, top_seg=None):
    """Target bar. With top_seg=(y_lo, color) the upper segment gets its own colour."""
    if top_seg is None:
        ax.add_patch(Rectangle((-0.32, 0), 0.64, Z_T, facecolor=C_OK,
                               edgecolor=AX_TXT, linewidth=0.8, zorder=5))
    else:
        y_lo, col = top_seg
        y_lo = min(max(y_lo, 0.0), Z_T)
        if y_lo > 0:
            ax.add_patch(Rectangle((-0.32, 0), 0.64, y_lo, facecolor=C_OK,
                                   edgecolor=AX_TXT, linewidth=0.8, zorder=5))
        ax.add_patch(Rectangle((-0.32, y_lo), 0.64, Z_T - y_lo, facecolor=col,
                               edgecolor=AX_TXT, linewidth=0.8, zorder=5))


def _platform(ax, xy, label):
    ax.plot([xy[0]], [xy[1]], marker="o", markersize=5.0,
            markerfacecolor="#F1EFE8", markeredgecolor=AX_TXT,
            markeredgewidth=0.9, zorder=6)
    ax.text(xy[0], xy[1] + 0.62, label, ha="center", va="bottom",
            fontsize=FS_SUB, color=AX_TXT)


def _zt(ax):
    ax.text(0.0, -1.20, r"$z_t=10$ m (schematic)", ha="center", va="center",
            fontsize=FS_AXIS, color=AX_TXT)


def _stack(ax, x, ha, l1, l2, l3, color):
    """Three status lines stacked in the blank strips (y = 6.4 / 5.2 / 3.7).

    Each line must be short enough for the blank strip beside the target bar: a full-width panel is only
    2.33 in wide, which is about 17 characters at 8.5 pt, so long sentences go to the caption.
    """
    ax.text(x, 6.4, l1, ha=ha, va="center", fontsize=FS_STAT1, color=color)
    ax.text(x, 5.2, l2, ha=ha, va="center", fontsize=FS_STAT2, color=color)
    ax.text(x, 3.7, l3, ha=ha, va="center", fontsize=FS_STAT3, color=AX_SUB)


def main():
    fig, axes = plt.subplots(1, 3, figsize=(FIG_W, FIG_H))
    for ax, ti in zip(axes, [r"(a) $h_2>z_t$", r"(b) $h_2\approx z_t$",
                             r"(c) $h_2<z_t$"]):
        _scene(ax, ti)
        _zt(ax)

    # -------- (a) h2 > z_t: the downward frustum works --------
    axA = axes[0]
    axA.text(-3.25, 14.1, "schematic", fontsize=FS_NOTE, color=AX_SUB,
             style="italic", va="center")
    _cone(axA, (1.55, 13.2), 30, 4.6, C_DOWN, up=False)
    _platform(axA, (1.55, 13.2), "station")
    _bar(axA)
    _stack(axA, -3.2, "left", "down-looking", "effective",
           "above the top", C_GREEN)

    # -------- (b) h2 = z_t: both orientations fail together --------
    axB = axes[1]
    axB.text(-3.25, 14.1, "schematic", fontsize=FS_NOTE, color=AX_SUB,
             style="italic", va="center")
    axB.add_patch(Rectangle((-3.5, Z_T - DH_STAR), 7.0, 2 * DH_STAR,
                            facecolor=C_DEAD, edgecolor=C_RED,
                            linewidth=0.7, linestyle=(0, (4, 2)),
                            alpha=0.9, zorder=1))
    axB.text(-3.25, 11.25, r"dead zone ($\pm2$ m)", ha="left", va="center",
             fontsize=FS_NOTE, color=C_RED)
    _cone(axB, (1.55, Z_T), 30, 4.2, C_DOWN, up=False, alpha=0.35)
    _cone(axB, (1.55, Z_T), 30, 4.2, C_UP, up=True, alpha=0.30)
    _platform(axB, (1.55, Z_T), "station")
    _bar(axB, top_seg=(0.0, C_BAD))
    _stack(axB, -3.2, "left", "both cones", "fail",
           "at the top", C_RED)

    # -------- (c) h2 < z_t: the upward frustum works --------
    axC = axes[2]
    axC.text(3.25, 14.1, "schematic", fontsize=FS_NOTE, color=AX_SUB,
             style="italic", va="center", ha="right")
    _cone(axC, (-2.35, 6.2), 34, 6.4, C_UP, up=True)
    _platform(axC, (-2.35, 6.2), "station")
    _bar(axC)
    _stack(axC, 0.62, "left", "up-looking", "effective",
           "below the top", C_GREEN)

    # * axes fill the canvas, so savefig without bbox_inches gives exactly figsize
    fig.subplots_adjust(left=0.002, right=0.998, top=0.985, bottom=0.015,
                        wspace=0.03)

    pdf = os.path.join(OUT, "fig_jstars_deadzone.pdf")
    png = os.path.join(OUT, "fig_jstars_deadzone.png")
    # no bbox_inches: with it the canvas shrinks and the scale factor is no longer 1.0
    fig.savefig(pdf)
    fig.savefig(png, dpi=170)
    plt.close(fig)

    import subprocess
    # * assert the canvas size with pure ASCII only: pdfinfo on this machine runs through a GBK console and
    #   reading its output raises UnicodeDecodeError (a Windows encoding issue, not a figure issue -- do not chase it)
    try:
        with open(pdf, "rb") as fh:
            raw = fh.read()
        i = raw.find(b"/MediaBox")
        box = raw[i:i + 80].split(b"]")[0].decode("ascii", "replace")
        print("[JSTARS-deadzone] MediaBox:", box.replace("/MediaBox", "").strip())
    except Exception as exc:                                  # noqa: BLE001
        print("[JSTARS-deadzone] MediaBox check skipped:", exc)
    print("[JSTARS-deadzone] ->", pdf)
    print("[JSTARS-deadzone] ->", png)


if __name__ == "__main__":
    main()
