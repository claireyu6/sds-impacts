"""
Dust-attributable deaths by country, 2019 deaths x long-term mean dust PM2.5 (to replace the Yang et al. denominator).

  deaths = sum over cause, age of  Y(country, cause, age) * population-weighted mean over grid cells of AF(cell)
  AF_total = 1 - RR(TMREL)/RR(C), zero below the TMREL;  C = non-dust + w * dust
  proportional (main)  AF_dust = AF_total(C) * w*dust / C
  subtraction          AF_dust = AF_total(C) - AF_total(non-dust)
Exposure: CAMRO-Dust (MERRA-2) aerodynamic; total PM2.5 at RH 35%; GPWv4 2020 weights.
Deaths:   IHME GBD 2023 Results tool, 2019 (database/gbd/deaths_2019).
Curves:   main = GBD 2019 (database/gbd/risk_curves_gbd2019): IHD and stroke by age 25+; COPD, lung cancer, type 2
          diabetes 25+; LRI all ages.
          sensitivity case = GBD 2023 (IHME 2026, database/gbd/risk_curves_gbd2023, *_MEAN_*): the same causes plus dementia, one curve
          per cause for all adult ages. The IHD, stroke, LRI and dementia files hold LOG relative risks, the others relative risks.
Orellano: Orellano et al. (2024) RR 1.095 per 10 ug/m3 on deaths from all causes minus injuries, 25+ (log-linear).
GEMM:     Burnett et al. (2018) SI Table S2 (scripts/gemm_parameters.csv), five causes, 25+, threshold 2.4 ug/m3; the fit without the
          Chinese cohort has no LRI model, so LRI keeps the main fit there.
Ranges are the curves' 95% limits applied to all causes together; exposure and death-count uncertainty are left out.
  python3 -I scripts/dust_burden_gbd.py --pop <GPWv4 count .nc> --yang <countrymortality.xlsx>
"""
import argparse, glob, os, sys, warnings
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
warnings.filterwarnings('ignore')
import numpy as np, pandas as pd, xarray as xr
from reduce_camro_dust import gpw_weights
from gap_statistics import name_to_iso3, load_yang

R = os.path.join(HERE, '..')
EXTRA = {'Bermuda': 'BMU', 'Cook Islands': 'COK', 'Saint Vincent and the Grenadines': 'VCT', 'Malta': 'MLT', 'Monaco': 'MCO',
         'Nauru': 'NRU', 'Seychelles': 'SYC', 'Northern Mariana Islands': 'MNP', 'Antigua and Barbuda': 'ATG', 'Singapore': 'SGP',
         'Barbados': 'BRB', 'Tuvalu': 'TUV', 'Comoros': 'COM', 'Andorra': 'AND', 'Grenada': 'GRD', 'San Marino': 'SMR',
         'American Samoa': 'ASM'}
AGES = list(range(25, 100, 5))
BAND = {q: f'{q}-{q + 4} years' if q < 95 else '95+ years' for q in AGES}
CAUSES = {'IHD': ('Ischemic heart disease', 'CVD_IHD'), 'Stroke': ('Stroke', 'CVD_STROKE'),
          'COPD': ('Chronic obstructive pulmonary disease', 'RESP_COPD'),
          'Lung cancer': ('Tracheal, bronchus, and lung cancer', 'NEO_LUNG'),
          'Type 2 diabetes': ('Diabetes mellitus type 2', 'T2_DM'), 'LRI': ('Lower respiratory infections', 'LRI')}
DEMENTIA = 'Alzheimer\'s disease and other dementias'
FILE23 = {'IHD': 'ISCHEMIC_HEART_DISEASE', 'Stroke': 'STROKE', 'COPD': 'COPD', 'Lung cancer': 'LUNG_CANCER', 'Type 2 diabetes': 'DIABETES',
          'LRI': 'LOWER_RESPIRATORY_INFECTIONS', 'Dementia': 'DEMENTIA'}
LOG23 = {'IHD', 'Stroke', 'LRI', 'Dementia'}


def curve23(k, col):
    f, = glob.glob(os.path.join(R, f'database/gbd/risk_curves_gbd2023/*_PM_RR_{FILE23[k]}_MEAN_*.CSV'))
    d = pd.read_csv(f); x = d['risk' if 'risk' in d else 'exposure'].values; v = d[col].values
    assert v[0] == (0 if k in LOG23 else 1), (k, v[0])     # log RR starts at 0, RR at 1
    return x, v if k in LOG23 else np.log(v)


def curve(key, col):
    f, = glob.glob(os.path.join(R, f'database/gbd/risk_curves_gbd2019/IHME_GBD_2019_PM_RISK_SUMM_{key}_Y*.CSV'))
    d = pd.read_csv(f)
    return d.exposure_spline.values, np.log(d[col].values)


def af_curve(cv, tm):
    x, lr = cv
    return lambda c: np.where(c > tm, 1 - np.exp(np.interp(tm, x, lr) - np.interp(c, x, lr)), 0.0)


