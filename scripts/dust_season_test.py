"""
Do dated non-literature records fall in each country's dusty months? 2026-12-28.
Records: database/event_dates_nonliterature.csv. Dust: manuscript/analysis/camro_exposure/country_dust_monthly.csv
(population-weighted MERRA-2 dust PM2.5, 2004-2023 without 2014, mean by calendar month).
Unit = country x year x month with at least one document, so an event covered many times counts once.
Statistic = share of units in the country's four dustiest months.
  null A: every calendar month equally likely (expected 1/3)
  null B: months reshuffled among units, which keeps the pooled month pattern (search windows, collection cut-off)
Dates are publication or upload dates, not storm dates. Output: manuscript/analysis/dust_season_test.csv
"""
import csv, os
import numpy as np, pandas as pd
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def load():
    iso = {r['country']: r['iso3'] for r in csv.DictReader(open(os.path.join(R, 'database/country_iso3_lookup_v2.csv'), encoding='utf-8-sig'))}
    r = pd.read_csv(os.path.join(R, 'database/event_dates_nonliterature.csv'), keep_default_na=False)
    r.loc[r.url.str.contains('eiQHQRwqcnw'), 'country'] = 'New Zealand'   # corrected in database v2, not yet in the dates file
    r['iso3'] = r.country.map(iso).fillna('')
    u = r[(r.date != '') & (r.iso3 != '')].copy()
    u['ym'] = u.date.str[:7]; u['month'] = u.date.str[5:7].astype(int)
    u['doc'] = u.url.where(u.url != '', u.title)
    docs = u.drop_duplicates(['iso3', 'doc'])
    c = pd.read_csv(os.path.join(R, 'manuscript/analysis/camro_exposure/country_dust_monthly.csv'), keep_default_na=False)
    clim = c.groupby(['iso3', 'month']).dust25_a.mean().unstack()
    return r, docs, clim


if __name__ == '__main__':
    r, docs, clim = load()
    print('entries', len(r), '| dated', (r.date != '').sum(), '| dated without ISO3', r[(r.date != '') & (r.iso3 == '')].country.value_counts().to_dict(),
          '| dated with ISO3', len(r[(r.date != '') & (r.iso3 != '')]), '| unique country-documents', len(docs))
    top = clim.rank(axis=1, ascending=False) <= 4
    rng = np.random.default_rng(42); out = []
    unit = docs.drop_duplicates(['iso3', 'ym']); unit = unit[unit.iso3.isin(clim.index)]
    mean = clim.mean(axis=1)
    sets = {'all countries': unit, 'without the United States': unit[unit.iso3 != 'USA'], 'United States only': unit[unit.iso3 == 'USA'],
            'mean dust >= 5 ug/m3': unit[unit.iso3.map(mean) >= 5], 'before 2026': unit[unit.ym < '2026'],
            'before 2026, without the United States': unit[(unit.ym < '2026') & (unit.iso3 != 'USA')],
            'news and social media only, without the United States': unit[(unit.source != 'ReliefWeb') & (unit.iso3 != 'USA')]}
    for name, u in sets.items():
        T = top.loc[u.iso3].values; m = u.month.values - 1; k = np.arange(len(m)); obs = T[k, m].mean()
        A = np.array([T[k, rng.integers(0, 12, len(m))].mean() for _ in range(10000)])
        B = np.array([T[k, rng.permutation(m)].mean() for _ in range(10000)])
        out.append({'set': name, 'country_months': len(u), 'countries': u.iso3.nunique(), 'share_in_4_dustiest_months': round(obs, 3),
                    'expected_uniform': round(A.mean(), 3), 'p_uniform': (1 + (A >= obs).sum()) / 10001,
                    'expected_reshuffled': round(B.mean(), 3), 'p_reshuffled': (1 + (B >= obs).sum()) / 10001})
    o = pd.DataFrame(out).round(4); o.to_csv(os.path.join(R, 'manuscript/analysis/dust_season_test.csv'), index=False)
    print(o.to_string())
    print(docs.iso3.value_counts().head(20).to_dict()); print(docs.date_type.value_counts().to_dict())
    print('US top months', list(clim.loc['USA'].nlargest(4).index))
