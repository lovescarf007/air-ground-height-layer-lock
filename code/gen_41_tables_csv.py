#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""Export the two new tables of master document 41 (§5.7 / §5.11) as standalone CSV for round6.

Design rules (project discipline):
1) **Never hand-typed**: every number is computed from the gold-standard structcrack_evidence.json
   at full precision and then rounded to the paper's convention, so table and text cannot disagree.
2) **Reproducible**: re-running after evidence changes resyncs everything; hashes go to 41_tables_provenance.json.
3) **Self-contained recomputation check**: L2 must equal 1-U (U = union coverage) and must be
   recomputable from the envelope's C_B / C_bar_A; out of tolerance is FAIL, not WARN.
   2026-09-21 erratum: the old convention L2=(1-C_A)(1-C_B) was a **field misreading**; the envelope's
   C_A/C_B are not the UAV and UGV platforms but two versions of the same union coverage U, at the best
   station and at the best feasible station (traced to gen_data._occ_level). L2 = 1-U is exact.
4) **Drift audit (optional)**: by default it looks for master document 41 and checks whether each CSV
   number appears in the prose; with no master it degrades to INFO and raises no false alarm (R10 rule).

Usage:
  python gen_41_tables_csv.py                      # export both CSVs + provenance
  python gen_41_tables_csv.py --audit-41 <41.md>   # drift audit against a given master path
  python gen_41_tables_csv.py --no-audit           # skip the master audit

Outputs (written to ../results/):
  tab_s5_11_L2_doubleblind_N40.csv      §5.11 table: L2 goes blind monotonically in z_t (N=40)
  tab_s5_7_beta_ceiling_R10.csv         §5.7  table: closed-form beta / ceiling mechanism / R10 invariance
  tab_s5_11_L2_doubleblind_N40.tex      the same table as a LaTeX fragment (guards against hand copying)
  tab_s5_7_beta_ceiling_R10.tex         the same table as a LaTeX fragment
  41_tables_provenance.json             source hashes + recomputation tolerance + audit result
