# -*- coding: utf-8 -*-
"""
J-13 -- closed-form test of UGV station reachability, and its closure against measurement
      -> Sec. 4.4, "Sufficient configurations and the design lookup table" (89 lines with no figure before this)

(a) Closed form: the intersection of $d^*(z_t)=(z_t-z_{\\rm ugv})/\\tan\\theta_{\\max}$ with the scene cap $d_{\\rm ach}^{\\max}$
    gives $z_t^{\\max}=7.44$ m; four check points (2/5/10/15 m) are annotated one by one.
(b) Closure against measurement: $C_{\\rm uav}$ and $C_{\\rm ugv}$ on the same $z_t$ grid (N=40, ceiling 8 m).
    The closed form says "unreachable above $z_t^{\\max}$" and the measurement returns exactly 0: each confirms the other.

Sources (all read here, no number typed)
------------------------------
* `results/tab_s5_11_L2_doubleblind_N40.csv`  C_uav / C_ugv @bestFeasible
* Geometric constants $z_{\\rm ugv}=0.6$, $\\theta_{\\max}=37^\\circ$, $d_{\\rm ach}^{\\max}=9.08$,`
  the same source as gen_fig_overview.py / gen_fig_J1_crackgeom.py, with the identity self-checked here.

Red lines
----
* This figure does **not** use the text's L831 measured band 0.278->0.074 / 1.000->0.667:
  that pair has no source anywhere in results/ (found in the 2026-10-18 audit) and is registered separately;
  it may not enter a figure until it is traced or recomputed, or an unsourced number would be drawn as evidence.
* Red line 5: $L_2$ is lower-is-better; this figure draws coverage $C$ (higher-is-better) only and never $L_2$, so the direction cannot be confused.
* Red line 6: the structural zero at $c_{\\rm ceil}=0$ does not enter this figure (the ceiling is 8 m here).
"""
from __future__ import annotations

import csv
import io
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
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
ROOT = os.path.dirname(HERE)
EV = _D()
OUT = os.path.join(ROOT, "figures")
SRC = os.path.join(EV, "tab_s5_11_L2_doubleblind_N40.csv")

# ---------------- geometric constants (same source as gen_fig_overview.py) ----------------
Z_UGV = 0.6          # UGV height, Sec. 3.2
TH_PITCH = 7.0       # UGV camera pitch, degrees
TH_HALF = 30.0       # half FOV, degrees
TH_MAX = TH_PITCH + TH_HALF          # 37°
D_ACH_MAX = 9.08     # scene standoff maximum
Z_UGV_MAX = 7.44     # A3: UGV rescue bound (= D_ACH_MAX*tan37 + Z_UGV)

AX_TXT = "#1F2A33"
AX_SUB = "#5A6672"
C_OK = "#2E6F9E"
C_BAD = "#B23A48"
C_LINE = "#1F5C8B"
C_BOUND = "#C77A16"

PASS, FAIL = [], []


def ck(name, ok, detail=""):
    (PASS if ok else FAIL).append(name)
    print("  %s  %s%s" % ("PASS" if ok else "FAIL", name,
                          ("  | " + detail) if detail else ""))


def d_star(zt):
    """Closed form: the minimum standoff for the target to enter the UGV view (Corollary 4 / Eq. ugv)."""
    return (np.asarray(zt, float) - Z_UGV) / np.tan(np.deg2rad(TH_MAX))


