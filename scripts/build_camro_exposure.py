"""
Country dust exposure from the reduced CAMRO-Dust files (scripts/reduce_camro_dust.py), and quality checks.
Population weights: GPWv4 2020, fixed for all years, countries from its own identifier grid.
Outputs (--out, default manuscript/analysis/camro_exposure/):
  country_dust_annual.csv   iso3, year, ug/m3 means (aerodynamic/geometric dust, total PM2.5), population above 5/10/25
  country_dust_mean.csv     2004-2023 means without 2014 (December 2014 is blank in the source), year-to-year SD, and Yang et al. (2022) 2019 dust deaths
Population columns are weights only: GPW's 2020 projection is poor for some countries (e.g. Qatar), so use GBD or UN
population for deaths.
  python3 -I scripts/build_camro_exposure.py --pop <GPWv4 count .nc> --yang <countrymortality.xlsx>
"""
import argparse, glob, os, re, sys, warnings
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); warnings.filterwarnings('ignore')
import numpy as np, pandas as pd, xarray as xr
from reduce_camro_dust import gpw_weights
from gap_statistics import load_yang
R = os.path.join(HERE, '..')
ap = argparse.ArgumentParser(); ap.add_argument('--pop', required=True); ap.add_argument('--yang', required=True)
ap.add_argument('--data', default=os.path.join(R, 'database/camro_dust')); ap.add_argument('--out', default=os.path.join(R, 'manuscript/analysis/camro_exposure'))
ap.add_argument('--years', type=int, nargs='+', default=[y for y in range(2004, 2024) if y != 2014]); a = ap.parse_args()
rows, glob_ann, W = [], {}, None
for y in a.years:
    ds = xr.load_dataset(os.path.join(a.data, f'camro_monthly_{y}.nc'))
    assert list(ds.time.dt.month.values) == list(range(1, 13)) and set(ds.time.dt.year.values) == {y}, y
    if W is None:
        lat, lon = ds.lat.values, ds.lon.values
        W, isos, share = gpw_weights(a.pop, lat, lon); P = np.asarray(W.sum(1)).ravel()
    assert np.array_equal(ds.lat, lat) and np.array_equal(ds.lon, lon), y
    r = pd.DataFrame({'iso3': isos, 'year': y, 'gpw2020_weight': P.round()})
    for v in ds.data_vars:
        assert np.isfinite(ds[v].values).all() and float(ds[v].min()) >= 0, (y, v)
        ann = ds[v].weighted(ds.time.dt.days_in_month).mean('time').values.astype('float64').ravel()
        r[v] = W @ ann / P
        if v == 'Dust25_A':
            glob_ann[y] = (W @ ann).sum() / P.sum()
            for t in (5, 10, 25): r[f'pop_above_{t}'] = (W @ (ann > t).astype(float)).round()
    assert (ds.Dust25_A.values <= ds.PM25_A_Dry.values * 1.0001 + 1e-3).all(), f'{y}: dust exceeds total PM2.5'
    cd = pd.read_csv(os.path.join(a.data, f'country_day_dust_{y}.csv'), keep_default_na=False)
    nd = (365, 366) if y % 4 == 0 else (365,)
    g = cd.groupby('iso3').dust25_a.agg(['mean', 'size'])
    assert g['size'].isin(nd).all() and not cd.duplicated(['iso3', 'date']).any(), (y, 'day count')
    cd['m'] = cd.date.str[5:7].astype(int); dim = pd.Series(ds.time.dt.days_in_month.values, range(1, 13))
    mm = cd.pivot_table(index='iso3', columns='m', values='dust25_a').mul(dim, axis=1).sum(axis=1) / dim.sum()
    if set(g.index) == set(isos):
        assert abs(mm.reindex(isos).values - r.Dust25_A.values).max() < 0.01, (y, 'daily vs monthly')
    else: print(y, 'daily series uses different borders')
    rows.append(r)
A = pd.concat(rows); os.makedirs(a.out, exist_ok=True)
A.sort_values(['iso3', 'year']).to_csv(os.path.join(a.out, 'country_dust_annual.csv'), index=False, float_format='%.6g')
vs = list(ds.data_vars)
M = A[A.year >= 2004].groupby('iso3')[vs].mean().add_suffix('_2004_2023')
M['Dust25_A_sd_2004_2023'] = A[A.year >= 2004].groupby('iso3').Dust25_A.std()
M['Dust25_A_2019'] = A[A.year == 2019].set_index('iso3').Dust25_A
M['dust_share_2004_2023'] = M['Dust25_A_2004_2023'] / M['PM25_A_Dry_2004_2023']
M['gpw2020_weight'] = pd.Series(P, isos).round()
yang, _ = load_yang(a.yang); M['yang_dust_deaths_2019'] = pd.Series(yang)
M.sort_values('Dust25_A_2004_2023', ascending=False).to_csv(os.path.join(a.out, 'country_dust_mean.csv'), float_format='%.6g')
sp = lambda x, y: x.corr(y, method='spearman')
print(f'{len(a.years)} years, {len(isos)} countries, {share:.2%} of population; all checks passed')
print('global pop-weighted dust by year:', ' '.join(f'{y}:{v:.2f}' for y, v in glob_ann.items()))
z = M[M.yang_dust_deaths_2019 > 0]
print('Yang countries', len(z), 'missing', [k for k, v in yang.items() if v > 0 and k not in isos], '| Spearman deaths/million vs dust 2019',
      round(sp(z.yang_dust_deaths_2019 / z.gpw2020_weight, z.Dust25_A_2019), 3), '| deaths vs dust x pop', round(sp(z.yang_dust_deaths_2019, z.Dust25_A_2019 * z.gpw2020_weight), 3))
b = M[M.gpw2020_weight > 1e6].copy(); b['r'] = b.Dust25_A_2019 / b.Dust25_A_2004_2023
if len(a.years) > 5:
    print('Spearman 2019 vs 2004-2023:', round(sp(b.Dust25_A_2019, b.Dust25_A_2004_2023), 4), '| global ratio', round(glob_ann[2019] / np.mean([v for y, v in glob_ann.items() if 2004 <= y <= 2023]), 3))
    q = b[b.Dust25_A_2004_2023 > 2]; print('2019 / long-term mean, extremes (mean dust > 2):'); print(pd.concat([q.nsmallest(6, 'r'), q.nlargest(6, 'r')])[['Dust25_A_2019', 'Dust25_A_2004_2023', 'r']].round(2))
print(b.nlargest(12, 'Dust25_A_2004_2023')[['Dust25_A_2004_2023', 'Dust25_A_sd_2004_2023', 'dust_share_2004_2023']].round(2))
print(M.loc[['UKR', 'RUS', 'NER', 'BGD', 'TKM'], ['Dust25_A_2019', 'Dust25_A_2004_2023', 'yang_dust_deaths_2019']].round(2))
print('countries mean >5/10/25:', [int((M.Dust25_A_2004_2023 > t).sum()) for t in (5, 10, 25)])
