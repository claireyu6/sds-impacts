"""Table S6 (file TableS15_burden_sensitivity.csv, old number): burden cases from dust_burden_gbd.py. 2026-12-28.
  python3 scripts/build_tableS6_burden_sensitivity.py [folder with scenarios_by_country.csv] [output csv]"""
import os, sys
import pandas as pd
M = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'manuscript')
src = sys.argv[1] if len(sys.argv) > 1 else f'{M}/analysis/dust_burden'
out = sys.argv[2] if len(sys.argv) > 2 else f'{M}/SI/TableS15_burden_sensitivity.csv'
S = pd.read_csv(f'{src}/scenarios_by_country.csv', index_col=0, keep_default_na=False, na_values=['']); sm = pd.read_csv(f'{src}/scenario_summary.csv', index_col=0)
u = pd.read_csv(f'{M}/analysis/gap/exposure_dustdeaths_gbd2019/under_documentation.csv', keep_default_na=False)
u = u[(u.outcome == 'health_all') & (u.documents.astype(float) == 0)]; un = S.index.intersection(u.iso3); print('undocumented countries:', len(un))
t = sm.rename(columns={'global': 'global_deaths', 'ratio': 'ratio_to_main', 'rho': 'spearman_with_main', 'top20_shared': 'top20_countries_shared'}).iloc[:, :4]
t['global_deaths'] = t.global_deaths.astype(int)
t['pct_deaths_in_countries_without_health_documents'] = (100 * S.loc[un].sum() / S.sum()).round(1)
for c in ('RUS', 'BGD', 'NER', 'GHA', 'UKR'): t[c] = S.loc[c].round().astype(int)
o = list(t.index); y = o.pop(o.index('Yang et al. 2022')); t = t.loc[o + [y]]
t.to_csv(out); print(t.to_string())
for k in S: print(k, '| top 5 undocumented:', list(S.loc[un, k].nlargest(5).index))
