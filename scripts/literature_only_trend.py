"""
Does the rise in annual entries (Section 3.5) hold for literature alone? 2026-12-29.
Mean entries per year by period, all sources and literature only, with the Human Health share of each.
Input: database/sds_impacts_meta_deduped_v2.csv. Output: manuscript/analysis/literature_only_trend.csv
"""
import os
import pandas as pd
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
d = pd.read_csv(R + '/database/sds_impacts_meta_deduped_v2.csv', keep_default_na=False, dtype=str)
d['y'] = pd.to_numeric(d.year, errors='coerce'); d = d[d.y.between(1990, 2025)]; lit = d[d.source_type == 'Literature']
out = []
for a, b in ((1990, 1999), (2000, 2004), (2005, 2009), (2010, 2014), (2015, 2019), (2020, 2025)):
    o = {'period': f'{a}-{b}'}
    for n, x in (('all', d), ('literature', lit)):
        x = x[x.y.between(a, b)]; o[f'{n}_entries_per_year'] = round(len(x) / (b - a + 1), 2); o[f'{n}_pct_human_health'] = round(100 * (x.category == 'Human Health').mean(), 1)
    out.append(o)
t = pd.DataFrame(out); t.to_csv(R + '/manuscript/analysis/literature_only_trend.csv', index=False); print(t.to_string(index=False))