def dust_af(f, nd, d, w, method):
    c = nd + w * d
    return f(c) * w * d / c if method == 'proportional' else f(c) - f(nd)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pop', required=True); ap.add_argument('--yang', required=True)
    ap.add_argument('--out', default=os.path.join(R, 'manuscript/analysis/dust_burden'))
    a = ap.parse_args()
    years, D, T = [], [], []
    for f in sorted(glob.glob(os.path.join(R, 'database/camro_dust/camro_monthly_20*.nc'))):
        y = int(f[-7:-3])
        if not 2004 <= y <= 2023:
            continue
        ds = xr.load_dataset(f); wt = ds.time.dt.days_in_month
        D.append(ds.Dust25_A.weighted(wt).mean('time').values.astype(float).ravel())
        T.append(ds.PM25_A_RH35.weighted(wt).mean('time').values.astype(float).ravel())
        years.append(y)
    W, isos, _ = gpw_weights(a.pop, ds.lat.values, ds.lon.values)
    cells = np.unique(W.indices); W = W[:, cells]; P = np.asarray(W.sum(1)).ravel()
    i19 = years.index(2019)
    m = (np.mean(D, 0)[cells], np.mean(T, 0)[cells]); y19 = (D[i19][cells], T[i19][cells])

    g = pd.concat(map(pd.read_csv, sorted(glob.glob(os.path.join(R, 'database/gbd/deaths_2019/*.csv')))))
    g = g.drop_duplicates(['location_name', 'cause_name', 'age_name']); assert set(g.year) == {2019}
    g['iso3'] = g.location_name.map({**name_to_iso3(), **EXTRA})
    assert g.iso3.notna().all() and g.groupby('iso3').location_name.nunique().max() == 1
    Y = g.pivot_table(index='iso3', columns=['cause_name', 'age_name'], values='val', aggfunc='sum').fillna(0)
    C = [i for i in Y.index if i in isos]
    lost = [i for i in Y.index if i not in isos]     # micro-states with no 15 arc-min population cell
    print('no exposure, left out:', lost, round(Y.loc[lost]['All causes', 'All ages'].sum()), 'deaths from all causes')
    assert len(lost) <= 5, lost
    Y = Y.loc[C]
    ix = [isos.index(i) for i in C]

    def cm(x):                                     # population-weighted country mean of a cell field
        return (W @ x / P)[ix]

    def gbd(expo, w=1.0, method='proportional', tm=4.15, col='mean', by=False):
        dust, tot = expo; nd = np.maximum(tot - dust, 0); out = {}
        for k, (name, key) in CAUSES.items():
            if k in ('IHD', 'Stroke'):
                out[k] = sum(Y[name, BAND[q]].values * cm(dust_af(af_curve(curve(f'{key}_{q}', col), tm), nd, dust, w, method))
                             for q in AGES)
            else:
                f = af_curve(curve(key, col), tm)
                out[k] = Y[name, 'All ages' if k == 'LRI' else '25+ years'].values * cm(dust_af(f, nd, dust, w, method))
        out = pd.DataFrame(out, index=C)
        return out if by else out.sum(axis=1)

    def gbd23(expo, col='mean', tm=4.15):          # by cause
        dust, tot = expo; nd = np.maximum(tot - dust, 0); out = {}
        for k in FILE23:
            y = Y[DEMENTIA if k == 'Dementia' else CAUSES[k][0], 'All ages' if k == 'LRI' else '25+ years'].values
            out[k] = y * cm(dust_af(af_curve(curve23(k, col), tm), nd, dust, 1.0, 'proportional'))
        return pd.DataFrame(out, index=C)

    def orellano(expo, tm, rr=1.095, cap=np.inf, causes=None):
        dust, tot = expo; b = np.log(rr) / 10
        y = (Y['All causes', '25+ years'] - Y['Injuries', '25+ years'] if causes is None else sum(Y[k, '25+ years'] for k in causes)).values
        f = lambda c: 1 - np.exp(-b * np.maximum(np.minimum(c, cap) - tm, 0))   # risk held constant above cap
        return pd.Series(y * cm(dust_af(f, np.maximum(tot - dust, 0), dust, 1.0, 'proportional')), C)

    gp = pd.read_csv(os.path.join(R, 'scripts/gemm_parameters.csv'))

    def gemm(expo, z=0, cn=True):
        dust, tot = expo; nd = np.maximum(tot - dust, 0); o = np.zeros(len(C))
        for r in gp[gp.cause != 'NCD+LRI'].to_dict('records'):
            x = '' if cn or np.isnan(r['theta_noCN']) else '_noCN'; th = r['theta' + x] + z * r['se' + x]
            f = lambda c: (lambda k: 1 - np.exp(-th * np.log1p(k / r['alpha' + x]) / (1 + np.exp(-(k - r['mu' + x]) / r['nu' + x]))))(np.maximum(c - 2.4, 0))
            o += Y[CAUSES[r['cause']][0], r['age'] + ' years'].values * cm(dust_af(f, nd, dust, 1.0, 'proportional'))
        return pd.Series(o, C)

    B = gbd(m, by=True)
    S = {'main': B.sum(axis=1), 'curve lower 95%': gbd(m, col='lower'), 'curve upper 95%': gbd(m, col='upper'),
         'subtraction': gbd(m, method='subtraction')}
    for w in (.75, .5, .25):
        S[f'toxicity -{1 - w:.0%}'] = gbd(m, w=w)
        S[f'toxicity -{1 - w:.0%}, subtraction'] = gbd(m, w=w, method='subtraction')
    S['TMREL 2.4'] = gbd(m, tm=2.4); S['TMREL 5.9'] = gbd(m, tm=5.9)
    S['2019 dust only'] = gbd(y19); S['2019 dust, subtraction'] = gbd(y19, method='subtraction')
    S['Orellano, TMREL 4.15'] = orellano(m, 4.15); S['Orellano, no threshold'] = orellano(m, 0.0)
    b23 = gbd23(m); print('GBD 2023 curves by cause', b23.sum().round(-2).to_dict())
    n23 = {'GBD 2023 curves': b23.sum(axis=1), 'GBD 2023 curves, lower 95%': gbd23(m, 'lower').sum(axis=1),
           'GBD 2023 curves, upper 95%': gbd23(m, 'upper').sum(axis=1), 'GBD 2023 curves, without dementia': b23.drop(columns='Dementia').sum(axis=1)}
    # HRAPIE-2 (WHO Europe 2025, section 1.3.3 and Table 2): use the RRs from 5 (AQG level) to 70 ug/m3
    S['Orellano, 5 to 70 range'] = orellano(m, 5.0, cap=70.0)
    # breakdown by cause, part of (not additional to) 'Orellano, TMREL 4.15'
    S['Orellano, circulatory only'] = orellano(m, 4.15, 1.127, causes=['Cardiovascular diseases'])
    S['Orellano, respiratory only'] = orellano(m, 4.15, 1.136, causes=['Chronic respiratory diseases', 'Lower respiratory infections'])
    S['GEMM'] = gemm(m); S['GEMM, lower 95%'] = gemm(m, -1.96); S['GEMM, upper 95%'] = gemm(m, 1.96); S['GEMM, without Chinese cohort'] = gemm(m, cn=False)
    S.update(n23)
    lo, up = orellano(m, 5.0), S['Orellano, 5 to 70 range']; print('5 to 70 vs 5 and above:', round(lo.sum()), round(up.sum()), '| population share in cells above 70:', round(float(np.asarray(W.sum(0)).ravel()[m[1] > 70].sum() / P.sum()), 4))
    S = pd.DataFrame(S); yang, _ = load_yang(a.yang); S['Yang et al. 2022'] = pd.Series(yang)

    os.makedirs(a.out, exist_ok=True)
    S.rename_axis('iso3').to_csv(os.path.join(a.out, 'scenarios_by_country.csv'), float_format='%.2f')
    t = B.copy(); t.insert(0, 'year', 'all')
    lim = S[['curve lower 95%', 'curve upper 95%']]
    t['deaths_main'], t['deaths_low'], t['deaths_high'] = S['main'], lim.min(axis=1), lim.max(axis=1)
    t['dust_pm25'], t['total_pm25'], t['yang_2022'] = cm(m[0]), cm(m[1]), S['Yang et al. 2022']
    t = t.sort_values('deaths_main', ascending=False).rename_axis('iso3')
    t.to_csv(os.path.join(a.out, 'dust_deaths_by_country.csv'), float_format='%.6g')
    ref = S['main']; ok = ref >= 1; rk = S.rank(ascending=False)
    top = lambda k: set(S[k].nlargest(20).index)
    sm = pd.DataFrame({'global': S.sum().round(-2), 'ratio': (S.sum() / ref.sum()).round(3),
                       'rho': [round(S.loc[ok, k].corr(ref[ok], method='spearman'), 4) for k in S],
                       'top20_shared': [len(top(k) & top('main')) for k in S]}, index=S.columns)
    for c in ('UKR', 'RUS', 'NER'):
        sm[c] = S.loc[c].round(); sm[c + '_rank'] = rk.loc[c]
    sm.rename_axis('scenario').to_csv(os.path.join(a.out, 'scenario_summary.csv'))
    pd.set_option('display.width', 220); pd.set_option('display.max_columns', 30)
    print('dust years', years); print(sm.to_string()); print('by cause', B.sum().round(-2).to_dict())
    print(t.head(20)[['dust_pm25', 'total_pm25', 'deaths_main', 'deaths_low', 'deaths_high', 'yang_2022']].round(1).to_string())
    print('countries with >= 1 death:', int(ok.sum()), '| > 0:', int((ref > 0).sum()))


if __name__ == '__main__':
    main()
