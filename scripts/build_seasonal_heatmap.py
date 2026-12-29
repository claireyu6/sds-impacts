"""
Seasonal heatmap: mean dust PM2.5 by country and calendar month, with dated news, report and social media documents. 2026-12-28.
Rows: the 30 countries with the most dust-attributable deaths plus any with 5 or more dated documents, by region, then dustiest month.
Color: population-weighted MERRA-2 aerodynamic dust PM2.5, 2004-2023 without 2014. Numbers: unique documents dated in that month
(all years; publication or upload date). Test: scripts/dust_season_test.py
Outputs: visualizations/seasonal_dust_heatmap{_300dpi.png,.pdf,_web.png}, 17 cm wide
"""
import csv, os
import numpy as np, pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.patches import Rectangle
from dust_season_test import load, R

plt.rcParams.update({'font.family': 'Times New Roman', 'pdf.fonttype': 42, 'mathtext.fontset': 'stix'})
INK = '#222222'
REG = {'West and Central Africa': 'NGA NER GHA CMR TCD MLI SEN CIV BFA', 'North and East Africa': 'EGY SDN DZA MAR ETH', 'Middle East\nand Türkiye': 'IRQ IRN SAU YEM TUR ARE KWT JOR',
       'South and Central Asia': 'IND PAK BGD UZB AFG KAZ', 'East and Southeast Asia': 'CHN MMR PRK MNG KOR', 'Europe': 'RUS UKR CYP ESP',
       'Americas and Oceania': 'USA AUS'}
_, docs, clim = load()
b = pd.read_csv(os.path.join(R, 'manuscript/analysis/dust_burden/dust_deaths_by_country.csv'), keep_default_na=False, na_values=['']).set_index('iso3')
n = docs.groupby(['iso3', 'month']).size().unstack(fill_value=0).reindex(columns=range(1, 13), fill_value=0)
want = set(b.deaths_main.nlargest(30).index) | set(n.index[n.sum(axis=1) >= 5])
reg = {i: g for g, s in REG.items() for i in s.split()}
assert want <= set(reg), want - set(reg)
name = {r['iso3']: r['name'] for r in csv.DictReader(open(os.path.join(R, 'database/country_covariates.csv'), encoding='utf-8-sig'))}
name.update({'RUS': 'Russia', 'IRN': 'Iran', 'EGY': 'Egypt', 'YEM': 'Yemen', 'TUR': 'Türkiye', 'KOR': 'South Korea', 'PRK': 'North Korea', 'CIV': "Côte d'Ivoire", 'USA': 'United States', 'ARE': 'United Arab Emirates'})

EDGE = [0, 1, 2, 5, 10, 20, 30, 45, 1000]
RAMP = ['#FFFFFF', '#FBF1E2', '#F5DDBB', '#EBBF87', '#DB9A55', '#BD7130', '#8F4B1B', '#592A0E']   # one hue, light to dark
cmap, norm = ListedColormap(RAMP), BoundaryNorm(EDGE, len(RAMP))
fig, ax = plt.subplots(figsize=(6.7, 7.9)); y = 0; yt, yl = [], []; shown = 0
for g in REG:
    rows = sorted((i for i in want if reg[i] == g), key=lambda i: (clim.loc[i].idxmax() - 10) % 12 + clim.loc[i].idxmax() / 100 + ord(name[i][0]) / 1e6)
    y0 = y
    for i in rows:
        for m in range(1, 13):
            k = norm(clim.loc[i, m]); ax.add_patch(Rectangle((m - .5, y), 1, 1, fc=RAMP[k], ec='#DDDDDD', lw=.4))
            c = int(n.loc[i, m]) if i in n.index else 0
            if c:
                shown += c; ax.text(m, y + .52, c, ha='center', va='center', fontsize=8, fontweight='bold', color='white' if k >= 5 else INK)
        p = clim.loc[i].idxmax(); ax.add_patch(Rectangle((p - .46, y + .06), .92, .88, fc='none', ec='#0B5C94', lw=1.2, zorder=4))
        yt.append(y + .5); yl.append(name[i])
        ax.text(13.4, y + .5, f'{np.average(clim.loc[i], weights=[31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]):.1f}', ha='right', va='center', fontsize=8, color=INK)
        t = int(n.loc[i].sum()) if i in n.index else 0
        ax.text(14.3, y + .5, t if t else '–', ha='center', va='center', fontsize=8, color=INK)
        y += 1
    ax.text(-4.75, (y0 + y) / 2, g.replace(' and ', ' and\n', 1) if '\n' not in g else g, ha='center', va='center', fontsize=8, color=INK, fontweight='bold', linespacing=1.1)
    y += .35
ax.set_xlim(.5, 12.5); ax.set_ylim(y - .3, 0); ax.set_yticks(yt, yl, fontsize=8); ax.set_xticks(range(1, 13), 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(), fontsize=8.5)
ax.xaxis.tick_top(); ax.tick_params(length=0)
for s in ax.spines.values(): s.set_visible(False)
ax.text(13.05, -.25, 'Annual\nmean', ha='center', va='bottom', fontsize=8, color=INK); ax.text(14.3, -.25, 'Dated\ndocs', ha='center', va='bottom', fontsize=8, color=INK)
fig.subplots_adjust(left=.36, right=.86, top=.945, bottom=.085)
k = fig.add_axes([.2, .045, .5, .016]); k.set_xlim(0, 8); k.set_ylim(0, 1); k.axis('off')
for j, c in enumerate(RAMP):
    k.add_patch(Rectangle((j, 0), 1, 1, fc=c, ec='#BBBBBB', lw=.4))
    k.text(j + .5, -.25, ['<1', '1–2', '2–5', '5–10', '10–20', '20–30', '30–45', '>45'][j], ha='center', va='top', fontsize=8, color=INK)
fig.text(.45, .008, 'Mean dust PM$_{2.5}$ (µg/m³)', ha='center', va='bottom', fontsize=8.5, color=INK)
q = fig.add_axes([.75, .04, .24, .03]); q.set_xlim(0, 10); q.set_ylim(0, 1); q.axis('off')
q.add_patch(Rectangle((.1, .1), .9, .8, fc='none', ec='#0B5C94', lw=1.2)); q.text(1.4, .5, 'Dustiest month', va='center', fontsize=8, color=INK)
fig.text(.757, .02, '3', fontsize=8, fontweight='bold', color=INK); fig.text(.7835, .02, 'Dated documents', fontsize=8, color=INK)
out = os.path.join(R, 'visualizations/seasonal_dust_heatmap')
for e, kw in (('_300dpi.png', {'dpi': 300}), ('.pdf', {}), ('_web.png', {'dpi': 110})): fig.savefig(out + e, facecolor='white', **kw)
print(len(yl), 'countries;', shown, 'of', len(docs), 'country-documents shown; countries with none:', sum(1 for i in want if i not in n.index), '; monthly max', round(float(clim.loc[list(want)].values.max()), 1))
