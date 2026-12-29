"""Sensitivity check: count each repeated news story once. 2026-12-29. Changes no database file, figure or draft.
Deduplication of the database was exact-match only, so one story carried by many outlets counts many times. Cases:
  main     as published (check: must reproduce the published values)
  story    news articles of one country dated 3 days or less apart AND about the same story (STORY rules below, set by
           reading every such group of titles) count as one document
  storm    all news of one country dated 3 days or less apart counts as one document (stricter: also merges different stories)
  north_korea_only, all_but_north_korea   'story' split in two, to show which story drives a change
  storm_all  as 'storm', for news, reports and social media (each source type separately); an upper bound
Within a merged document one entry is kept per country and subcategory. Literature is never merged.
  python scripts/repeated_news_check.py [--deposit FOLDER]  -> manuscript/analysis/repeated_news/{summary,stories,story_members}.csv
--deposit reads the public data deposit instead of the working files (stories from its news_story column) and writes
summary_deposit.csv only. If the deposit has no country_dust_deaths.csv, the comparisons with deaths are left out; otherwise, as with
the working files, they need database/country_covariates.csv for the income groups and capacity models."""
import argparse, collections, csv, os, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pandas as pd
import gap_statistics as G
R = os.path.join(HERE, '..'); OUT = f'{R}/manuscript/analysis/repeated_news'
# (country, first date, last date, pattern in the title, story)
STORY = [('North Korea', '2020-10-01', '2020-10-31', '.', 'Yellow dust and COVID-19 warning'),
         ('Sudan', '2018-03-29', '2018-03-30', '.', 'Khartoum flights canceled'),
         ('China', '2017-12-29', '2017-12-31', '.', 'Shaanxi PM10'), ('China', '2023-03-10', '2023-03-12', '.', 'Beijing air quality'),
         ('Egypt', '2023-06-01', '2023-06-02', '.', 'Cairo billboard collapse'), ('India', '2017-05-03', '2017-05-04', '.', 'Uttar Pradesh mango harvest'),
         ('Spain', '2020-02-24', '2020-02-25', '.', 'Canary Islands flights and schools'),
         ('', '2023-09-18', '2023-09-20', 'toxic pollutants', 'Dust pollutants and indoor health risk')] + [('United States', *x) for x in [
         ('2018-04-30', '2018-05-01', '.', 'Nebraska 29-vehicle crash'), ('2018-07-11', '2018-07-11', 'derailment', 'Arizona train derailment'),
         ('2019-04-16', '2019-04-17', 'Texas', 'Texas highway crashes'), ('2021-07-26', '2021-07-27', '.', 'Utah I-15 pileup'),
         ('2022-05-13', '2022-05-13', 'Nebraska', 'Nebraska I-80 whiteout'), ('2022-10-07', '2022-10-08', 'Haboob', 'Salton Sea haboob'),
         ('2023-09-01', '2023-09-01', 'power', 'Arizona power outage'), ('2023-11-23', '2023-11-24', 'Google Maps', 'Google Maps detour'),
         ('2024-04-24', '2024-04-24', 'crash', 'Nebraska fatal crash'), ('2024-09-30', '2024-09-30', 'crash|Pileup', 'Washington SR17 crash'),
         ('2025-03-03', '2025-03-03', 'tears across', 'Southwest haboob'), ('2025-03-04', '2025-03-04', 'stranded', 'New Mexico drivers stranded'),
         ('2025-03-15', '2025-03-15', '3 people have been killed|3 killed', 'Texas Panhandle crashes'), ('2025-03-16', '2025-03-21', 'Kansas', 'Kansas pileup'),
         ('2025-03-19', '2025-03-19', 'La Bajada', 'La Bajada crash'), ('2025-07-02', '2025-07-05', 'Las Vegas', 'Las Vegas power outage'),
         ('2026-04-13', '2026-04-14', 'Kourtney', 'Coachella camp'), ('2026-05-13', '2026-05-14', '195', 'Washington Highway 195'),
         ('2026-05-13', '2026-05-14', 'Idaho|five - vehicle|5 - vehicle', 'Idaho 5-vehicle crash')]]


