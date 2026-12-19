"""
Publication-ready temporal trend figures from summer_26/database/sds_impacts_meta_deduped_v2.csv:
  fig1: stacked bar (one "colorbar" per year), records per year by category
  fig2: small multiples, records per year for the 10 most-documented countries
  fig3: small multiples, records per year for the 16 most-documented subcategories

Outputs (PDF, 300dpi PNG, web PNG) land in summer_26/visualizations/.
"""
import csv, collections, os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
META_CSV = os.path.join(HERE, '..', 'database', 'sds_impacts_meta_deduped_v2.csv')
OUTDIR = os.path.join(HERE, '..', 'visualizations')
os.makedirs(OUTDIR, exist_ok=True)

YEAR_LO, YEAR_HI = 1990, 2026

CATEGORY_ORDER = [
    "Human Health", "Ecosystem Health", "Transportation and Safety",
    "Agriculture and Food Systems", "Infrastructure and Energy",
    "Socioeconomic Impacts", "Animal Health",
]
CATEGORY_HEX = {
    "Human Health": "#d62828",
    "Ecosystem Health": "#27a04f",
    "Transportation and Safety": "#1b556d",
    "Agriculture and Food Systems": "#f39a16",
    "Infrastructure and Energy": "#6a4c93",
    "Socioeconomic Impacts": "#b5179e",
    "Animal Health": "#f77f00",
}
from chart_palette import palette, line_color  # SDS_PALETTE=soft -> soft colours, outputs suffixed _soft
CATEGORY_HEX, PAL = palette(CATEGORY_HEX)

with open(META_CSV, newline='', encoding='utf-8') as f:
    rows = list(csv.DictReader(f))

def usable_year(r):
    y = r['year'].strip()
    if not y:
        return None
    try:
        yi = int(float(y))
    except ValueError:
        return None
    if YEAR_LO <= yi <= YEAR_HI:
        return yi
    return None

usable = [(r, usable_year(r)) for r in rows]
usable = [(r, y) for r, y in usable if y is not None]
N_USABLE = len(usable)
print(f'Usable-year records: {N_USABLE} / {len(rows)} ({YEAR_LO}-{YEAR_HI} window)')

plt.rcParams['font.family'] = 'DejaVu Sans'

def savefig(fig, stem):
    stem += PAL
    fig.savefig(f'{OUTDIR}/{stem}.pdf', bbox_inches='tight', facecolor='white')
    fig.savefig(f'{OUTDIR}/{stem}_300dpi.png', dpi=300, bbox_inches='tight', facecolor='white')
    fig.savefig(f'{OUTDIR}/{stem}_web.png', dpi=110, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f'Saved {stem} (pdf, 300dpi png, web png)')

# =========================================================
# FIG 1: annual trend by category, with known-event annotations
# =========================================================
plt.rcParams['font.family'] = 'Times New Roman'  # fig1 only; fig2/fig3 keep DejaVu Sans below
# fig1 stops at 2025, not the shared YEAR_HI (2026) -- 2026 is the current,
# still-incomplete year (see currentDate), and a partial final bar reads as
# a misleading decline rather than the year simply not being over yet.
# fig2/fig3 keep their own full 1990-2026 range via `years_full` below.
FIG1_YEAR_HI = 2025
years = list(range(YEAR_LO, FIG1_YEAR_HI + 1))
usable_fig1 = [(r, y) for r, y in usable if y <= FIG1_YEAR_HI]
N_USABLE_FIG1 = len(usable_fig1)
cat_year_counts = {c: collections.Counter() for c in CATEGORY_ORDER}
year_totals = collections.Counter()
for r, y in usable_fig1:
    c = r['category']
    if c in cat_year_counts:
        cat_year_counts[c][y] += 1
    year_totals[y] += 1

