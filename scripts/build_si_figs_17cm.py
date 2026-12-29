"""
Figs. S1, S2, S5, S6, S7 redrawn at print size: 17 cm wide, Times New Roman, text 7.5-9 pt (Claire, 2026-12-28).
Same data and counts as build_temporal_figures.py, build_spatial_source_figures.py and build_source_comparison_figures.py,
whose wider outputs are kept. Titles are left to the captions; n sits beside each panel title, clear of the lines.
  /opt/miniconda3/bin/python3 scripts/build_si_figs_17cm.py  -> visualizations/figSI_*_17cm.{pdf}, _300dpi.png
"""
import collections, csv, os, textwrap
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from chart_palette import SOFT, SOFT_SOURCE, line_color
from panel_labels import label_axes
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); W = 17 / 2.54; C = collections.Counter
rows = list(csv.DictReader(open(R + '/database/sds_impacts_meta_deduped_v2.csv', encoding='utf-8')))
plt.rcParams.update({'font.family': 'Times New Roman', 'pdf.fonttype': 42, 'font.size': 8, 'axes.linewidth': .6, 'xtick.major.width': .6,
                     'ytick.major.width': .6, 'xtick.major.size': 2.5, 'ytick.major.size': 2.5, 'xtick.labelsize': 7.5, 'ytick.labelsize': 7.5})
CATS, SRC = list(SOFT), ['Literature', 'Reports', 'News', 'Social media']
LABELS = {'Gulf Coast', 'Caribbean', 'Africa', 'Aral Sea', 'North Atlantic'}  # wider regions, not countries
Y0, Y1 = 1990, 2026
def year(r):
    try: v = int(float(r['year']))
    except ValueError: return None
    return v if Y0 <= v <= Y1 else None
def save(fig, stem):
    for e, k in (('.pdf', {}), ('_300dpi.png', {'dpi': 300})): fig.savefig(f'{R}/visualizations/{stem}_17cm{e}', facecolor='white', **k)
    plt.close(fig)
def from_spatial(name, end):
    s = open(R + '/scripts/build_spatial_source_figures.py', encoding='utf-8').read(); a = s.index(name + ' = '); g = {'collections': collections}
    exec(s[a:s.index(end, a) + len(end)], g); return g[name]
usable = [(r, year(r)) for r in rows if year(r)]

def small_multiples(key, names, nr, nc, h, color, wrap, stem, top, bottom, legend=None):
    n = C(r[key] for r, _ in usable); cy = C((r[key], y) for r, y in usable); xs = list(range(Y0, Y1 + 1))
    ym = max(cy[(a, y)] for a in names for y in xs) * 1.05
    fig, axs = plt.subplots(nr, nc, figsize=(W, h), sharex=True, sharey=True)
    for i, (ax, a) in enumerate(zip(axs.flat, names)):
        ys = [cy[(a, y)] for y in xs]; assert sum(ys) == n[a]
        ax.fill_between(xs, ys, color=color(a), alpha=.25, lw=0); ax.plot(xs, ys, color=line_color(color(a), '_soft'), lw=1.1)
        ax.plot(xs[-1], ys[-1], 'o', ms=2.8, color=line_color(color(a), '_soft'), clip_on=False)
        ax.set_title('\n'.join(textwrap.wrap(a, wrap, break_on_hyphens=False)), fontsize=8.5, fontweight='bold', loc='left', pad=11)
        ax.text(0, 1.02, f'n = {n[a]}', transform=ax.transAxes, fontsize=7.5, color='#444444', va='bottom')
        ax.set_xlim(Y0, Y1); ax.set_ylim(0, ym); ax.set_xticks([1990, 2000, 2010, 2020]); ax.set_yticks([0, 10, 20, 30, 40])
        ax.grid(axis='y', color='#E6E6E6', lw=.5); ax.set_axisbelow(True); ax.spines[['top', 'right']].set_visible(False)
        ax.tick_params(labelbottom=True)
        for q in ax.get_xticklabels(): q.set_ha('center')
    fig.supylabel('Entries per year', fontsize=8.5, x=.004)
    if legend:
        fig.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=SOFT[c]) for c in legend], labels=legend, ncol=3, loc='lower center',
                   frameon=False, fontsize=8, handlelength=1.2, handleheight=.8, bbox_to_anchor=(.5, 0))
    fig.subplots_adjust(left=.068, right=.985, top=top, bottom=bottom, wspace=.2, hspace=.72); save(fig, stem)

sub = [s for s, _ in C(r['subcategory'] for r, _ in usable if r['subcategory']).most_common(16)]; cat = {r['subcategory']: r['category'] for r in rows}
small_multiples('subcategory', sub, 4, 4, 7.3, lambda a: SOFT[cat[a]], 23, 'figSI_subcategory_trends', .93, .1, [c for c in CATS if c in {cat[s] for s in sub}])
top10 = [c for c, _ in C(r['country'] for r, _ in usable if r['country']).most_common(10)]
small_multiples('country', top10, 2, 5, 3.5, lambda a: '#C1440E', 30, 'figSI_country_trends', .89, .075)

def bars(ax, names, counts, cols, share=False):
    left = [0] * len(names)
    for k, col in cols.items():
        v = [counts[a][k] / (sum(counts[a].values()) / 100 if share else 1) for a in names]
        ax.barh(range(len(names)), v, left=left, color=col, height=.68, edgecolor='white', lw=.5, label=k); left = [p + q for p, q in zip(left, v)]
    ax.set_ylim(len(names) - .45, -.55); ax.set_yticks(range(len(names))); ax.spines[['top', 'right']].set_visible(False); ax.tick_params(axis='y', length=0)

