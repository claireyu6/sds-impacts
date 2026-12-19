"""
Fig. 6 redrawn at print size (17 cm wide), Claire 2026-12-19: "make it visible/bigger".

The earlier Fig. 6 (build_temporal_normalized.py) stacked a 14 in wide panel a over panel b, so at 17 cm its legend
and event labels printed at ~3-4 pt. This version draws both panels natively at 6.7 in with text >= 6 pt:
  a  records per year by category, 1990-2025; the six cross-checked events are numbered above their year's bar
     and named in a key placed in the empty early years of the plot
  b  each year's records by source type, as a share of that year (numbers above bars = records)
Same data, year window and events as build_temporal_figures.py (fig1) and build_temporal_normalized.py.
Colours: chart_palette (soft palette when SDS_PALETTE=soft, as in the final set; suffix _soft).

  SDS_PALETTE=soft /opt/miniconda3/bin/python3 scripts/build_fig6_17cm.py
Outputs: visualizations/fig6_temporal_17cm{_soft}{_300dpi.png,.pdf,_web.png}
"""
import collections, csv, os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from chart_palette import palette, source_palette

HERE = os.path.dirname(os.path.abspath(__file__))
META_CSV = os.path.join(HERE, '..', 'database', 'sds_impacts_meta_deduped_v2.csv')
OUTDIR = os.path.join(HERE, '..', 'visualizations')
plt.rcParams['font.family'] = 'Times New Roman'
YEAR_LO, YEAR_HI = 1990, 2025   # 2026 is a partial year (see build_temporal_figures.py)

CATEGORY_ORDER = ["Human Health", "Ecosystem Health", "Transportation and Safety", "Agriculture and Food Systems",
                  "Infrastructure and Energy", "Socioeconomic Impacts", "Animal Health"]
CATEGORY_HEX, PAL = palette({"Human Health": "#d62828", "Ecosystem Health": "#27a04f", "Transportation and Safety": "#1b556d",
                             "Agriculture and Food Systems": "#f39a16", "Infrastructure and Energy": "#6a4c93",
                             "Socioeconomic Impacts": "#b5179e", "Animal Health": "#f77f00"})
SOURCE_COLORS = source_palette({'Literature': '#2e5e8c', 'Reports': '#c1622d', 'News': '#4c8c4a', 'Social media': '#8c4c8c'})
# same events as build_temporal_figures.py, each checked against this database's own records for that year
EVENTS = [
    # no records are dated 1998; the event is in the database through a 2006 study of it (4 entries, Human Health)
    (1998, 'Gobi dust crossed the Pacific to western North America; linked to hospital admissions in British Columbia (study published 2006)'),
    # each of the next three checked in the database 2026-12-19: 2002 -> one 2007 Scopus record on the March 2002 event;
    # 2011 -> a 2011 YouTube record of the July Phoenix haboob (plus later haboob studies); 2015 -> one 2018 Scopus record
    (2002, 'East Asian dust event (March); cesium-137 deposited with the dust in Japan (study published 2007)'),
    (2009, 'Sydney "Red Dawn" dust storm (Australia)'),
    (2011, 'Phoenix haboob, about 100 miles wide (Arizona, July)'),
    (2015, 'Arabian Peninsula dust storm (April); radioactivity in the dust measured (study published 2018)'),
    (2018, 'Sudan sandstorm (Khartoum flight cancellations); US multi-vehicle dust pileups'),
    (2020, 'Saharan "Godzilla" dust plume, reached the Caribbean and US'),
    (2021, 'Beijing / northern China sandstorm, "worst in a decade"'),
    (2022, 'US haboob cluster (Salton Sea, New England)'),
    (2025, 'Southwest US dust storms; fatal Kansas and New Mexico pileups'),
]

rows = list(csv.DictReader(open(META_CSV, newline='', encoding='utf-8-sig')))
cat_year, src_year = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
for r in rows:
    y = r['year'].strip()
    try:
        yi = int(float(y))
    except ValueError:
        continue
    if YEAR_LO <= yi <= YEAR_HI:
        cat_year[yi][r['category']] += 1
        src_year[yi][r['source_type']] += 1
years = list(range(YEAR_LO, YEAR_HI + 1))
totals = [sum(cat_year[y].values()) for y in years]
N = sum(totals)

W = 6.7
FS_T, FS_L, FS_K, FS_N, FS_V = 7.0, 7.0, 6.5, 6.2, 6.0   # ticks, labels/legends, event key, note, bar numbers
LEFT, RIGHT = 0.55, 0.08
AW = W - LEFT - RIGHT
A_H, B_H = 2.9, 1.9
top = 0.12
ya = top                              # panel a top (in, from figure top)
yleg_a = ya + A_H + 0.38              # category legend under panel a
yb = yleg_a + 0.42                    # panel b top
yleg_b = yb + B_H + 0.48
ynote = yleg_b + 0.22
H = ynote + 0.25
fig = plt.figure(figsize=(W, H))
to_fig = lambda x, y, w, h: [x / W, 1 - (y + h) / H, w / W, h / H]

