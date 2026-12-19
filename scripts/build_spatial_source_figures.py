"""
Spatial-analysis and cross-source-comparison figures from
summer_26/database/sds_impacts_meta_deduped_v2.csv:

  fig7:  global hotspots            -- country-level choropleth (log-scaled)
  fig8:  regional differences       -- record volume + category mix by region
  fig9:  underrepresented regions   -- coverage vs. known dust-source corridors
  fig10: cross-source comparison    -- agreement / news-dominated / social-unique,
                                        all read off the same subcategory x region grid

Outputs (PDF, 300dpi PNG, web PNG) land in summer_26/visualizations/.
"""
import csv, collections, os, json, urllib.request
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
from matplotlib.collections import PatchCollection
import matplotlib.colors as mcolors
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
META_CSV = os.path.join(HERE, '..', 'database', 'sds_impacts_meta_deduped_v2.csv')
OUTDIR = os.path.join(HERE, '..', 'visualizations')
CACHE_DIR = os.path.join(HERE, '_cache')
os.makedirs(OUTDIR, exist_ok=True)
os.makedirs(CACHE_DIR, exist_ok=True)

WORLD_GEOJSON_URL = 'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_110m_admin_0_countries.geojson'
WORLD_GEOJSON_PATH = os.path.join(CACHE_DIR, 'world.geojson')
if not os.path.exists(WORLD_GEOJSON_PATH):
    urllib.request.urlretrieve(WORLD_GEOJSON_URL, WORLD_GEOJSON_PATH)
with open(WORLD_GEOJSON_PATH) as f:
    WORLD = json.load(f)

with open(META_CSV, newline='', encoding='utf-8') as f:
    rows = list(csv.DictReader(f))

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

def draw_basemap(ax, fill_by=None, cmap=None, norm=None, default_fc='#e8e6e0'):
    patches, colors = [], []
    for feat in WORLD['features']:
        name = feat['properties']['NAME']
        geom = feat['geometry']
        coords = geom['coordinates']
        polys = coords if geom['type'] == 'MultiPolygon' else [coords]
        val = fill_by.get(name) if fill_by else None
        fc = cmap(norm(val)) if (fill_by is not None and val is not None) else default_fc
        for poly in polys:
            ring = poly[0]
            patches.append(Polygon(ring, closed=True))
            colors.append(fc)
    pc = PatchCollection(patches, facecolor=colors, edgecolor='#b8b5ac', linewidth=0.35, zorder=1)
    ax.add_collection(pc)
    ax.set_facecolor('#d7ebf5')
    ax.set_xlim(-170, 180)
    ax.set_ylim(-60, 82)
    ax.set_xticks([]); ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)

# =========================================================
# FIG 7: global hotspots (country-level choropleth, log scale)
# =========================================================
NAME_ALIAS = {'United States': 'United States of America'}
country_counts = collections.Counter(r['country'] for r in rows if r['country'])
choropleth_counts = {NAME_ALIAS.get(c, c): n for c, n in country_counts.items()}

vals = [n for n in choropleth_counts.values()]
norm = mcolors.LogNorm(vmin=1, vmax=max(vals))
cmap = plt.get_cmap('YlOrRd')

fig, ax = plt.subplots(figsize=(16, 8.6), dpi=300)
draw_basemap(ax, fill_by=choropleth_counts, cmap=cmap, norm=norm)

sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
cbar = fig.colorbar(sm, ax=ax, orientation='horizontal', fraction=0.05, pad=0.05, shrink=1.0,
                     aspect=45, anchor=(0.0, 1.0), location='bottom')
cbar.set_label('Total documented entries (log scale)', fontsize=9.5)
cbar.ax.tick_params(labelsize=8)

# annotate the six highest-count countries directly on the map
top6 = sorted(country_counts.items(), key=lambda x: -x[1])[:6]
# (label anchor, point-of-interest); anchor is offset from the true location when the
# country is small enough that a direct label would collide with its neighbors.
CENTROIDS = {
    'United States': ((-98, 39), (-98, 39)),
    'Iran': ((58, 42), (54, 32)),
    'China': ((104, 35), (104, 35)),
    'Australia': ((134, -25), (134, -25)),
    'Japan': ((138, 37), (138, 37)),
    'Kuwait': ((40, 20), (47.6, 29.3)),
}
for name, n in top6:
    if name in CENTROIDS:
        (lx, ly), (px, py) = CENTROIDS[name]
        if (lx, ly) != (px, py):
            ax.annotate(f'{name}\nn={n}', xy=(px, py), xytext=(lx, ly), fontsize=8.5, fontweight='bold', ha='center',
                        color='#1a1a1a', zorder=5,
                        arrowprops=dict(arrowstyle='-', color='#555555', lw=0.6),
                        bbox=dict(boxstyle='round,pad=0.25', fc='white', ec='#999', lw=0.5, alpha=0.9))
        else:
            ax.annotate(f'{name}\nn={n}', (lx, ly), fontsize=8.5, fontweight='bold', ha='center',
                        color='#1a1a1a', zorder=5,
                        bbox=dict(boxstyle='round,pad=0.25', fc='white', ec='#999', lw=0.5, alpha=0.85))

