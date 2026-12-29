"""
Fig. 3 (file name fig4_source_panels, old number), drawn at print size: 17 cm wide, text 7-8 pt, vector PDF.
  (a) share of each source type's entries by impact category   (b) entries by subcategory and source type
Same counts as build_source_comparison_figures.py. Notes and titles are left to the caption.
  SDS_PALETTE=soft /opt/miniconda3/bin/python3 scripts/build_fig4_panels.py -> visualizations/fig4_source_panels_soft{_300dpi.png,.pdf,_web.png}
"""
import collections, csv, os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from chart_palette import palette
from panel_labels import label_figure

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); W = 17 / 2.54
COL, PAL = palette({"Human Health": "#d62828", "Ecosystem Health": "#27a04f", "Transportation and Safety": "#1b556d", "Agriculture and Food Systems": "#f39a16",
                    "Infrastructure and Energy": "#6a4c93", "Socioeconomic Impacts": "#b5179e", "Animal Health": "#f77f00"})
SRC = ['Literature', 'Reports', 'News', 'Social media']
rows = list(csv.DictReader(open(R + '/database/sds_impacts_meta_deduped_v2.csv', encoding='utf-8')))
plt.rcParams.update({'font.family': 'Times New Roman', 'pdf.fonttype': 42, 'font.size': 8, 'axes.linewidth': .6, 'xtick.major.width': .6,
                     'xtick.major.size': 2.5, 'xtick.labelsize': 7.5, 'ytick.labelsize': 8})
C = collections.Counter
n = C(r['source_type'] for r in rows); assert set(n) == set(SRC)
cat = C((r['source_type'], r['category']) for r in rows); sub = C((r['subcategory'], r['source_type']) for r in rows)
names = [s for s, _ in C(r['subcategory'] for r in rows).most_common()]

LEFT, TOP, HA, GAP, HB, FOOT = 1.75, .1, 1.35, 1.0, 5.1, .28       # inches
H = TOP + HA + GAP + HB + FOOT; fig = plt.figure(figsize=(W, H)); at = lambda y, w, h: [LEFT / W, 1 - (y + h) / H, w / W, h / H]
a = fig.add_axes(at(TOP, W - LEFT - .12, HA)); left = np.zeros(4)
for c, col in COL.items():
    v = np.array([100 * cat[s, c] / n[s] for s in SRC]); a.barh(range(4), v, left=left, height=.66, color=col, edgecolor='white', lw=.6, label=c); left += v
assert np.allclose(left, 100)
a.set_yticks(range(4), [f'{s} (n = {n[s]:,})' for s in SRC]); a.set_ylim(3.5, -.5); a.set_xlim(0, 100); a.set_xlabel('Share of entries (%)', fontsize=8.5)
a.spines[['top', 'right']].set_visible(False); a.tick_params(axis='y', length=0)
fig.legend(*a.get_legend_handles_labels(), loc='upper center', bbox_to_anchor=(.5, 1 - (TOP + HA + .38) / H), ncol=4, fontsize=8, frameon=False,
           handlelength=1.2, handleheight=.8, columnspacing=1.4, labelspacing=.35, borderaxespad=0)

yb = TOP + HA + GAP; m = np.array([[sub[k, s] for s in SRC] for k in names]); g = np.log1p(m); assert m.sum() == len(rows)
b = fig.add_axes(at(yb, W - LEFT - .85, HB)); im = b.imshow(g, aspect='auto', cmap='YlGnBu', vmin=0)
b.set_yticks(range(len(names)), names); b.set_xticks(range(4), SRC, fontsize=8.5); b.tick_params(length=0); b.spines[:].set_visible(False)
for (i, j), v in np.ndenumerate(m):
    if v: b.text(j, i, v, ha='center', va='center', fontsize=7.5, color='white' if g[i, j] / g.max() > .55 else '#222222')
k = fig.add_axes([(W - .7) / W, 1 - (yb + HB * .75) / H, .14 / W, HB * .5 / H]); q = fig.colorbar(im, cax=k); t = [0, 1, 3, 10, 30, 100, m.max()]
q.set_ticks(np.log1p(t), labels=t); q.ax.tick_params(labelsize=7.5, length=2.5, width=.6); q.set_label('Entries (log scale)', fontsize=8.5, labelpad=2); q.outline.set_linewidth(.6)
label_figure(fig, .006, 1 - TOP / H, 'a'); label_figure(fig, .006, 1 - (yb - .16) / H, 'b')
for e, kw in (('_300dpi.png', {'dpi': 300}), ('.pdf', {}), ('_web.png', {'dpi': 110})): fig.savefig(f'{R}/visualizations/fig4_source_panels{PAL}{e}', facecolor='white', **kw)
print(f'Fig. 3: {W * 2.54:.1f} x {H * 2.54:.1f} cm', dict(n))
