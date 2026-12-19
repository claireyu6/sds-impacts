"""
Country dust exposure from a gridded surface-dust file (task 12, outline 2.7). Drop-in for the
WMO data: any NetCDF with dims (time, lat, lon) -- daily or annual -- plus a gridded population
file (GPW v4 or WorldPop GeoTIFF, or a NetCDF).

Method: every population pixel is assigned a country (Natural Earth admin-0 polygons, ISO3) and
the dust cell it falls in; summing population over (country, dust cell) gives a weight matrix W.
Then, per country:
  pop_weighted_mean    sum(W * annual-mean dust) / sum(W), per year and over all years
  pop_above_<t>        population living where annual-mean dust > t, for t in --thresholds
  event_days           days per year on which the country's population-weighted daily dust > --event-threshold
  event_person_days    sum over days of the population in cells above --event-threshold
Writes the country-day series too (--daily-out), which event_matching.py reads.

  python3 scripts/compute_country_exposure.py --dust wmo_dust.nc --var dust_pm10 --pop gpw_2020_15min.tif
        [--thresholds 5 10 25] [--event-threshold 50] [--out database/country_exposure.csv]
        [--daily-out database/country_day_dust.csv]
  python3 scripts/compute_country_exposure.py --self-test      # synthetic NetCDF + population grid

Units are those of the input (WMO/MERRA-2 surface dust in ug/m3 expected).
Country polygons: scripts/_cache/world.geojson (Natural Earth 1:110m); small islands and
micro-states without a polygon get no exposure (listed in the log).
"""
import argparse, csv, json, os, tempfile
import numpy as np
import xarray as xr

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
WORLD = os.path.join(HERE, '_cache', 'world.geojson')
ALIAS = {'CYN': 'CYP', 'SDS': 'SSD', 'KOS': 'XKX', 'SOL': 'SOM'}  # NE units folded into ISO3 countries


def countries():
    import geopandas as gpd
    w = gpd.read_file(WORLD)
    iso = w['ISO_A3_EH'].where(w['ISO_A3_EH'] != '-99', w['ADM0_A3']).replace(ALIAS)
    w = w.assign(iso3=iso).dissolve('iso3', as_index=False)
    return w[['iso3', 'geometry']].reset_index(drop=True)


def load_pop(path):
    """returns (pop 2-D array, lat centers, lon centers), lat descending or ascending as stored"""
    if path.endswith(('.tif', '.tiff')):
        import rasterio
        with rasterio.open(path) as src:
            a = src.read(1).astype('float64')
            a[(a == src.nodata) | ~np.isfinite(a) | (a < 0)] = 0
            t = src.transform
            lon = t.c + t.a * (np.arange(src.width) + 0.5)
            lat = t.f + t.e * (np.arange(src.height) + 0.5)
        return a, lat, lon
    ds = xr.open_dataset(path)
    var = [v for v in ds.data_vars][0]
    a = np.nan_to_num(ds[var].squeeze().values.astype('float64'))
    a[a < 0] = 0
    return a, ds[[c for c in ds.coords if c.lower().startswith('lat')][0]].values, ds[[c for c in ds.coords if c.lower().startswith('lon')][0]].values


def edges(c):
    c = np.asarray(c, dtype='float64')
    mid = (c[1:] + c[:-1]) / 2
    return np.concatenate([[c[0] - (mid[0] - c[0])], mid, [c[-1] + (c[-1] - mid[-1])]])