ax.set_title('Global Hotspots — Total Documented Entries by Country', fontsize=16, fontweight='bold', pad=14)
fig.text(0.01, 0.03, 'Country totals combine all four source types. Countries not covered by the 110m basemap\n(small states/territories) are recorded in the underlying data but not shaded here.',
          fontsize=8, color='#666666', ha='left')

savefig(fig, 'fig7_global_hotspots')

# =========================================================
# FIG 8: regional differences
# =========================================================
REGION_OF = {
    'United States': 'North America', 'Canada': 'North America', 'Mexico': 'North America',
    'Puerto Rico': 'North America', 'U.S. Virgin Islands': 'North America', 'Gulf Coast': 'North America',
    'Guadeloupe': 'Central America & Caribbean', 'Barbados': 'Central America & Caribbean',
    'Grenada': 'Central America & Caribbean', 'Caribbean': 'Central America & Caribbean',
    'Argentina': 'South America', 'Chile': 'South America', 'Brazil': 'South America',
    'Ecuador': 'South America', 'Paraguay': 'South America', 'French Guiana': 'South America',
    'Spain': 'Europe', 'Greece': 'Europe', 'Italy': 'Europe', 'Portugal': 'Europe', 'France': 'Europe',
    'Hungary': 'Europe', 'Serbia': 'Europe', 'Iceland': 'Europe', 'Poland': 'Europe', 'Germany': 'Europe',
    'Monaco': 'Europe', 'Belarus': 'Europe', 'Ukraine': 'Europe', 'Russia': 'Europe', 'Cyprus': 'Europe',
    'Egypt': 'North Africa', 'Sudan': 'North Africa', 'Morocco': 'North Africa', 'Algeria': 'North Africa',
    'Mauritania': 'North Africa', 'North Africa': 'North Africa',
    'Mali': 'Sub-Saharan Africa', 'Niger': 'Sub-Saharan Africa', 'Chad': 'Sub-Saharan Africa',
    'Senegal': 'Sub-Saharan Africa', 'Nigeria': 'Sub-Saharan Africa', 'Cameroon': 'Sub-Saharan Africa',
    'Kenya': 'Sub-Saharan Africa', 'Namibia': 'Sub-Saharan Africa', 'South Africa': 'Sub-Saharan Africa',
    'Ghana': 'Sub-Saharan Africa', 'Benin': 'Sub-Saharan Africa', 'Burkina Faso': 'Sub-Saharan Africa',
    'Cape Verde': 'Sub-Saharan Africa', 'Somalia': 'Sub-Saharan Africa', 'Africa': 'Sub-Saharan Africa',
    'Iran': 'Middle East', 'Iraq': 'Middle East', 'Saudi Arabia': 'Middle East', 'Kuwait': 'Middle East',
    'Qatar': 'Middle East', 'United Arab Emirates': 'Middle East', 'Bahrain': 'Middle East',
    'Israel': 'Middle East', 'Palestine': 'Middle East', 'Jordan': 'Middle East', 'Syria': 'Middle East',
    'Lebanon': 'Middle East', 'Yemen': 'Middle East', 'Turkey': 'Middle East', 'Middle East': 'Middle East',
    'Kazakhstan': 'Central Asia', 'Uzbekistan': 'Central Asia', 'Kyrgyzstan': 'Central Asia',
    'Tajikistan': 'Central Asia', 'Aral Sea': 'Central Asia',
    'India': 'South Asia', 'Pakistan': 'South Asia', 'Afghanistan': 'South Asia',
    'China': 'East Asia', 'Japan': 'East Asia', 'South Korea': 'East Asia', 'North Korea': 'East Asia',
    'Mongolia': 'East Asia', 'Hong Kong': 'East Asia', 'Taiwan': 'East Asia',
    'Philippines': 'Southeast Asia',
    'Australia': 'Oceania', 'New Zealand': 'Oceania',
    'North Atlantic': 'Other / Transnational',
}
missing = set(country_counts) - set(REGION_OF)
if missing:
    print('WARNING unmapped countries (region):', missing)

REGION_ORDER = ['North America', 'Central America & Caribbean', 'South America', 'Europe',
                'North Africa', 'Sub-Saharan Africa', 'Middle East', 'Central Asia',
                'South Asia', 'East Asia', 'Southeast Asia', 'Oceania', 'Other / Transnational']

