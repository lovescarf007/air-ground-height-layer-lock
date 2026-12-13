# Why Overhead Vantage Points Fail on Tall Targets: Code and Data

Reproducibility package for the manuscript *Why Overhead Vantage Points Fail on
Tall Targets: A Height-Layer Lock in Air-Ground Coverage*
(submitted to IEEE JSTARS).

This package contains the complete simulation code, the scenario definitions, and
every raw evidence file behind the numbers reported in the paper. No number in the
manuscript was typed by hand. Where a value in the paper conflicts with a file in
this package, the package is authoritative and the paper contains an error.

---

## 1. Description

The paper shows that for tall targets an air-ground team fails to expand
perceptual coverage, and that the failure is geometrical rather than a matter of
calibration or fusion. The package lets an independent researcher reproduce four
analytical results and one measured comparison.

| Result | Reproduced from | Headline value |
|---|---|---|
| Monotone double-blind partition, $L_2 \equiv 1-U$ | `code/s_structcrack_exact.py` | $L_2$ at the best feasible station rises from 0.0278 to 1.0000 as target height goes from 0.3 m to 15 m |
| Coincident dead zone, $h_2 \approx z_t$ | `code/gen_fig_J3_deadzone.py`, `code/gen_fig_JSTARS_deadzone.py` | closed form, no fitted parameter |
| Invariant feasibility criterion with a hard station-height boundary | `code/gen_l3_tables.py` | 11 of 11 ratios pass; cross-layer invariance maximum deviation 0.0431 |
| Two-mechanism decomposition of the coverage overestimate | `code/s_compare_baselines.py` | ours 0.8859 against a naive proxy at 0.9915, a gap of 10.56 percentage points |
| Sample-size robustness of the sign test | `results/l3_delta_full_n200/` | rerun of the whole grid at 200 scenes per cell: 14 of the 18 structurally zero cells still return $\Delta = 0$ on every scene, and the grid-mean $\Delta$ moves from 0.4199 to 0.4190 |

The package also contains a light public-imagery block built from public unmanned
aerial vehicle imagery. That block supports the altitude range used in the paper
and records why the two metre band around a roof edge is unsampled by such
benchmarks. It does **not** support a claim that apparent target size scales as
the inverse of altitude; that relation was tested and rejected, and the manuscript
does not assert it.

---

## 2. Size

The package holds **465 files totalling 8.4 MB**. The composition
is 364 CSV result tables, 40 Python scripts, 35 JSON evidence
files, 10 LaTeX table fragments, and 6 Markdown documents.
`MANIFEST.csv` lists every file in the package except itself, with its byte
count and MD5 digest (**465 entries**; the manifest cannot hash
itself).

No single file exceeds a few megabytes, and the whole package downloads in one
request.

---

## 3. Platform

The experiments are **CPU-only**. No GPU, no CUDA, no deep-learning framework, no
robot middleware, and no simulator binary is required. A commodity laptop
completes the whole pipeline. The heaviest job is the image-level render grid,
which runs in tens of minutes on one core.

---

## 4. Environment

| Item | Requirement |
|---|---|
| Operating system | Any; tested on Windows 11 and on Linux |
| Python | 3.11 or newer |
| Third-party packages | `numpy` for the core experiments, `matplotlib` for the figures |
| Standard library only for | `csv`, `json`, `statistics`, `hashlib`, `os`, `re` |
| Shell | None required; every entry point is a plain `python script.py` |

Install the two dependencies with:

```bash
python -m pip install numpy matplotlib
```

No build step, no compilation, and no data download are needed. Two environment
variables exist, and both are optional:

| Variable | Default | Read by |
|---|---|---|
| `ROUND3_GEN_DIR` | the `code/` directory | Steps 3, 3b, 3c |
| `ROUND3_OCC_DIR` | the `code/` directory | Steps 3, 3b, 3c |

They locate `gen_data.py` and `occlusion.py`, the scene engine that Section 5
explains is not redistributed. If you place both files inside `code/`, nothing
needs to be set. Every other step, including the whole table and figure chain,
does not read them.

---

## 5. Major component description

