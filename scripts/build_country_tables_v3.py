"""
Country tables, Dec 2026 revision (task 2 of FIGURE_TASKS_2026-12.md).

Main text: top 25 countries by entries x 7 categories, plus one "All other countries" row.
Supplement (Table S8): every country x 30 subcategories, as .xlsx and .csv (not an image).

Cell = entry count + a symbol for which sources document it, and a fill colour that carries
the same information (the symbol keeps it readable in grayscale):
  *  confirmed            literature and non-literature   blue
  #  literature only                                      light amber
  $  non-literature only                                  gray
     none                                                 white

Countries = sovereign states, territories and disputed units (region-level entries excluded),
from database/sds_impacts_meta_deduped_v2_iso3.csv.

Outputs: visualizations/table_country_category_v3{_300dpi.png,.pdf,_web.png,.csv}
         manuscript/SI/TableS8_country_by_subcategory_v3.{xlsx,csv}
"""
import collections, csv, os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
ISO_CSV = os.path.join(ROOT, 'database', 'sds_impacts_meta_deduped_v2_iso3.csv')
VIS = os.path.join(ROOT, 'visualizations')
SI = os.path.join(ROOT, 'manuscript', 'SI')
TOP_N = 25
NATIONAL = {'sovereign', 'territory', 'disputed'}
CATEGORY_ORDER = ["Human Health", "Ecosystem Health", "Transportation and Safety", "Infrastructure and Energy",
                  "Socioeconomic Impacts", "Agriculture and Food Systems", "Animal Health"]
SHORT = {"Human Health": "Human\nHealth", "Ecosystem Health": "Ecosystem\nHealth",
         "Transportation and Safety": "Transport.\n& Safety", "Infrastructure and Energy": "Infrastr.\n& Energy",
         "Socioeconomic Impacts": "Socio-\neconomic", "Agriculture and Food Systems": "Agric. &\nFood",
         "Animal Health": "Animal\nHealth"}
STATUS = {  # key: (symbol, fill, legend text)
    'both': ('*', '#9DC3E6', 'confirmed (literature and non-literature)'),
    'lit': ('#', '#FCE4B0', 'literature only'),
    'nonlit': ('$', '#D9D9D9', 'non-literature only'),
    'none': ('', '#FFFFFF', 'none'),
}
plt.rcParams['font.family'] = 'Times New Roman'


def status(has_lit, has_non):
    return 'both' if has_lit and has_non else 'lit' if has_lit else 'nonlit' if has_non else 'none'


with open(ISO_CSV, newline='', encoding='utf-8-sig') as f:
    rows = [r for r in csv.DictReader(f) if r['unit_type'] in NATIONAL]
SUBCATS = collections.OrderedDict()
for cat in CATEGORY_ORDER:
    SUBCATS[cat] = sorted({r['subcategory'] for r in rows if r['category'] == cat} |
                          {r['subcategory'] for r in csv.DictReader(open(os.path.join(ROOT, 'database', 'sds_impacts_meta_deduped_v2.csv'), encoding='utf-8-sig')) if r['category'] == cat})


def tally(key):
    t = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, False, False]))
    for r in rows:
        c = t[r['country']][r[key]]
        c[0] += 1
        if r['source_type'] == 'Literature':
            c[1] = True
        else:
            c[2] = True
    return t


by_cat = tally('category')
totals = collections.Counter(r['country'] for r in rows)
top = [c for c, _ in totals.most_common(TOP_N)]
others = [c for c in totals if c not in top]

# ---- main-text table (top 25 x 7 categories + other countries) ----
table = []
for c in top:
    table.append((c, totals[c], [by_cat[c][k] for k in CATEGORY_ORDER]))
agg = []
for k in CATEGORY_ORDER:
    n = sum(by_cat[c][k][0] for c in others)
    agg.append([n, any(by_cat[c][k][1] for c in others if by_cat[c][k][0]), any(by_cat[c][k][2] for c in others if by_cat[c][k][0])])
table.append((f'All other countries (n = {len(others)})', sum(totals[c] for c in others), agg))