region_totals = collections.Counter()
region_cat = {reg: collections.Counter() for reg in REGION_ORDER}
for r in rows:
    if not r['country']:
        continue
    reg = REGION_OF.get(r['country'])
    if reg is None:
        continue
    region_totals[reg] += 1
    if r['category']:
        region_cat[reg][r['category']] += 1

present_regions = [reg for reg in REGION_ORDER if region_totals[reg] > 0]
present_regions_sorted = sorted(present_regions, key=lambda r: -region_totals[r])

fig, axes = plt.subplots(1, 2, figsize=(15, 5.6), dpi=300, gridspec_kw={'width_ratios': [1, 1.55]})

axA = axes[0]
y_pos = np.arange(len(present_regions_sorted))
vals = [region_totals[r] for r in present_regions_sorted]
axA.barh(y_pos, vals, color='#5b7fa6', height=0.62)
axA.set_yticks(y_pos)
axA.set_yticklabels(present_regions_sorted, fontsize=9.5)
axA.invert_yaxis()
axA.set_xlabel('Total entries', fontsize=9.5)
axA.spines['top'].set_visible(False); axA.spines['right'].set_visible(False); axA.spines['left'].set_visible(False)
for i, v in enumerate(vals):
    axA.text(v + max(vals)*0.01, i, str(v), va='center', fontsize=8.5, fontweight='bold')
axA.set_title('A.  Entry Volume by Region', fontsize=12, fontweight='bold', loc='left', pad=10)
axA.set_xlim(0, max(vals) * 1.14)

axB = axes[1]
left = np.zeros(len(present_regions_sorted))
y_pos2 = np.arange(len(present_regions_sorted))
for cat in CATEGORY_ORDER:
    widths = np.array([100 * region_cat[reg][cat] / region_totals[reg] for reg in present_regions_sorted])
    axB.barh(y_pos2, widths, left=left, color=CATEGORY_HEX[cat], label=cat, height=0.62, edgecolor='white', linewidth=1.0 if PAL else 0.4)
    left += widths
axB.set_yticks(y_pos2)
axB.set_yticklabels(present_regions_sorted, fontsize=9.5)
axB.invert_yaxis()
axB.set_xlim(0, 100)
axB.set_xlabel('Share of entries (%)', fontsize=9.5)
axB.spines['top'].set_visible(False); axB.spines['right'].set_visible(False); axB.spines['left'].set_visible(False)
axB.set_title('B.  Category Mix by Region', fontsize=12, fontweight='bold', loc='left', pad=10)
axB.legend(loc='upper center', bbox_to_anchor=(0.5, -0.14), ncol=4, fontsize=7.8, frameon=False)

fig.suptitle('Regional Differences in Documented Impacts', fontsize=14.5, fontweight='bold', x=0.01, ha='left', y=1.03)
fig.tight_layout()

savefig(fig, 'fig8_regional_differences')

# =========================================================
# FIG 9: underrepresented regions (vs. known dust-source corridors)
# =========================================================
DUST_CORRIDORS = collections.OrderedDict([
    ('Sahara (North Africa)', ['Algeria', 'Morocco', 'Mauritania', 'Egypt', 'Sudan', 'Mali', 'Niger', 'Chad', 'North Africa', 'Africa']),
    ('Arabian Peninsula & Mesopotamia', ['Iraq', 'Saudi Arabia', 'Kuwait', 'Qatar', 'United Arab Emirates', 'Bahrain', 'Syria', 'Jordan', 'Yemen', 'Middle East']),
    ('East Asia (Gobi & Taklamakan)', ['China', 'Mongolia']),
    ('North American Drylands', ['United States', 'Mexico', 'Gulf Coast']),
    ('South Asia (Thar Desert)', ['India', 'Pakistan', 'Afghanistan']),
    ('Central Asia (Aral Sea Basin)', ['Kazakhstan', 'Uzbekistan', 'Kyrgyzstan', 'Tajikistan', 'Aral Sea']),
    ('Australia', ['Australia']),
    ('Sahel (West & Central Africa)', ['Mali', 'Niger', 'Chad', 'Senegal', 'Burkina Faso', 'Nigeria', 'Cameroon']),
    ('Horn of Africa', ['Somalia', 'Sudan', 'Kenya']),
    ('Southern Africa (Kalahari)', ['Namibia', 'South Africa']),
    ('Patagonia (South America)', ['Argentina', 'Chile']),
])

corridor_counts = {}
for corridor, countries in DUST_CORRIDORS.items():
    corridor_counts[corridor] = sum(country_counts.get(c, 0) for c in countries)

order = sorted(corridor_counts.items(), key=lambda x: x[1])
labels = [c for c, _ in order]
vals = [v for _, v in order]
median_v = np.median(vals)

