"""
Country covariates for the gap model (task 11). One row per ISO3 for every World Bank economy
(plus database units the World Bank does not list, e.g. Taiwan), with zero-entry countries included.

Raw files in database/covariates_raw/ (downloaded 2026-12-15 unless noted):
  CLASS.xlsx                    World Bank income classification (FY2026 list of economies)
  wdi_IT.NET.USER.ZS.json       WDI internet users, % of population, most recent value per country
  wdi_SP.POP.TOTL.json          WDI population, most recent value
  english_official_wikipedia.html   "List of countries and territories where English is an official language"
  scimago_countryrank*.xlsx     SCImago country rank -- NOT downloadable by script (HTTP 403); save it by hand from
                                https://www.scimagojr.com/countryrank.php (Export to Excel; all subject areas,
                                and Environmental Science) and re-run: research_output fills in automatically.

Outputs: database/country_covariates.csv, database/country_covariates_metadata.csv
"""
import collections, csv, glob, io, json, os, re
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
RAW = os.path.join(ROOT, 'database', 'covariates_raw')
ISO_CSV = os.path.join(ROOT, 'database', 'sds_impacts_meta_deduped_v2_iso3.csv')
OUT = os.path.join(ROOT, 'database', 'country_covariates.csv')
META = os.path.join(ROOT, 'database', 'country_covariates_metadata.csv')
NATIONAL = {'sovereign', 'territory', 'disputed'}
ISO_FIX = {'NRO': 'NRU', 'BAN': 'BGD'}  # wrong codes on the Wikipedia page
SCIMAGO_NAMES = {  # SCImago spellings not covered by gap_statistics.name_to_iso3 (standard ISO 3166-1 codes)
    'American Samoa': 'ASM', 'Andorra': 'AND', 'Anguilla': 'AIA', 'Antigua and Barbuda': 'ATG', 'Barbados': 'BRB', 'Bermuda': 'BMU',
    'Bouvet Island': 'BVT', 'British Indian Ocean Territory': 'IOT', 'Christmas Island': 'CXR', 'Cocos (Keeling) Islands': 'CCK',
    'Comoros': 'COM', 'Cook Islands': 'COK', 'Curaçao': 'CUW', 'Côte d’Ivoire': 'CIV', 'Democratic Republic Congo': 'COD',
    'Federated States of Micronesia': 'FSM', 'French Southern Territories': 'ATF', 'Gibraltar': 'GIB', 'Grenada': 'GRD', 'Haïti': 'HTI',
    'Heard Island and McDonald Islands': 'HMD', 'Liechtenstein': 'LIE', 'Malta': 'MLT', 'Mayotte': 'MYT', 'Monaco': 'MCO',
    'Montserrat': 'MSR', 'Nauru': 'NRU', 'Netherlands Antilles': 'ANT', 'Norfolk Island': 'NFK', 'Northern Mariana Islands': 'MNP',
    'Pitcairn': 'PCN', 'Saint Helena': 'SHN', 'Saint Martin (Dutch)': 'SXM', 'Saint Martin (French)': 'MAF',
    'Saint Vincent and the Grenadines': 'VCT', 'San Marino': 'SMR', 'Seychelles': 'SYC', 'Singapore': 'SGP',
    'South Georgia and the South Sandwich Islands': 'SGS', 'Svalbard and Jan Mayen': 'SJM', 'Turks and Caicos Islands': 'TCA',
    'Tuvalu': 'TUV', 'United States Minor Outlying Islands': 'UMI', 'Vatican City State': 'VAT', 'Virgin Islands (British)': 'VGB',
    'Virgin Islands (U.S.)': 'VIR', 'Wallis and Futuna': 'WLF',
}
TERRITORY_ISO = {'American Samoa': 'ASM', 'Anguilla': 'AIA', 'Bermuda': 'BMU', 'Cayman Islands': 'CYM', 'Cook Islands': 'COK',
                 'Curaçao': 'CUW', 'Falkland Islands and South Georgia': 'FLK', 'Gibraltar': 'GIB', 'Guam': 'GUM',
                 'Hong Kong': 'HKG', 'Isle of Man': 'IMN', 'Jersey': 'JEY', 'Niue': 'NIU', 'Norfolk Island': 'NFK',
                 'Northern Mariana Islands': 'MNP', 'Pitcairn Islands': 'PCN', 'Puerto Rico': 'PRI', 'Sint Maarten': 'SXM',
                 'Turks and Caicos Islands': 'TCA', 'United States Virgin Islands': 'VIR', 'Virgin Islands, British': 'VGB'}

# ---- World Bank classification ----
cls = pd.read_excel(os.path.join(RAW, 'CLASS.xlsx'), sheet_name='List of economies')
cls = cls[cls['Code'].notna() & cls['Region'].notna()]  # drops aggregates
rows = {r['Code']: {'iso3': r['Code'], 'name': r['Economy'], 'wb_region': r['Region'],
                    'wb_income_group': r['Income group'] if isinstance(r['Income group'], str) else ''} for _, r in cls.iterrows()}


def wdi(path):
    out = {}
    for x in json.load(open(path))[1]:
        if x['countryiso3code'] and x['value'] is not None:
            out[x['countryiso3code']] = (x['value'], x['date'])
    return out


internet = wdi(os.path.join(RAW, 'wdi_IT.NET.USER.ZS.json'))
population = wdi(os.path.join(RAW, 'wdi_SP.POP.TOTL.json'))