```
structcrack_release/
|-- README.md            this file
|-- MANIFEST.csv         path, bytes, MD5, category, one-line note per file
|-- LICENSE              MIT, covers all code under code/
|-- LICENSE-DATA         CC BY 4.0, covers results/, figures/, scenarios/
|-- NOTICE               third-party attribution and redistribution boundaries
|-- code/                all simulation, analysis and figure scripts
|   |-- risk_gate.py               gate logic, L0/L1/L2 partition, feasible stations
|   |-- soft_render.py             renderer for the pixel-level visibility ratio
|   |-- feasibility_gate.py        imported but never invoked, shipped for audit
|   |-- s_compare_baselines.py     main experiment, ours against a naive proxy
|   |-- s_structcrack_exact.py     closed-form double-blind solution
|   |-- s_structcrack_joint.py     joint configuration sweep
|   |-- s_structcrack_airspace.py  airspace requirement
|   |-- s_structcrack_local.py     single-point and local analysis
|   |-- s_structcrack_l3_render.py image-level render grid
|   |-- gen_l3_tables.py           the eight L3 tables, with integrity locks
|   |-- gen_fig_JSTARS_*.py        the five figures printed in the paper
|   `-- validation/                public-imagery scope checks
|-- figures/             the five PDF figures used in the paper
|-- scenarios/           grid-definition provenance
`-- results/             every raw evidence file
    |-- compare_baselines/   the three curves of the main figure
    |-- structcrack/         exact solution and invariance evidence
    |-- airspace/            airspace sweeps
    |-- airspace_fine/       finer airspace sweeps
    |-- joint/               joint configuration results
    |-- l3_delta_crack/      image-level delta grid, medium scale
    |-- l3_delta_full/       image-level delta grid, full scale
    |-- l3_delta_full_n200/  same grid rerun at 200 scenes per cell (sample-size check)
    |-- l3_verify_medium/    re-check of the medium grid
    |-- l3_verify_full/      re-check of the full grid
    |-- l3_render_aligned/   render-layer alignment
    |-- tables/              table fragments quoted in the paper
    |-- validation/          derived quantities from public imagery
    `-- provenance/          top-level provenance digests
```

Two properties of the code deserve emphasis, because the paper states both.

**`feasibility_gate.py` is imported but never invoked.** It is shipped for
auditability only. The feasibility predicate used by the main experiment is
re-implemented inline in `s_compare_baselines.py`, and Section V-A of the
manuscript says so.

**`gen_l3_tables.py` carries nine integrity locks and four fixtures.** They force
$\Delta$ and $\bar\Delta$ to remain distinct. $\Delta$ is the overestimate taken
at the extremal station, and $\bar\Delta$ is the same quantity averaged over the
candidate height set. The two are never equal cell by cell, and the locks abort
the build if any code path merges them.

**Two components are not shipped.** The first is the scene engine: `gen_data.py`
and `occlusion.py` generate the scenes and resolve box occlusion. They are shared
with an unrelated tracking study by the same authors, they carry that study's
working terminology, and they are therefore not redistributed here. Only the
configuration sweeps call them, namely `s_structcrack_airspace.py` and
`s_structcrack_joint.py`. The second is the image renderer `carlaair_render`,
which needs a graphics card and was provided by the site where the image-level
grid was produced; `s_structcrack_l3_render.py` detects its absence and stops
after the geometric self-check. In both cases the numerical output is shipped in
full under `results/`, so every table and every figure in the paper is
reproducible from this package alone. A reader who has either component can point
`ROUND3_GEN_DIR` and `ROUND3_OCC_DIR` at the engine, or place the renderer on the
path, and rerun the relevant step; Section 7 marks which step depends on which.

---

## 6. Detailed setup instructions

```bash
# 1. Copy the package to any writable location, for example
#    D:/work/structcrack_release   or   ~/work/structcrack_release

# 2. Enter the package root
cd structcrack_release

