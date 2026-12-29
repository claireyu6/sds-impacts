"""
Apply clear-cut country/coordinate corrections found by map_country_iso3.py to
database/sds_impacts_meta_deduped.csv and write a new version.

Only errors that the title or the database itself settles are fixed. Replacement
coordinates are ones the database already uses for that place. Ambiguous flags
stay in database/iso3_review_flags.csv for manual review.

Outputs (the canonical file is not modified):
  database/sds_impacts_meta_deduped_v2.csv
  database/geo_corrections_log.csv   one row per changed entry
"""
import csv, os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
IN_CSV = os.path.join(ROOT, 'database', 'sds_impacts_meta_deduped.csv')
OUT_CSV = os.path.join(ROOT, 'database', 'sds_impacts_meta_deduped_v2.csv')
LOG_CSV = os.path.join(ROOT, 'database', 'geo_corrections_log.csv')

# (title starts with, current country, current lat, expected rows, changes, reason)
FIXES = [
    ('Montana highway vehicle pileup', 'Spain', '47.3752671', 1,
     {'country': 'United States'},
     'Title and coordinates are Montana, USA'),
    ('Riding through a dust storm, Can\'t see', 'United States', '34.2744', 1,
     {'longitude': '-111.6602'},
     'Longitude sign flipped (point fell in China); 34.2744, -111.6602 is used by 18 other US entries'),
    ('Dust Storm in Village | Rural Life of Punjab Pakistan', 'Pakistan', '50.1821204', 1,
     {'latitude': '30.38', 'longitude': '69.35'},
     'Coordinates were in Belgium; replaced with the Pakistan point used for other Pakistan entries'),
    ('Gran Canaria sandstorm causes airport closures', 'Spain', '54.7023545', 1,
     {'latitude': '28.29', 'longitude': '-16.63'},
     'Coordinates were in the UK; replaced with the Canary Islands point used for other Canary Islands entries'),
    ('Delhi Building Collapse', 'India', '31.5525905', 2,
     {'latitude': '28.6448', 'longitude': '77.216721'},
     'Coordinates were Lahore, Pakistan; replaced with the Delhi point used by another YouTube entry'),
    ('Burden of fine air pollution on mortality in the desert climate of Kuwait', 'Kuwait', '29.35', 1,
     {'latitude': '29.31', 'longitude': '47.48'},
     'Point fell in Iraq; replaced with the Kuwait point used by 26 other Kuwait entries'),
    ('Calls for action as South African communities', 'North Africa', '-29.25353', 1,
     {'country': 'South Africa'},
     'Title and coordinates are South Africa'),
    ('Mass Evacuation in Dubai', 'Middle East', '25.0742823', 1,
     {'country': 'United Arab Emirates'},
     'Title and coordinates are Dubai, UAE'),
    ('How Saharan dust impacts tropical development', '', '0.0', 1,
     {'latitude': '', 'longitude': ''},
     '0, 0 is a null placeholder, not a location'),
    # decisions by C. Yu, 2026-10-29, on database/iso3_review_flags_v2.csv
    ('Desert Dust Storms and Associated Human Health Effects', 'Greece', '35.1856', 5,
     {'country': 'Cyprus'},
     'Coordinates are Nicosia; relabelled Cyprus (C. Yu review)'),
    ('Ep 91', 'Spain', '54.7023545', 1,
     {'country': 'Chad', 'latitude': '23.42', 'longitude': '25.66'},
     'Title names a Sahara Desert dust storm; assigned to Chad with the Sahara point already used in the database (C. Yu review)'),
    ("Villager's Cultural Expedition Turns Wild with a Saudi Sandstorm Twist", 'Saudi Arabia', '', 1,
     {'latitude': '23.885942', 'longitude': '45.079162'},
     'No coordinates; Saudi Arabia centroid supplied by C. Yu'),
    ('Humans linked to dust cloud damage', 'United States', '-37.5', 1,
     {'latitude': '37.5', 'longitude': '-110.0'},
     'Both signs flipped (point was in the Indian Ocean); video is about the Colorado Plateau (checked by C. Yu)'),
    # decision by C. Yu, 2026-12-19 (found as a stray point on the Oceania regional map)
    ("Dust not settling on Northland's rural roads", 'Philippines', '15.2678', 1,
     {'country': 'New Zealand', 'latitude': '-35.5', 'longitude': '174.0'},
     'Northland is a region of New Zealand, not the Philippines; approximate Northland region point (C. Yu decision)'),
]

with open(IN_CSV, newline='', encoding='utf-8-sig') as f:
    reader = csv.DictReader(f)
    fields = reader.fieldnames
    rows = list(reader)

log = []
for prefix, country, lat, expected, changes, reason in FIXES:
    hits = [r for r in rows if r['title'].startswith(prefix)
            and r['country'] == country and r['latitude'] == lat]
    if len(hits) != expected:
        raise SystemExit(f'{prefix!r}: expected {expected} rows, found {len(hits)}')
    for r in hits:
        for k, v in changes.items():
            log.append(dict(title=r['title'], source=r['source'], subcategory=r['subcategory'],
                            field=k, old=r[k], new=v, reason=reason))
            r[k] = v

# entries that are not SDS impacts, removed after review
REMOVE = [('https://www.youtube.com/watch?v=X12zCqci49M', 1,
           'Heart attack symptoms at 19,000 ft are about altitude and cycling, not dust (C. Yu, 2026-12-29)')]
for url, expected, reason in REMOVE:
    hits = [r for r in rows if r['doi_url'] == url]
    if len(hits) != expected:
        raise SystemExit(f'{url}: expected {expected} rows, found {len(hits)}')
    for r in hits:
        log.append(dict(title=r['title'], source=r['source'], subcategory=r['subcategory'], field='(entry)', old='kept', new='removed', reason=reason))
        rows.remove(r)

with open(OUT_CSV, 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(rows)
with open(LOG_CSV, 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(log[0]))
    w.writeheader()
    w.writerows(log)

print(f'{len(rows)} rows; {len({(l["title"], l["subcategory"]) for l in log})} entries changed, '
      f'{len(log)} field edits -> {os.path.relpath(OUT_CSV, ROOT)}')
