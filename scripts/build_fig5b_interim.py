"""
Fig. 5b prototype, INTERIM (task 8): Human Health documents vs dust-related deaths per country, using
Yang et al. (2022) deaths (countrymortality.xlsx, column N) until this study's own burden estimates exist.

All countries with deaths > 0 are shown, including those with no Human Health documents (strip below the
axis). Log axes; NB2 exposure-only fit (gap_statistics.py) with its expected line; points coloured by World
Bank income group (database/country_covariates.csv); largest outliers labelled.
Run gap_statistics.py --yang first.

Outputs: visualizations/fig5b_health_gap_interim{_300dpi.png,.pdf,_web.png}
--print17 (Claire 2026-12-19, "17 cm visibility"): same plot, larger text (>= 7 pt), points and legend below the axes
  -> fig5b_health_gap_interim_17cm{...}; the default output is unchanged.
--camro (2026-12-28): this study's dust deaths (scripts/dust_burden_gbd.py) instead of Yang et al.; run gap_statistics.py
  --exposure manuscript/analysis/dust_burden/gap_denominators.csv --exposure-col dustdeaths_gbd2019 first
  -> fig5b_health_gap_camro[_17cm]{...}; no red note inside the figure (that text belongs in the caption).
"""
import csv, math, os, sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
CAMRO = '--camro' in sys.argv
PANEL = '--panel' in sys.argv  # with --camro --print17: 11 cm tall, for Fig. 4b (build_fig4_combined.py)
GAP = os.path.join(ROOT, 'manuscript', 'analysis', 'gap', 'exposure_dustdeaths_gbd2019' if CAMRO else 'interim_yang_deaths')
COV = os.path.join(ROOT, 'database', 'country_covariates.csv')
P17 = '--print17' in sys.argv
OUT = os.path.join(ROOT, 'visualizations', ('fig5b_health_gap_camro' if CAMRO else 'fig5b_health_gap_interim') + ('_17cm' if P17 else '') + ('_panel' if PANEL else ''))
# font sizes: ticks, axis labels, legend, point labels, strip label, note; point size
FT, FA, FL, FP, FS, FN, PS = (8.5, 9.5, 8, 8, 8, 7, 34) if P17 else (7.5, 8.5, 6.3, 6.3, 6.5, 5.8, 22)
INCOME = [('Low income', '#2D1E3E'), ('Lower middle income', '#5B4B8A'), ('Upper middle income', '#3E8E9E'),
          ('High income', '#8FD1A6'), ('No classification', '#BDBDBD')]  # ordered dark -> light; separable in grayscale
plt.rcParams['font.family'] = 'Times New Roman'
if PANEL: plt.rcParams['pdf.fonttype'] = 42
SHORT = {'RUS': 'Russia', 'SYR': 'Syria', 'TWN': 'Taiwan', 'IRN': 'Iran', 'EGY': 'Egypt', 'KOR': 'South Korea', 'USA': 'United States',
         'COD': 'DR Congo', 'YEM': 'Yemen', 'VEN': 'Venezuela', 'TUR': 'Türkiye', 'LAO': 'Laos', 'PRK': 'North Korea'}
rng = np.random.default_rng(1)

rows = [r for r in csv.DictReader(open(os.path.join(GAP, 'under_documentation.csv'))) if r['outcome'] == 'health_all']
cov = {r['iso3']: r for r in csv.DictReader(open(COV))}
nb = [r for r in csv.DictReader(open(os.path.join(GAP, 'nb_models.csv'))) if r['outcome'] == 'health_all' and r['model'] == 'exposure only']
b0 = float(next(r['coef'] for r in nb if r['term'] == 'intercept')); b1 = float(next(r['coef'] for r in nb if r['term'] == 'log_exposure'))
for r in rows:
    r['deaths'] = float(r['exposure']); r['docs'] = int(r['documents'])
    r['income'] = cov.get(r['iso3'], {}).get('wb_income_group') or 'No classification'
    r['name'] = SHORT.get(r['iso3'], cov.get(r['iso3'], {}).get('name', r['iso3']))
    r['resid'] = math.log((r['docs'] + 0.5) / (float(r['expected']) + 0.5))

fig, ax = plt.subplots(figsize=(6.7, 4.35 if PANEL else 5.6 if P17 else 4.6), dpi=300)  # 17 cm wide
STRIP = 0.285 if PANEL else 0.35  # y position of the zero-document strip (log axis)
for lab, col in INCOME:
    sel = [r for r in rows if r['income'] == lab]
    if not sel:
        continue
    for r in sel:
        r['y'] = r['docs'] if r['docs'] else STRIP * math.exp(rng.uniform(-0.18, 0.18))  # jitter inside the strip
    ax.scatter([r['deaths'] for r in sel], [r['y'] for r in sel], s=PS, c=col,
               edgecolors='white', linewidths=0.5, label=f'{lab} (n = {len(sel)})', zorder=3)
