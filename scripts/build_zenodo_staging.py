"""
Zenodo data deposit. Writes zenodo_staging/ from the working files; nothing is uploaded.

  sds_impacts_database.csv / .geojson   one row per entry, with direction of effect and date; for GDELT, YouTube and
                                         TikTok the title is removed and only the URL + platform id are kept
  taxonomy_TableS1.csv, TableS2-S4       taxonomy, Scopus queries, keyword and negative-keyword tables
  country_*.csv                          country-level results; dust exposure and dust deaths are separate files because
                                         they are derived from third-party data (CAMRO-Dust, IHME GBD)
  codebook.csv, README.md, LICENSE.md
  country_dust_deaths.csv is held back until IHME confirms how estimates derived from GBD may be shared: it is written to
  zenodo_held/ instead. Run with --with-deaths to put it in the deposit.
Not included: Yang et al. (2022) deaths, SCImago output counts, IHME input files, platform titles.
"""
import ast, collections, csv, json, os, re, shutil, sys

import pandas as pd

from build_impact_table import classify_impacts
import repeated_news_check

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
SRC = os.path.join(ROOT, 'database', 'sds_impacts_meta_deduped_v2_iso3.csv')
OUT = os.path.join(ROOT, 'zenodo_staging'); HELD = os.path.join(ROOT, 'zenodo_held')
DEATHS = '--with-deaths' in sys.argv
os.makedirs(OUT, exist_ok=True)
PLATFORM = {'GDELT', 'YouTube', 'TikTok'}


def platform_id(source, url):
    if source == 'YouTube':
        m = re.search(r'v=([\w-]{6,})', url) or re.search(r'youtu\.be/([\w-]{6,})', url)
        return m.group(1) if m else ''
    if source == 'TikTok':
        m = re.search(r'/video/(\d+)', url)
        return m.group(1) if m else ''
    return ''


# direction of effect, as in Fig. 2b (build_direction_pies.py)
D = {}
for node in ast.walk(ast.parse(open(os.path.join(HERE, 'build_table3_direction_classification.py'), encoding='utf-8').read())):
    if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') in ('POSITIVE', 'NEUTRAL'):
        D[node.targets[0].id] = ast.literal_eval(node.value)


def direction(r):
    labels = [l for l in classify_impacts(r['category'], r['subcategory'], r['title']) if not l.startswith('Other/unspecified')]
    dirs = {'positive' if l in D['POSITIVE'] else 'neutral' if l in D['NEUTRAL'] else 'negative' for l in labels}
    return 'not classified' if not dirs else 'positive' if 'positive' in dirs else 'neutral' if dirs == {'neutral'} else 'negative'


dates = {}
with open(os.path.join(ROOT, 'database', 'event_dates_nonliterature.csv'), newline='', encoding='utf-8-sig') as f:
    for e in csv.DictReader(f):
        k = (e['url'], e['title']); v = (e['date'], e['date_type'] if e['date'] else '')
        assert dates.setdefault(k, v) == v, k

with open(SRC, newline='', encoding='utf-8-sig') as f:
    rows = list(csv.DictReader(f))
# label of the repeated news story an article belongs to (Table S16); our own wording, not the article titles
st = repeated_news_check.load(); assert list(st.title) == [r['title'] for r in rows] and list(st.subcategory) == [r['subcategory'] for r in rows]
stories = [s.lstrip(': ') for s in st.story_name]
docs = {}
out = []
for i, r in enumerate(rows, 1):
    key = r['doi_url'] or r['title']
    docs.setdefault(key, len(docs) + 1)
    year = r['year'][:4] if r['year'] else ''
    out.append({
        'record_id': i, 'document_id': docs[key], 'source': r['source'], 'source_type': r['source_type'],
        'title': '' if r['source'] in PLATFORM else r['title'],
        'doi_or_url': r['doi_url'], 'platform_id': platform_id(r['source'], r['doi_url']),
        'category': r['category'], 'subcategory': r['subcategory'],
        'country': r['country'], 'iso3': r['iso3'], 'unit_type': r['unit_type'] or ('none' if not r['country'] else ''),
        'sovereign_iso3': r['sovereign_iso3'], 'latitude': r['latitude'], 'longitude': r['longitude'], 'year': year,
        'direction': direction(r), 'date': dates.get((r['doi_url'], r['title']), ('', ''))[0], 'date_type': dates.get((r['doi_url'], r['title']), ('', ''))[1],
        'news_story': stories[i - 1],
    })
