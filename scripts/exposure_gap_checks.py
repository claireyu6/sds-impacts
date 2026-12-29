"""
Checks for Section 3.6: is the exposure association dust or country size? 2026-12-28.
Splits person_dust into log population and log mean dust, and adds the capacity index (gap_statistics.py functions).
Output: manuscript/analysis/exposure_gap_checks.csv
"""
import csv, os
import numpy as np, pandas as pd
import gap_statistics as g
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
e = pd.read_csv(R + '/manuscript/analysis/camro_exposure/country_exposure_camro.csv', keep_default_na=False, na_values=['']).set_index('iso3')
cov = {r['iso3']: r for r in csv.DictReader(open(R + '/database/country_covariates.csv', encoding='utf-8-sig'))}
docs = g.documents(); need = ('research_output', 'wb_income_group', 'internet_pct')
ok = [i for i in e.index if i in cov and all(cov[i].get(k) for k in need)]
out = []
for sname, iso in (('all countries', ok), ('dust >5 ug/m3 for some people', [i for i in ok if e.pop_above_5[i] > 0]),
                   ('dust >10 ug/m3 for some people', [i for i in ok if e.pop_above_10[i] > 0]), ('mean dust >=5 ug/m3', [i for i in ok if e.mean_dust[i] >= 5]),
                   ('all without USA and CHN', [i for i in ok if i not in ('USA', 'CHN')])):
    z = g.capacity_index(cov, iso)[0]; lp = np.log(e.population[iso].values); ld = np.log(e.mean_dust[iso].values)
    for outcome in ('all', 'health_all', 'nonliterature'):
        y = np.array([docs.get(outcome, {}).get(i, 0) for i in iso])
        for m, X, nm in (('population', [lp], ['log_population']), ('mean dust', [ld], ['log_mean_dust']), ('person dust', [lp + ld], ['log_person_dust']),
                         ('population + mean dust', [lp, ld], ['log_population', 'log_mean_dust']),
                         ('person dust + capacity', [lp + ld, z], ['log_person_dust', 'capacity_index_per_SD']),
                         ('population + mean dust + capacity', [lp, ld, z], ['log_population', 'log_mean_dust', 'capacity_index_per_SD'])):
            rows, r2 = g.model(y, X, nm)[:2]
            out += [dict(set=sname, n=len(iso), outcome=outcome, model=m, pseudo_R2=round(r2, 3), **{k: q[k] for k in ('term', 'IRR', 'IRR_low', 'IRR_high')}) for q in rows[1:]]
o = pd.DataFrame(out); o.to_csv(R + '/manuscript/analysis/exposure_gap_checks.csv', index=False)
print(o[o.outcome != 'nonliterature'].round(2).to_string())
z = e[[docs['all'].get(i, 0) == 0 for i in e.index]]
print('zero docs', len(z), 'of', len(e), '| of >=1 million people', int((z.population >= 1e6).sum()), 'of', int((e.population >= 1e6).sum()),
      '| share of person-dust %.1f%%' % (100 * z.person_dust.sum() / e.person_dust.sum()))
for x in (5, 10, 25):
    q = z[z[f'pop_above_{x}'] > 0]; print(x, 'zero-doc countries', len(q), 'people (million) %.1f' % (q[f'pop_above_{x}'].sum() / 1e6), 'of', int((e[f'pop_above_{x}'] > 0).sum()), 'and %.0f' % (e[f'pop_above_{x}'].sum() / 1e6), list(q[f'pop_above_{x}'].nlargest(8).index))
