"""
World map of dust-attributable deaths against Human Health documents (3 x 3 classes). 2026-12-28.

Hue = Human Health documents (0 / 1-9 / 10+); darkness = dust-attributable deaths per year (<100 / 100-999 / 1,000+).
Input: manuscript/analysis/gap/exposure_dustdeaths_gbd2019/under_documentation.csv (outcome health_all, 181 countries),
from scripts/dust_burden_gbd.py + gap_statistics.py. Sixteen small countries without a 1:110m outline are drawn as dots.
Gray = under 1 estimated death or no estimate. The ten largest burdens with no document are labelled.
Outputs: visualizations/burden_records_map{_300dpi.png,.pdf,_web.png}, 17 cm wide
"""
import csv, json, os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.patches import Rectangle
import cartopy.crs as ccrs
from shapely.geometry import shape, box

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
GAP = os.path.join(ROOT, 'manuscript/analysis/gap/exposure_dustdeaths_gbd2019/under_documentation.csv')
OUT = os.path.join(ROOT, 'visualizations/burden_records_map')
plt.rcParams.update({'font.family': 'Times New Roman', 'pdf.fonttype': 42})
COL = [['#F7CDBD', '#E68560', '#8C1D0F'],   # no document: deaths low -> high
       ['#F4EDA6', '#E3CB4E', '#9A7B00'],   # 1-9
       ['#CDE2EE', '#4A9FD3', '#075C9A']]   # 10+
NONE, INK = '#E4E4E4', '#222222'
ALIAS = {'Somaliland': 'SOM', 'N. Cyprus': 'CYP'}          # as in gap_statistics.py
DOTS = {'BHR': (50.55, 26.05), 'CPV': (-23.6, 15.1), 'MLT': (14.4, 35.9), 'SGP': (103.8, 1.35), 'BRB': (-59.55, 13.2), 'STP': (6.6, 0.2),
        'MDV': (73.5, 4.2), 'GRD': (-61.7, 12.1), 'LCA': (-61.0, 13.9), 'VCT': (-61.2, 13.2), 'DMA': (-61.35, 15.4), 'VIR': (-64.8, 18.0),
        'COM': (43.3, -11.7), 'ATG': (-61.8, 17.1), 'MUS': (57.5, -20.3), 'KNA': (-62.7, 17.3)}
# name, label position (lon, lat), leader end (lon, lat) or None when the label sits on the country
LABEL = {'RUS': ('Russia', (95, 62), None), 'BGD': ('Bangladesh', (77.5, -4), (90.0, 22.8)), 'NER': ('Niger', (9.5, 17.5), None),
         'GHA': ('Ghana', (-9, -5), (-1.2, 6.5)), 'DZA': ('Algeria', (2.5, 28), None), 'YEM': ('Yemen', (57, 6), (48, 15)),
         'UKR': ('Ukraine', (35, 43.2), (31.5, 48.5)), 'MMR': ('Myanmar', (94, -17), (95.0, 17.5)), 'ETH': ('Ethiopia', (52.5, -8), (41, 7)),
         'MAR': ('Morocco', (-27, 35), (-7.5, 31.5))}

rows = {r['iso3']: (float(r['exposure']), int(r['documents'])) for r in csv.DictReader(open(GAP, encoding='utf-8-sig')) if r['outcome'] == 'health_all'}
cls = {i: ((0 if n == 0 else 1 if n < 10 else 2), (0 if d < 100 else 1 if d < 1000 else 2)) for i, (d, n) in rows.items()}
top = [i for i in sorted(rows, key=lambda i: -rows[i][0]) if rows[i][1] == 0][:10]
assert set(top) == set(LABEL), top

pc, proj = ccrs.PlateCarree(), ccrs.Robinson(central_longitude=11)
fig = plt.figure(figsize=(6.7, 4.5))
ax = fig.add_axes([0.0, 0.265, 1.0, 0.735], projection=proj)
ax.set_extent([-168, 179, -56, 83.5], crs=pc); ax.spines['geo'].set_visible(False)
drawn = set()
for f in json.load(open(os.path.join(ROOT, 'scripts/_cache/world.geojson'), encoding='utf-8'))['features']:
    p = f['properties']
    if p['ADM0_A3'] == 'ATA':
        continue
    iso = ALIAS.get(p['NAME']) or next((p[k] for k in ('ISO_A3_EH', 'ISO_A3', 'ADM0_A3') if p[k] in rows), None)
    if iso: drawn.add(iso)
    ax.add_geometries([shape(f['geometry'])], pc, facecolor=COL[cls[iso][0]][cls[iso][1]] if iso else NONE, edgecolor='white', linewidth=0.3)
assert not set(rows) - drawn - set(DOTS), set(rows) - drawn - set(DOTS)
for i, (x, y) in DOTS.items():
    ax.plot(x, y, 'o', ms=3.4, mfc=COL[cls[i][0]][cls[i][1]], mec='#555555', mew=0.35, transform=pc, zorder=4)
halo = [pe.withStroke(linewidth=1.8, foreground='white')]
for name, at, end in LABEL.values():
    x, y = proj.transform_point(*at, pc)
    if end:
        ax.annotate('', proj.transform_point(*end, pc), (x, y), arrowprops=dict(arrowstyle='-', lw=0.5, color=INK, shrinkA=5, shrinkB=0), zorder=5)
    ax.text(x, y, name, fontsize=8 if end else 7.5, color=INK if end else 'white', ha='center', va='center', path_effects=halo if end else None, zorder=6)

# 3 x 3 key with the number of countries in each class
k = fig.add_axes([0.30, 0.095, 0.42, 0.165]); k.set_xlim(0, 3); k.set_ylim(0, 3); k.axis('off')
for h in range(3):
    for s in range(3):
        k.add_patch(Rectangle((s + .015, 2 - h + .03), .97, .94, fc=COL[h][s], ec='none'))
        k.text(s + .5, 2.5 - h, sum(c == (h, s) for c in cls.values()), ha='center', va='center', fontsize=8, color='white' if s == 2 else INK)
    k.text(-.05, 2.5 - h, ['None', '1–9', '10 or more'][h], ha='right', va='center', fontsize=8, color=INK)
for s, t in enumerate(['Under 100', '100–999', '1,000 or more']):
    k.text(s + .5, -.1, t, ha='center', va='top', fontsize=8, color=INK)
k.text(1.5, -.62, 'Dust-attributable deaths per year', ha='center', va='top', fontsize=8.5, color=INK)
k.text(-.75, 1.5, 'Human Health\ndocuments', ha='right', va='center', fontsize=8.5, color=INK)
k.add_patch(Rectangle((3.15, 1.2), .22, .6, fc=NONE, ec='none', clip_on=False))
k.text(3.43, 1.5, 'Under 1 death\nor no estimate', ha='left', va='center', fontsize=8, color=INK)
for ext, kw in (('_300dpi.png', {'dpi': 300}), ('.pdf', {}), ('_web.png', {'dpi': 110})):
    fig.savefig(OUT + ext, facecolor='white', **kw)
print(len(rows), 'countries;', len(drawn), 'as outlines,', len(DOTS), 'as dots; classes', [[sum(c == (h, s) for c in cls.values()) for s in range(3)] for h in range(3)])