def load():
    d = pd.read_csv(f'{R}/database/sds_impacts_meta_deduped_v2_iso3.csv', keep_default_na=False, encoding='utf-8-sig')
    e = pd.read_csv(f'{R}/database/event_dates_nonliterature.csv', keep_default_na=False).drop_duplicates(['source', 'title', 'url', 'country', 'subcategory'])
    n = len(d); d = d.merge(e[['source', 'title', 'url', 'country', 'subcategory', 'date']], how='left', left_on=['source', 'title', 'doi_url', 'country', 'subcategory'],
                            right_on=['source', 'title', 'url', 'country', 'subcategory']); assert len(d) == n == 1636
    assert d[d.source == 'GDELT'].date.fillna('').ne('').all()
    d['date'] = d.date.fillna(''); d['main'] = [u or t for u, t in zip(d.doi_url, d.title)]; d['story_name'] = ''
    for c, a, b, p, name in STORY:
        d.loc[(d.source == 'GDELT') & (d.country == c) & d.date.between(a, b) & d.title.str.contains(p, case=False), 'story_name'] = f'{c}: {name}'
    return group(d)


def load_deposit(folder):
    d = pd.read_csv(f'{folder}/sds_impacts_database.csv', keep_default_na=False)
    d['main'] = 'document ' + d.document_id.astype(str); d['story_name'] = d.news_story
    return group(d)


def group(d):
    d['story'] = d.story_name.where(d.story_name != '', d.main)
    for k, types in (('storm', ['News']), ('storm_all', ['News', 'Reports', 'Social media'])):
        x = d[d.source_type.isin(types) & (d.date != '') & (d.country != '')].sort_values(['source_type', 'country', 'date']); t = pd.to_datetime(x.date)
        g = ((x.source_type != x.source_type.shift()) | (x.country != x.country.shift()) | (t.diff().dt.days > 3)).cumsum()
        d[k] = d.main; d.loc[x.index, k] = 'group ' + g.astype(str)
    d['north_korea_only'] = d.main.where(~d.story_name.str.startswith('North Korea'), d.story_name)
    d['all_but_north_korea'] = d.story.where(~d.story_name.str.startswith('North Korea'), d.main)
    return d


def docs_for(d, k):
    o = collections.defaultdict(lambda: collections.defaultdict(set))
    for i, u, key, st, cat in zip(d.iso3, d.unit_type, d[k], d.source_type, d.category):
        if u not in G.NATIONAL: continue
        lit = 'literature' if st == 'Literature' else 'nonliterature'; o['all'][i].add(key); o[lit][i].add(key)
        if cat == 'Human Health': o['health_all'][i].add(key); o['health_' + lit][i].add(key)
    return {a: {i: len(v) for i, v in b.items()} for a, b in o.items()}


