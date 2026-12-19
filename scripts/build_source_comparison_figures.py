"""
Publication figures comparing subcategory and geographic coverage across the
four source types feeding summer_26/database/sds_impacts_meta_deduped_v2.csv:
  Scopus -> Literature, ReliefWeb -> Reports, GDELT -> News, YouTube/TikTok -> Social Media

  fig4: category composition by source type (100% stacked bar)
  fig5: subcategory x source-type coverage heatmap
  fig6: geographic coverage by source type (unique countries + top-country composition)

Outputs (PDF, 300dpi PNG, web PNG) land in summer_26/visualizations/.
"""
import csv, collections, os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
META_CSV = os.path.join(HERE, '..', 'database', 'sds_impacts_meta_deduped_v2.csv')
OUTDIR = os.path.join(HERE, '..', 'visualizations')
os.makedirs(OUTDIR, exist_ok=True)

SOURCE_GROUP = {
    'Scopus': 'Literature', 'ReliefWeb': 'Reports', 'GDELT': 'News',
    'YouTube': 'Social Media', 'TikTok': 'Social Media',
}
SOURCE_ORDER = ['Literature', 'Reports', 'News', 'Social Media']
SOURCE_HEX = {
    'Literature': '#2e5e8c', 'Reports': '#c1622d',
    'News': '#4c8c4a', 'Social Media': '#8c4c8c',
}
from chart_palette import source_palette
SOURCE_HEX = source_palette(SOURCE_HEX)

CATEGORY_ORDER = [
    "Human Health", "Ecosystem Health", "Transportation and Safety",
    "Agriculture and Food Systems", "Infrastructure and Energy",
    "Socioeconomic Impacts", "Animal Health",
]
CATEGORY_HEX = {
    "Human Health": "#d62828", "Ecosystem Health": "#27a04f",
    "Transportation and Safety": "#1b556d", "Agriculture and Food Systems": "#f39a16",
    "Infrastructure and Energy": "#6a4c93", "Socioeconomic Impacts": "#b5179e",
    "Animal Health": "#f77f00",
}
from chart_palette import palette  # SDS_PALETTE=soft -> soft colours, outputs suffixed _soft
CATEGORY_HEX, PAL = palette(CATEGORY_HEX)

with open(META_CSV, newline='', encoding='utf-8') as f:
    rows = list(csv.DictReader(f))
for r in rows:
    r['source_group'] = SOURCE_GROUP.get(r['source'], r['source'])

plt.rcParams['font.family'] = 'Times New Roman'

def savefig(fig, stem):
    stem += PAL
    fig.savefig(f'{OUTDIR}/{stem}.pdf', bbox_inches='tight', facecolor='white')
    fig.savefig(f'{OUTDIR}/{stem}_300dpi.png', dpi=300, bbox_inches='tight', facecolor='white')
    fig.savefig(f'{OUTDIR}/{stem}_web.png', dpi=110, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f'Saved {stem} (pdf, 300dpi png, web png)')

# =========================================================
# FIG 4: category composition by source type (100% stacked bar)
# =========================================================
src_totals = collections.Counter(r['source_group'] for r in rows)
cat_src_counts = {s: collections.Counter() for s in SOURCE_ORDER}
for r in rows:
    if r['category'] and r['source_group'] in cat_src_counts:
        cat_src_counts[r['source_group']][r['category']] += 1

fig, ax = plt.subplots(figsize=(9.5, 3.6), dpi=300)
y_pos = np.arange(len(SOURCE_ORDER))
left = np.zeros(len(SOURCE_ORDER))
for cat in CATEGORY_ORDER:
    widths = np.array([100 * cat_src_counts[s][cat] / src_totals[s] for s in SOURCE_ORDER])
    ax.barh(y_pos, widths, left=left, color=CATEGORY_HEX[cat], label=cat, height=0.62, edgecolor='white', linewidth=1.0 if PAL else 0.5)
    left += widths

ax.set_yticks(y_pos)
ax.set_yticklabels([f'{s}\n(n={src_totals[s]:,})' for s in SOURCE_ORDER], fontsize=10)
ax.set_xlim(0, 100)
ax.set_xlabel('Share of entries (%)', fontsize=10)
ax.set_title('Category Composition by Source Type', fontsize=14, fontweight='bold', loc='left', pad=12)
ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)
ax.spines['left'].set_visible(False)
ax.invert_yaxis()
ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.28), ncol=4, fontsize=8, frameon=False)
fig.text(0.01, -0.46, 'Literature = Scopus; Reports = ReliefWeb; News = GDELT; Social Media = YouTube + TikTok.',
          fontsize=8, color='#666666', ha='left', transform=ax.transAxes)

savefig(fig, 'fig4_category_by_source')

# =========================================================
# FIG 5: subcategory x source-type coverage heatmap
# =========================================================
subcat_totals = collections.Counter(r['subcategory'] for r in rows if r['subcategory'])
subcat_order = [s for s, _ in subcat_totals.most_common()]
subcat_src_counts = {s: collections.Counter() for s in subcat_order}
for r in rows:
    if r['subcategory'] and r['source_group'] in SOURCE_ORDER:
        subcat_src_counts[r['subcategory']][r['source_group']] += 1

mat = np.array([[subcat_src_counts[s][src] for src in SOURCE_ORDER] for s in subcat_order])
mat_log = np.log1p(mat)

