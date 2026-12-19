"""
Map the `country` column of database/sds_impacts_meta_deduped.csv to ISO 3166-1
alpha-3 codes, flag territories / disputed units / non-national regions, and
check each entry's coordinates against Natural Earth 110m country polygons.

Run with a Python that has geopandas (e.g. /opt/miniconda3/bin/python3).

Usage: map_country_iso3.py [input csv in database/, default sds_impacts_meta_deduped_v2.csv (working file)]

Outputs (new files; the input database is not modified), for input <stem>.csv:
  database/country_iso3_lookup[_tag].csv  one row per country name
  database/<stem>_iso3.csv                database + iso3 columns
  database/iso3_review_flags[_tag].csv    entries that need a decision
where tag is the stem minus "sds_impacts_meta_deduped_" (none for the default input).
"""
import collections, os, sys
import geopandas as gpd
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
DB_DIR = os.path.join(ROOT, 'database')
IN_NAME = sys.argv[1] if len(sys.argv) > 1 else 'sds_impacts_meta_deduped_v2.csv'
STEM = os.path.splitext(os.path.basename(IN_NAME))[0]
TAG = '' if STEM == 'sds_impacts_meta_deduped' else '_' + STEM.replace('sds_impacts_meta_deduped_', '')
META_CSV = os.path.join(DB_DIR, os.path.basename(IN_NAME))
WORLD = os.path.join(HERE, '_cache', 'world.geojson')
OUT_LOOKUP = os.path.join(DB_DIR, f'country_iso3_lookup{TAG}.csv')
OUT_DB = os.path.join(DB_DIR, f'{STEM}_iso3.csv')
OUT_FLAGS = os.path.join(DB_DIR, f'iso3_review_flags{TAG}.csv')

# name in database -> (iso3, unit_type, sovereign_iso3, note)
S = 'sovereign'
ISO3 = {
    'Afghanistan': ('AFG', S), 'Algeria': ('DZA', S), 'Argentina': ('ARG', S),
    'Australia': ('AUS', S), 'Bahrain': ('BHR', S), 'Barbados': ('BRB', S),
    'Belarus': ('BLR', S), 'Benin': ('BEN', S), 'Brazil': ('BRA', S),
    'Burkina Faso': ('BFA', S), 'Cameroon': ('CMR', S), 'Canada': ('CAN', S),
    'Cape Verde': ('CPV', S, '', 'ISO name: Cabo Verde'), 'Chad': ('TCD', S),
    'Chile': ('CHL', S), 'China': ('CHN', S), 'Cyprus': ('CYP', S),
    'Ecuador': ('ECU', S), 'Egypt': ('EGY', S), 'France': ('FRA', S),
    'Germany': ('DEU', S), 'Ghana': ('GHA', S), 'Greece': ('GRC', S),
    'Grenada': ('GRD', S), 'Hungary': ('HUN', S), 'Iceland': ('ISL', S),
    'India': ('IND', S), 'Iran': ('IRN', S), 'Iraq': ('IRQ', S), 'Israel': ('ISR', S),
    'Italy': ('ITA', S), 'Japan': ('JPN', S), 'Jordan': ('JOR', S),
    'Kazakhstan': ('KAZ', S), 'Kenya': ('KEN', S), 'Kuwait': ('KWT', S),
    'Kyrgyzstan': ('KGZ', S), 'Lebanon': ('LBN', S), 'Mali': ('MLI', S),
    'Mauritania': ('MRT', S), 'Mexico': ('MEX', S), 'Monaco': ('MCO', S),
    'Mongolia': ('MNG', S), 'Morocco': ('MAR', S), 'Namibia': ('NAM', S),
    'New Zealand': ('NZL', S), 'Niger': ('NER', S), 'Nigeria': ('NGA', S),
    'North Korea': ('PRK', S), 'Pakistan': ('PAK', S), 'Paraguay': ('PRY', S),
    'Philippines': ('PHL', S), 'Poland': ('POL', S), 'Portugal': ('PRT', S),
    'Qatar': ('QAT', S), 'Russia': ('RUS', S), 'Saudi Arabia': ('SAU', S),
    'Senegal': ('SEN', S), 'Serbia': ('SRB', S), 'Somalia': ('SOM', S),
    'South Africa': ('ZAF', S), 'South Korea': ('KOR', S), 'Spain': ('ESP', S),
    'Sudan': ('SDN', S), 'Syria': ('SYR', S), 'Tajikistan': ('TJK', S),
    'Turkey': ('TUR', S, '', 'ISO name: Türkiye'), 'Ukraine': ('UKR', S),
    'United Arab Emirates': ('ARE', S), 'United States': ('USA', S),
    'Uzbekistan': ('UZB', S), 'Yemen': ('YEM', S),
    # territories and disputed units: own ISO3, plus the sovereign for roll-ups
    'Hong Kong': ('HKG', 'territory', 'CHN', 'SAR of China'),
    'Puerto Rico': ('PRI', 'territory', 'USA', 'US territory'),
    'U.S. Virgin Islands': ('VIR', 'territory', 'USA', 'US territory'),
    'Guadeloupe': ('GLP', 'territory', 'FRA', 'French overseas department'),
    'French Guiana': ('GUF', 'territory', 'FRA', 'French overseas department'),
    'Palestine': ('PSE', 'disputed', '', 'UN observer state'),
    'Taiwan': ('TWN', 'disputed', '', 'ISO lists as Taiwan, Province of China'),
    # non-national regions: no ISO3
    'Africa': ('', 'region', '', 'continent'),
    'North Africa': ('', 'region', '', 'subregion'),
    'Middle East': ('', 'region', '', 'subregion'),
    'Caribbean': ('', 'region', '', 'subregion'),
    'Aral Sea': ('', 'region', '', 'spans KAZ and UZB'),
    'Gulf Coast': ('', 'region', '', 'ambiguous (US Gulf Coast or Persian Gulf)'),
    'North Atlantic': ('', 'region', '', 'ocean'),
}