# 3. Install the two dependencies
python -m pip install numpy matplotlib
```

To confirm the copy is intact before running anything, verify every file against
the manifest:

```bash
python -c "import csv,hashlib,os;rows=list(csv.DictReader(open('MANIFEST.csv',encoding='utf-8-sig')));bad=[r['path'] for r in rows if os.path.isfile(r['path']) and hashlib.md5(open(r['path'],'rb').read()).hexdigest()!=r['md5']];print('mismatch:',bad or 'none')"
```

If you obtained this package by cloning the Git repository, run that check
before changing any file. `.gitattributes` disables end-of-line conversion, so
a clone reproduces the digests exactly even when your Git is configured with
`core.autocrlf=true`. Editing a file, or letting an editor rewrite its line
endings, will change its digest — that is expected and is not a defect.

No directory creation, no file relocation, and no configuration file is required.
Every script resolves its output directory relative to the package root.

---

## 7. Detailed run instructions

Run these from the package root, in order. Each step overwrites only its own
outputs, so re-running any step is safe.

```bash
# Step 1 - main comparison, about half a minute (28 s measured).
#   Produces the three curves and the summary behind the main figure and main table.
python code/s_compare_baselines.py

# Step 2 - closed-form solution and invariance, under a second.
python code/s_structcrack_exact.py

# Step 3 - airspace requirement, about three minutes (200 s measured on one core).
#   Needs the scene engine, see Section 4.
python code/s_structcrack_airspace.py

# Step 3b - joint configuration sweep, about five and a half minutes (326 s).
#   Needs the scene engine, see Section 4.
python code/s_structcrack_joint.py

# Step 3c - optional: the finer ceiling grid the paper actually quotes
#   (60 scenes, grid includes 13 m). About five minutes. Needs the scene engine.
python code/s_structcrack_airspace.py --scenes 60 --ceilings 6 8 10 12 13 14 15 16 18 20 22 24 26 28 --out results/airspace_fine

# Step 4 - the eight L3 tables, including the delta integrity locks, under a second.
python code/gen_l3_tables.py

# Step 5 - image-level render grid, tens of minutes, and only with the external
#   renderer. Without it the script prints the specification and stops.
python code/s_structcrack_l3_render.py

# Step 6 - the five figures printed in the paper, seconds each.
python code/gen_fig_JSTARS_overview.py
python code/gen_fig_JSTARS_crackgeom.py
python code/gen_fig_JSTARS_deadzone.py
python code/gen_fig_JSTARS_harness.py
python code/gen_fig_JSTARS_curves.py
```

Steps 1 and 2 need nothing but numpy. Step 4 rebuilds every table from the shipped
evidence, and Step 6 reprints every figure from it, so the paper's numbers and
figures are reproducible without the engine and without the renderer. Steps 3, 3b
and 3c regenerate the sweeps whose output is already in `results/`. Step 5 is
needed only for a fresh image-level campaign.

---

## 7b. Public-imagery block

```bash
# Derived quantities from public unmanned aerial vehicle imagery.
python code/validation/auair_height_layers.py

# Station-height bound implied by the benchmark's stated ground sampling
# distance. Sources the 40-120 m figure of Section V-C.
python code/validation/benchmark_station_bound.py

