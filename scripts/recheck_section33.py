"""
Section 3.3 recheck (task 7, Dec 2026): literature shares quoted in the drafts vs the working file.

Output: manuscript/section33_recheck_2026-12-15.csv  (quoted value, where it was quoted, recount)
        and the top / bottom five subcategories by literature share (all, and n >= 15)
"""
import collections, csv, os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
META_CSV = os.path.join(ROOT, 'database', 'sds_impacts_meta_deduped_v2.csv')
OUT = os.path.join(ROOT, 'manuscript', 'section33_recheck_2026-12-15.csv')

with open(META_CSV, newline='', encoding='utf-8-sig') as f:
    rows = list(csv.DictReader(f))


def lit_share(field):
    t = collections.defaultdict(lambda: [0, 0])
    for r in rows:
        t[r[field]][0] += r['source_type'] == 'Literature'
        t[r[field]][1] += 1
    return {k: (round(100 * a / b, 1), a, b) for k, (a, b) in t.items()}


cat, sub = lit_share('category'), lit_share('subcategory')
QUOTED = [  # (item, level, quoted %, where quoted)
    ('Transportation and Safety', 'category', 31.1, 'draft v2/v3 §3.3, abstract'),
    ('Socioeconomic Impacts', 'category', 29.9, 'draft v2/v3 §3.3, abstract'),
    ('Ecosystem Health', 'category', 92.0, 'draft v2/v3 §3.3, abstract'),
    ('Cardiovascular Health', 'subcategory', 97.4, "Claire's docx (task file)"),
    ('Cardiovascular Health', 'subcategory', 96.7, 'draft v3 §3.3'),
    ('Marine Ecosystems', 'subcategory', 93.4, "Claire's docx (task file)"),
    ('Marine Ecosystems', 'subcategory', 93.3, 'draft v3 §3.3'),
    ('Toxic and Environmental Exposures', 'subcategory', 94.1, 'draft v3 §3.3'),
    ('Road Transportation', 'subcategory', 21.1, 'draft v3 §3.3'),
    ('Community and Well-Being', 'subcategory', 22.2, 'draft v3 §3.3'),
    ('Buildings and Infrastructure', 'subcategory', 23.5, 'draft v3 §3.3'),
]
out = []
for item, level, q, where in QUOTED:
    pct, lit, n = (cat if level == 'category' else sub)[item]
    out.append({'item': item, 'level': level, 'quoted_pct': q, 'quoted_in': where, 'recount_pct': pct,
                'literature_n': lit, 'total_n': n, 'match': 'yes' if abs(pct - q) < 0.05 else 'NO'})
ranked_all = sorted(sub.items(), key=lambda kv: (kv[1][0], kv[1][2]))
ranked_15 = [kv for kv in ranked_all if kv[1][2] >= 15]
for label, ranked in (('all subcategories', ranked_all), ('subcategories with n >= 15', ranked_15)):
    for pos, (k, (pct, lit, n)) in [('bottom', x) for x in ranked[:5]] + [('top', x) for x in ranked[::-1][:5]]:
        out.append({'item': k, 'level': f'{pos} 5 by literature share, {label}', 'quoted_pct': '', 'quoted_in': '',
                    'recount_pct': pct, 'literature_n': lit, 'total_n': n, 'match': ''})
with open(OUT, 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(out[0]))
    w.writeheader(); w.writerows(out)
for o in out:
    print(f"{o['item'][:34]:<34} {o['level'][:44]:<44} quoted {str(o['quoted_pct']):>5} -> {o['recount_pct']:>5}  ({o['literature_n']}/{o['total_n']}) {o['match']}")
