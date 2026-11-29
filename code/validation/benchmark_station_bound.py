# -*- coding: utf-8 -*-
"""Station-height bound implied by a published ground sampling distance.

Section V-C of the manuscript argues that the ISPRS/EuroSDR multi-platform
photogrammetry benchmark cannot sample the two metre band around the target top:
its aerial block flies far above the roof and its ground stations stand at eye
height. The station heights themselves are not published, so they are recovered
from the stated ground sampling distance under a pinhole, nadir, small-angle
model,

    h = GSD * f / p,

with h the flying height, f the focal length and p the pixel pitch.

The constants below are read from the benchmark description and from the camera
specification. None of them is fitted here, and the script reads no file, so the
two numbers quoted in Section V-C can be regenerated on any machine with a Python
interpreter and no third-party package.

Usage
-----
    python benchmark_station_bound.py
    python benchmark_station_bound.py --out benchmark_station_bound.json

Without --out the script only prints, which keeps a verification run from
writing into the package.
"""

import argparse
import json

# Sony Nex-7, the camera used for the benchmark's aerial block.
PIXEL_PITCH_M = 3.9e-6
FOCAL_M = 16e-3

# Stated ground sampling distance of the delivered imagery.
GSD_M = (0.01, 0.03)

# Half-width of the dead zone, from Section V-C of the manuscript.
BAND_HALF_WIDTH_M = 2.0

# A terrestrial station stands at eye height.
GROUND_STATION_M = (1.5, 2.0)

# Roof heights over which the comparison is made, in metres. The first is the
# ten metre threshold below which the paper does not claim the lock, the last is
# a mid-rise facade.
ROOF_HEIGHTS_M = (10.0, 15.0, 20.0, 25.0)


def station_height(gsd_m, focal_m=FOCAL_M, pixel_m=PIXEL_PITCH_M):
    """Flying height that produces the given ground sampling distance."""
    return gsd_m * focal_m / pixel_m


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default="", help="write the JSON record here")
    a = ap.parse_args()

    lo = station_height(GSD_M[0])
    hi = station_height(GSD_M[1])
    print("aerial station height implied by the stated GSD")
    print("  GSD %.0f cm -> %.2f m" % (GSD_M[0] * 100, lo))
    print("  GSD %.0f cm -> %.2f m" % (GSD_M[1] * 100, hi))
    print("  quoted in Section V-C as %d-%d m" % (round(lo, -1), round(hi, -1)))
    print("ground station height %.1f-%.1f m" % GROUND_STATION_M)
    print("dead-zone half-width  %.1f m" % BAND_HALF_WIDTH_M)
    print("")

    rows = []
    for z_t in ROOF_HEIGHTS_M:
        gap_air = lo - z_t
        gap_gnd = z_t - GROUND_STATION_M[1]
        inside = (abs(gap_air) <= BAND_HALF_WIDTH_M
                  or abs(gap_gnd) <= BAND_HALF_WIDTH_M)
        print("  roof %5.1f m | aerial gap %+6.1f m | ground gap %+6.1f m | "
              "band sampled: %s" % (z_t, gap_air, gap_gnd, inside))
        rows.append({"roof_height_m": z_t,
                     "aerial_gap_m": round(gap_air, 2),
                     "ground_gap_m": round(gap_gnd, 2),
                     "band_sampled": inside})

    sampled = any(r["band_sampled"] for r in rows)
    print("")
    print("band sampled anywhere in the table: %s" % sampled)

    if a.out:
        rec = {
            "model": "h = GSD * f / p, nadir pinhole",
            "pixel_pitch_m": PIXEL_PITCH_M,
            "focal_m": FOCAL_M,
            "gsd_m": list(GSD_M),
            "aerial_height_m": [round(lo, 2), round(hi, 2)],
            "quoted_range_m": [round(lo, -1), round(hi, -1)],
            "ground_station_m": list(GROUND_STATION_M),
            "band_half_width_m": BAND_HALF_WIDTH_M,
            "by_roof_height": rows,
            "band_sampled": sampled,
            "note": "The aerial family sits above every roof in the table and the "
                    "ground family at eye height, so the two metre band around the "
                    "target top is not sampled by this benchmark. The manuscript "
                    "states this in Section V-C and draws no numerical result from "
                    "the campaign.",
        }
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(rec, indent=2, ensure_ascii=True) + "\n")
        print("wrote %s" % a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
