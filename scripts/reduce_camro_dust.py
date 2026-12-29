"""
Download CAMRO-Dust (UMBC, MERRA-2 based PM2.5 and dust; daily, 0.5 x 0.625 deg) one monthly file at a
time, keep monthly means and a country-day dust series, and delete the ~200 MB source file.

Outputs (database/camro_dust/):
  camro_monthly_<year>.nc       monthly means of the variables in KEEP, ug/m3
  country_day_dust_<year>.csv   iso3, date, population-weighted daily aerodynamic dust PM2.5
29 February is absent from the source in leap years (seen in 2016); the February mean then covers 28 days.
Months already in camro_monthly_<year>.nc's parts folder are skipped, so a stopped run can resume.

  python3 -I scripts/reduce_camro_dust.py --years 2019 --pop <GPWv4 count 15 arc-min .nc> --tmp <folder>
Source: https://acros.umbc.edu/data-and-models/camro-dust-merra2-based-pm2-5-and-dust-data/
"""
import argparse, calendar, os, re, shutil, subprocess, sys, warnings
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
warnings.filterwarnings('ignore')
import numpy as np, pandas as pd, xarray as xr
from scipy import sparse

OUT = os.path.join(HERE, '..', 'database', 'camro_dust')
ROOT_FOLDER = '1LSKR2QJdJaTZdwxzs8XdG-zF_fe3kM3z'
LOOKUP = os.path.expanduser('~/Downloads/gpw-v4-population-density-rev11_totpop_15_min_nc/gpw_v4_national_identifier_grid_rev11_lookup.txt')
KEEP = ['Dust25_A', 'Dust25_G', 'PM25_A_Dry', 'PM25_A_RH35']


def gpw_weights(path, dlat, dlon, lookup=LOOKUP):
    """Sparse W[country, dust cell] = GPWv4 rev11 2020 population. Countries come from the file's own National
    Identifier Grid (raster 11), which covers 99.99% of the population including small islands.
    One population year is used throughout, so changes between years reflect dust only."""
    ds = xr.open_dataset(path)
    v = ds[list(ds.data_vars)[0]]
    pop = v.sel(raster=5).values.astype('float64'); pop = np.where(np.isfinite(pop) & (pop > 0), pop, 0)
    nid = np.nan_to_num(v.sel(raster=11).values).astype(int)
    lk = pd.read_csv(lookup, sep='\t', encoding='latin1', keep_default_na=False)
    code = dict(zip(lk.Value, lk.ISOCODE.replace({'KOS': 'XKX'})))
    ok = (pop > 0) & np.isin(nid, [k for k in code if 0 < k < 32767])
    isos = sorted({code[i] for i in np.unique(nid[ok])}); pos = {c: i for i, c in enumerate(isos)}
    near = lambda c, g: np.abs(np.asarray(g)[:, None] - c[None, :]).argmin(0)
    li = near(ds.latitude.values, dlat); lon = ds.longitude.values
    gap = np.abs(np.asarray(dlon)[:, None] - lon[None, :]); lj = np.minimum(gap, 360 - gap).argmin(0)
    cell = li[:, None] * len(dlon) + lj[None, :]
    row = np.vectorize(lambda k: pos[code[k]])(nid[ok])
    W = sparse.csr_matrix((pop[ok], (row, cell[ok])), shape=(len(isos), len(dlat) * len(dlon)))
    return W, isos, pop[ok].sum() / pop.sum()


def listing(folder):
    t = subprocess.run(['curl', '-sL', '-m', '60', '-A', 'Mozilla/5.0',
                        f'https://drive.google.com/embeddedfolderview?id={folder}#list'],
                       capture_output=True, check=True).stdout.decode('utf-8', 'replace')
    pairs = re.findall(r'href="https://drive\.google\.com/(?:file/d|drive/folders)/([\w-]+)[^"]*".{0,1500}?flip-entry-title">([^<]+)<', t, re.S)
    return {name: i for i, name in pairs}


