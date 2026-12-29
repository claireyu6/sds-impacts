"""Cause-specific documentation gap: Orellano et al. (2024) respiratory and circulatory dust deaths against documents
in the Respiratory Health and Cardiovascular Health subcategories. 2026-12-29.
  python3 -I scripts/cause_specific_gap.py
Documents = unique source documents per country. Universe = countries with >= 1 dust death from that cause.
Checks: literature only; documents matched by title words in any Human Health subcategory; GBD 2019 deaths by cause.
-> manuscript/analysis/cause_specific_gap/ (summary.csv, by_country.csv, income.csv)"""
import csv, os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import gap_statistics as G
A = os.path.join(HERE, '..', 'manuscript', 'analysis'); OUT = f'{A}/cause_specific_gap'; os.makedirs(OUT, exist_ok=True)
rd = lambda p: pd.read_csv(p, keep_default_na=False, na_values=['']).set_index('iso3')
S, B = rd(f'{A}/dust_burden/scenarios_by_country.csv'), rd(f'{A}/dust_burden/dust_deaths_by_country.csv')
COV = {r['iso3']: r for r in csv.DictReader(open(os.path.join(HERE, '..', 'database', 'country_covariates.csv'), encoding='utf-8-sig'))}
NAME = {k: v['name'] for k, v in COV.items()}
d = pd.read_csv(G.ISO_CSV, keep_default_na=False, encoding='utf-8-sig')
d = d[(d.category == 'Human Health') & d.unit_type.isin(G.NATIONAL)].copy(); d['doc'] = d.doi_url.where(d.doi_url != '', d.title)
RX = {'Respiratory': r'respirat|asthma|copd|chronic obstructive|pneumonia|bronch|lung|pulmon|breath|wheez|airway',
      'Circulatory': r'cardi|circulator|stroke|cerebrovasc|heart|myocard|ischa?emi|coronary|vascular|hypertens|blood pressure'}
SUB = {'Respiratory': 'Respiratory Health', 'Circulatory': 'Cardiovascular Health'}
DEATHS = {'Respiratory': S['Orellano, respiratory only'], 'Circulatory': S['Orellano, circulatory only']}
GBD = {'Respiratory': B['COPD'] + B['LRI'], 'Circulatory': B['IHD'] + B['Stroke']}
inc = pd.Series({k: v['wb_income_group'] for k, v in COV.items()}); LV = ['High income', 'Upper middle income', 'Lower middle income', 'Low income']


def docs(c, how):
    q = d[d.title.str.lower().str.contains(RX[c])] if how == 'title words' else d[d.subcategory == SUB[c]]
    if how == 'literature only': q = q[q.source_type == 'Literature']
    return q.groupby('iso3').doc.nunique()


def one(c, deaths, how):
    y = deaths[c].dropna(); y = y[y >= 1]; n = docs(c, how).reindex(y.index).fillna(0); o = {'cause': c, 'documents_by': how}
    o.update(deaths=round(y.sum()), documents=int(n.sum()), docs_per_1000=1000 * n.sum() / y.sum(), countries=len(y), documented=int((n > 0).sum()),
             pct_deaths_undocumented=100 * y[n == 0].sum() / y.sum(), undocumented_ge1000=int((y[n == 0] >= 1000).sum()))
    u, dd = y.to_dict(), n.to_dict(); g = G.concentration(u, dd)[0]; lo, hi = G.bootstrap_gini(u, dd, 1000); o['gini'] = f'{g:.2f} ({lo:.2f}-{hi:.2f})'
    r, r2, _, _ = G.model(n.values, [np.log(y.values)], ['deaths']); f = lambda r: f"{r['IRR']:.2f} ({r['IRR_low']:.2f}-{r['IRR_high']:.2f})"; o['IRR_deaths'] = f(r[1]); o['R2_deaths'] = r2
    h = [i for i in y.index if all(COV.get(i, {}).get(k) not in (None, '') for k in ('research_output', 'wb_income_group', 'internet_pct'))]
    z = G.capacity_index(COV, h)[0]; r, r2, _, _ = G.model(n[h].values, [np.log(y[h].values), z], ['deaths', 'cap']); o['IRR_capacity'] = f(r[2]); o['R2_both'] = r2; o['n_cov'] = len(h)
    for l in LV: k = inc.reindex(y.index) == l; o[l] = 1000 * n[k].sum() / y[k].sum()
    o['top_undocumented'] = ', '.join(f'{NAME.get(i, i)} {v:,.0f}' for i, v in y[n == 0].nlargest(8).items()); return o


R = pd.DataFrame([one(c, D, how) | {'deaths_from': t} for t, D, hows in (('Orellano', DEATHS, ('subcategory', 'literature only', 'title words')), ('GBD 2019', GBD, ('subcategory',))) for how in hows for c in DEATHS])
R.to_csv(f'{OUT}/summary.csv', index=False)
T = pd.DataFrame({'country': pd.Series(NAME), 'income': inc}).join(pd.DataFrame({f'{c}_deaths': DEATHS[c] for c in DEATHS}), how='right')
for c in DEATHS: T[f'{c}_docs'] = docs(c, 'subcategory').reindex(T.index).fillna(0).astype(int)
T.sort_values('Circulatory_deaths', ascending=False).rename_axis('iso3').to_csv(f'{OUT}/by_country.csv', float_format='%.1f')
pd.set_option('display.width', 200); pd.set_option('display.max_colwidth', 170); print(R.T.to_string())