# ---- English as an official language ----
tables = pd.read_html(io.StringIO(open(os.path.join(RAW, 'english_official_wikipedia.html'), encoding='utf-8').read()))
clean = lambda s: re.sub(r'\[.*?\]', '', str(s)).strip()
de_jure = {ISO_FIX.get(c, c) for c in tables[0]['ISO code']}
predominant = {ISO_FIX.get(c, c) for c in tables[1]['ISO code']}            # ATG, AUS, GBR, USA
working = {ISO_FIX.get(c, c) for c in tables[2]['ISO code']}                # de facto working language
territories = {TERRITORY_ISO[clean(e)] for e in tables[3]['Entity'] if clean(e) in TERRITORY_ISO}
official = de_jure | predominant | territories

# ---- SCImago (optional, saved by hand) ----
scimago, scimago_unmatched = {}, set()
for path in sorted(glob.glob(os.path.join(RAW, 'scimago*.xls*')) + glob.glob(os.path.join(RAW, 'scimago*.csv'))):
    try:  # the site exports semicolon-separated CSV (decimal commas); Excel exports also work
        df = pd.read_csv(path, sep=';', encoding='utf-8-sig') if path.endswith('.csv') else pd.read_excel(path)
    except Exception:
        continue
    if 'Documents' not in df.columns:
        continue
    from gap_statistics import name_to_iso3
    names = name_to_iso3()
    names.update(SCIMAGO_NAMES)
    tag = 'environmental_science' if 'env' in os.path.basename(path).lower() else 'all_subjects'
    for _, r in df.iterrows():
        iso = names.get(str(r['Country']).strip())
        if iso:
            scimago.setdefault(iso, {})[tag] = int(r['Documents'])
        else:
            scimago_unmatched.add(str(r['Country']).strip())

# ---- database counts (zero-entry countries included) ----
ent = collections.Counter(); ent_h = collections.Counter(); docs = collections.defaultdict(set); docs_h = collections.defaultdict(set)
with open(ISO_CSV, newline='', encoding='utf-8-sig') as f:
    for r in csv.DictReader(f):
        if r['unit_type'] not in NATIONAL:
            continue
        key = r['doi_url'] or r['title']
        ent[r['iso3']] += 1; docs[r['iso3']].add(key)
        if r['category'] == 'Human Health':
            ent_h[r['iso3']] += 1; docs_h[r['iso3']].add(key)
        rows.setdefault(r['iso3'], {'iso3': r['iso3'], 'name': r['country'], 'wb_region': '', 'wb_income_group': ''})

out = []
for iso, r in sorted(rows.items()):
    out.append({**r,
                'internet_pct': round(internet[iso][0], 2) if iso in internet else '', 'internet_year': internet.get(iso, ('', ''))[1],
                'population': int(population[iso][0]) if iso in population else '', 'population_year': population.get(iso, ('', ''))[1],
                'english_official': 'Y' if iso in official else 'N', 'english_de_facto_working': 'Y' if iso in working else 'N',
                'research_output': scimago.get(iso, {}).get('all_subjects', ''),
                'research_output_envsci': scimago.get(iso, {}).get('environmental_science', ''),
                'in_database': 'Y' if ent[iso] else 'N', 'entries_all': ent[iso], 'entries_human_health': ent_h[iso],
                'documents_all': len(docs[iso]), 'documents_human_health': len(docs_h[iso])})
with open(OUT, 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)

META_ROWS = [
    ('wb_income_group, wb_region', 'World Bank country and lending groups (CLASS.xlsx)', 'https://datacatalogfiles.worldbank.org/ddh-published/0037712/DR0090755/CLASS.xlsx', '2026-12-15', 'current fiscal-year classification'),
    ('internet_pct', 'World Bank WDI IT.NET.USER.ZS, individuals using the Internet (% of population)', 'https://api.worldbank.org/v2/country/all/indicator/IT.NET.USER.ZS?format=json&mrnev=1', '2026-12-15', 'most recent value; year in internet_year'),
    ('population', 'World Bank WDI SP.POP.TOTL', 'https://api.worldbank.org/v2/country/all/indicator/SP.POP.TOTL?format=json&mrnev=1', '2026-12-15', 'most recent value; year in population_year'),
    ('english_official, english_de_facto_working', 'Wikipedia, List of countries and territories where English is an official language (each entry cited there)',
     'https://en.wikipedia.org/wiki/List_of_countries_and_territories_where_English_is_an_official_language', '2026-12-15',
     'official = de jure official, predominant without de jure status (ATG, AUS, GBR, USA), or official in a listed territory; NRO and BAN on the page corrected to NRU and BGD'),
    ('research_output, research_output_envsci', 'SCImago Journal & Country Rank, documents', 'https://www.scimagojr.com/countryrank.php',
     'pending' if not scimago else '2026-12-15', 'blocked for scripts (HTTP 403); save the Excel export to database/covariates_raw/ by hand'),
    ('entries_*, documents_*', 'This database (sds_impacts_meta_deduped_v2_iso3.csv), country-level entries only', '', '2026-12-15', 'documents = unique URL/DOI (else title)'),
]
with open(META, 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['columns', 'source', 'url', 'retrieved', 'note']); w.writerows(META_ROWS)
n_db = sum(1 for r in out if r['in_database'] == 'Y')
print(f'{len(out)} countries ({n_db} in the database, {len(out) - n_db} with zero entries); '
      f'income group for {sum(1 for r in out if r["wb_income_group"])}, internet for {sum(1 for r in out if r["internet_pct"] != "")}, '
      f'English official {sum(1 for r in out if r["english_official"] == "Y")}; research output {"present" if scimago else "PENDING (SCImago by hand)"}')
missing = [r['iso3'] for r in out if r['in_database'] == 'Y' and (not r['wb_income_group'] or r['internet_pct'] == '')]
print('database countries missing income or internet:', missing)
if scimago_unmatched:
    print(f'SCImago names not matched to ISO3 ({len(scimago_unmatched)}):', '; '.join(sorted(scimago_unmatched)))
