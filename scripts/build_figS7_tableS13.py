"""
Fig. S7 (concentration curves) and Table S13 (regressions, priority gaps) for Section 3.6. 2026-12-28.
Needs gap_statistics.py runs for person_dust, person_dust_noUSCN, pop_above_5, pop_above_5_noUSCN, pop_above_10,
pop_above_10_noUSCN (country_exposure_camro.csv) and dustdeaths_gbd2019, plus exposure_gap_checks.py.
"""
import os
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); G = R + '/manuscript/analysis/gap/exposure_'
rd = lambda p: pd.read_csv(p, keep_default_na=False)
plt.rcParams.update({'font.family': 'Times New Roman', 'pdf.fonttype': 42, 'font.size': 8.5})
c, gi = rd(G + 'person_dust/concentration_curve.csv'), rd(G + 'person_dust/gini.csv')
fig, ax = plt.subplots(1, 2, figsize=(6.7, 3.55), sharey=True)
for a, (o, title) in zip(ax, (('all', '(a)  All impact categories'), ('health_all', '(b)  Human Health'))):
    a.plot([0, 100], [0, 100], color='#8A8A8A', lw=1, ls='--', label='Equal documentation')
    for s, col, lw in (('all sources', '#075C9A', 1.8), ('literature only', '#C2571A', 1.5)):
        q = c[(c.outcome == o) & (c.sources == s)]; k = gi[(gi.outcome == o) & (gi.sources == s)].iloc[0]
        a.plot(100 * q.cum_exposure.astype(float), 100 * q.cum_documents.astype(float), color=col, lw=lw,
               label=f'{s.capitalize()}: Gini {float(k.gini):.2f} ({float(k.ci_low):.2f}–{float(k.ci_high):.2f})')
    a.set_title(title, loc='left', fontsize=9.5, fontweight='bold'); a.set_xlim(0, 100); a.set_ylim(0, 100); a.set_aspect('equal')
    a.set_xlabel('Cumulative dust exposure (%)'); a.spines[['top', 'right']].set_visible(False)
    a.legend(frameon=False, fontsize=8, loc='upper left', handlelength=1.6, borderaxespad=.2)
ax[0].set_ylabel('Cumulative documents (%)'); fig.subplots_adjust(left=.075, right=.985, top=.92, bottom=.13, wspace=.1)
for e, kw in (('_300dpi.png', {'dpi': 300}), ('.pdf', {}), ('_web.png', {'dpi': 110})): fig.savefig(R + '/visualizations/figS7_concentration_curves' + e, facecolor='white', **kw)

LAB = {'person_dust': 'Population x mean dust (main)', 'person_dust_noUSCN': 'Population x mean dust, without USA and China', 'pop_above_5': 'People above 5 ug/m3', 'pop_above_5_noUSCN': 'People above 5 ug/m3, without USA and China',
       'pop_above_10': 'People above 10 ug/m3', 'pop_above_10_noUSCN': 'People above 10 ug/m3, without USA and China', 'dustdeaths_gbd2019': 'Dust-attributable deaths',
       'dustdeaths_orellano': 'Dust-attributable deaths, Orellano et al. (2024)'}
OUTC = {'all': 'All categories, all sources', 'nonliterature': 'All categories, non-literature', 'health_all': 'Human Health, all sources', 'health_nonliterature': 'Human Health, non-literature'}
T = []
for k, lab in LAB.items():
    m = rd(G + k + '/nb_models.csv'); m = m[m.term != 'intercept'].copy(); m.insert(0, 'denominator', lab); T.append(m)
T = pd.concat(T); T['documents'] = T.outcome.map(OUTC)
T[['denominator', 'documents', 'model', 'term', 'IRR', 'IRR_low', 'IRR_high', 'pseudo_R2', 'n']].to_csv(R + '/manuscript/SI/TableS13_regression.csv', index=False)
nm = rd(R + '/database/country_covariates.csv').set_index('iso3').name; P = []
for k in ('person_dust', 'dustdeaths_gbd2019'):
    u = rd(G + k + '/under_documentation.csv'); u = u[u.outcome.isin(['all', 'health_all']) & (u.documents.astype(float) == 0)].copy(); u['e'] = u.expected.astype(float)
    u = u.sort_values('e', ascending=False).groupby('outcome').head(20).drop(columns='e')  # all tie at index 0, so rank by expected (2026-12-28)
    u.insert(0, 'denominator', LAB[k]); u.insert(3, 'country', u.iso3.map(nm)); P.append(u)
P = pd.concat(P); P['documents_type'] = P.outcome.map(OUTC); P['exposure'] = P.exposure.astype(float)
P.sort_values(['denominator', 'outcome', 'exposure'], ascending=[True, True, False])[['denominator', 'documents_type', 'country', 'iso3', 'exposure', 'documents', 'expected', 'under_documentation_index']].to_csv(R + '/manuscript/SI/TableS13_priority_gaps.csv', index=False)
q = T[T.model.isin(['exposure only', 'exposure + capacity index']) & T.outcome.isin(['all', 'health_all'])]
print(q[['denominator', 'outcome', 'model', 'term', 'IRR', 'IRR_low', 'IRR_high', 'pseudo_R2', 'n']].to_string())