fields = list(out[0])
with open(os.path.join(OUT, 'sds_impacts_database.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(out)
feats = [{'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [float(r['longitude']), float(r['latitude'])]},
          'properties': {k: v for k, v in r.items() if k not in ('latitude', 'longitude')}}
         for r in out if r['latitude'] and r['longitude']]
json.dump({'type': 'FeatureCollection', 'features': feats}, open(os.path.join(OUT, 'sds_impacts_database.geojson'), 'w'), ensure_ascii=False)

cats = sorted({r['category'] for r in out}); subs = sorted({r['subcategory'] for r in out})
CODEBOOK = [
    ('record_id', 'integer', 'Row identifier in this release', f'1–{len(out)}'),
    ('document_id', 'integer', 'Source document identifier; records from one paper, report, article or video share it', '1–' + str(len(docs))),
    ('source', 'text', 'Source the record was retrieved from', 'Scopus; ReliefWeb; GDELT; YouTube; TikTok'),
    ('source_type', 'text', 'Source group', 'Literature; Reports; News; Social media'),
    ('title', 'text', 'Title for literature and reports; empty for GDELT, YouTube and TikTok (platform terms)', 'free text or empty'),
    ('doi_or_url', 'text', 'DOI link (literature) or URL of the report, article or video', 'URL'),
    ('platform_id', 'text', 'YouTube video id or TikTok video id', 'id or empty'),
    ('category', 'text', 'Impact category (Table S1)', '; '.join(cats)),
    ('subcategory', 'text', 'Impact subcategory (Table S1)', '30 values: ' + '; '.join(subs)),
    ('country', 'text', 'Country, territory or multi-country region the impact refers to', 'name or empty'),
    ('iso3', 'text', 'ISO 3166-1 alpha-3 code of the country or territory', 'code or empty (regions, no location)'),
    ('unit_type', 'text', 'Kind of location unit', 'sovereign; territory; disputed; region; general region; none'),
    ('sovereign_iso3', 'text', 'ISO3 of the sovereign state, for roll-ups of territories', 'code or empty'),
    ('latitude', 'decimal degrees', 'Latitude (WGS84); city or country centroid', '-90–90 or empty'),
    ('longitude', 'decimal degrees', 'Longitude (WGS84)', '-180–180 or empty'),
    ('year', 'integer', 'Publication or posting year; empty for TikTok (see date) and where unknown', '1965–2026 or empty'),
    ('direction', 'text', 'Direction of the documented effect, from the specific impacts matched in the title (Table S1): positive if any is positive, neutral if all are neutral, otherwise negative', 'negative; neutral; positive; not classified (no specific impact matched)'),
    ('date', 'date', 'Exact date for reports, news and social media; not the date of the storm', 'YYYY-MM-DD or empty'),
    ('date_type', 'text', 'What the date refers to', 'report date; first seen by GDELT; upload date; video creation; empty'),
    ('news_story', 'text', 'Our label for a news story carried by more than one article (grouped by hand; same country, dated 3 days or less apart). To count each story once, keep one entry per news_story, country and subcategory, and count news_story as one document', f'{len(set(stories) - {""})} labels, or empty (not news, or a story found in one article only)'),
]
CODE = [('sds_impacts_database.csv / .geojson', *c) for c in CODEBOOK]
SI, AN = os.path.join(ROOT, 'manuscript', 'SI'), os.path.join(ROOT, 'manuscript', 'analysis')
for a, b in ((f'{SI}/TableS1_taxonomy_direction.csv', 'taxonomy_TableS1.csv'), (os.path.join(ROOT, 'scopus_lit_search', 'TableS2_scopus_queries.csv'), 'TableS2_scopus_queries.csv'),
             (f'{SI}/TableS3_keyword_table.csv', 'TableS3_keyword_tables.csv'), (f'{SI}/TableS4_negative_keywords.csv', 'TableS4_negative_keywords.csv'), (f'{SI}/TableS4_removal_counts.csv', 'TableS4_removal_counts.csv')):
    shutil.copy(a, os.path.join(OUT, b))

# ---- country-level results ----
rd = lambda p: pd.read_csv(p, keep_default_na=False, na_values=[''], encoding='utf-8-sig')
d = pd.DataFrame(out); c = d[d.unit_type.isin(['sovereign', 'territory', 'disputed'])]
cov = rd(os.path.join(ROOT, 'database', 'country_covariates.csv')).set_index('iso3')
cause = rd(f'{AN}/cause_specific_gap/by_country.csv').set_index('iso3')
exp = rd(f'{AN}/camro_exposure/country_exposure_camro.csv').set_index('iso3')
sc = rd(f'{AN}/dust_burden/scenarios_by_country.csv').set_index('iso3')
und = rd(f'{AN}/gap/exposure_dustdeaths_gbd2019/under_documentation.csv'); und = und[und.outcome == 'health_all'].set_index('iso3')
EXTRA = {'ALA': 'Aland Islands', 'AIA': 'Anguilla', 'BES': 'Bonaire, Sint Eustatius and Saba', 'BLM': 'Saint Barthelemy', 'COK': 'Cook Islands', 'ESH': 'Western Sahara', 'FLK': 'Falkland Islands',
         'GGY': 'Guernsey', 'GLP': 'Guadeloupe', 'GUF': 'French Guiana', 'JEY': 'Jersey', 'MSR': 'Montserrat', 'MTQ': 'Martinique', 'MYT': 'Mayotte', 'NFK': 'Norfolk Island', 'NIU': 'Niue',
         'PCN': 'Pitcairn', 'REU': 'Reunion', 'SHN': 'Saint Helena', 'SJM': 'Svalbard and Jan Mayen', 'SPM': 'Saint Pierre and Miquelon', 'TKL': 'Tokelau', 'VAT': 'Vatican City', 'WLF': 'Wallis and Futuna', 'TWN': 'Taiwan'}
NAME = {**EXTRA, **cov.name.to_dict(), **c.drop_duplicates('iso3').set_index('iso3').country.to_dict()}


def put(t, name, codes):
    assert list(t.columns) == [k[0] for k in codes], (name, list(t.columns)); assert t.country.notna().all(), t[t.country.isna()].iso3.tolist()
    t.to_csv(os.path.join(OUT, name), index=False); CODE.extend((name, *k) for k in codes)


ID = [('iso3', 'text', 'ISO 3166-1 alpha-3 code', 'code'), ('country', 'text', 'Country or territory name', 'text')]
iso = sorted(set(exp.index) | set(sc.index) | set(c.iso3))
t = pd.DataFrame({'iso3': iso, 'country': [NAME.get(k) for k in iso]}); ix = t.iso3
n = lambda s: ix.map(s).fillna(0).astype(int)
uniq = lambda q: q.groupby('iso3').document_id.nunique()
t['income_group'] = ix.map(cov.wb_income_group); t['entries'] = n(c.groupby('iso3').size())
for k in ('negative', 'neutral', 'positive', 'not classified'): t['entries_' + k.replace(' ', '_')] = n(c[c.direction == k].groupby('iso3').size())
t['documents'] = n(uniq(c)); t['documents_human_health'] = n(uniq(c[c.category == 'Human Health']))
t['documents_respiratory_health'] = n(uniq(c[c.subcategory == 'Respiratory Health'])); t['documents_cardiovascular_health'] = n(uniq(c[c.subcategory == 'Cardiovascular Health']))
put(t, 'country_documentation.csv', ID + [('income_group', 'text', 'World Bank income group, retrieved 2026-12-15', 'text or empty'), ('entries', 'integer', 'Entries assigned to the country', '0 or more')] +
    [('entries_' + k, 'integer', f'Entries with direction "{k.replace("_", " ")}"', '0 or more') for k in ('negative', 'neutral', 'positive', 'not_classified')] +
    [('documents', 'integer', 'Unique source documents; a document covering several countries counts once in each', '0 or more'), ('documents_human_health', 'integer', 'Unique documents in Human Health', '0 or more'),
     ('documents_respiratory_health', 'integer', 'Unique documents in Respiratory Health', '0 or more'), ('documents_cardiovascular_health', 'integer', 'Unique documents in Cardiovascular Health', '0 or more')])

x = pd.crosstab(c.iso3, c.subcategory).reindex(columns=subs, fill_value=0).reset_index(); x.insert(1, 'country', x.iso3.map(NAME)); x.columns.name = None
x.to_csv(os.path.join(OUT, 'country_by_subcategory.csv'), index=False)
CODE += [('country_by_subcategory.csv', *k) for k in ID] + [('country_by_subcategory.csv', '(30 subcategory columns)', 'integer', 'Entries in that subcategory', '0 or more')]

mo = rd(f'{AN}/camro_exposure/country_dust_monthly.csv').groupby(['iso3', 'month']).dust25_a.mean().unstack()
e = pd.DataFrame({'iso3': exp.index}); e.insert(1, 'country', e.iso3.map(NAME))
for a, b in (('population', 'population'), ('population_source', 'population_source'), ('mean_dust', 'mean_dust_pm25'), ('person_dust', 'total_exposure'), ('pop_above_5', 'population_above_5'), ('pop_above_10', 'population_above_10'), ('pop_above_25', 'population_above_25')):
    e[b] = e.iso3.map(exp[a])
MON = 'jan feb mar apr may jun jul aug sep oct nov dec'.split()
for m, k in enumerate(MON, 1): e['dust_' + k] = e.iso3.map(mo[m]).round(3)
put(e.sort_values('iso3'), 'country_dust_exposure.csv', ID + [('population', 'number', 'Population', '0 or more'), ('population_source', 'text', 'Source of the population total', 'World Bank or GPWv4'),
    ('mean_dust_pm25', 'ug/m3', 'Population-weighted mean dust PM2.5 (aerodynamic), 2004-2023 without 2014', '0 or more'), ('total_exposure', 'person ug/m3', 'population x mean_dust_pm25', '0 or more')] +
    [(f'population_above_{k}', 'number', f'People living where mean dust PM2.5 exceeds {k} ug/m3', '0 or more') for k in (5, 10, 25)] + [('dust_' + k, 'ug/m3', f'Mean dust PM2.5 in calendar month {k}, same years', '0 or more') for k in MON])

b = pd.DataFrame({'iso3': sc.index}); b.insert(1, 'country', b.iso3.map(NAME)); codes = list(ID)
for a, k, m in (('main', 'deaths_main', 'Main estimate: 2019 deaths, GBD 2019 curves, dust share of total PM2.5'), ('curve lower 95%', 'deaths_low', 'Main estimate with the lower 95% limit of the curves'), ('curve upper 95%', 'deaths_high', 'Main estimate with the upper 95% limit of the curves'),
                ('subtraction', 'deaths_subtraction', 'Deaths at total PM2.5 minus deaths without dust'), ('toxicity -25%', 'deaths_toxicity_minus25', 'Dust toxicity reduced by 25%'), ('toxicity -50%', 'deaths_toxicity_minus50', 'Dust toxicity reduced by 50%'),
                ('toxicity -75%', 'deaths_toxicity_minus75', 'Dust toxicity reduced by 75%'), ('Orellano, TMREL 4.15', 'deaths_orellano', 'All-cause function of Orellano et al. (2024), threshold 4.15 ug/m3'), ('Orellano, 5 to 70 range', 'deaths_orellano_5to70', 'Same function limited to 5-70 ug/m3'),
                ('Orellano, circulatory only', 'deaths_orellano_circulatory', 'Circulatory deaths, Orellano et al. (2024); part of deaths_orellano, do not add'), ('Orellano, respiratory only', 'deaths_orellano_respiratory', 'Respiratory deaths, Orellano et al. (2024); part of deaths_orellano, do not add'),
                ('GEMM', 'deaths_gemm', 'Five causes, GEMM of Burnett et al. (2018), threshold 2.4 ug/m3'), ('GEMM, without Chinese cohort', 'deaths_gemm_no_chinese_cohort', 'Same, with the fit that leaves out the cohort of Chinese men'),
                ('GBD 2023 curves', 'deaths_gbd2023_curves', 'GBD 2023 risk curves for seven causes, dementia included'), ('GBD 2023 curves, without dementia', 'deaths_gbd2023_curves_no_dementia', 'Same, without dementia')):
    b[k] = b.iso3.map(sc[a]).round(2); codes.append((k, 'deaths per year', m, '0 or more'))
b['documents_human_health'] = b.iso3.map(t.set_index('iso3').documents_human_health); b['documents_expected'] = b.iso3.map(und.expected); b['under_documentation_index'] = b.iso3.map(und.under_documentation_index)
codes += [('documents_human_health', 'integer', 'Unique Human Health documents', '0 or more'), ('documents_expected', 'number', 'Human Health documents expected from deaths_main alone (negative binomial model)', 'empty if deaths_main < 1'), ('under_documentation_index', 'number', 'Observed / expected documents', 'below 1 = fewer than expected; empty if deaths_main < 1')]
put(b.sort_values('iso3'), 'country_dust_deaths.csv', codes)
if not DEATHS:
    os.makedirs(HELD, exist_ok=True); os.replace(os.path.join(OUT, 'country_dust_deaths.csv'), os.path.join(HELD, 'country_dust_deaths.csv'))
    held = [k for k in CODE if k[0] == 'country_dust_deaths.csv']; CODE = [k for k in CODE if k[0] != 'country_dust_deaths.csv']
    with open(os.path.join(HELD, 'codebook_country_dust_deaths.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['file', 'column', 'type_or_unit', 'meaning', 'allowed_values']); w.writerows(held)
g = rd(f'{SI}/TableS13_regression.csv'); g.to_csv(os.path.join(OUT, 'TableS14_regression.csv'), index=False)
CODE += [('TableS14_regression.csv', *k) for k in (('denominator', 'text', 'Exposure or burden measure', 'text'), ('documents', 'text', 'Documents counted', 'text'), ('model', 'text', 'Terms in the negative binomial model', 'text'), ('term', 'text', 'Model term', 'text'),
         ('IRR', 'number', 'Incidence rate ratio', 'above 0'), ('IRR_low', 'number', 'Lower 95% limit', 'above 0'), ('IRR_high', 'number', 'Upper 95% limit', 'above 0'), ('pseudo_R2', 'number', 'McFadden pseudo-R2', '0-1'), ('n', 'integer', 'Countries in the model', '1 or more'))]
assert set(g.columns) == {k[1] for k in CODE if k[0] == 'TableS14_regression.csv'}, list(g.columns)

with open(os.path.join(OUT, 'codebook.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['file', 'column', 'type_or_unit', 'meaning', 'allowed_values']); w.writerows(CODE)
if DEATHS:
    T_FILE = '| `country_dust_deaths.csv` | Estimated dust-attributable deaths by country, main and sensitivity cases |\n'
    T_NEWS = '''repeats the check; its capacity models also need
  `database/country_covariates.csv`, built by `build_country_covariates.py`.'''
    T_IHME = '''- Deaths and risk curves: Institute for Health Metrics and Evaluation, Global Burden of Disease 2023 (deaths; curves for a sensitivity case) and 2019 (curves). Only our own
  estimates are included, not the IHME files.'''
else:
    T_FILE = ''
    T_NEWS = '''repeats the entry and document counts. The
  comparison with deaths needs the country death estimates, which are not included.'''
    T_IHME = '''- Deaths and risk curves: Institute for Health Metrics and Evaluation, Global Burden of Disease 2023 (deaths) and 2019 (curves). Our estimates of
  dust-attributable deaths by country are not included, because IHME's terms limit use to non-commercial purposes. They can be recalculated with
  the code and the IHME files. `TableS14_regression.csv` holds model results only.'''
open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8').write(f"""# Global multi-source database of sand and dust storm impacts

Version 1.0.0. Claire M. Yu and Daniel Tong. DOI: [data DOI]

{len(out):,} entries from {len(docs):,} source documents (Scopus literature, ReliefWeb reports, GDELT news, YouTube and TikTok videos),
classified into 7 categories and 30 subcategories and geolocated where possible. An entry is one source document x subcategory x
location. Entries measure documentation, not the number or severity of impacts.

This is the dataset for: Yu, C. M., & Tong, D. (in prep.). *Where Sand and Dust Storm Health Impacts Go Unrecorded: A Multi-Source,
Multi-Sector Global Evidence Map*. Code: https://github.com/claireyu6/sds-impacts

## Files

| File | Content |
| --- | --- |
| `sds_impacts_database.csv` | All {len(out):,} entries |
| `sds_impacts_database.geojson` | The {len(feats):,} entries with coordinates |
| `codebook.csv` | Every column of the database and country files |
| `taxonomy_TableS1.csv` | Categories, subcategories and specific impacts, with direction of effect and counts |
| `TableS2_scopus_queries.csv` | Scopus search strings |
| `TableS3_keyword_tables.csv` | Keywords used for GDELT, TikTok and YouTube |
| `TableS4_negative_keywords.csv`, `TableS4_removal_counts.csv` | Exclusion terms and the records they removed |
| `country_documentation.csv` | Entries and documents by country, with direction of effect |
| `country_by_subcategory.csv` | Entries by country and subcategory ({len(x)} countries and territories) |
| `country_dust_exposure.csv` | Dust exposure by country, annual and by month |
{T_FILE}| `TableS14_regression.csv` | Documentation-gap models |

Files are UTF-8. Empty cells mean not available. Table numbers are those of the paper's Supporting Information.

## Notes for users

- **Labels:** category, subcategory and location were assigned by a large language model and reviewed by one person. In a blind sample of
  200 entries, the category agreed with a human coder in 85.6% of entries that describe an impact.
- **Direction** is read from title keywords; {sum(r['direction'] == 'not classified' for r in out)} entries match no specific impact and are "not classified".
- **Location:** {len(c):,} entries have a country or territory. Coordinates are often country or city centroids.
- **Dates** are publication, upload or first-seen dates, not storm dates.
- **Repeated news stories:** only exact duplicates were removed, so a story carried by several outlets appears several times. `news_story` labels
  {len({r['document_id'] for r in out if r['news_story']})} news articles that belong to {len(set(stories) - {""})} such stories, so that each can be counted once (Table S16). One person grouped them from the titles.
  `scripts/repeated_news_check.py --deposit <this folder>` in the code repository {T_NEWS}
- **Searches** ran 16 June - 15 July 2026, in English only.
- **Platform content:** for GDELT, YouTube and TikTok, only the URL and identifier are given, with our derived fields. Titles, descriptions
  and media are not redistributed, and some links may no longer work. Because titles are removed, direction cannot be recomputed for these entries.

## Third-party data behind the country files

- Dust: CAMRO-Dust (ACROS Group, UMBC), based on NASA MERRA-2; population distribution from GPWv4 (CIESIN).
- Population totals and income groups: World Bank.
{T_IHME}
- Additional risk functions: Orellano et al. (2024) and GEMM (Burnett et al., 2018).

## License

CC BY 4.0, see `LICENSE.md`. Please cite this dataset and the paper.
""")
open(os.path.join(OUT, 'LICENSE.md'), 'w', encoding='utf-8').write("""# License

Copyright (c) 2026 Claire M. Yu and Daniel Tong

This dataset is licensed under the Creative Commons Attribution 4.0 International License (CC BY 4.0).
Full text: https://creativecommons.org/licenses/by/4.0/legalcode

The license covers the database and the authors' derived results. It does not cover the documents, articles and videos that the entries
link to, which remain the property of their owners.
""")
print(f'{len(out)} entries, {len(docs)} documents, {len(feats)} with coordinates, {len(c)} with a country -> zenodo_staging/')
