"""
New Results numbers asked for in paper outline v3 (§3.1–3.3), from the working file.

  1. Country × subcategory cells: share filled only by non-literature sources
     (= cells literature alone would leave empty), overall and per subcategory.
  2. Entries without a country: do they differ by source and category? (chi-square)
  3. Top / bottom five subcategories; direction of effect of entries, via the
     specific-impact matching in build_impact_table.py.

Country-level units are sovereign states, territories and disputed units
(region-level entries are not counted as geolocated).

Outputs in manuscript/analysis/: cells_by_subcategory.csv, no_country_by_source.csv,
no_country_by_category.csv, direction_of_effect.csv; summary printed.
"""
import ast, collections, csv, os
from scipy.stats import chi2_contingency

from build_impact_table import classify_impacts

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
ISO_CSV = os.path.join(ROOT, 'database', 'sds_impacts_meta_deduped_v2_iso3.csv')
OUTDIR = os.path.join(ROOT, 'manuscript', 'analysis')
os.makedirs(OUTDIR, exist_ok=True)
NATIONAL = {'sovereign', 'territory', 'disputed'}

with open(ISO_CSV, newline='', encoding='utf-8-sig') as f:
    rows = list(csv.DictReader(f))
N = len(rows)
lit = lambda r: r['source_type'] == 'Literature'
pct = lambda a, b: round(100 * a / b, 1) if b else 0.0


def write(name, out):
    with open(os.path.join(OUTDIR, name), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)


# ---- 1. cells ----
cells = collections.defaultdict(lambda: [False, False])  # (iso3, sub) -> [literature, non-literature]
for r in rows:
    if r['unit_type'] in NATIONAL:
        cells[(r['iso3'], r['subcategory'])][0 if lit(r) else 1] |= True
kind = {k: ('both' if a and b else 'literature only' if a else 'non-literature only') for k, (a, b) in cells.items()}
tot = collections.Counter(kind.values())
n_cells = len(kind)
per_sub = collections.defaultdict(collections.Counter)
for (iso, sub), k in kind.items():
    per_sub[sub][k] += 1
out = []
for sub, c in per_sub.items():
    n = sum(c.values())
    out.append({'subcategory': sub, 'populated_cells': n, 'both': c['both'],
                'literature_only': c['literature only'], 'non_literature_only': c['non-literature only'],
                'pct_empty_without_literature': pct(c['non-literature only'], n),
                'pct_needing_literature': pct(c['literature only'], n)})
out.sort(key=lambda x: -x['pct_empty_without_literature'])
write('cells_by_subcategory.csv', out)
big = [o for o in out if o['populated_cells'] >= 10]

# ---- 2. entries without a country ----
def no_country_table(field):
    t = collections.defaultdict(lambda: [0, 0])
    for r in rows:
        t[r[field]][0 if r['unit_type'] in NATIONAL else 1] += 1
    chi2, p, dof, _ = chi2_contingency([v for v in t.values()])
    o = [{field: k, 'entries': a + b, 'with_country': a, 'without_country': b, 'pct_without': pct(b, a + b)}
         for k, (a, b) in sorted(t.items(), key=lambda kv: -sum(kv[1]))]
    return o, chi2, p, dof

nc_src, chi_s, p_s, d_s = no_country_table('source')
nc_cat, chi_c, p_c, d_c = no_country_table('category')
write('no_country_by_source.csv', nc_src)
write('no_country_by_category.csv', nc_cat)
n_without = sum(o['without_country'] for o in nc_src)

# ---- 3. top / bottom subcategories and direction ----
sub_n = collections.Counter(r['subcategory'] for r in rows).most_common()
d = {}
for node in ast.walk(ast.parse(open(os.path.join(HERE, 'build_table3_direction_classification.py')).read())):
    if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') in ('POSITIVE', 'NEUTRAL'):
        d[node.targets[0].id] = ast.literal_eval(node.value)
direction = lambda l: 'Positive' if l in d['POSITIVE'] else 'Neutral' if l in d['NEUTRAL'] else 'Negative'
entry_dir = collections.Counter()
pair_dir = collections.Counter()
unmatched = 0
for r in rows:
    labels = [l for l in classify_impacts(r['category'], r['subcategory'], r['title']) if not l.startswith('Other/unspecified')]
    if not labels:
        unmatched += 1
        continue
    dirs = {direction(l) for l in labels}
    for l in labels:
        pair_dir[direction(l)] += 1
    entry_dir['Positive' if 'Positive' in dirs else 'Neutral only' if dirs == {'Neutral'} else
              'Negative (with neutral)' if dirs == {'Negative', 'Neutral'} else 'Negative'] += 1
matched = N - unmatched
write('direction_of_effect.csv', [{'entry_direction': k, 'entries': v, 'pct_of_matched': pct(v, matched)}
                                  for k, v in entry_dir.most_common()])

# ---- summary ----
print(f'1. Populated country × subcategory cells: {n_cells}')
for k in ('both', 'literature only', 'non-literature only'):
    print(f'   {k}: {tot[k]} ({pct(tot[k], n_cells)}%)')
print('   most dependent on non-literature (cells ≥ 10, % empty without literature):')
for o in big[:3]:
    print(f"     {o['subcategory']}: {o['pct_empty_without_literature']}% of {o['populated_cells']}")
print('   most literature-dependent (lowest % non-literature-only):')
for o in sorted(big, key=lambda x: (x['pct_empty_without_literature'], -x['pct_needing_literature']))[:3]:
    print(f"     {o['subcategory']}: {o['pct_empty_without_literature']}% non-lit only, {o['pct_needing_literature']}% lit only, of {o['populated_cells']}")
print(f'2. Entries without a country: {n_without} of {N} ({pct(n_without, N)}%)')
print(f'   by source: chi2 = {chi_s:.1f}, df = {d_s}, p = {p_s:.2g}; ' + ', '.join(f"{o['source']} {o['pct_without']}%" for o in nc_src))
print(f'   by category: chi2 = {chi_c:.1f}, df = {d_c}, p = {p_c:.2g}; ' + ', '.join(f"{o['category']} {o['pct_without']}%" for o in nc_cat))
print('3. Top 5: ' + ', '.join(f'{s} {n}' for s, n in sub_n[:5]))
print('   Bottom 5: ' + ', '.join(f'{s} {n}' for s, n in sub_n[-5:]))
print(f'   Direction: {matched} of {N} entries matched a specific impact ({pct(matched, N)}%)')
for k, v in entry_dir.most_common():
    print(f'     {k}: {v} ({pct(v, matched)}%)')
print('   impact assignments: ' + ', '.join(f'{k} {v}' for k, v in pair_dir.most_common()))