reg = from_spatial('REGION_OF', '\n}'); rc = collections.defaultdict(C)
for r in rows:
    if r['country']: rc[reg[r['country']]][r['category']] += 1
names = sorted(rc, key=lambda a: -sum(rc[a].values())); tot = [sum(rc[a].values()) for a in names]; assert sum(tot) == 1253
fig, (a, b) = plt.subplots(1, 2, figsize=(W, 3.9), gridspec_kw={'width_ratios': [1, 1.75]})
bars(a, names, {n: C({'n': t}) for n, t in zip(names, tot)}, {'n': '#5B7FA8'}); a.set_yticklabels([n.replace('Central America & Caribbean', 'Central America\nand Caribbean').replace('Other / Transnational', 'North Atlantic') for n in names], fontsize=8)
for i, t in enumerate(tot): a.text(t + 6, i, t, va='center', fontsize=8)
a.set_xlim(0, 365); a.set_xticks([0, 100, 200, 300]); a.set_xlabel('Entries', fontsize=8.5); label_axes(a, 'a', 'Entries by region')
bars(b, names, rc, {c: SOFT[c] for c in CATS}, True); b.set_yticklabels([]); b.set_xlim(0, 100); b.set_xlabel('Share of entries (%)', fontsize=8.5); label_axes(b, 'b', 'Impact categories by region')
fig.legend(*b.get_legend_handles_labels(), ncol=4, loc='lower center', frameon=False, fontsize=8, handlelength=1.2, handleheight=.8, columnspacing=1.4, bbox_to_anchor=(.5, 0))
fig.subplots_adjust(left=.155, right=.978, top=.93, bottom=.215, wspace=.06); save(fig, 'figSI_regional_differences')

cs = collections.defaultdict(C); uniq = collections.defaultdict(set)
for r in rows:
    if r['country'] and r['country'] not in LABELS: cs[r['country']][r['source_type']] += 1; uniq[r['source_type']].add(r['country'])
assert sum(sum(v.values()) for v in cs.values()) == 1248 and len(cs) == 78
t12 = sorted(cs, key=lambda c: -sum(cs[c].values()))[:12]; col = {s: SOFT_SOURCE[s.lower()] for s in SRC}
fig, (a, b) = plt.subplots(1, 2, figsize=(W, 3.5), gridspec_kw={'width_ratios': [1, 1.9]})
a.barh(range(4), [len(uniq[s]) for s in SRC], color=[col[s] for s in SRC], height=.62); a.set_ylim(3.6, -.6); a.set_yticks(range(4), SRC, fontsize=8)
for i, s in enumerate(SRC): a.text(len(uniq[s]) + 1.5, i, len(uniq[s]), va='center', fontsize=8)
a.set_xlim(0, 82); a.set_xlabel('Countries documented', fontsize=8.5); a.spines[['top', 'right']].set_visible(False); a.tick_params(axis='y', length=0); label_axes(a, 'a', 'Countries by source type')
bars(b, t12, cs, col); b.set_yticklabels(t12, fontsize=8); b.set_xlim(0, 325); b.set_xlabel('Entries', fontsize=8.5); label_axes(b, 'b', 'Entries in the 12 most-documented countries')
for i, c in enumerate(t12): b.text(sum(cs[c].values()) + 4, i, sum(cs[c].values()), va='center', fontsize=8)
b.legend(frameon=False, fontsize=8, loc='lower right', handlelength=1.2, handleheight=.8)
fig.subplots_adjust(left=.105, right=.985, top=.925, bottom=.125, wspace=.36); save(fig, 'figSI_geographic_coverage_by_source')

by = C(r['country'] for r in rows); cor = {k.replace('&', 'and'): sum(by[c] for c in v) for k, v in from_spatial('DUST_CORRIDORS', '\n])').items()}
nm = sorted(cor, key=lambda k: -cor[k]); v = [cor[k] for k in nm]; med = sorted(v)[len(v) // 2]; assert len(v) % 2
fig, a = plt.subplots(figsize=(W, 3.3)); a.barh(range(len(v)), v, color=['#C1622D' if x < med else '#5B7FA8' for x in v], height=.66)
for i, x in enumerate(v): a.text(x + 4, i, x, va='center', fontsize=8)
a.axvline(med, color='#8A8A8A', ls='--', lw=.8); a.text(med + 3, len(v) - .65, f'Median = {med}', fontsize=8, va='bottom', color='#444444')
a.set_ylim(len(v) - .4, -.6); a.set_yticks(range(len(v)), nm, fontsize=8); a.set_xlim(0, 325); a.set_xlabel('Entries', fontsize=8.5); a.spines[['top', 'right']].set_visible(False); a.tick_params(axis='y', length=0)
a.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=c) for c in ('#5B7FA8', '#C1622D')], labels=['At or above median', 'Below median'], frameon=False, fontsize=8, loc='lower right', handlelength=1.2, handleheight=.8)
fig.subplots_adjust(left=.268, right=.985, top=.98, bottom=.125); save(fig, 'figSI_underrepresented_regions'); print(cor)
print(sub, top10, dict(zip(names, tot)), {s: len(uniq[s]) for s in SRC}, sep='\n')
