"""
Zenodo package draft (task 16). Writes zenodo_staging/ from the working file; nothing else changes.

  sds_impacts_database.csv / .geojson   one row per impact record; for GDELT, YouTube and TikTok the
                                         title is removed and only the URL + platform id are kept
  codebook.csv                           one row per column: name, type, meaning, allowed values
  taxonomy_TableS1.csv                   copy of manuscript/SI/TableS1_taxonomy_direction.csv
  README.md, LICENSE_suggestion.md
"""
import csv, json, os, re, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
SRC = os.path.join(ROOT, 'database', 'sds_impacts_meta_deduped_v2_iso3.csv')
OUT = os.path.join(ROOT, 'zenodo_staging')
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


with open(SRC, newline='', encoding='utf-8-sig') as f:
    rows = list(csv.DictReader(f))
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
    ('record_id', 'integer', 'Row identifier in this release', '1–1637'),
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
    ('year', 'integer', 'Publication or posting year (TikTok records carry no year in this release)', '1965–2026 or empty'),
]
with open(os.path.join(OUT, 'codebook.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['column', 'type', 'meaning', 'allowed_values']); w.writerows(CODEBOOK)
shutil.copy(os.path.join(ROOT, 'manuscript', 'SI', 'TableS1_taxonomy_direction.csv'), os.path.join(OUT, 'taxonomy_TableS1.csv'))
open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8').write(f"""# Global multi-source database of sand and dust storm (SDS) impacts — draft release

{len(out):,} impact records from {len(docs):,} source documents (Scopus literature, ReliefWeb reports, GDELT news,
YouTube and TikTok videos), classified into 7 categories and 30 subcategories and geolocated where possible.
An impact record is one source document × subcategory × location.

Files
- `sds_impacts_database.csv` — all records; `sds_impacts_database.geojson` — the {len(feats):,} records with coordinates
- `codebook.csv` — column definitions and allowed values
- `taxonomy_TableS1.csv` — the taxonomy with specific impacts, direction of effect and record counts

Platform content: for GDELT, YouTube and TikTok records only the URL and platform identifier are released, not
titles, descriptions, captions or media. Retrieve content from the platform if needed.

Searches ran 16 June – 15 July 2026. See the paper (Methods 2.1–2.6, Table 1, Fig. 2) for the pipeline.
Citation: [paper citation and DOI]. Licence: see LICENSE_suggestion.md.
""")
open(os.path.join(OUT, 'LICENSE_suggestion.md'), 'w', encoding='utf-8').write("""# Licence suggestion

- Data (CSV, GeoJSON, codebook, taxonomy): CC BY 4.0 — reuse with attribution; the common choice on Zenodo.
- Code (separate GitHub release): MIT.
Check before choosing: Scopus metadata terms (titles of literature records are included) and the WMO dataset's
licence, if any derived exposure values are added. Platform content is already excluded.
""")
print(f'{len(out)} records, {len(docs)} documents, {len(feats)} with coordinates -> zenodo_staging/ '
      f'({sum(1 for r in out if r["source"] in PLATFORM)} platform titles removed)')