def weights(pop, plat, plon, dlat, dlon, world, chunk=400):
    """W[country, dust_cell] = population; dust cells indexed lat-major on (dlat, dlon)."""
    import regionmask
    regs = regionmask.from_geopandas(world, names='iso3', abbrevs='iso3')
    elat, elon = edges(dlat), edges(dlon)
    lat_order = np.argsort(elat)
    n_cells = len(dlat) * len(dlon)
    W = np.zeros((len(world), n_cells))
    lon_idx = np.clip(np.searchsorted(np.sort(elon), plon) - 1, 0, len(dlon) - 1)
    if elon[0] > elon[-1]:
        lon_idx = len(dlon) - 1 - lon_idx
    for r0 in range(0, len(plat), chunk):
        lat_c = plat[r0:r0 + chunk]
        p = pop[r0:r0 + chunk]
        if not p.any():
            continue
        m = regs.mask(plon, lat_c).values  # country index per pixel, NaN over sea
        li = np.clip(np.searchsorted(elat[lat_order], lat_c) - 1, 0, len(dlat) - 1)
        if elat[0] > elat[-1]:
            li = len(dlat) - 1 - li
        cell = li[:, None] * len(dlon) + lon_idx[None, :]
        ok = np.isfinite(m) & (p > 0)
        np.add.at(W, (m[ok].astype(int), cell[ok]), p[ok])
    return W


