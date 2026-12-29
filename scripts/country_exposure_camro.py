"""
Country dust exposure from MERRA-2 (CAMRO), 2004-2023 mean without 2014, for Sections 2.9 and 3.6. 2026-12-28.
  person_dust  = population x population-weighted mean dust PM2.5 (person ug/m3): main denominator, no cut-off
  pop_above_X  = population living where long-term mean dust PM2.5 exceeds X = 5, 10, 25 ug/m3 (checks)
Country totals: World Bank SP.POP.TOTL (database/country_covariates.csv); GPWv4 2020 gives only the distribution within
countries, and the total where the World Bank has none. Year-to-year change in exposure is not included.
  python3 scripts/country_exposure_camro.py <GPWv4 count .nc>
Output: manuscript/analysis/camro_exposure/country_exposure_camro.csv (plus *_noUSCN columns)
"""
import glob, os, sys, warnings
warnings.filterwarnings('ignore')
import numpy as np, pandas as pd, xarray as xr
from reduce_camro_dust import gpw_weights

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def main():
    D = []
    for f in sorted(glob.glob(R + '/database/camro_dust/camro_monthly_20*.nc')):
        if not 2004 <= int(f[-7:-3]) <= 2023:
            continue
        ds = xr.load_dataset(f)
        D.append(ds.Dust25_A.weighted(ds.time.dt.days_in_month).mean('time').values.astype(float).ravel())
    d = np.mean(D, 0); W, isos, _ = gpw_weights(sys.argv[1], ds.lat.values, ds.lon.values)
    P = np.asarray(W.sum(1)).ravel()
    t = pd.DataFrame({'iso3': isos, 'year': 'all', 'gpw_population': P, 'mean_dust': W @ d / P})
    for x in (5, 10, 25):
        t[f'share_above_{x}'] = W @ (d > x).astype(float) / P
    c = pd.read_csv(R + '/database/country_covariates.csv', keep_default_na=False).set_index('iso3').population.replace('', np.nan).astype(float)
    t['population'] = t.iso3.map(c); t['population_source'] = np.where(t.population.notna(), 'World Bank', 'GPWv4 2020')
    t['population'] = t.population.fillna(t.gpw_population)
    t['person_dust'] = t.population * t.mean_dust
    for x in (5, 10, 25):
        t[f'pop_above_{x}'] = t.population * t[f'share_above_{x}']
    for k in ('person_dust', 'pop_above_5', 'pop_above_10'):
        t[k + '_noUSCN'] = t[k].where(~t.iso3.isin(['USA', 'CHN']))
    t.sort_values('person_dust', ascending=False).to_csv(R + '/manuscript/analysis/camro_exposure/country_exposure_camro.csv', index=False, float_format='%.6g')
    print(len(D), 'years;', len(t), 'countries and territories')
    print('GPW total used for:', t[t.population_source != 'World Bank'].sort_values('population', ascending=False)[['iso3', 'population']].head(12).round().to_string(index=False))
    print('people above 5/10/25 (million):', [round(t[f'pop_above_{x}'].sum() / 1e6) for x in (5, 10, 25)], 'countries:', [int((t[f'pop_above_{x}'] > 0).sum()) for x in (5, 10, 25)])
    print(t.sort_values('person_dust', ascending=False).head(12)[['iso3', 'population', 'mean_dust', 'pop_above_10']].round(1).to_string(index=False))


if __name__ == '__main__':
    main()