def main():
    if not os.path.exists(SRC):
        print("[FATAL] data source missing:", SRC)
        sys.exit(1)

    print("=" * 78)
    print("J-13 self-check")
    print("=" * 78)

    # ---------------- (1) constant identity ----------------
    zmax_calc = D_ACH_MAX * np.tan(np.deg2rad(TH_MAX)) + Z_UGV
    ck("constant identity $z_t^{max}=d_{ach}^{max}\\\\tan37+z_{ugv}$",
       abs(zmax_calc - Z_UGV_MAX) < 0.01,
       "%.4f vs %.2f" % (zmax_calc, Z_UGV_MAX))
    ck("$\\theta_{max}=7°+30°=37°$", abs(TH_MAX - 37.0) < 1e-9, "%.1f" % TH_MAX)

    # ---------------- (2) four check points agree with the text ----------------
    zt4 = [2.0, 5.0, 10.0, 15.0]
    ds4 = [float(d_star(z)) for z in zt4]
    ref4 = [1.86, 5.84, 12.47, 19.11]
    ck("four $d^*$ values agree with the text: 1.86/5.84/12.47/19.11",
       all(abs(a - b) < 0.005 for a, b in zip(ds4, ref4)),
       " ".join("%.2f" % v for v in ds4))
    ck("z=2,5 reachable ($d^*<d_{ach}^{max}$)", ds4[0] < D_ACH_MAX and ds4[1] < D_ACH_MAX,
       "%.2f, %.2f < %.2f" % (ds4[0], ds4[1], D_ACH_MAX))
    ck("z=10,15 unreachable ($d^*>d_{ach}^{max}$)", ds4[2] > D_ACH_MAX and ds4[3] > D_ACH_MAX,
       "%.2f, %.2f > %.2f" % (ds4[2], ds4[3], D_ACH_MAX))
    ck("$d^*(z_t^{max})=d_{ach}^{max}$ (the intersection is consistent)",
       abs(float(d_star(Z_UGV_MAX)) - D_ACH_MAX) < 0.01,
       "%.4f" % float(d_star(Z_UGV_MAX)))

    # ---------------- (3) measured C_uav / C_ugv ----------------
    with io.open(SRC, encoding="utf-8-sig") as f:
        rows = {r["metric"]: r for r in csv.DictReader(f)}
    cols = [k for k in rows["C_uav @bestFeasible"] if k.startswith("z_t=")]
    ck("the CSV has 5 z_t columns", len(cols) == 5, " ".join(cols))

    zt = [float(c.replace("z_t=", "")) for c in cols]
    cuav = [float(rows["C_uav @bestFeasible"][c]) for c in cols]
    cugv = [float(rows["C_ugv @bestFeasible"][c]) for c in cols]
    ck("z_t grid = 0.3/2/5/10/15", zt == [0.3, 2.0, 5.0, 10.0, 15.0],
       " ".join("%.1f" % z for z in zt))
    ck("$C_{ugv}$ matches the evidence value by value: 0.7503/0.4444/0.0229/0/0",
       [round(v, 4) for v in cugv] == [0.7503, 0.4444, 0.0229, 0.0, 0.0],
       " ".join("%.4f" % v for v in cugv))
    ck("$C_{ugv}$ is non-increasing in $z_t$",
       all(a >= b - 1e-12 for a, b in zip(cugv, cugv[1:])),
       " ".join("%.4f" % v for v in cugv))
    ck("the closed form 'unreachable above $z_t^{max}$' is confirmed: $C_{ugv}\\\\equiv0$",
       abs(cugv[3]) < 1e-12 and abs(cugv[4]) < 1e-12,
       "z=10: %.4f, z=15: %.4f" % (cugv[3], cugv[4]))
    ck("under the same ceiling $C_{uav}$ is also zero (so $L_2=1$ is not a UGV-only failure)",
       abs(cuav[3]) < 1e-12 and abs(cuav[4]) < 1e-12,
       "z=10: %.4f, z=15: %.4f" % (cuav[3], cuav[4]))
    ck("on the reachable side $C_{ugv}>0$ and strictly decreasing (still non-zero at z=2)", cugv[1] > 0 and cugv[1] > cugv[2],
       "%.4f > %.4f" % (cugv[1], cugv[2]))

    # ================================================================= #
    # draw
    # ================================================================= #
    fig = plt.figure(figsize=(11.4, 4.80))
    fig.patch.set_facecolor("white")

    # ---------------- (a) closed-form test ----------------
    axA = fig.add_axes([0.068, 0.245, 0.395, 0.655])
    zz = np.linspace(0.9, 16.4, 400)
    dd = d_star(zz)

    # reachable / unreachable fill
    axA.fill_between(zz, 0, np.minimum(dd, D_ACH_MAX), color="#DCE9F3", zorder=1)
    axA.fill_between(zz, D_ACH_MAX, np.maximum(dd, D_ACH_MAX),
                     where=(dd > D_ACH_MAX), color="#F6E0E2", zorder=1)

    axA.plot(zz, dd, color=C_LINE, lw=2.0, zorder=4,
             label=r"$d^*(z_t)=(z_t-z_{\rm ugv})/\tan\theta_{\max}$")
    axA.axhline(D_ACH_MAX, color=C_BOUND, lw=1.6, ls="--", zorder=3,
                label=r"$d_{\rm ach}^{\max}=9.08$ m (scene)")
    axA.axvline(Z_UGV_MAX, color="#6B7783", lw=1.1, ls=":", zorder=3)

    # intersection
    axA.plot([Z_UGV_MAX], [D_ACH_MAX], marker="*", markersize=13,
             color=C_BOUND, markeredgecolor="white", markeredgewidth=0.8, zorder=6)
    axA.annotate(r"$z_t^{\max}\approx7.44$ m", xy=(Z_UGV_MAX, D_ACH_MAX),
                 xytext=(8.4, 5.6), fontsize=8.2, color="#7A4A00",
                 arrowprops=dict(arrowstyle="->", color="#7A4A00", lw=1.0))

    # four points
    for z, d, ok in zip(zt4, ds4, [True, True, False, False]):
        axA.plot([z], [d], marker="o", markersize=8.0,
                 markerfacecolor=(C_OK if ok else "white"),
                 markeredgecolor=(C_OK if ok else C_BAD),
                 markeredgewidth=1.6, zorder=7)
        axA.text(z + 0.22, d, r"$d^*(%g)=%.2f$" % (z, d), fontsize=7.9,
                 color=(AX_TXT if ok else C_BAD), va="center", ha="left")
    axA.text(6.4, 1.15, "reachable", fontsize=8.2, color=C_OK, ha="center")
    axA.text(13.4, 3.2, "unreachable\nat this scene scale", fontsize=8.2,
             color=C_BAD, ha="center")

    axA.set_xlim(0.6, 16.4)
    axA.set_ylim(0, 21.0)
    axA.set_xlabel(r"target layer $z_t$ (m)", fontsize=9.2, color=AX_SUB)
    axA.set_ylabel(r"required standoff $d^*$ (m)", fontsize=9.2, color=AX_SUB)
    axA.set_title("(a) Corollary 4 as a closed-form test:\n"
                  "the UGV cone caps rescue at a scene-scale height",
                  fontsize=9.8, color=AX_TXT, pad=8)
    axA.grid(color="#E4E9EE", linewidth=0.7)
    axA.set_axisbelow(True)
    axA.legend(fontsize=7.9, loc="upper left", framealpha=0.95)
    for s in axA.spines.values():
        s.set_color("#C3CBD3")
    axA.tick_params(labelsize=8.6, colors=AX_SUB)

    # ---------------- (b) closure against measurement ----------------
    axB = fig.add_axes([0.598, 0.245, 0.360, 0.655])
    xs = np.arange(len(zt))
    w = 0.38
    ok_mask = [z <= Z_UGV_MAX + 1e-9 for z in zt]
    cols_uav = [C_OK if m else "#A9C3D6" for m in ok_mask]
    cols_ugv = [C_BOUND if m else "#E3B583" for m in ok_mask]

    b1 = axB.bar(xs - w / 2, cuav, width=w, color=cols_uav,
                 edgecolor="white", linewidth=0.8, zorder=3, label=r"$C_{\rm uav}$")
    b2 = axB.bar(xs + w / 2, cugv, width=w, color=cols_ugv,
                 edgecolor="white", linewidth=0.8, zorder=3, label=r"$C_{\rm ugv}$")

    axB.axvline(2.5, color="#6B7783", lw=1.1, ls=":", zorder=2)
    axB.text(2.55, 0.945, r"$z_t^{\max}$", fontsize=8.0, color="#6B7783", va="top")

    # labels: one per bar on the reachable side; a cell that is zero for both platforms is labelled once, so labels cannot overlap
    for i, (a, b) in enumerate(zip(cuav, cugv)):
        if a < 1e-9 and b < 1e-9:
            axB.text(i, 0.035, "both $0.0000$", ha="center", va="bottom",
                     fontsize=7.6, color=C_BAD, zorder=5)
        else:
            axB.text(i - w / 2, a + 0.016, "%.4f" % a, ha="center", va="bottom",
                     fontsize=7.3, color=AX_SUB, zorder=5)
            axB.text(i + w / 2, b + 0.016, "%.4f" % b, ha="center", va="bottom",
                     fontsize=7.3, color=AX_TXT, zorder=5)

    axB.set_xticks(xs)
    axB.set_xticklabels(["$%g$" % z for z in zt], fontsize=8.8, color=AX_TXT)
    axB.set_xlabel(r"target layer $z_t$ (m)", fontsize=9.2, color=AX_SUB)
    axB.set_ylabel("coverage fraction at best feasible station", fontsize=9.0, color=AX_SUB)
    axB.set_ylim(0, 1.02)
    axB.set_title("(b) What the closed form predicts, the measurement shows:\n"
                  "exactly $0$ past $z_t^{\\max}$ (ceiling $8$ m, $N=40$)",
                  fontsize=9.8, color=AX_TXT, pad=8)
    axB.grid(axis="y", color="#E4E9EE", linewidth=0.7)
    axB.set_axisbelow(True)
    axB.legend(fontsize=8.2, loc="upper right", framealpha=0.95)
    for s in axB.spines.values():
        s.set_color("#C3CBD3")
    axB.tick_params(labelsize=8.6, colors=AX_SUB)

    axB.annotate("predicted unreachable\n$\\Rightarrow$ measured $0$",
                 xy=(3.0, 0.055), xytext=(2.62, 0.72), fontsize=7.9,
                 color=C_BAD, ha="left", va="center",
                 arrowprops=dict(arrowstyle="->", color=C_BAD, lw=1.0,
                                 linestyle="--",
                                 connectionstyle="arc3,rad=0.18"))

    # ---------------- footnote (wrapped by hand so it fits the canvas) ----------------
    fig.text(0.5, 0.030,
             "Standoff is exact geometry: $d^*(z_t)=(z_t-0.6)/\\tan37^\\circ$, and "
             "$z_t^{\\max}=9.08\\tan37^\\circ+0.6=7.44$ m uses the same constants as Fig. 1 and the crack-geometry figure.\n"
             "Measurement is the $N=40$ harness at ceiling $8$ m. The four-point check holds with no exception: "
             "both reachable layers keep $C_{\\rm ugv}>0$, both unreachable layers give exactly $0$.\n"
             "$C_{\\rm uav}$ also reaches $0$ there, because $h_u^*=z_t/\\beta$ exceeds the $8$ m ceiling — the all-blind cell "
             "is a ceiling effect, not a ground-side failure. Retreat-band figures are omitted until their source is recovered.",
             ha="center", va="bottom", fontsize=7.2, color=AX_SUB)

    os.makedirs(OUT, exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(OUT, "fig_ugv_reach.%s" % ext),
                    dpi=170, facecolor="white")
    plt.close(fig)
    print("\n[ok] -> figures/fig_ugv_reach.{pdf,png}")

    print()
    print("=" * 78)
    print("result: PASS=%d  FAIL=%d" % (len(PASS), len(FAIL)))
    if FAIL:
        for f in FAIL:
            print("  FAILED:", f)
        sys.exit(1)
    print("[ok] J-13 every self-check passed")


if __name__ == "__main__":
    main()