fig, ax = plt.subplots(figsize=(6.8, 10.5), dpi=300)
im = ax.imshow(mat_log, aspect='auto', cmap='YlGnBu', vmin=0, vmax=mat_log.max())

ax.set_xticks(range(len(SOURCE_ORDER)))
ax.set_xticklabels(SOURCE_ORDER, fontsize=9.5, rotation=0)
ax.set_yticks(range(len(subcat_order)))
ax.set_yticklabels(subcat_order, fontsize=8.2)
ax.tick_params(length=0)
for spine in ax.spines.values():
    spine.set_visible(False)

for i in range(len(subcat_order)):
    for j in range(len(SOURCE_ORDER)):
        v = mat[i, j]
        if v == 0:
            continue
        lum = mat_log[i, j] / mat_log.max()
        color = 'white' if lum > 0.55 else '#222222'
        ax.text(j, i, str(v), ha='center', va='center', fontsize=7, color=color)

ax.set_title('Subcategory Coverage by Source Type', fontsize=14, fontweight='bold', loc='left', pad=14)
cbar = fig.colorbar(im, ax=ax, fraction=0.035, pad=0.03)
# ticks show real counts at their log(1+n) positions, so the bar no longer reads 0-5 as counts
_ticks = [n for n in (0, 1, 3, 10, 30, 100) if np.log1p(n) <= mat_log.max() + 1e-9] + [int(mat.max())]  # top tick = the largest cell
cbar.set_ticks([np.log1p(n) for n in _ticks])
cbar.set_ticklabels([str(n) for n in _ticks])
cbar.set_label('Entries (log scale)', fontsize=8.5)
cbar.ax.tick_params(labelsize=7.5)
fig.text(0.02, 0.005, 'Cell values are raw entry counts; color uses a log(1+n) scale to keep low-coverage cells legible.\nBlank cells = zero entries for that subcategory/source combination.',
          fontsize=7.8, color='#666666', ha='left')

savefig(fig, 'fig5_subcategory_source_coverage')

# =========================================================
# FIG 6: geographic coverage by source type
# =========================================================
country_src_set = {s: set() for s in SOURCE_ORDER}
country_src_counts = {s: collections.Counter() for s in SOURCE_ORDER}
# multi-country region labels are not countries (see database/country_iso3_lookup_v2.csv, unit_type = region)
NON_COUNTRY = {'Africa', 'Aral Sea', 'Caribbean', 'Gulf Coast', 'North Atlantic', 'North Africa', 'Middle East'}
for r in rows:
    if r['country'] and r['country'] not in NON_COUNTRY and r['source_group'] in SOURCE_ORDER:
        country_src_set[r['source_group']].add(r['country'])
        country_src_counts[r['source_group']][r['country']] += 1

all_country_totals = collections.Counter()
for s in SOURCE_ORDER:
    all_country_totals.update(country_src_counts[s])
top_countries = [c for c, _ in all_country_totals.most_common(12)]

fig, axes = plt.subplots(1, 2, figsize=(13, 5), dpi=300, gridspec_kw={'width_ratios': [1, 2.1]})

# panel A: unique country counts
axA = axes[0]
n_unique = [len(country_src_set[s]) for s in SOURCE_ORDER]
bars = axA.barh(range(len(SOURCE_ORDER)), n_unique, color=[SOURCE_HEX[s] for s in SOURCE_ORDER], height=0.6)
axA.set_yticks(range(len(SOURCE_ORDER)))
axA.set_yticklabels(SOURCE_ORDER, fontsize=10)
axA.invert_yaxis()
axA.set_xlabel('Unique countries documented', fontsize=9.5)
axA.spines['top'].set_visible(False)
axA.spines['right'].set_visible(False)
axA.spines['left'].set_visible(False)
for b, v in zip(bars, n_unique):
    axA.text(v + 1, b.get_y() + b.get_height()/2, str(v), va='center', fontsize=9.5, fontweight='bold')
axA.set_title('A.  Breadth of Coverage', fontsize=12, fontweight='bold', loc='left', pad=10)
axA.set_xlim(0, max(n_unique) * 1.18)

# panel B: top-12 countries, stacked by source type
axB = axes[1]
y_pos = np.arange(len(top_countries))
left = np.zeros(len(top_countries))
for s in SOURCE_ORDER:
    widths = np.array([country_src_counts[s][c] for c in top_countries])
    axB.barh(y_pos, widths, left=left, color=SOURCE_HEX[s], label=s, height=0.62, edgecolor='white', linewidth=0.5)
    left += widths
axB.set_yticks(y_pos)
axB.set_yticklabels(top_countries, fontsize=9.5)
axB.invert_yaxis()
axB.set_xlabel('Entries', fontsize=9.5)
axB.spines['top'].set_visible(False)
axB.spines['right'].set_visible(False)
axB.spines['left'].set_visible(False)
axB.set_title('B.  Depth of Coverage, Twelve Most-Documented Countries', fontsize=12, fontweight='bold', loc='left', pad=10)
axB.legend(loc='lower right', fontsize=8.5, frameon=False)

fig.suptitle('Geographic Coverage by Source Type', fontsize=14.5, fontweight='bold', x=0.01, ha='left', y=1.04)
fig.tight_layout()

savefig(fig, 'fig6_geographic_coverage_by_source')

print('All source-comparison figures done.')