with open(os.path.join(VIS, 'table_country_category_v3.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['Country', 'Entries'] + CATEGORY_ORDER)
    for name, tot, cells in table:
        w.writerow([name, tot] + [f'{n} {STATUS[status(l, o)][0]}'.strip() if n else '' for n, l, o in cells])

import sys
P17 = '--print17' in sys.argv  # 17 cm portrait version drawn at print size (Claire 2026-12-19: "more visible")
W_IN = 6.7 if P17 else 9.4  # 17 cm column, or landscape page width minus margins
col_w = ([1.15, 0.45] + [0.73] * len(CATEGORY_ORDER)) if P17 else ([2.0, 0.65] + [0.95] * len(CATEGORY_ORDER))
FS_H, FS_C, FS_L, FS_N = (7.4, 7.0, 6.8, 6.4) if P17 else (8, 7.5, 7, 6.5)
scale = W_IN / sum(col_w)
col_w = [w * scale for w in col_w]
row_h, head_h = (0.175, 0.4) if P17 else (0.205, 0.46)
H_IN = head_h + row_h * len(table) + 0.55
fig = plt.figure(figsize=(W_IN, H_IN), dpi=300)
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W_IN); ax.set_ylim(H_IN, 0); ax.axis('off')
xs = [sum(col_w[:i]) for i in range(len(col_w) + 1)]
heads = ['Country', 'Entries'] + [SHORT[c] for c in CATEGORY_ORDER]
for i, h in enumerate(heads):
    ax.text(xs[i] + (0.06 if i == 0 else col_w[i] / 2), head_h - 0.05, h, ha='left' if i == 0 else 'center',
            va='bottom', fontsize=FS_H, fontweight='bold')
ax.plot([0, W_IN], [head_h, head_h], color='black', lw=0.8)
for ri, (name, tot, cells) in enumerate(table):
    y = head_h + ri * row_h
    if ri == len(table) - 1:
        ax.plot([0, W_IN], [y, y], color='black', lw=0.5)
    ax.text(xs[0] + 0.06, y + row_h / 2, name, va='center', fontsize=FS_C,
            style='italic' if ri == len(table) - 1 else 'normal')
    ax.text(xs[1] + col_w[1] / 2, y + row_h / 2, f'{tot:,}', ha='center', va='center', fontsize=FS_C)
    for ci, (n, has_l, has_o) in enumerate(cells):
        sym, fill, _ = STATUS[status(has_l, has_o)]
        x = xs[ci + 2]
        ax.add_patch(Rectangle((x + 0.02, y + 0.015), col_w[ci + 2] - 0.04, row_h - 0.03, facecolor=fill, edgecolor='none'))
        if n:
            ax.text(x + col_w[ci + 2] / 2, y + row_h / 2, f'{n} {sym}', ha='center', va='center', fontsize=FS_C)
y_end = head_h + row_h * len(table)
ax.plot([0, W_IN], [y_end, y_end], color='black', lw=0.8)
lx = 0.06
for key in ('both', 'lit', 'nonlit'):
    sym, fill, text = STATUS[key]
    ax.add_patch(Rectangle((lx, y_end + 0.14), 0.22, 0.14, facecolor=fill, edgecolor='#888888', lw=0.4))
    ax.text(lx + 0.29, y_end + 0.21, f'{sym}  {text}', va='center', fontsize=FS_L)
    lx += 2.2 if P17 else 2.9
ax.text(0.06, y_end + 0.43, f'Cells: entries per country and category; top {TOP_N} countries by entries. '
        f'Region-level entries (no single country) are excluded.', fontsize=FS_N, color='#444444', va='center')
stem = os.path.join(VIS, 'table_country_category_v3' + ('_17cm' if P17 else ''))
for ext, kw in [('_300dpi.png', {'dpi': 300}), ('.pdf', {}), ('_web.png', {'dpi': 110})]:
    fig.savefig(stem + ext, facecolor='white', **kw)
plt.close(fig)

# ---- supplement: every country x 30 subcategories (xlsx + csv) ----
by_sub = tally('subcategory')
sub_cols = [(cat, s) for cat in CATEGORY_ORDER for s in SUBCATS[cat]]
countries = [c for c, _ in totals.most_common()]
with open(os.path.join(SI, 'TableS8_country_by_subcategory_v3.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['Country', 'ISO3', 'Entries'] + [s for _, s in sub_cols])
    iso = {r['country']: r['iso3'] for r in rows}
    for c in countries:
        w.writerow([c, iso[c], totals[c]] + [f'{by_sub[c][s][0]} {STATUS[status(*by_sub[c][s][1:])][0]}'.strip()
                                             if by_sub[c][s][0] else '' for _, s in sub_cols])
wb = Workbook(); ws = wb.active; ws.title = 'Country x subcategory'
thin = Side(style='thin', color='BFBFBF')
ws.append(['', '', ''] + [cat for cat, _ in sub_cols])
ws.append(['Country', 'ISO3', 'Entries'] + [s for _, s in sub_cols])
for c in countries:
    ws.append([c, iso[c], totals[c]] + [f'{by_sub[c][s][0]} {STATUS[status(*by_sub[c][s][1:])][0]}'.strip()
                                        if by_sub[c][s][0] else '' for _, s in sub_cols])
    for j, (_, s) in enumerate(sub_cols):
        n, l, o = by_sub[c][s]
        cell = ws.cell(row=ws.max_row, column=4 + j)
        cell.fill = PatternFill('solid', fgColor=STATUS[status(l, o)][1].lstrip('#'))
        cell.alignment = Alignment(horizontal='center')
        cell.border = Border(left=thin, right=thin, top=thin, bottom=thin)
for cell in ws[1] + ws[2]:
    cell.font = Font(bold=True)
    cell.alignment = Alignment(wrap_text=True, horizontal='center', vertical='center', text_rotation=90 if cell.row == 2 and cell.column > 3 else 0)
# merge the category header over its subcategory columns
col = 4
for cat in CATEGORY_ORDER:
    n = len(SUBCATS[cat])
    ws.merge_cells(start_row=1, start_column=col, end_row=1, end_column=col + n - 1)
    ws.cell(row=1, column=col).value = cat
    col += n
ws.row_dimensions[2].height = 150
ws.column_dimensions['A'].width = 24
for j in range(len(sub_cols)):
    ws.column_dimensions[get_column_letter(4 + j)].width = 6
ws.freeze_panes = 'D3'
lg = wb.create_sheet('Legend')
lg.append(['Symbol', 'Fill', 'Meaning'])
for key in ('both', 'lit', 'nonlit', 'none'):
    sym, fill, text = STATUS[key]
    lg.append([sym, '', text])
    lg.cell(row=lg.max_row, column=2).fill = PatternFill('solid', fgColor=fill.lstrip('#'))
lg.append([]); lg.append(['', '', 'Countries = sovereign states, territories and disputed units; region-level entries excluded.'])
wb.save(os.path.join(SI, 'TableS8_country_by_subcategory_v3.xlsx'))
print(f'Main table: top {TOP_N} + {len(others)} other countries; S8: {len(countries)} countries x {len(sub_cols)} subcategories')

# ---- supplement: country x direction of effect (spreadsheet only; task 3) ----
import ast
from build_impact_table import classify_impacts
_d = {}
for node in ast.walk(ast.parse(open(os.path.join(HERE, 'build_table3_direction_classification.py')).read())):
    if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') in ('POSITIVE', 'NEUTRAL'):
        _d[node.targets[0].id] = ast.literal_eval(node.value)
_dir = lambda l: 'Positive' if l in _d['POSITIVE'] else 'Neutral' if l in _d['NEUTRAL'] else 'Negative'
by_dir = collections.defaultdict(collections.Counter)
for r in rows:
    labels = [l for l in classify_impacts(r['category'], r['subcategory'], r['title']) if not l.startswith('Other/unspecified')]
    if not labels:
        by_dir[r['country']]['No specific impact matched'] += 1
        continue
    dirs = {_dir(l) for l in labels}
    by_dir[r['country']]['Positive' if 'Positive' in dirs else 'Neutral' if dirs == {'Neutral'} else 'Negative'] += 1
with open(os.path.join(SI, 'TableS_country_by_direction_v3.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['Country', 'ISO3', 'Entries', 'Negative', 'Neutral', 'Positive', 'No specific impact matched'])
    for c in countries:
        w.writerow([c, iso[c], totals[c]] + [by_dir[c][k] for k in ('Negative', 'Neutral', 'Positive', 'No specific impact matched')])
print(f'Country x direction: {len(countries)} countries -> manuscript/SI/TableS_country_by_direction_v3.csv')