# respiratory vs circulatory: ratio of documents per death, countries resampled
V = T.dropna(subset=['Respiratory_deaths', 'Circulatory_deaths']); rng = np.random.default_rng(42)
q = lambda v: (v.Respiratory_docs.sum() / v.Respiratory_deaths.sum()) / (v.Circulatory_docs.sum() / v.Circulatory_deaths.sum())
bs = [q(V.iloc[rng.integers(0, len(V), len(V))]) for _ in range(4000)]; print('\nresp/circ documents per death: %.1f (%.1f-%.1f)' % (q(V), *np.percentile(bs, [2.5, 97.5])))
print('without USA %.1f; without USA, CHN, IRN %.1f' % (q(V.drop('USA')), q(V.drop(['USA', 'CHN', 'IRN']))))
a, b = V.Respiratory_docs > 0, V.Circulatory_docs > 0; W = V[(V.Circulatory_deaths >= 1)]; a, b = a[W.index], b[W.index]
print('countries: both', (a & b).sum(), '| respiratory only', (a & ~b).sum(), '| circulatory only', (~a & b).sum(), '| neither', (~a & ~b).sum())
print('more deaths from circulatory than respiratory in', int((V.Circulatory_deaths > V.Respiratory_deaths).sum()), 'of', len(V))
print('respiratory docs, no circulatory docs:', ', '.join(f'{r.country} {r.Circulatory_deaths:,.0f}' for r in V[(V.Respiratory_docs > 0) & (V.Circulatory_docs == 0)].nlargest(12, 'Circulatory_deaths').itertuples()))
print(V.nlargest(15, 'Circulatory_deaths')[['country', 'Circulatory_deaths', 'Circulatory_docs', 'Respiratory_deaths', 'Respiratory_docs']].round(0).to_string())
print('docs in top 3 countries:', {c: V[f'{c}_docs'].nlargest(3).to_dict() for c in DEATHS})
al = pd.read_csv(G.ISO_CSV, keep_default_na=False, encoding='utf-8-sig'); al = al[al.category == 'Human Health']; al['doc'] = al.doi_url.where(al.doi_url != '', al.title)
x, y = (set(al[al.subcategory == SUB[c]].doc) for c in DEATHS); print('unique documents incl. no country: resp', len(x), 'circ', len(y), 'both', len(x & y))
mort = al.title.str.lower().str.contains('mortalit|death|died|killed'); print('titles on mortality:', {c: al[mort & (al.subcategory == SUB[c])].doc.nunique() for c in DEATHS})

# stress tests: how far could labels move the ratio?
LV0 = {c: DEATHS[c][DEATHS[c] >= 1].sum() for c in DEATHS}
rat = lambda r, c: (r.groupby('iso3').doc.nunique().sum() / LV0['Respiratory']) / (c.groupby('iso3').doc.nunique().sum() / LV0['Circulatory'])
r0, c0 = d[d.subcategory == SUB['Respiratory']], d[d.subcategory == SUB['Circulatory']]; lit = d.source_type == 'Literature'
print('\nstress tests, resp/circ ratio: base %.1f | literature only %.1f' % (rat(r0, c0), rat(r0[r0.source_type == 'Literature'], c0[c0.source_type == 'Literature'])))
mi = d[(d.subcategory == 'Mortality and Injury') & lit]
print('all Mortality and Injury papers counted as circulatory only: %.1f' % rat(r0, pd.concat([c0, mi])))
cv = d[d.title.str.lower().str.contains(RX['Circulatory'])]; print('circulatory = subcategory or title words: %.1f' % rat(r0, pd.concat([c0, cv])))
cp, rc = 5 / 6, 5 / 9; print('circulatory count corrected by blind sample (5 of 6 right, 5 of 9 found): %.1f' % (rat(r0, c0) / (cp / rc)))

# Table S14(c)
R = R[R.deaths_from == 'Orellano']
g = lambda c, h: R[(R.cause == c) & (R.documents_by == h)].iloc[0]
cols = [g('Respiratory', 'subcategory'), g('Circulatory', 'subcategory'), g('Respiratory', 'literature only'), g('Circulatory', 'literature only')]
dash = lambda s: s.replace('-', '–')
rows = [('Dust-attributable deaths per year', lambda r: f'{r.deaths:,.0f}'), ('Documents', lambda r: str(r.documents)), ('Documents per 1,000 deaths', lambda r: f'{r.docs_per_1000:.2f}'),
        ('Countries with a document / all countries', lambda r: f'{r.documented} / {r.countries}'), ('Deaths in countries without a document (%)', lambda r: f'{r.pct_deaths_undocumented:.1f}'),
        ('Countries without a document and at least 1,000 deaths', lambda r: str(r.undocumented_ge1000)), ('Gini (95% CI)', lambda r: dash(r.gini)), ('IRR per log unit of deaths (95% CI)', lambda r: dash(r.IRR_deaths)),
        ('IRR per SD of capacity index (95% CI)', lambda r: dash(r.IRR_capacity))] + [('Documents per 1,000 deaths: ' + l.lower(), lambda r, l=l: f'{r[l]:.3f}' if r[l] < .1 and r[l] > 0 else f'{r[l]:.2f}') for l in ('High income', 'Upper middle income', 'Lower middle income', 'Low income')]
T = pd.DataFrame([[n] + [f(r) for r in cols] for n, f in rows], columns=['Measure', 'Respiratory, all sources', 'Circulatory, all sources', 'Respiratory, literature only', 'Circulatory, literature only'])
T.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'manuscript', 'SI', 'TableS13_cause_specific.csv'), index=False); print(T.to_string())