def run(dust_path, var, pop_path, thresholds, event_thr, out, daily_out=None):
    ds = xr.open_dataset(dust_path)
    latn = [c for c in ds[var].dims if c.lower().startswith('lat')][0]
    lonn = [c for c in ds[var].dims if c.lower().startswith('lon')][0]
    da = ds[var].transpose('time', latn, lonn)
    dlat, dlon = ds[latn].values, ds[lonn].values
    if dlon.max() > 180:  # 0..360 grids -> -180..180
        da = da.assign_coords({lonn: ((da[lonn] + 180) % 360) - 180}).sortby(lonn)
        dlon = da[lonn].values
    world = countries()
    pop, plat, plon = load_pop(pop_path)
    W = weights(pop, plat, plon, dlat, dlon, world)
    popc = W.sum(1)
    times = da['time'].values
    years = np.array([str(t)[:4] for t in times]).astype(int)
    daily = len(np.unique(years)) < len(times)
    rows, day_rows = [], []
    for y in np.unique(years):
        sel = da.values[years == y].reshape((years == y).sum(), -1)      # (days, cells)
        sel = np.nan_to_num(sel)
        annual = sel.mean(0)
        pw = (W @ annual) / np.where(popc > 0, popc, np.nan)
        above = {t: W @ (annual > t) for t in thresholds}
        if daily:
            cdaily = (sel @ W.T) / np.where(popc > 0, popc, np.nan)       # (days, countries)
            ev_days = (cdaily > event_thr).sum(0)
            ev_pd = (sel > event_thr).astype(float) @ W.T                 # person-days per day
            ev_pd = ev_pd.sum(0)
            if daily_out:
                for di, t in enumerate(times[years == y]):
                    for ci, iso in enumerate(world['iso3']):
                        if popc[ci] > 0:
                            day_rows.append({'iso3': iso, 'date': str(t)[:10], 'dust': round(float(cdaily[di, ci]), 3),
                                             'event': int(cdaily[di, ci] > event_thr)})
        for ci, iso in enumerate(world['iso3']):
            if popc[ci] <= 0:
                continue
            r = {'iso3': iso, 'year': int(y), 'population': round(popc[ci]), 'pop_weighted_mean_dust': round(float(pw[ci]), 4)}
            r.update({f'pop_above_{t:g}': round(float(above[t][ci])) for t in thresholds})
            if daily:
                r.update({'event_days': int(ev_days[ci]), 'event_person_days': round(float(ev_pd[ci]))})
            rows.append(r)
    # all-years summary per country
    by = {}
    for r in rows:
        by.setdefault(r['iso3'], []).append(r)
    summary = []
    for iso, rs in by.items():
        s = {'iso3': iso, 'year': 'all', 'population': round(np.mean([r['population'] for r in rs])),
             'pop_weighted_mean_dust': round(float(np.mean([r['pop_weighted_mean_dust'] for r in rs])), 4)}
        for k in rs[0]:
            if k.startswith(('pop_above', 'event_')):
                s[k] = round(float(np.mean([r[k] for r in rs])), 1)
        summary.append(s)
    os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
    with open(out, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(summary + rows)
    if daily_out and day_rows:
        with open(daily_out, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=list(day_rows[0])); w.writeheader(); w.writerows(day_rows)
    no_cells = [iso for iso, p in zip(world['iso3'], popc) if p <= 0]
    return summary, rows, day_rows, no_cells


def self_test():
    """Synthetic: 2-degree daily dust for one year with a hot blob over the Sahara; uniform population."""
    import shutil
    tmp = tempfile.mkdtemp()
    lat = np.arange(-89, 90, 2.0); lon = np.arange(-179, 180, 2.0)
    time = np.array(np.arange('2021-01-01', '2022-01-01', dtype='datetime64[D]'))
    LON, LAT = np.meshgrid(lon, lat)
    blob = 200 * np.exp(-(((LAT - 20) / 8) ** 2 + ((LON - 10) / 15) ** 2))   # centred on Niger/Chad/Libya
    rng = np.random.default_rng(0)
    pulse = (rng.random(len(time)) < 0.1).astype(float)                        # 10% of days are dust events
    dust = 2 + blob[None] * (0.2 + pulse[:, None, None])
    xr.Dataset({'dust_pm10': (('time', 'lat', 'lon'), dust.astype('float32'))},
               coords={'time': time, 'lat': lat, 'lon': lon}).to_netcdf(os.path.join(tmp, 'dust.nc'))
    plat = np.arange(89.75, -90, -0.5); plon = np.arange(-179.75, 180, 0.5)
    xr.Dataset({'pop': (('lat', 'lon'), np.ones((len(plat), len(plon))))},
               coords={'lat': plat, 'lon': plon}).to_netcdf(os.path.join(tmp, 'pop.nc'))
    out = os.path.join(tmp, 'exposure.csv')
    summary, rows, days, no_cells = run(os.path.join(tmp, 'dust.nc'), 'dust_pm10', os.path.join(tmp, 'pop.nc'),
                                        [5, 10, 25], 50, out, os.path.join(tmp, 'days.csv'))
    s = {r['iso3']: r for r in summary}
    assert s['NER']['pop_weighted_mean_dust'] > 25 > s['FRA']['pop_weighted_mean_dust'], (s['NER'], s['FRA'])
    assert s['NER']['pop_above_25'] > 0 and s['FRA']['pop_above_25'] == 0
    assert 20 < s['NER']['event_days'] < 60 and s['FRA']['event_days'] == 0, (s['NER'], s['FRA'])
    assert abs(s['FRA']['pop_weighted_mean_dust'] - 2) < 0.5
    print(f"self-test passed: Niger mean {s['NER']['pop_weighted_mean_dust']:.1f}, {s['NER']['event_days']:.0f} event days/yr; "
          f"France mean {s['FRA']['pop_weighted_mean_dust']:.1f}, 0 event days; {len(s)} countries; "
          f"{len(days)} country-days written; no cells for {len(no_cells)} polygons")
    shutil.rmtree(tmp)  # ~25 MB of synthetic input


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--dust'); ap.add_argument('--var', default='dust'); ap.add_argument('--pop')
    ap.add_argument('--thresholds', type=float, nargs='+', default=[5, 10, 25])
    ap.add_argument('--event-threshold', type=float, default=50)
    ap.add_argument('--out', default=os.path.join(ROOT, 'database', 'country_exposure.csv'))
    ap.add_argument('--daily-out')
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        self_test()
    else:
        if not (a.dust and a.pop):
            ap.error('--dust and --pop are required (or --self-test)')
        summary, rows, days, no_cells = run(a.dust, a.var, a.pop, a.thresholds, a.event_threshold, a.out, a.daily_out)
        print(f'{len(summary)} countries -> {a.out}' + (f'; {len(days)} country-days -> {a.daily_out}' if days else ''))
        if no_cells:
            print(f'no population/dust overlap for: {", ".join(no_cells)}')