# --- known real-world SDS events, each verified against this database's own
# records for that year (not asserted from outside knowledge alone) -- see
# the checks run before adding these. Not every one lines up with a visible
# spike in the aggregate count; that mismatch is itself part of the
# face-validity picture (e.g. 2009's Sydney "Red Dawn" storm is a landmark
# real event but this database only captured a handful of records on it).
# (year, label, text-box x position, text-box y position)
EVENTS = [
    (2009, 'Sydney "Red Dawn" dust storm\n(Australia)', 1997, 165),
    (2018, 'Sudan sandstorm (Khartoum\nflight cancellations); US\nmulti-vehicle dust pileups', 2005, 260),
    (2020, 'Saharan "Godzilla" dust\nplume — reached Caribbean/US', 2013, 330),
    (2021, 'Beijing / N. China sandstorm\n— "worst in a decade"', 2021, 380),
    (2022, 'US haboob cluster\n(Salton Sea, New England)', 2019.5, 260),
    (2025, 'Southwest US dust storms —\nfatal Kansas/New Mexico pileups', 2025, 310),
]

fig, ax = plt.subplots(figsize=(14, 7.2), dpi=300)
bottom = np.zeros(len(years))
for c in CATEGORY_ORDER:
    heights = np.array([cat_year_counts[c][y] for y in years])
    ax.bar(years, heights, bottom=bottom, width=0.82, color=CATEGORY_HEX[c],
           label=c, edgecolor='white', linewidth=0.3)
    bottom += heights

for yr, text, tx, ty in EVENTS:
    ax.annotate(text, xy=(yr, year_totals[yr]), xytext=(tx, ty),
                ha='center', va='bottom', fontsize=6.8, color='#333333',
                arrowprops=dict(arrowstyle='-', color='#666666', lw=0.7),
                bbox=dict(boxstyle='round,pad=0.25', fc='#fffaf0', ec='#cccccc', lw=0.5))

ax.set_title(f'Sand and Dust Storm Impact Entries by Category, {YEAR_LO}–{FIG1_YEAR_HI}',
             fontsize=14, fontweight='bold', loc='left', pad=12)
ax.set_xlabel('Year', fontsize=10)
ax.set_ylabel('Entries per year', fontsize=10)
ax.set_xlim(YEAR_LO - 0.5, FIG1_YEAR_HI + 0.5)  # bars are 0.82 wide; a flush xlim clips the outer half of the end bars
ax.set_ylim(0, 420)
ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)
ax.grid(axis='y', color='#e5e5e5', linewidth=0.6, zorder=0)
ax.set_axisbelow(True)
ax.legend(loc='upper left', fontsize=8.5, frameon=False, ncol=2)
fig.text(0.01, -0.02, f'n = {N_USABLE_FIG1} entries with a usable year, {YEAR_LO}–{FIG1_YEAR_HI} window. '
          'Annotated events are cross-checked against this database\'s own entries for that year, not asserted from '
          'outside knowledge alone.', fontsize=8, color='#666666', ha='left')

savefig(fig, 'fig1_category_trends')

# =========================================================
# FIG 2: small multiples by country (top 10)
# =========================================================
plt.rcParams['font.family'] = 'DejaVu Sans'  # revert -- fig2/fig3 stay DejaVu Sans, not Times New Roman
years_full = list(range(YEAR_LO, YEAR_HI + 1))  # fig2/fig3 use the full 1990-2026 range, unlike fig1
years = years_full
country_counts = collections.Counter(r['country'] for r, y in usable if r['country'])
top_countries = [c for c, _ in country_counts.most_common(10)]

country_year = {c: collections.Counter() for c in top_countries}
for r, y in usable:
    if r['country'] in country_year:
        country_year[r['country']][y] += 1

y_max = max(max(country_year[c].values(), default=0) for c in top_countries)
y_max = max(y_max, 5)
ACCENT = '#c1440e'

fig, axes = plt.subplots(2, 5, figsize=(14, 5.4), dpi=300, sharey=True)
fig.suptitle('Entries per Year, Ten Most-Documented Countries', fontsize=14, fontweight='bold', x=0.01, ha='left')