# ---------- a ----------
ax = fig.add_axes(to_fig(LEFT, ya, AW, A_H))
bottom = np.zeros(len(years))
for c in CATEGORY_ORDER:
    h = np.array([cat_year[y][c] for y in years])
    ax.bar(years, h, bottom=bottom, width=0.8, color=CATEGORY_HEX[c], label=c, edgecolor='white', linewidth=0.5 if PAL else 0.3)
    bottom += h
ymax = 175
for k, (yr, _) in enumerate(EVENTS, 1):
    t = totals[years.index(yr)]
    ax.text(yr, t + 3, str(k), ha='center', va='bottom', fontsize=FS_K, fontweight='bold', color='#222222')
ax.set_xlim(YEAR_LO - 0.6, YEAR_HI + 0.6); ax.set_ylim(0, ymax)
ax.set_ylabel('Entries per year', fontsize=FS_L)
ax.tick_params(labelsize=FS_T, length=2.5, width=0.5)
ax.spines[['top', 'right']].set_visible(False)
for s in ('left', 'bottom'):
    ax.spines[s].set_linewidth(0.6)
ax.grid(axis='y', color='#e8e8e8', linewidth=0.5); ax.set_axisbelow(True)
# event key in the empty early years (bars there stay below ~25 records)
key_x, key_y = YEAR_LO + 0.2, ymax * 0.95
ax.text(key_x, key_y, 'Numbered events (each has entries in this database):', fontsize=FS_K, fontstyle='italic',
        va='top', color='#333333')
import textwrap
yy = key_y - ymax * 0.06
for k, (yr, txt) in enumerate(EVENTS, 1):
    lines = textwrap.wrap(f'{yr}: {txt}', 70)
    ax.text(key_x, yy, f'{k}', fontsize=FS_K, fontweight='bold', va='top', color='#222222')
    for j, ln in enumerate(lines):
        ax.text(key_x + 0.9, yy - j * ymax * 0.042, ln, fontsize=FS_K, va='top', color='#333333')
    yy -= ymax * (0.042 * len(lines) + 0.016)
handles, labels = ax.get_legend_handles_labels()
fig.legend(handles, labels, loc='upper left', bbox_to_anchor=(LEFT / W, 1 - (ya + A_H + 0.24) / H), ncol=4, fontsize=FS_L,
           frameon=False, handlelength=1.1, handleheight=0.8, columnspacing=1.0, labelspacing=0.3, borderaxespad=0)
fig.text(0.01, 1 - ya / H, 'a', fontsize=10, fontweight='bold', family='Arial', va='top')

# ---------- b ----------
bx = fig.add_axes(to_fig(LEFT, yb, AW, B_H))
bottom = np.zeros(len(years))
for st, col in SOURCE_COLORS.items():
    share = np.array([100 * src_year[y][st] / t if t else 0 for y, t in zip(years, totals)])
    bx.bar(years, share, bottom=bottom, width=0.8, color=col, label=st, edgecolor='white', linewidth=0.5 if PAL else 0.3)
    bottom += share
for y, t in zip(years, totals):
    if t:
        bx.text(y, 102, str(t), ha='center', va='bottom', fontsize=FS_V, color='#555555', rotation=0)
bx.set_xlim(YEAR_LO - 0.6, YEAR_HI + 0.6); bx.set_ylim(0, 110)
bx.set_yticks([0, 25, 50, 75, 100])
bx.set_ylabel('Share of year\'s entries (%)', fontsize=FS_L)
bx.set_xlabel('Year', fontsize=FS_L)
bx.tick_params(labelsize=FS_T, length=2.5, width=0.5)
bx.spines[['top', 'right']].set_visible(False)
for s in ('left', 'bottom'):
    bx.spines[s].set_linewidth(0.6)
h2, l2 = bx.get_legend_handles_labels()
fig.legend(h2, l2, loc='upper left', bbox_to_anchor=(LEFT / W, 1 - (yb + B_H + 0.36) / H), ncol=4, fontsize=FS_L,
           frameon=False, handlelength=1.1, handleheight=0.8, columnspacing=1.2, borderaxespad=0)
fig.text(0.01, 1 - yb / H, 'b', fontsize=10, fontweight='bold', family='Arial', va='top')
fig.text(LEFT / W, 1 - ynote / H, f'n = {N:,} entries with a usable year, {YEAR_LO}–{YEAR_HI} (2026 is a partial year and is left out). '
         'Numbers above the bars in b are entries per year. Literature = Scopus; Reports = ReliefWeb; News = GDELT; '
         'Social media = YouTube + TikTok.', fontsize=FS_N, color='#444444', va='top', wrap=True)

stem = os.path.join(OUTDIR, 'fig6_temporal_17cm' + PAL)
fig.savefig(stem + '_300dpi.png', dpi=300, facecolor='white')
fig.savefig(stem + '.pdf', facecolor='white')
fig.savefig(stem + '_web.png', dpi=1600 / W, facecolor='white')
print(f'Saved {os.path.basename(stem)}: 17.0 x {H * 2.54:.1f} cm; n = {N}')
