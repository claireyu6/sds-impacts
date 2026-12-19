"""
Supplementary tables S1, S3 and S4 (paper outline v3 numbering) as CSV + one XLSX.

  S1  taxonomy (category > subcategory > specific impact) with direction of effect,
      from TAXONOMY in build_impact_table.py and the POSITIVE / NEUTRAL sets in
      build_table3_direction_classification.py; entry counts from the working file.
  S3  keyword table: keywords used for GDELT/TikTok classification
      (keyword_tables/impact_table_with_keywords.csv) beside the YouTube title-
      classification keywords (impact_table_final_v8.csv, nearest surviving
      version of the v7 table the script read).
  S4  negative-keyword lists from the collection scripts, plus the per-impact
      negative keywords column of the keyword table; records affected per list
      from count_negative_filters.py (run it first).

Outputs: manuscript/SI/TableS1_taxonomy_direction.csv, TableS3_keyword_table.csv, TableS5_*.csv, TableS6_*.csv,
         TableS4_negative_keywords.csv, SI_tables_S1_S3_S4.xlsx
"""
import ast, collections, csv, os
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment
from openpyxl.utils import get_column_letter

from build_impact_table import TAXONOMY, classify_impacts

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
META_CSV = os.path.join(ROOT, 'database', 'sds_impacts_meta_deduped_v2.csv')
KW_GDELT = os.path.join(ROOT, 'keyword_tables', 'impact_table_with_keywords.csv')
KW_YT = os.path.join(ROOT, 'keyword_tables', 'impact_table_final_v8.csv')
OUTDIR = os.path.join(ROOT, 'manuscript', 'SI')
os.makedirs(OUTDIR, exist_ok=True)

CATEGORY_ORDER = [
    "Human Health", "Animal Health", "Ecosystem Health", "Transportation and Safety",
    "Agriculture and Food Systems", "Infrastructure and Energy", "Socioeconomic Impacts",
]


def literal_assigns(path, names):
    """Read list/set constants from a script without running it."""
    out = {}
    for node in ast.walk(ast.parse(open(path, encoding='utf-8').read())):
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if getattr(t, 'id', None) in names:
                    out[t.id] = ast.literal_eval(node.value)
    return out