def lookup(name):
    v = ISO3[name]
    iso3, kind = v[0], v[1]
    sov = (v[2] if len(v) > 2 else '') or (iso3 if kind in (S, 'disputed') else '')
    note = v[3] if len(v) > 3 else ''
    return iso3, kind, sov, note


df = pd.read_csv(META_CSV, dtype=str, keep_default_na=False, encoding='utf-8-sig')
names = sorted(n for n in df['country'].unique() if n.strip())
unmatched = [n for n in names if n not in ISO3]

df['iso3'], df['unit_type'], df['sovereign_iso3'] = '', '', ''
for i, n in df['country'].items():
    if n in ISO3:
        iso3, kind, sov, _ = lookup(n)
        df.at[i, 'iso3'], df.at[i, 'unit_type'], df.at[i, 'sovereign_iso3'] = iso3, kind, sov
    elif n.strip():
        df.at[i, 'unit_type'] = 'unmatched'

# ---- coordinate check against Natural Earth 110m ----
world = gpd.read_file(WORLD)[['ADM0_A3', 'ISO_A3_EH', 'geometry']]
world['ne_iso3'] = world['ISO_A3_EH'].where(world['ISO_A3_EH'] != '-99', world['ADM0_A3'])
# NE splits Northern Cyprus (CYN) out; Nicosia sits on the line, so count it as Cyprus
world['ne_iso3'] = world['ne_iso3'].replace({'CYN': 'CYP'})
world = world.to_crs(3857)
has_xy = (df['latitude'] != '') & (df['longitude'] != '')
pts = gpd.GeoDataFrame(
    df.loc[has_xy, []],
    geometry=gpd.points_from_xy(df.loc[has_xy, 'longitude'].astype(float),
                                df.loc[has_xy, 'latitude'].astype(float)),
    crs=4326).to_crs(3857)
# nearest polygon within 50 km catches coastal points that fall just offshore at 110m
hit = gpd.sjoin_nearest(pts, world[['ne_iso3', 'geometry']], how='left',
                        max_distance=50_000, distance_col='dist_m')
hit = hit[~hit.index.duplicated()]
df['coord_iso3'] = ''
df.loc[hit.index, 'coord_iso3'] = hit['ne_iso3'].fillna('')
ne_codes = set(world['ne_iso3'])


# Entries checked by hand (C. Yu, 2026-10-29) whose label is kept although the point falls elsewhere
REVIEWED_OK = (
    'Long-range transported bacteria perturbing airborne bacterial diversity',  # India; point on Bhutan border
    "Sandstorm worsens hardship for Gaza's displaced residents",                # Palestine; NE 110m puts Gaza in Israel
    'Ep 91',                                                                    # Chad; Sahara point lies outside Chad
)


def check(r):
    if r['latitude'] == '' or r['longitude'] == '':
        return 'no coordinates' if r['country'] else ''
    if not r['country']:
        return 'general region (no country)'
    if r['title'].startswith(REVIEWED_OK):
        return 'ok (reviewed)'
    if r['unit_type'] == 'region':
        return 'region'
    if r['iso3'] not in ne_codes:
        return 'not checkable (unit not in NE 110m)'
    if r['coord_iso3'] == '':
        # coastal/island points beyond the coarse 1:110m coastline; labels kept after review (C. Yu, 2026-10-29)
        return 'offshore (reviewed)'
    if r['coord_iso3'] in (r['iso3'], r['sovereign_iso3']):
        return 'ok'
    return 'MISMATCH'


df['coord_check'] = df.apply(check, axis=1)
df.loc[df['coord_check'] == 'general region (no country)', 'unit_type'] = 'general region'
df.to_csv(OUT_DB, index=False)

# ---- lookup table ----
cnt = collections.Counter(df['country'])
chk = df.groupby('country')['coord_check'].agg(lambda s: dict(collections.Counter(s)))
lk = []
for n in names:
    iso3, kind, sov, note = lookup(n) if n in ISO3 else ('', 'unmatched', '', '')
    c = chk.get(n, {})
    lk.append(dict(country=n, iso3=iso3, unit_type=kind, sovereign_iso3=sov,
                   n_entries=cnt[n], coord_ok=c.get('ok', 0),
                   coord_mismatch=c.get('MISMATCH', 0), note=note))
pd.DataFrame(lk).to_csv(OUT_LOOKUP, index=False)

flags = df[df['coord_check'].isin(['MISMATCH', 'no coordinates'])
           | (df['unit_type'] == 'unmatched')]
flags = flags[['title', 'source', 'country', 'iso3', 'unit_type', 'latitude', 'longitude',
               'coord_iso3', 'coord_check', 'subcategory', 'doi_url']]
flags.sort_values(['coord_check', 'country']).to_csv(OUT_FLAGS, index=False)

print(f'{len(names)} names: {sum(1 for x in lk if x["unit_type"] == S)} sovereign, '
      f'{sum(1 for x in lk if x["unit_type"] == "territory")} territory, '
      f'{sum(1 for x in lk if x["unit_type"] == "disputed")} disputed, '
      f'{sum(1 for x in lk if x["unit_type"] == "region")} region, unmatched: {unmatched or "none"}')
print('coord_check:', dict(collections.Counter(df['coord_check'])))
print(f'{len(flags)} entries flagged -> {os.path.relpath(OUT_FLAGS, ROOT)}')