def fetch(fid, dest):
    subprocess.run(['curl', '-sfL', '--retry', '3', '-m', '900', '-o', dest,
                    f'https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t'], check=True)
    with open(dest, 'rb') as f:
        if f.read(4) != b'\x89HDF':
            raise RuntimeError(f'{dest} is not NetCDF4 (Google Drive quota or warning page?)')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--years', type=int, nargs='+', required=True)
    ap.add_argument('--pop', required=True); ap.add_argument('--tmp', required=True)
    ap.add_argument('--local', help='folder of files already downloaded by hand; read in place, never deleted')
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True); os.makedirs(a.tmp, exist_ok=True)
    folders = {} if a.local else listing(ROOT_FOLDER)
    for y in a.years:
        parts = os.path.join(OUT, f'_parts_{y}')
        done = [os.path.join(OUT, f) for f in (f'camro_monthly_{y}.nc', f'country_day_dust_{y}.csv')]
        if all(map(os.path.exists, done)) and not os.path.isdir(parts):
            print(f'{y}: already complete, skipped', flush=True); continue
        os.makedirs(parts, exist_ok=True)
        files = {f: f for f in os.listdir(a.local)} if a.local else listing(folders[f'Y{y}'])
        W = None
        for m in range(1, 13):
            name = f'MERRA2_PM25_DU25_{y}{m:02d}.nc4'
            pn, pc = os.path.join(parts, f'{m:02d}.nc'), os.path.join(parts, f'{m:02d}.csv')
            if os.path.exists(pn) and os.path.exists(pc):
                continue
            if name not in files:
                print(f'{name}: not in the source folder'); continue
            if shutil.disk_usage(a.tmp).free < 1e9:
                raise SystemExit('less than 1 GB free; stopping')
            src = os.path.join(a.local or a.tmp, name)
            if not a.local:
                fetch(files[name], src)
            with xr.open_dataset(src) as ds:
                blank = float(ds.Dust25_A.min()) > 1e30 and float(ds.Lat.min()) > 1e30
            if blank:                                      # e.g. 1998-10: file exists but nothing was written to it
                if not a.local: os.remove(src)
                print(f'{name}: blank in the source, year left incomplete', flush=True); continue
            with xr.open_dataset(src) as ds:
                lat, lon, nd = ds.Lat.values, ds.Lon.values, ds.sizes['day']
                full = calendar.monthrange(y, m)[1]
                if m == 2 and full == 29 and nd == 28:      # source files omit 29 February
                    print(f'{name}: 28 days, 29 February missing in the source', flush=True)
                else:
                    assert nd == full, (name, nd)
                mon = {}
                for v in KEEP:
                    x = ds[v].values.astype('float64')
                    assert np.isfinite(x).all() and x.min() >= 0 and x.max() < 1e5, (name, v)
                    mon[v] = (('lat', 'lon'), x.mean(0).astype('float32'), {'units': 'ug/m3'})
                    if v == 'Dust25_A':
                        dust = x.reshape(nd, -1)
            if W is None:
                W, isos, share = gpw_weights(a.pop, lat, lon); pc_tot = np.asarray(W.sum(1)).ravel()
                print(f'{y}: GPWv4 2020; {share:.2%} of population assigned to {len(isos)} countries', flush=True)
            cd = (W @ dust.T).T / pc_tot
            d = pd.DataFrame(cd, columns=isos, index=pd.date_range(f'{y}-{m:02d}-01', periods=nd))
            d.index.name = 'date'
            tidy = d.reset_index().melt('date', var_name='iso3', value_name='dust25_a')
            tidy.to_csv(pc, index=False, float_format='%.4f')
            xr.Dataset(mon, coords={'lat': lat, 'lon': lon}).expand_dims(time=[pd.Timestamp(y, m, 1)]).to_netcdf(
                pn, encoding={v: {'zlib': True, 'complevel': 5} for v in KEEP})
            if not a.local:
                os.remove(src)
            print(f'{name}: done', flush=True)
        ps = [os.path.join(parts, f'{m:02d}') for m in range(1, 13)]
        if all(os.path.exists(p + '.nc') for p in ps):
            ds = xr.concat([xr.load_dataset(p + '.nc') for p in ps], 'time')
            ds.attrs = {'source': 'CAMRO-Dust (UMBC ACROS), from MERRA-2', 'note': 'monthly means of daily values'}
            ds.to_netcdf(os.path.join(OUT, f'camro_monthly_{y}.nc'), encoding={v: {'zlib': True, 'complevel': 5} for v in KEEP})
            pd.concat([pd.read_csv(p + '.csv') for p in ps]).sort_values(['iso3', 'date']).to_csv(
                os.path.join(OUT, f'country_day_dust_{y}.csv'), index=False)
            shutil.rmtree(parts)
            print(f'{y}: complete')
        else:
            print(f'{y}: incomplete year, parts kept in {parts}')


if __name__ == '__main__':
    main()