def run(a):
    k, name, s, docs, cov = a
    res, mod, _, _ = G.analyse(s, docs, f'rep_{k}_{name}', cov, outroot=tempfile.mkdtemp())
    f = lambda out, m, t: next(r for r in mod if (r['outcome'], r['model'], r['term']) == (out, m, t)); ci = lambda r: f"{r['IRR']:.2f} ({r['IRR_low']:.2f}-{r['IRR_high']:.2f})"
    s = pd.Series(s); d = pd.Series({i: docs['health_all'].get(i, 0) for i in s.index}); inc = pd.Series({i: cov.get(i, {}).get('wb_income_group') or 'none' for i in s.index})
    p = {g: 1000 * d[inc == g].sum() / s[inc == g].sum() for g in ('High income', 'Upper middle income', 'Lower middle income', 'Low income')}
    h = (inc == 'High income') & (s.index != 'USA'); g = next(r for r in res if r['outcome'] == 'health_all' and r['sources'] == 'all sources')
    x = 'exposure + capacity index'; e = 'exposure only'; c = 'capacity_index_per_SD'
    return (k, name), {'health documents': int(d.sum()), 'undocumented countries': int((d == 0).sum()), '% deaths undocumented': round(100 * s[d == 0].sum() / s.sum(), 1),
        **{f'docs per 1,000 deaths, {q}': round(v, 3) for q, v in p.items()}, 'ratio high/lower-middle': round(p['High income'] / p['Lower middle income'], 1),
        'ratio without US': round(1000 * d[h].sum() / s[h].sum() / p['Lower middle income'], 1), 'Gini': f"{g['gini']:.2f} ({g['ci_low']:.2f}-{g['ci_high']:.2f})",
        'IRR deaths, health': ci(f('health_all', e, 'log_exposure')), 'IRR capacity, health': ci(f('health_all', x, c)), 'IRR capacity, health non-lit': ci(f('health_nonliterature', x, c)),
        'IRR capacity, all': ci(f('all', x, c)), 'IRR capacity, all non-lit': ci(f('nonliterature', x, c))}


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--deposit'); dep = ap.parse_args().deposit
    d = load_deposit(dep) if dep else load(); K = ['main', 'story', 'storm', 'storm_all', 'north_korea_only', 'all_but_north_korea']; os.makedirs(OUT, exist_ok=True)
    path = f'{dep}/country_dust_deaths.csv' if dep else f'{R}/manuscript/analysis/dust_burden/scenarios_by_country.csv'; H = {}
    if dep and not os.path.exists(path): print('No country_dust_deaths.csv in the deposit: comparisons with deaths left out')
    else:
     S = pd.read_csv(path, keep_default_na=False, na_values=['']).set_index('iso3')
     S = S.rename(columns={'deaths_main': 'main', 'deaths_orellano': 'Orellano, TMREL 4.15', 'deaths_gemm': 'GEMM'}); S = S[S['main'] >= 1]
     cov = {r['iso3']: r for r in csv.DictReader(open(f'{R}/database/country_covariates.csv', encoding='utf-8-sig'))}
     jobs = [(k, n, S[c].astype(float).to_dict(), docs_for(d, k), cov) for k in K for n, c in (('GBD', 'main'), ('Orellano', 'Orellano, TMREL 4.15'), ('GEMM', 'GEMM'))]
     with ProcessPoolExecutor(8) as p: H = dict(p.map(run, jobs))
     s0 = S['main'].drop('PRK').astype(float).to_dict()  # models without North Korea at all
     for k in ('main', 'story'): print('without North Korea,', k, {a: b for a, b in run((k, 'noPRK', s0, docs_for(d, k), cov))[1].items() if 'IRR' in a or 'ratio' in a})
    B = {}
    for k in K:
        u = d[(d[k] == d.main) | ~d.duplicated([k, 'country', 'subcategory'])]  # only merged groups lose entries
        n = len(u); o = {'entries': n, 'source documents': u[k].nunique()}
        pct = lambda m, t: round(100 * m.sum() / t, 1); T = lambda c: u[u.category == c]
        for c in ('Human Health', 'Ecosystem Health', 'Transportation and Safety', 'Infrastructure and Energy', 'Socioeconomic Impacts', 'Agriculture and Food Systems', 'Animal Health'): o[f'% of entries, {c}'] = pct(u.category == c, n)
        for t in ('Literature', 'News', 'Reports', 'Social media'): v = u[u.source_type == t]; o[f'entries, {t}'] = len(v); o[f'% Human Health, {t}'] = pct(v.category == 'Human Health', len(v)); o[f'% Transportation, {t}'] = pct(v.category == 'Transportation and Safety', len(v)); o[f'largest category, {t}'] = v.category.value_counts().index[0]
        for c in ('Transportation and Safety', 'Socioeconomic Impacts'): o[f'% non-literature, {c}'] = pct(T(c).source_type != 'Literature', len(T(c)))
        q = u[u.subcategory == 'Road Transportation']; o['Road Transportation entries'] = len(q); o['Road Transportation, literature'] = int((q.source_type == 'Literature').sum())
        m = u[u.subcategory == 'Mortality and Injury']; o['Mortality and Injury entries'] = len(m)
        w = u[u.unit_type.isin(G.NATIONAL)].country.value_counts(); o['entries with a country'] = int(w.sum()); o['top countries'] = ' '.join(f'{a} {b};' for a, b in w.head(5).items()); o['top 3 share %'] = round(100 * w.head(3).sum() / w.sum(), 1); o['North Korea entries'] = int(w.get('North Korea', 0))
        y = pd.to_numeric(u.year, errors='coerce'); o['entries 2021'] = int((y == 2021).sum()); o['entries 2020-2025 per year'] = round(y.between(2020, 2025).sum() / 6, 1); o['% literature 2015-2025'] = pct(u[y.between(2015, 2025)].source_type == 'Literature', y.between(2015, 2025).sum())
        for nme in ('GBD', 'Orellano', 'GEMM'): o.update({f'{nme}: {a}': b for a, b in H.get((k, nme), {}).items()})
        B[k] = o
    T = pd.DataFrame(B); T.to_csv(f'{OUT}/summary{"_deposit" if dep else ""}.csv')  # collect_final_figures.py copies it as TableS16_repeated_news.csv
    pd.set_option('display.width', 250, 'display.max_rows', 200, 'display.max_colwidth', 90); print(T.to_string())
    s = d[d.story_name != ''].groupby('story_name').agg(articles=('main', 'nunique'), entries=('main', 'size'), first=('date', 'min')).sort_values('articles', ascending=False)
    if not dep: s.to_csv(f'{OUT}/stories.csv')
    print(s, len(s), s.articles.sum())
    if not dep: d[d.story_name != ''][['story_name', 'date', 'title', 'subcategory']].sort_values(['story_name', 'date']).to_csv(f'{OUT}/story_members.csv', index=False)