# Implementation of the station-height protocol against the photogrammetric
# benchmark. Inert until its imagery is present under a local data root.
python code/validation/dortmund_visibility.py
```

The first script reads annotation files that are **not** redistributed here; see
`NOTICE` for attribution and for the download route. Its outputs are shipped
precomputed under `results/validation/`, so the paper can be checked without the
raw imagery.

The second script reads nothing, needs no third-party package, and prints the
arithmetic behind Section V-C: a one to three centimetre ground sampling distance
with a 3.9 micrometre pixel and a 16 mm lens puts the aerial stations at 41 to 123
metres, while the ground stations stand at eye height. Its record ships as
`results/validation/benchmark_station_bound.json`, and it writes nothing unless
`--out` is given.

The third script is the protocol and not a result. Nothing it would produce
appears in the manuscript, because the benchmark imagery does not sample the
height band the paper is about: its aerial stations fly tens of metres above the
roof and its ground stations stand at eye height. `NOTICE` section 2.2 states the
same, and Section V-C of the paper gives the arithmetic. The script is included so
that the protocol can be inspected and, by a reader who obtains the imagery, run.

---

## 8. Output description

Every script writes into `results/` and prints a short summary. The table below
gives expected values, so a user can tell success from silent failure.

| Output file | Produced by | Expected content |
|---|---|---|
| `results/compare_baselines/coverage_vs_step.csv` | `s_compare_baselines.py` | ours converges to **0.8859**; the naive proxy reaches **0.9915** by step 5 and stays flat; the gap is **10.56 percentage points** |
| `results/compare_baselines/l2_vs_zt.csv` | `s_compare_baselines.py` | double-blind fraction by height band, monotone non-decreasing: **0.0000, 0.0000, 0.0158, 0.0661, 0.2706** |
| `results/compare_baselines/delta_vs_ceiling.csv` | `s_compare_baselines.py` | overestimate against flight ceiling, peaking at **0.3227** at a 4 m ceiling |
| `results/compare_baselines/summary.json` | `s_compare_baselines.py` | scene count, seed, default ceiling, and the reach bound $z_t^{\max} \approx 7.44$ m |
| `results/structcrack/l2_exact_vs_zt.csv` | `s_structcrack_exact.py` | exact double-blind values **0.0278, 0.0503, 0.3986, 1.0000, 1.0000** at 0.3, 2, 5, 10 and 15 m |
| `results/structcrack/invariance.csv` | `s_structcrack_exact.py` | cross-layer invariance, maximum absolute deviation **0.0431** |
| `results/airspace/airspace_rows.csv` | `s_structcrack_airspace.py` | 2 m ceiling grid at 40 scenes: the band closes at **14, 14, 24, 28 m** for 2, 5, 10 and 15 m targets |
| `results/airspace_fine/airspace_evidence.json` | `s_structcrack_airspace.py --scenes 60 --ceilings 6 8 10 12 13 14 15 16 18 20 22 24 26 28` | **the grid the paper quotes**: $h^\star$ = **13, 13, 22, 26 m**, i.e. the intervals (12,13], (12,13], (20,22], (24,26] m. Re-running with a different scene draw can move an entry by one grid step (2 m), which is the tolerance the paper states for this sweep; the JSON shipped here is the authoritative copy |
| `results/joint/joint_L2_by_cfg.csv` | `s_structcrack_joint.py` | single-platform coverage decaying to zero as height grows |
| `results/tables/*.csv` | `gen_l3_tables.py` | the full grid quoted in the paper, with the delta locks passing |
| `results/l3_delta_full_n200/*.csv` | the same render driver, `scenes=200` | 200 rows per cell; 14 of the 18 structurally zero cells are zero on every row; grid-mean $\Delta$ = **0.418978** |
| `results/validation/*.csv` | `code/validation/auair_height_layers.py` | altitude bins and category-by-altitude counts from public imagery |
| `results/validation/benchmark_station_bound.json` | `code/validation/benchmark_station_bound.py` | aerial stations at **41.03** and **123.08** m for a 1 and a 3 cm GSD, quoted in the paper as 40 to 120 m; the band around the roof is unsampled at every roof height tested |
| `figures/fig_jstars_*.pdf` | `gen_fig_JSTARS_*.py` | the five printed figures, each drawn at its final display width |

A run that reports success but does not match these values indicates a partial
overwrite or a stale file. Delete the corresponding `results/` subdirectory and
re-run that single step.

---

## 9. Contact information

Correspondence about this package, including requests for clarification or for
materials that are not redistributed here, should be addressed to the
corresponding author of the manuscript. The affiliation and e-mail address appear
on the title page of the paper and in `NOTICE`.

---

## License

Code is released under the MIT License. Data, figures and result tables are
released under Creative Commons Attribution 4.0 International. See `LICENSE`,
`LICENSE-DATA` and `NOTICE`.

## Independence statement

This package contains no asset from a companion study on heterogeneous cross-view
association. It is built entirely from the simulation and validation work reported
in this manuscript, and it shares no dataset, model or metric with that study. The
scene engine that is deliberately not redistributed, `gen_data.py` and
`occlusion.py`, is shared code with an unrelated tracking study by the same
authors; sharing a geometry and rendering utility is not a sharing of data, model
or metric, and nothing in that study is used, cited or evaluated here. See
`NOTICE`, Section 3.
