"""
Event matching with daily MERRA-2 (CAMRO) dust, Section 2.10. 2026-12-28.
Event day = population-weighted national dust PM2.5 above the country's own 95th percentile of days (fixed before the results
were seen; 90th and 99th as checks), 2004-2023 incl. Jan-Nov 2014. Matched = event day 0-3 days before the record date.
Units:  entries (as planned) | events = entries of one country chained when 3 days or less apart, dated by the first.
Nulls:  year  = random day of the same country and year (as planned)
        month = random day of the same country, year and calendar month (removes season)
Expected shares are exact means over the null days; p = one-sided, 20,000 draws of independent units.
Outputs: manuscript/analysis/event_matching_camro.csv, event_profile_camro.csv
"""
import glob, os
import numpy as np, pandas as pd
from dust_season_test import load, R

rng = np.random.default_rng(42)


def daily():
    f = sorted(glob.glob(R + '/database/camro_dust/country_day_dust_20*.csv'))
    f += sorted(glob.glob(R + '/database/camro_dust/_parts_2014/*.csv'))
    D = pd.concat([pd.read_csv(x, keep_default_na=False) for x in f]); D['date'] = pd.to_datetime(D.date)
    D = D[(D.date >= '2004') & (D.date < '2024')]
    assert not D.duplicated(['iso3', 'date']).any()
    return D.pivot(index='date', columns='iso3', values='dust25_a').astype(float).reindex(pd.date_range('2004-01-01', '2023-12-31'))


def events(x):
    x = x.sort_values(['iso3', 'd'])
    return x[(x.iso3 != x.iso3.shift()) | (x.d.diff().dt.days > 3)]


def flags(D, q, lag):                 # True on days with an event day 0..lag days earlier
    E = D.gt(D.quantile(q)); F = E.copy()
    for k in range(1, lag + 1):
        F |= E.shift(k, fill_value=False)
    return F.where(D.notna())


def test(x, F, null):
    obs = np.array([F.at[d, i] for d, i in zip(x.d, x.iso3)], float); p = []
    for d, i in zip(x.d, x.iso3):
        s = F[i].loc[str(d.year) if null == 'year' else f'{d.year}-{d.month:02d}'].dropna().astype(float)
        p.append(s.mean())
    p = np.array(p); sim = (rng.random((20000, len(p))) < p).sum(1)
    return dict(n=len(x), matched=int(obs.sum()), observed=round(obs.mean(), 4), expected=round(p.mean(), 4),
                ratio=round(obs.mean() / p.mean(), 2), p=round((1 + (sim >= obs.sum()).sum()) / 20001, 5))


def main():
    D = daily(); r, _, _ = load()
    r = r[(r.date != '') & r.iso3.isin(D.columns)].copy(); r['d'] = pd.to_datetime(r.date); total = len(r)
    r = r[(r.d >= '2004') & (r.d < '2024')]
    r = r[[pd.notna(D.at[d, i]) for d, i in zip(r.d, r.iso3)]]
    print('dated with ISO3', total, '| inside the dust series', len(r), '| countries', r.iso3.nunique())
    F = {k: flags(D, *k) for k in [(.95, 3), (.90, 3), (.99, 3), (.95, 0), (.95, 1), (.95, 7)]}
    ev = events(r); m = D.mean(); ns = r[r.source != 'ReliefWeb']
    sets = {'all': ev, 'news': events(r[r.source == 'GDELT']), 'social media': events(r[r.source.isin(['YouTube', 'TikTok'])]),
            'ReliefWeb reports': events(r[r.source == 'ReliefWeb']), 'without United States': ev[ev.iso3 != 'USA'],
            'United States only': ev[ev.iso3 == 'USA'], 'mean dust >= 5 ug/m3': ev[ev.iso3.map(m) >= 5],
            'news and social, without US': events(ns[ns.iso3 != 'USA'])}
    jobs = [('entries', 'all', r, k) for k in F] + [('events', 'all', ev, k) for k in F]
    jobs += [('events', s, x, (.95, 3)) for s, x in sets.items() if s != 'all']
    out = pd.DataFrame([dict(unit=u, set=s, percentile=round(k[0] * 100), window_days=k[1], null=null, **test(x, F[k], null))
                        for u, s, x, k in jobs for null in ('year', 'month')])
    out.to_csv(R + '/manuscript/analysis/event_matching_camro.csv', index=False); print(out.to_string())
    PC = D.rank(pct=True) * 100; prof = []   # dust rank and share above the 95th percentile around each event's first record
    X = D.gt(D.quantile(.95)).where(D.notna())
    for s in ('all', 'without United States', 'news and social, without US'):
        x = sets[s]
        for k in range(-14, 15):
            v = np.array([PC[i].get(d + pd.Timedelta(days=k), np.nan) for d, i in zip(x.d, x.iso3)]); v = v[~np.isnan(v)]
            e = np.array([X[i].get(d + pd.Timedelta(days=k), np.nan) for d, i in zip(x.d, x.iso3)], float); e = e[~np.isnan(e)]
            prof.append(dict(set=s, day=k, n=len(v), mean_pct=round(v.mean(), 2), se=round(v.std(ddof=1) / len(v) ** .5, 2), share_event_day=round(e.mean(), 4)))
    prof = pd.DataFrame(prof); prof.to_csv(R + '/manuscript/analysis/event_profile_camro.csv', index=False)
    print(prof.pivot(index='day', columns='set', values='share_event_day').to_string())


if __name__ == '__main__':
    main()
