"""Health documentation gap with Orellano et al. (2024) deaths instead of the GBD 2019 curves. 2026-12-29.
Reruns gap_statistics.analyse for the main estimate (check: must reproduce the published values) and Orellano,
GEMM and GBD 2023 cases, each on its own countries with >= 1 death and on the 181 countries of the main analysis.
  python3 -I scripts/orellano_gap_check.py      -> manuscript/analysis/orellano_gap_check.csv"""
import csv, os, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pandas as pd
import gap_statistics as G
A = os.path.join(HERE, '..', 'manuscript', 'analysis')
S = pd.read_csv(f'{A}/dust_burden/scenarios_by_country.csv', keep_default_na=False, na_values=['']).set_index('iso3')
COV = {r['iso3']: r for r in csv.DictReader(open(os.path.join(HERE, '..', 'database', 'country_covariates.csv'), encoding='utf-8-sig'))}
MAIN = list(S.index[S['main'] >= 1])
RUNS = {'gbd2019': ('main', False), 'orellano': ('Orellano, TMREL 4.15', False), 'orellano_same181': ('Orellano, TMREL 4.15', True),
        'orellano_5to70': ('Orellano, 5 to 70 range', False),
        'gemm_same181': ('GEMM', True), 'gemm_noCN_same181': ('GEMM, without Chinese cohort', True),
        'gbd2023_same181': ('GBD 2023 curves', True), 'gbd2023_no_dementia_same181': ('GBD 2023 curves, without dementia', True)}


def run(k):
    col, same = RUNS[k]; s = S.loc[MAIN, col] if same else S[col][S[col] >= 1]
    docs = G.documents(); res, mod, idx, logit = G.analyse({i: float(v) for i, v in s.items()}, docs, f'check_{k}', COV, outroot=tempfile.gettempdir(), note=f'{col}; same 181 countries: {same}')
    d = pd.Series({i: docs['health_all'].get(i, 0) for i in s.index}); o = {'run': k, 'deaths': s.sum(), 'countries': len(s), 'no_health_doc': int((d == 0).sum()),
         'pct_deaths_no_doc': 100 * s[d == 0].sum() / s.sum(), 'no_doc_ge1000': int((s[d == 0] >= 1000).sum())}
    g = next(r for r in res if r['outcome'] == 'health_all' and r['sources'] == 'all sources'); o['gini'] = f"{g['gini']:.3f} ({g['ci_low']:.3f}-{g['ci_high']:.3f})"
    f = lambda out, m, t: next(r for r in mod if (r['outcome'], r['model'], r['term']) == (out, m, t))
    ci = lambda r: f"{r['IRR']:.3f} ({r['IRR_low']:.3f}-{r['IRR_high']:.3f})"
    e, x = 'exposure only', 'exposure + capacity index'
    o['irr_deaths'] = ci(f('health_all', e, 'log_exposure')); o['r2_deaths'] = f('health_all', e, 'log_exposure')['pseudo_R2']
    o['irr_capacity'] = ci(f('health_all', x, 'capacity_index_per_SD')); o['r2_both'] = f('health_all', x, 'log_exposure')['pseudo_R2']; o['n_cov'] = f('health_all', x, 'log_exposure')['n']
    o['irr_capacity_nonlit_health'] = ci(f('health_nonliterature', x, 'capacity_index_per_SD')); o['irr_capacity_nonlit_all'] = ci(f('nonliterature', x, 'capacity_index_per_SD'))
    inc = pd.Series({i: COV.get(i, {}).get('wb_income_group') or 'none' for i in s.index})
    for n, l in (('hi', 'High income'), ('um', 'Upper middle income'), ('lm', 'Lower middle income'), ('lo', 'Low income')):
        o['per1000_' + n] = 1000 * d[inc == l].sum() / s[inc == l].sum()
    o['ratio_hi_lm'] = o['per1000_hi'] / o['per1000_lm']
    h = inc[inc == 'High income'].index.difference(['USA']); o['ratio_noUSA'] = 1000 * d[h].sum() / s[h].sum() / o['per1000_lm']
    o['top_no_doc'] = ' '.join(f'{i}:{v:.0f}' for i, v in s[d == 0].nlargest(10).items()); return o


if __name__ == '__main__':
    with ProcessPoolExecutor(4) as p: T = pd.DataFrame(list(p.map(run, RUNS))).set_index('run').T
    T.to_csv(f'{A}/orellano_gap_check.csv'); pd.set_option('display.width', 250); pd.set_option('display.max_colwidth', 150); print(T.to_string())