xs = np.logspace(math.log10(min(r['deaths'] for r in rows)), math.log10(max(r['deaths'] for r in rows)), 100)
ax.plot(xs, np.exp(b0 + b1 * np.log(xs)), color='#444444', lw=1.1, ls='--', zorder=2,
        label=f'Expected from deaths alone (NB fit, IRR {math.exp(b1):.2f} per log unit)')
ax.set_xscale('log'); ax.set_yscale('log')
ax.set_ylim(0.2 if PANEL else 0.25, max(r['docs'] for r in rows) * 2)
ax.axhspan(0.2 if PANEL else 0.25, 0.6 if PANEL else 0.55, color='#F2F2F2', zorder=0)
ax.text(ax.get_xlim()[0] * 1.15, 0.475, 'no Human Health documents', fontsize=FS, color='#555555', va='center')
ax.set_yticks([1, 10, 100]); ax.set_yticklabels(['1', '10', '100'])
ax.set_xlabel('Dust-attributable deaths per year' if CAMRO else 'Dust-related deaths per year (Yang et al. 2022)', fontsize=FA)
ax.set_ylabel('Human Health documents', fontsize=FA)
ax.tick_params(labelsize=FT)
for s in ('top', 'right'):
    ax.spines[s].set_visible(False)
# label: most over-documented, most under-documented with documents, the largest burdens with none, and the big three
over = sorted(rows, key=lambda r: -r['resid'])[:4]
under = sorted([r for r in rows if r['docs']], key=lambda r: r['resid'])[:3]
zero = sorted([r for r in rows if not r['docs']], key=lambda r: -r['deaths'])[:5]
big = [r for r in rows if r['iso3'] in ('CHN', 'IRN', 'IND') and r not in over + under]
for r in over + big:
    t = ax.annotate(r['name'], (r['deaths'], r['y']), xytext=(-6, -13) if CAMRO and r['iso3'] == 'CYP' else (4, 2), textcoords='offset points', fontsize=FP, color='#222222')
    t.set_path_effects([pe.withStroke(linewidth=2, foreground='white')])
for k, r in enumerate(sorted(under, key=lambda r: r['deaths'])):  # stagger, leader lines
    t = ax.annotate(r['name'], (r['deaths'], r['y']), xytext={'SDN': (-18, 14), 'PAK': (-34, 14), 'NGA': (-4, 22)}.get(r['iso3'], (-18 + 6 * k, 14 + 11 * k)) if CAMRO else (-18 + 6 * k, 14 + 11 * k), textcoords='offset points', fontsize=FP,
                    color='#222222', arrowprops=dict(arrowstyle='-', lw=0.4, color='#777777'))
    t.set_path_effects([pe.withStroke(linewidth=2, foreground='white')])
# the five largest burdens with no health documents: ringed, named in a note on the strip (labels would collide)
ax.scatter([r['deaths'] for r in zero], [r['y'] for r in zero], s=PS * 2.7, facecolors='none', edgecolors='#B22222', linewidths=1.0, zorder=4)
RINGED = ', '.join(r['name'] for r in sorted(zero, key=lambda r: -r['deaths']))
if P17:
    ax.legend(fontsize=FL, frameon=False, loc='upper center', bbox_to_anchor=(0.45, -0.155 if PANEL else -0.12), ncol=2, columnspacing=1.2, handletextpad=0.3)
else:
    ax.legend(fontsize=FL, frameon=False, loc='upper left')
if not CAMRO: fig.text(0.01, 0.005, f'INTERIM: denominator = Yang et al. (2022) dust-related deaths; replaced by this study\'s burden estimates (Section 2.8).' + ('\n' if P17 else ' ') +
         f'{len(rows)} countries with deaths > 0; {sum(1 for r in rows if not r["docs"])} have no Human Health documents.\n'
         f'Ringed (red): the largest burdens with no health documents: {RINGED}.',
         fontsize=FN, color='#8B0000', va='bottom', linespacing=1.3)
fig.subplots_adjust(left=0.1, right=0.98, top=0.97, bottom=(0.29 if PANEL else 0.23 if P17 else 0.12) if CAMRO else (0.28 if P17 else 0.17))
for ext, kw in (('_300dpi.png', {'dpi': 300}), ('.pdf', {}), ('_web.png', {'dpi': 110})):
    fig.savefig(OUT + ext, facecolor='white', **kw)
print(f'Saved {os.path.basename(OUT)}: {len(rows)} countries, {sum(1 for r in rows if not r["docs"])} with no health documents; '
      f'labelled over: {[r["iso3"] for r in over]}, under: {[r["iso3"] for r in under]}, zero: {[r["iso3"] for r in zero]}')