for ax, country in zip(axes.flat, top_countries):
    counts = country_year[country]
    series = [counts.get(y, 0) for y in years]
    ax.plot(years, series, color=ACCENT, linewidth=1.3, zorder=3)
    ax.fill_between(years, series, color=ACCENT, alpha=0.15, zorder=2)
    last_y = years[-1]
    ax.scatter([last_y], [series[-1]], color=ACCENT, s=14, zorder=4)
    ax.set_title(country, fontsize=10, fontweight='bold', loc='left')
    ax.text(0.97, 0.90, f'n={country_counts[country]}', transform=ax.transAxes,
            fontsize=8, color='#888888', ha='right', va='top')
    ax.set_ylim(0, y_max)
    ax.set_xlim(YEAR_LO, YEAR_HI)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_visible(False)
    ax.grid(axis='y', color='#eeeeee', linewidth=0.5, zorder=0)
    ax.set_axisbelow(True)
    ax.xaxis.set_major_locator(mticker.MultipleLocator(20))
    ax.tick_params(labelsize=8)

fig.text(0.01, -0.02, 'Shared y-axis across panels; endpoint marks the most recent year.',
          fontsize=8, color='#666666', ha='left')
fig.tight_layout(rect=[0, 0.02, 1, 0.96])

savefig(fig, 'fig2_country_trends')

# =========================================================
# FIG 3: small multiples by subcategory (top 16)
# =========================================================
subcat_counts = collections.Counter((r['subcategory'], r['category']) for r, y in usable if r['subcategory'])
subcat_total = collections.Counter()
subcat_cat = {}
for (sub, cat), n in subcat_counts.items():
    subcat_total[sub] += n
    subcat_cat[sub] = cat
top_subcats = [s for s, _ in subcat_total.most_common(16)]

subcat_year = {s: collections.Counter() for s in top_subcats}
for r, y in usable:
    if r['subcategory'] in subcat_year:
        subcat_year[r['subcategory']][y] += 1

y_max3 = max(max(subcat_year[s].values(), default=0) for s in top_subcats)
y_max3 = max(y_max3, 5)

fig, axes = plt.subplots(4, 4, figsize=(13, 12), dpi=300, sharey=True)
fig.suptitle('Entries per Year, Sixteen Most-Documented Subcategories', fontsize=14, fontweight='bold', x=0.01, ha='left')

for ax, sub in zip(axes.flat, top_subcats):
    color = CATEGORY_HEX.get(subcat_cat[sub], '#888888')
    counts = subcat_year[sub]
    series = [counts.get(y, 0) for y in years]
    ax.plot(years, series, color=line_color(color, PAL), linewidth=1.3, zorder=3)
    ax.fill_between(years, series, color=color, alpha=0.15, zorder=2)
    ax.scatter([years[-1]], [series[-1]], color=line_color(color, PAL), s=14, zorder=4)
    ax.set_title(sub, fontsize=9.5, fontweight='bold', loc='left')
    ax.text(0.97, 0.90, f'n={subcat_total[sub]}', transform=ax.transAxes,
            fontsize=8, color='#888888', ha='right', va='top')
    ax.set_ylim(0, y_max3)
    ax.set_xlim(YEAR_LO, YEAR_HI)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_visible(False)
    ax.grid(axis='y', color='#eeeeee', linewidth=0.5, zorder=0)
    ax.set_axisbelow(True)
    ax.xaxis.set_major_locator(mticker.MultipleLocator(20))
    ax.tick_params(labelsize=8)

legend_handles = [plt.Line2D([0], [0], color=CATEGORY_HEX[c], lw=3, label=c)
                  for c in CATEGORY_ORDER if c in set(subcat_cat[s] for s in top_subcats)]
fig.legend(handles=legend_handles, loc='lower center', ncol=4, fontsize=9, frameon=False, bbox_to_anchor=(0.5, -0.01))
fig.tight_layout(rect=[0, 0.035, 1, 0.97])

savefig(fig, 'fig3_subcategory_trends')

print('All temporal figures done.')