def read_csv(path):
    with open(path, newline='', encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def write_csv(name, rows):
    path = os.path.join(OUTDIR, name)
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return path


# ---- S1: taxonomy + direction of effect ----
d = literal_assigns(os.path.join(HERE, 'build_table3_direction_classification.py'), {'POSITIVE', 'NEUTRAL'})
POSITIVE, NEUTRAL = d['POSITIVE'], d['NEUTRAL']
direction = lambda label: 'Positive' if label in POSITIVE else 'Neutral' if label in NEUTRAL else 'Negative'

meta = read_csv(META_CSV)
n_sub = collections.Counter(r['subcategory'] for r in meta)
# entries per specific impact (an entry can match several, so these need not sum to the subcategory),
# overall and by source type -- same matching as the country tables (classify_impacts)
TYPES = ['Literature', 'Reports', 'News', 'Social media']
n_imp = collections.defaultdict(collections.Counter)
for r in meta:
    for label in classify_impacts(r['category'], r['subcategory'], r['title']):
        n_imp[(r['subcategory'], label)][r['source_type']] += 1
s1 = []
for cat in CATEGORY_ORDER:
    for (c, sub) in sorted(k for k in TAXONOMY if k[0] == cat):
        for label, kws in TAXONOMY[(c, sub)]:
            cnt = n_imp[(sub, label)]
            s1.append({'Category': c, 'Subcategory': sub, 'Specific impact': label,
                       'Direction of effect': direction(label),
                       'Subcategory entries (n)': n_sub[sub],
                       'Specific-impact entries (n)': sum(cnt.values()),
                       **{f'{t} (n)': cnt[t] for t in TYPES},
                       'Matching terms': '; '.join(kws)})
        other = n_imp[(sub, f'Other/unspecified ({sub})')]
        if other:  # entries in this subcategory that match none of its specific impacts
            s1.append({'Category': c, 'Subcategory': sub, 'Specific impact': '(no specific impact matched)',
                       'Direction of effect': '', 'Subcategory entries (n)': n_sub[sub],
                       'Specific-impact entries (n)': sum(other.values()), **{f'{t} (n)': other[t] for t in TYPES},
                       'Matching terms': ''})
unknown = (POSITIVE | NEUTRAL) - {r['Specific impact'] for r in s1}  # every coded impact is in the taxonomy
assert not unknown, f'direction labels not in taxonomy: {unknown}'

# ---- S3: keyword table ----
gd = {(r['Category'], r['Subcategory'], r['Specific_Impact']): r for r in read_csv(KW_GDELT)}
yt = {(r['Category'], r['Subcategory'], r['Specific_Impact']): r for r in read_csv(KW_YT)}
assert gd.keys() == yt.keys()
s3 = []
for cat in CATEGORY_ORDER:
    for k in [k for k in gd if k[0] == cat]:
        row = {'Category': k[0], 'Subcategory': k[1], 'Specific impact': k[2],
               'Keywords: GDELT and TikTok': gd[k]['Keywords'],
               'Keywords: YouTube titles': yt[k]['Keywords'],
               'Negative keywords': yt[k]['Negative Keywords']}
        if gd[k]['Negative Keywords'] != yt[k]['Negative Keywords']:
            row['Negative keywords'] = (f"GDELT/TikTok: {gd[k]['Negative Keywords']} | "
                                        f"YouTube: {yt[k]['Negative Keywords']}")
        s3.append(row)

# ---- S4: negative-keyword lists ----
LISTS = [
    ('scopus_lit_search/georeferenced_impacts.py', 'EXCLUDE_KEYWORDS',
     'Scopus', 'Astronomy filter: records matching any term removed (2,879 → 2,756 DOIs)'),
    ('scripts/collection/gdelt/classify_simple.py', 'EXCLUDE_KEYWORDS',
     'GDELT', 'Relevance-classifier exclusion list (false positives such as mining companies)'),
    ('scripts/collection/gdelt/automate_classification.py', 'DEFAULT_NEGATIVE_KEYWORDS',
     'GDELT', 'Global negative terms in the provisional keyword pass (confidence penalty, not removal)'),
    ('scripts/collection/youtube/discovery_youtube.py', 'MARTIAN_KEYWORDS',
     'YouTube', 'Extraterrestrial-dust filter in the discovery search (not in the final file chain)'),
]
s4 = []
for rel, name, source, use in LISTS:
    terms = literal_assigns(os.path.join(ROOT, rel), {name})[name]
    for t in terms:
        s4.append({'List': name, 'Source': source, 'Applied in': use, 'Script': rel,
                   'Term': t, 'Applies to': 'all records'})
neg = collections.defaultdict(set)
for k, r in yt.items():
    for t in r['Negative Keywords'].split(','):
        if t.strip():
            neg[t.strip()].add(k[1])
for t in sorted(neg):
    s4.append({'List': 'Negative Keywords column', 'Source': 'Keyword table',
               'Applied in': 'Per-impact negatives; applied as a confidence penalty in the GDELT keyword pass (hits recorded in the GDELT files); no YouTube/TikTok step found',
               'Script': 'keyword_tables/impact_table_final_v8.csv', 'Term': t,
               'Applies to': '; '.join(sorted(neg[t]))})

# ---- S5: entries by category, source, and source type; S6: category x source-type row % ----
N = len(meta)
pct = lambda a, b: round(100 * a / b, 1)
s5 = []
for field, label in [('category', 'Category'), ('source', 'Source'), ('source_type', 'Source type')]:
    for k, n in collections.Counter(r[field] for r in meta).most_common():
        s5.append({'Grouping': label, 'Value': k, 'Entries': n, 'Share of database (%)': pct(n, N)})
TYPES = ['Literature', 'Reports', 'News', 'Social media']
by_ct = collections.defaultdict(collections.Counter)
for r in meta:
    by_ct[r['category']][r['source_type']] += 1
s6 = []
for cat in sorted(by_ct, key=lambda c: -sum(by_ct[c].values())):
    n = sum(by_ct[cat].values())
    s6.append({'Category': cat, **{f'% {t}': pct(by_ct[cat][t], n) for t in TYPES}, 'Entries': n})

paths = [write_csv('TableS1_taxonomy_direction.csv', s1),
         write_csv('TableS5_entries_by_category_source.csv', s5),
         write_csv('TableS6_category_by_source_type.csv', s6),
         write_csv('TableS3_keyword_table.csv', s3),
         write_csv('TableS4_negative_keywords.csv', s4)]

# ---- one workbook for the SI ----
wb = Workbook()
wb.remove(wb.active)
counts_csv = os.path.join(OUTDIR, 'TableS4_removal_counts.csv')
s4_counts = read_csv(counts_csv) if os.path.exists(counts_csv) else []
sheets = [('S1 Taxonomy', s1), ('S3 Keywords', s3), ('S4 Negative keywords', s4)]
if s4_counts:
    sheets.append(('S4 Removal counts', s4_counts))
sheets += [('S5 Entries', s5), ('S6 Category x source', s6)]
for title, rows in sheets:
    ws = wb.create_sheet(title)
    ws.append(list(rows[0]))
    for r in rows:
        ws.append([r[k] for k in rows[0]])
    for c in ws[1]:
        c.font = Font(bold=True)
    for i, k in enumerate(rows[0], 1):
        width = min(60, max(len(k), *(len(str(r[k])) for r in rows)) + 2)
        ws.column_dimensions[get_column_letter(i)].width = width
        for c in ws[get_column_letter(i)][1:]:
            c.alignment = Alignment(wrap_text=True, vertical='top')
    ws.freeze_panes = 'A2'
wb.save(os.path.join(OUTDIR, 'SI_tables_S1_S3_S4.xlsx'))

dirs = collections.Counter(r['Direction of effect'] for r in s1)
print(f'S1: {sum(1 for r in s1 if r["Direction of effect"])} specific impacts (+ {sum(1 for r in s1 if not r["Direction of effect"])} no-match rows) in {len({r["Subcategory"] for r in s1})} subcategories; {dict(dirs)}')
print(f'S3: {len(s3)} rows; keywords identical in {sum(r["Keywords: GDELT and TikTok"] == r["Keywords: YouTube titles"] for r in s3)}')
print(f'S4: {len(s4)} rows ({sum(1 for r in s4 if r["Source"] != "Keyword table")} from scripts, {len(neg)} unique per-impact terms)')
for p in paths:
    print('  ', os.path.relpath(p, ROOT))