fig, ax = plt.subplots(figsize=(10, 5.6), dpi=300)
colors = ['#c1622d' if v < median_v else '#5b7fa6' for v in vals]
bars = ax.barh(range(len(labels)), vals, color=colors, height=0.62)
ax.set_yticks(range(len(labels)))
ax.set_yticklabels(labels, fontsize=10)
ax.set_xlabel('Total documented entries (countries in corridor, may overlap)', fontsize=9.5)
ax.spines['top'].set_visible(False); ax.spines['right'].set_visible(False); ax.spines['left'].set_visible(False)
for i, v in enumerate(vals):
    ax.text(v + max(vals)*0.012, i, str(v), va='center', fontsize=9, fontweight='bold')
ax.axvline(median_v, color='#999', linestyle='--', linewidth=1)
ax.text(median_v, len(labels) - 0.3, f' median = {median_v:.0f}', fontsize=8, color='#666666', va='bottom')

ax.set_title('Underrepresented Regions — Coverage Against Known Dust-Source Corridors', fontsize=13.5, fontweight='bold', loc='left', pad=12)
from matplotlib.patches import Patch
leg_handles = [Patch(facecolor='#c1622d', label='Below median (underrepresented)'),
               Patch(facecolor='#5b7fa6', label='At or above median')]
ax.legend(handles=leg_handles, loc='lower right', fontsize=8.5, frameon=False)
fig.text(0.01, -0.06, 'Corridors follow recognized global dust-source geography (e.g., WMO SDS-WAS); entries are summed\nover corridor countries and corridors may overlap (e.g., Sudan appears in both Sahara and Horn of Africa).',
          fontsize=8, color='#666666', ha='left')

savefig(fig, 'fig9_underrepresented_regions')

# =========================================================
# FIG 10: cross-source comparison
# =========================================================
# All three panels use the same unit of analysis: subcategory x region
# combinations, so "agreement," "News dominance," and "social media's unique
# contribution" are all read off the same geography-and-topic grid.
topic_region_src = collections.defaultdict(collections.Counter)
for r in rows:
    if r['subcategory'] and r['country']:
        reg = REGION_OF.get(r['country'])
        if reg is None:
            continue
        topic_region_src[(r['subcategory'], reg)][r['source_group']] += 1

topic_region_stats = []
for (sub, reg), counts in topic_region_src.items():
    total = sum(counts.values())
    if total < 5:
        continue
    shares = {s: counts.get(s, 0) / total for s in SOURCE_ORDER}
    breadth = sum(1 for v in shares.values() if v >= 0.10)
    topic_region_stats.append((f'{sub} — {reg}', total, shares, breadth, counts))

agreement = sorted([t for t in topic_region_stats if t[3] >= 3], key=lambda x: -x[1])[:8]
news_dom = sorted([t for t in topic_region_stats if max(t[2], key=t[2].get) == 'News' and t[2]['News'] >= 0.4],
                   key=lambda x: -x[2]['News'])[:8]
social_top = sorted(topic_region_stats, key=lambda x: -x[2]['Social Media'])[:8]

fig, axes = plt.subplots(1, 3, figsize=(16.5, 5.6), dpi=300)

def stacked_panel(ax, items, title):
    labels = [it[0] for it in items]
    y_pos = np.arange(len(labels))
    left = np.zeros(len(labels))
    for s in SOURCE_ORDER:
        widths = np.array([it[4].get(s, 0) for it in items])
        ax.barh(y_pos, widths, left=left, color=SOURCE_HEX[s], label=s, height=0.62, edgecolor='white', linewidth=0.4)
        left += widths
    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels, fontsize=9)
    ax.invert_yaxis()
    ax.set_xlabel('Entries', fontsize=9)
    ax.spines['top'].set_visible(False); ax.spines['right'].set_visible(False); ax.spines['left'].set_visible(False)
    ax.set_title(title, fontsize=11.5, fontweight='bold', loc='left', pad=9)

stacked_panel(axes[0], agreement, 'A.  Where Sources Agree\n(topic × region, ≥3 of 4 source types)')
stacked_panel(axes[1], news_dom, 'B.  Where News Dominates\n(topic × region, News ≥40% share)')
stacked_panel(axes[2], social_top, 'C.  Where Social Media Adds Most\n(topic × region, ranked by social-media share)')

handles, labels_ = axes[0].get_legend_handles_labels()
fig.legend(handles, labels_, loc='lower center', ncol=4, fontsize=9, frameon=False, bbox_to_anchor=(0.5, -0.08))
fig.suptitle('Cross-Source Comparison', fontsize=15, fontweight='bold', x=0.01, ha='left', y=1.06)
fig.tight_layout()

savefig(fig, 'fig10_cross_source_comparison')

print('All spatial + source-comparison figures done.')
