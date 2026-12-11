# -*- coding: utf-8 -*-
"""
dortmund_visibility.py -- ISPRS/EuroSDR Dortmund (IO) block:
what this benchmark can and cannot support

Purpose
-------
The paper's coincident dead zone is derived in closed form and rendered at image
level. This block records the relation between that result and public imagery. It
is deliberately narrow, and it makes two separate statements.

  1. Proposition 1 (the orientation lock) is testable here. Scenario C images one
     building with one camera from two platforms, so the elevation of a facade
     point, gamma, can be compared with the vertical half-angle of the frustum,
     alpha_v, image by image, and the outcome tabulated as a confusion matrix.
     Proposition 1 predicts that the discriminating term is the sign of the axis
     offset, not its magnitude.

  2. The band around h_2 = z_t is NOT sampled by this benchmark, and this is an
     arithmetic fact rather than an access problem. At the delivered ground
     sampling distance of 1-3 cm, a 3.9 micrometre pixel and a 16 mm lens put the
     aerial stations 40-120 m above the street, while the ground stations stand at
     eye height. Neither family comes within the two metre half-width of a roof
     edge. See benchmark_station_bound.py, whose JSON output states the same for
     every roof height it tabulates.

So the campaign is reported as "unsampled rather than contradicted", and no
number in the paper is drawn from it.

Data layout and licence
-----------------------
The benchmark imagery is not redistributable. Nothing under external/ may enter
the release package; only derived quantities are shipped.

Symbols (taken from the paper, not restated here as new definitions)
--------------------------------------------------------------------
  z_t     target height, m
  h_2     station height of the aerial platform, m
  C2      coincident dead zone: the down-looking cone is effective iff h_2 > z_t,
          the up-looking cone iff h_2 < z_t, so both fail where the two coincide.
          The paper puts the half-width at about two metres.
  C3      hard boundary h_u* = z_t / beta with beta grid-bounded to [0.50, 0.75);
          at z_t = 15 m this is [20, 30] m.
  Every number above is read from the paper or from the evidence files; this
  script hard-codes none of them.

Usage
-----
  python dortmund_visibility.py --check-data   # is external/dortmund_io/ in place?
  python dortmund_visibility.py --plan        # print the execution plan

Exit code 3 means NOT READY, which is an expected state and not an error.
"""

import os
import sys

VAL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXT = os.path.join(VAL, "external", "dortmund_io")

# Expected layout of the delivery
EXPECT_DIRS = [
    ("uav", "aerial imagery (146 images reported by the provider)"),
    ("terr", "terrestrial imagery (204 images reported by the provider)"),
    ("calibration", "camera calibration -- without it there is no adjustment; request by mail"),
    ("gcp", "GCP / CP coordinates, image and object space"),
    ("tls_als", "TLS and ALS reference point clouds"),
]

IMAGE_EXT = (".jpg", ".jpeg", ".tif", ".tiff", ".png")


def count_images(d):
    if not os.path.isdir(d):
        return 0
    return len([f for f in os.listdir(d) if f.lower().endswith(IMAGE_EXT)])


def check_data():
    print("=" * 74)
    print("Dortmund (IO) data availability")
    print("=" * 74)
    if not os.path.isdir(EXT):
        print("  [NOT READY] %s does not exist" % EXT)
        print()
        print("  Next step: complete the ISPRS registration form for the benchmark,")
        print("             then unpack the delivered data into the path above.")
        print("=" * 74)
        return 3
    ok = True
    for d, desc in EXPECT_DIRS:
        p = os.path.join(EXT, d)
        n = count_images(p)
        exists = os.path.isdir(p)
        mark = "OK  " if exists else "MISS"
        if not exists:
            ok = False
        extra = ("  %d images" % n) if exists and n else ""
        print("  [%s] %-14s %s%s" % (mark, d, desc, extra))
    print("-" * 74)
    if ok:
        uav = count_images(os.path.join(EXT, "uav"))
        terr = count_images(os.path.join(EXT, "terr"))
        # The provider reports 146 aerial and 204 terrestrial images. The counts
        # are printed but never used as a pass criterion: a delivered subset is
        # possible, as it is for Scenario A.
        print("  image counts: aerial %d (reported 146) / terrestrial %d (reported 204)"
              % (uav, terr))
        if uav == 0 and terr == 0:
            print("  [NOT READY] both imagery directories are empty")
            ok = False
    print()
    if ok:
        print("  Data in place => run --plan for the sequence")
        print("=" * 74)
        return 0
    print("  [NOT READY] data incomplete")
    print("=" * 74)
    return 3


PLAN = """
Execution plan (in order, once the data is in place)
==============================================================================
Stage 1  Bundle adjustment: precise poses for the 350 images        HARDEST STEP
------------------------------------------------------------------------------
  The provider ships direct positioning truncated to whole degrees and whole
  metres (45.342 deg -> 45). The L1 GPS in EXIF is affected by masking and
  multipath, so the poses have to be adjusted, not read.

  COLMAP is recommended (Windows binaries available, accepts known intrinsics
  and GCPs):
    1) colmap feature_extractor --database_path db.sqlite --image_path <uav+terr>
    2) colmap sequential_matcher --database_path db.sqlite
    3) import calibration: --ImageReader.camera_model PINHOLE
                           --ImageReader.camera_params fx,fy,cx,cy
    4) colmap mapper --database_path db.sqlite --image_path <...> --output_path sparse
    5) georeference to GCP: colmap model_aligner --input_path sparse/0
                            --ref_images_path gcp/ --ref_is_gps 0
  Alternative: OpenMVG (SfM_GlobalPipeline.py + SfM_Bundle_Adjustment, which
  accepts control points).

  Acceptance: the GCP residual must be clearly better than the EXIF-only fit,
  and the check points are evaluated independently and never take part in the
  adjustment.

Stage 2  Per-image test of Proposition 1 (orientation lock)
------------------------------------------------------------------------------
  For each image, compute the elevation gamma of a facade point of known height,
  compare |gamma + psi| with alpha_v from the calibrated intrinsic and the lens
  field of view, and tabulate the outcome as a confusion matrix against the
  observed visible / not-visible labels read off a sample of the images.
  Output: derived/dortmund_prop1_confusion.csv
  Prediction: the discriminating term is the sign of psi, not its magnitude.

Stage 3  Station-height gap against the target top (why the band is unsampled)
------------------------------------------------------------------------------
  Read the imagery GSD and the calibration, convert to station height with the
  nadir pinhole model, and tabulate the gap between each station family and the
  roof height. This is the arithmetic already shipped as
  derived/benchmark_station_bound.json, and it is what the paper reports.
  No virtual stations are introduced here: doing so would re-use the geometric
  model under test and would add nothing to external validity.

Stage 4  Placement and delivery
------------------------------------------------------------------------------
  - Derived tables go to derived/ and may be shipped.
  - external/dortmund_io/ must never enter the package (licence: not
    redistributable).
  - The paper reports the campaign as unsampled rather than contradicted, and
    draws no numerical result from it.
==============================================================================
"""


def main(argv):
    if "--plan" in argv:
        print(PLAN)
        return 0
    return check_data()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