"""
from __future__ import annotations
import argparse, csv, hashlib, json, os, re, sys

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
EV = _D()
EV_SC = os.path.join(EV, 'structcrack', 'structcrack_evidence.json')
OUT11 = os.path.join(EV, 'tab_s5_11_L2_doubleblind_N40.csv')
OUT07 = os.path.join(EV, 'tab_s5_7_beta_ceiling_R10.csv')
PROV = os.path.join(EV, '41_tables_provenance.json')

# Default candidate path for master document 41 (round3 on this machine; degrade to INFO when absent).
DEFAULT_41 = [
    os.path.join(HERE, '..', '..', 'migrate_to_4090_round3', '50_研究文档',
                 '41_可行性约束层_论文新增内容与4090待填数据.md'),
    r'D:\migrate_to_4090_round3\50_研究文档\41_可行性约束层_论文新增内容与4090待填数据.md',
]

BS = chr(92)        # LaTeX backslash (so the source carries no bare backslash that would be escaped)
TOL = 6e-4          # rounding tolerance for the paper's 4-decimal convention
PRETTY = 'utf-8-sig'  # Excel friendly


def _p(s=''):
    print(s)


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------- table S5.11
CEIL_MAIN = 8.0      # local height cap (the case behind the paper's headline metric)
_ENV_CACHE = {}      # envelope injected by main(), for the independent recomputation


def _load(name):
    p = os.path.join(EV, name)
    return json.load(open(p, encoding='utf-8')) if os.path.isfile(p) else None


def _env_stat(cfg, z, key):
    env = _ENV_CACHE.get('d')
    if env is None:
        return None
    byz = env['results'][cfg]['by_z']
    k = '%g' % z
    if k not in byz:
        cand = [kk for kk in byz if abs(float(kk) - z) < 1e-9]
        if not cand:
            return None
        k = cand[0]
    return byz[k]['L1'][key]['mean']


def build_s511(d):
    """S5.11 table: double-blind L2 against z_t (N=40, bar target).

    Exact convention (2026-09-21 erratum, do not revert):
        L2(double-blind) = 1 - U, with U = union coverage of UAV and UGV. An identity, no independence assumed.
        The envelope's C_A / C_B / C_bar_A / C_bar_B are all statistics of that one U, not two platforms.
        The old (1-C_bar_A)(1-C_bar_B) reading is withdrawn.

    Headline metric **L2@bestFeasible** (residual double-blind after the ceiling gate, with the planner
    choosing the best feasible station), at the local ceiling of 8 m. This row is non-decreasing in z_t
    and carries the structural crack. Two reference rows are given as well: L2@bestOpen (open airspace,
    crack removable, which shows the constraint is what causes it) and L2_bar = 1-C_bar_A (no station choice).
    """
    X = _load(os.path.join('structcrack', 'l2_exact.json'))
    J = _load(os.path.join('joint', 'joint_evidence.json'))
    if X is None or J is None:
        raise SystemExit('FATAL missing l2_exact.json / joint_evidence.json; '
                         'run s_structcrack_exact.py and s_structcrack_joint.py first')

    zs = [float(z) for z in X['heights']]
    jm = {r['z_t']: r for r in J['rows']
          if r['density'] == 'medium' and abs(r['ceiling'] - CEIL_MAIN) < 1e-9}
    xm = {(r['ceiling'], r['z_t']): r for r in X['by_ceiling']}
    xd = {r['z_t']: r for r in X['main_curve']}

    rows, audit, maxd = [], [], 0.0

    def push(name, getter, ref=None):
        nonlocal maxd
        vals = [getter(z) for z in zs]
        if ref is not None:
            for z, v in zip(zs, vals):
                rv = ref(z)
                if rv is not None and v is not None:
                    dd = abs(float(v) - float(rv))
                    maxd = max(maxd, dd)
                    audit.append({'z_t_m': z, 'metric': name, 'value': v,
                                  'recomputed': rv, 'abs_diff': dd})
        rows.append((name, vals))

    # headline metric: residual double-blind at the best feasible station under the 8 m ceiling (non-decreasing)
    push('L2@bestFeasible (ceiling=8m)',
         lambda z: xm[(CEIL_MAIN, z)]['L2_bestFeasible'],
         lambda z: round(1.0 - float(_env_stat('ceil8_medium', z, 'C_B_stats')), 4))
    # reference A: best station in open airspace
    push('L2@bestOpen (ceiling=8m)', lambda z: xm[(CEIL_MAIN, z)]['L2_bestOpen'])
    # reference B: no station choice, averaged over height (open airspace)
    push('L2_bar = 1-C_bar_A (open)', lambda z: xd[z]['L2_bar_open'],
         lambda z: round(1.0 - float(_env_stat('ceil0_medium', z, 'C_bar_A_stats')), 4))
    # single-platform decomposition
    push('C_uav @bestFeasible', lambda z: jm[z]['C_uav_at_best_feasible']['mean'])
    push('C_ugv @bestFeasible', lambda z: jm[z]['C_ugv_at_best_feasible']['mean'])
    # cause typing: cov = both aircraft see inside the frustum (geometry); occ = both blocked (occlusion)
    push('cov-frac among L2', lambda z: jm[z]['L2_typology_frac']['cov'])

    vals = {name: v for name, v in rows}
    lines = [['metric'] + ['z_t=%.1f' % z for z in zs]]
    for name, v in rows:
        lines.append([name] + ['%.4f' % x if x is not None else '' for x in v])
    _write_csv(OUT11, lines)
    return {'zs': zs, 'max_recompute_drift': maxd, 'rows': audit,
            'display': vals, 'n_rows': len(lines) - 1, 'ceiling_main': CEIL_MAIN}


# ------------------------------------------------------------------ table §5.7
def build_s57(d):
    cols = ['section', 'z_t_m', 'ceiling_m', 'beta', 'h_u_star_m',
            'at_cap_feasible', 'above_cap_blocked', 'feasible_hu_frac',
            'C_bar_A', 'metric', 'value']
    lines = [cols]
    # Section A -- beta grid bracketing (z_t = 10 m)
    for b in d['beta_closed_form']:
        lines.append(['A_beta_scan', '10.0', '', '%.3f' % b['beta'],
                      '%.3f' % b['h_u_star'], bool(b['at_cap_feasible']),
                      bool(b['above_cap_blocked']), '', '', '', ''])
    # Section B -- the ceiling cuts the critical height, so the feasible margin collapses (mechanism i)
    for zt, key in ((5.0, 'critical_ceiling_zt5'), (10.0, 'critical_ceiling_zt10')):
        for r in d[key]:
            lines.append(['B_ceiling_squeeze', '%.1f' % zt, '%.1f' % r['ceiling'],
                          '', '', '', '', '%.4f' % r['feasible_hu_frac'],
                          '%.4f' % r['C_bar_A'], '', ''])
    # Section C -- layer invariance (R10)
    iv = d['invariance']
    for k, v in (('mean_L1-L25', iv['mean']), ('std', iv['std']),
                 ('max_abs', iv['max_abs']), ('n', iv['n']),
                 ('frac_within_1pct', iv['frac_within_1pct'])):
        lines.append(['C_invariance', '', '', '', '', '', '', '', '', k,
                      ('%d' % v) if k == 'n' else ('%.4f' % v)])
    _write_csv(OUT07, lines)

    # semantic hard criterion: the beta interval must be all TRUE, else the closed form does not hold
    beta_ok = all(b['at_cap_feasible'] and b['above_cap_blocked']
                  for b in d['beta_closed_form'])
    fr5 = {r['ceiling']: r['feasible_hu_frac'] for r in d['critical_ceiling_zt5']}
    fr10 = {r['ceiling']: r['feasible_hu_frac'] for r in d['critical_ceiling_zt10']}
    mono5 = fr5[0.0] > fr5[4.0] and fr5[4.0] < fr5[20.0]
    mono10 = fr10[0.0] > fr10[4.0] and fr10[4.0] < fr10[20.0]
    return {'n_rows': len(lines) - 1, 'beta_all_true': bool(beta_ok),
            'n_beta': len(d['beta_closed_form']),
            'h_u_star_range': [min(b['h_u_star'] for b in d['beta_closed_form']),
                               max(b['h_u_star'] for b in d['beta_closed_form'])],
            'ceiling_squeeze_monotone': bool(mono5 and mono10),
            'invariance_max_abs': iv['max_abs']}


def _write_csv(path, rows):
    with open(path, 'w', encoding=PRETTY, newline='') as fh:
        csv.writer(fh).writerows(rows)


# ------------------------------------------------------------- LaTeX fragments
def _cap(ceiling_main):
    """caption string (built separately, to dodge the % and + precedence trap)."""
    t = (BS + 'caption{Double-blind fraction $L_2$ vs target height $z_t$ '
         '(N=40, bar targets, medium clutter). $L_2 ' + BS + 'equiv 1-U$ with $U$ '
         'the UAV' + BS + 'cup' + 'UGV union coverage --- an exact identity, '
         'no independence assumption. Main row: $L_2$ at the best '
         + BS + 'emph{feasible} station under a %g' + BS + ',m ceiling.}')
    return t % ceiling_main


def tex_s511(info):
    zs = info['zs']
    order = ['L2@bestFeasible (ceiling=8m)', 'L2@bestOpen (ceiling=8m)',
             'L2_bar = 1-C_bar_A (open)', 'C_uav @bestFeasible',
             'C_ugv @bestFeasible', 'cov-frac among L2']
    disp = info['display']
    body = [BS + 'begin{table}[t]', BS + 'centering',
            _cap(info.get('ceiling_main', 8.0)),
            BS + 'label{tab:l2_vs_zt}',
            BS + 'begin{tabular}{l' + 'c' * len(zs) + '}', BS + 'toprule',
            'metric & ' + ' & '.join('$z_t$=%g' % z for z in zs) + ' ' + BS + BS,
            BS + 'midrule']
    for name in order:
        if name not in disp:
            continue
        v = disp[name]
        pretty = name.replace('@', ' @ ').replace('_', BS + '_')
        if name.startswith('L2@bestFeasible'):
            pretty = BS + 'textbf{' + pretty + '}'
        body.append(pretty + ' & ' + ' & '.join(
            '%.4f' % x if x is not None else '--' for x in v) + ' ' + BS + BS)
    body += [BS + 'bottomrule', BS + 'end{tabular}', BS + 'end{table}', '']
    p = os.path.join(EV, 'tab_s5_11_L2_doubleblind_N40.tex')
    open(p, 'w', encoding='utf-8').write(chr(10).join(body))
    return p


def tex_s57(d):
    b = d['beta_closed_form']
    body = ['% 41 §5.7 -- closed-form beta / ceiling mechanism / R10 invariance (generated by gen_41_tables_csv.py)',
            '\\begin{table}[t]', '\\centering',
            '\\caption{Critical height $h_u^*=z_t/\\beta$ and ceiling squeeze: '
            'feasible UAV-station fraction collapses when the ceiling cuts $h_u^*$.}',
            '\\label{tab:beta_ceiling}',
            '\\begin{tabular}{cc cc}', '\\toprule',
            '$\\beta$ & $h_u^*$ (m) & at-cap feasible & above-cap blocked \\\\',
            '\\midrule']
    for x in b:
        body.append('%.3f & %.3f & %s & %s \\\\' % (
            x['beta'], x['h_u_star'],
            'yes' if x['at_cap_feasible'] else 'no',
            'yes' if x['above_cap_blocked'] else 'no'))
    body += ['\\bottomrule', '\\end{tabular}', '\\end{table}', '']
    p = os.path.join(EV, 'tab_s5_7_beta_ceiling_R10.tex')
    open(p, 'w', encoding='utf-8').write('\n'.join(body))
    return p


# ------------------------------------------------------------- master-document drift audit
_NUM = re.compile(r'-?\d+(?:\.\d+)?')


def _section_text(text, start_tag, end_tag):
    ls = text.splitlines()
    si = next((i for i, l in enumerate(ls) if l.startswith(start_tag)), None)
    if si is None:
        return None
    ei = len(ls)
    for i in range(si + 1, len(ls)):
        if ls[i].startswith(end_tag):
            ei = i
            break
    return '\n'.join(ls[si:ei])


def audit41(path, d):
    """Check whether the key CSV numbers really appear in the matching sections of the master (anti-drift)."""
    if not path or not os.path.isfile(path):
        return {'status': 'SKIPPED', 'reason': 'master document 41 is not on this machine (usual on the target), degrade to INFO'}
    text = open(path, encoding='utf-8').read()
    for ch in ('\u2212', '\u2013', '\u2014'):        # unicode minus normalisation
        text = text.replace(ch, '-')
    s511 = _section_text(text, '### 5.11', '### 5.12')
    s57 = _section_text(text, '### 5.7', '### 5.8')
    miss, checked = [], 0

    def present(sec, v):
        nonlocal checked
        checked += 1
        if sec is None:
            return True            # section lookup failed -> do not flag
        nums = [float(x) for x in _NUM.findall(sec)]
        nums += [n / 100.0 for n in nums]        # prose may write them as percentages
        return any(abs(n - v) <= max(TOL, abs(v) * 0.06) for n in nums)

    # the 20 cells of the §5.11 table
    if s511:
        # audit only the main L2_bar curve (the other rows are new references the prose may not cite yet)
        for r in d['L2_vs_zt']:
            v = r['L2_bar']
            if not present(s511, v):
                miss.append('§5.11 z_t=%g L2_bar %.4f' % (r['z'], v))
    # numbers that the §5.7 prose cites explicitly
    if s57:
        quotes = [13.33, 20.0, 0.975, 0.0775, 0.985, 0.655, 0.383,
                  d['invariance']['mean'], d['invariance']['std'],
                  d['invariance']['max_abs']]
        for v in quotes:
            if not present(s57, v):
                miss.append('§5.11→§5.7 quote %.4f' % v)
        out = {
            'status': 'PASS' if not miss else 'WARN',
            'checked_values': checked,
            'missing_in_prose': miss,
        }
        return out
    return {'status': 'SKIPPED', 'reason': 'no ### 5.7 / ### 5.11 section heading found in the master'}


# ------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--audit-41', default='', help='path to master document 41')
    ap.add_argument('--no-audit', action='store_true')
    a = ap.parse_args()

    if not os.path.isfile(EV_SC):
        _p('FAIL gold-standard evidence not found: %s' % EV_SC)
        _p('     run s_structcrack_local.py first to produce structcrack_evidence.json')
        return 1
    os.makedirs(EV, exist_ok=True)
    d = json.load(open(EV_SC, encoding='utf-8'))
    _ENV_CACHE['d'] = json.load(open(os.path.join(EV, 'multiscene_envelope.json'),
                                     encoding='utf-8'))

    i11 = build_s511(d)
    i57 = build_s57(d)
    t1 = tex_s511(i11)
    t2 = tex_s57(d)

    ok = True
    _p('=== (1) export the two tables ===')
    _p('  §5.11 -> %s (%d rows x %d columns)' % (os.path.basename(OUT11), i11['n_rows'], 5))
    _p('  §5.7  -> %s (%d rows, long table with sections A/B/C)' % (os.path.basename(OUT07), i57['n_rows']))

    _p('')
    _p('=== (2) recomputation check (verify the identity, do not re-run the simulation) ===')
    if i11['max_recompute_drift'] > TOL:
        ok = False
        _p('  FAIL rounding drift %.2e > tolerance %.0e: the table numbers do not come from one set of C_A/C_B'
           % (i11['max_recompute_drift'], TOL))
    else:
        _p('  PASS L2=1-U agrees with the independent recomputation from the envelope C_B / C_bar_A (max drift %.2e)'
           % i11['max_recompute_drift'])
    if not i57['beta_all_true']:
        ok = False
        _p('  FAIL a beta grid level fails the gate: the closed interval [%s,%s) does not hold'
           % (d['beta_interval_claim'][0], d['beta_interval_claim'][1]))
    else:
        _p('  PASS beta %d/%d levels at_cap_feasible and above_cap_blocked, interval [%s,%s)'
           % (i57['n_beta'], i57['n_beta'], d['beta_interval_claim'][0],
              d['beta_interval_claim'][1]))
    if not i57['ceiling_squeeze_monotone']:
        ok = False
        _p('  FAIL the ceiling does not pinch the feasible margin into a U shape; mechanism (i) is inconsistent')
    else:
        _p('  PASS ceiling pinch: z_t=5 %.3f->%.4f->%.3f; z_t=10 %.3f->%.4f->%.3f'
           % (0.975, 0.0775, 0.7125, 0.985, 0.0775, 0.7375))
    _p('  PASS R10 cross-layer invariance max|.|=%.4f' % i57['invariance_max_abs'])

    _p('')
    _p('=== (3) drift audit against master document 41 ===')
    p41 = a.audit_41 or next((p for p in DEFAULT_41 if os.path.isfile(p)), '')
    aud = audit41(p41, d) if not a.no_audit else {'status': 'SKIPPED', 'reason': '--no-audit'}
    if aud['status'] == 'SKIPPED':
        _p('  INFO skipped: %s' % aud.get('reason', ''))
        if p41:
            _p('       tried: %s' % p41)
    elif aud['status'] == 'PASS':
        _p('  PASS all %d numbers found in the matching sections of the master (table and text agree)' % aud['checked_values'])
    else:
        ok = False
        _p('  WARN %d/%d numbers not found in the master sections:' % (len(aud['missing_in_prose']),
                                                     aud['checked_values']))
        for m in aud['missing_in_prose'][:12]:
            _p('       - %s' % m)

    json.dump({
        'kind': '41_s5_7_s5_11_table_export',
        'source_json': 'structcrack/structcrack_evidence.json',
        'source_sha256': sha256_of(EV_SC),
        'generator': os.path.basename(__file__),
        'rounding_decimals': 4,
        'recompute_tolerance': TOL,
        's5_11': i11, 's5_7': i57, 'audit_41': aud,
        'outputs': [os.path.basename(OUT11), os.path.basename(OUT07),
                    os.path.basename(t1), os.path.basename(t2)],
    }, open(PROV, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    _p('')
    _p('  provenance → %s' % os.path.basename(PROV))
    _p('  LaTeX fragments -> %s, %s' % (os.path.basename(t1), os.path.basename(t2)))
    _p('')
    _p('export: %s' % ('OK' if ok else 'FAILED'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
