"""
Exact dates for non-literature entries, for the daily dust-event timing test
(documentation vs WMO dust-event days). Scopus has publication years only and is left out.

Joins on the entry URL (doi_url) in the working file:
  GDELT     seendate (first seen by GDELT)        news_searches/gdelt_impacts_llm_reclassified.csv,
                                                  fallback raw/gdelt_searches/gdelt_classified_final.csv
  TikTok    video creation time                   raw TikTok pulls (date / createTimeISO), fallback the
                                                  timestamp encoded in the video ID (top 32 bits = Unix seconds)
  ReliefWeb report date                           gov_searches/reliefweb_sds_reports.csv
  YouTube   upload date                           not captured by the pipeline (flat yt-dlp search); fetched
                                                  afterwards by scripts/collection/youtube/fetch_upload_dates.py

Output: database/event_dates_nonliterature.csv (one row per non-literature entry)
"""
import csv, datetime as dt, glob, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
p = lambda *a: os.path.join(ROOT, *a)
META_CSV = p('database', 'sds_impacts_meta_deduped_v2.csv')
OUT_CSV = p('database', 'event_dates_nonliterature.csv')


def read(path):
    with open(path, newline='', encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def iso(s):
    """Normalise the date formats in the stage files to YYYY-MM-DD."""
    s = s.strip()
    if re.fullmatch(r'\d{8}T\d{6}Z', s) or re.fullmatch(r'\d{8}', s):
        return f'{s[:4]}-{s[4:6]}-{s[6:8]}'
    m = re.match(r'(\d{4}-\d{2}-\d{2})', s)
    if m:
        return m.group(1)
    if re.fullmatch(r'\d{9,10}', s):
        return dt.datetime.fromtimestamp(int(s), dt.timezone.utc).strftime('%Y-%m-%d')
    return ''


gdelt = {}
for f in [p('raw', 'gdelt_searches', 'gdelt_classified_final.csv'), p('news_searches', 'gdelt_impacts_llm_reclassified.csv')]:
    for r in read(f):  # later file wins
        if iso(r['seendate']):
            gdelt[r['url'].strip()] = iso(r['seendate'])

tiktok = {}
for f in sorted(glob.glob(p('raw', 'tiktok_searches', '*.csv'))) + sorted(glob.glob(p('social_media', 'tiktok_working', '*.csv'))):
    for r in read(f):
        vid = (r.get('video_id') or r.get('id') or '').strip()
        d = next((iso(r[c]) for c in ('createTimeISO', 'created_at', 'date', 'createTime') if r.get(c) and iso(r[c])), '')
        if vid and d:
            tiktok.setdefault(vid, d)

youtube = {}
yt_csv = p('social_media', 'youtube_working', 'youtube_upload_dates.csv')
if os.path.exists(yt_csv):
    youtube = {r['url']: r['upload_date'] for r in read(yt_csv) if r['status'] == 'ok'}

relief = {}
for r in read(p('gov_searches', 'reliefweb_sds_reports.csv')):
    nid = re.sub(r'[a-z]$', '', r['report_id'])
    if iso(r['date']):
        relief[nid] = iso(r['date'])

out, n = [], {}
for r in read(META_CSV):
    src = r['source']
    if src == 'Scopus':
        continue
    url, date, kind, how = r['doi_url'].strip(), '', '', ''
    if src == 'GDELT':
        date, kind, how = gdelt.get(url, ''), 'first seen by GDELT', 'seendate'
    elif src == 'TikTok':
        vid = url.rstrip('/').split('/')[-1]
        kind = 'video creation'
        if vid in tiktok:
            date, how = tiktok[vid], 'scraper timestamp'
        elif vid.isdigit():
            date, how = dt.datetime.fromtimestamp(int(vid) >> 32, dt.timezone.utc).strftime('%Y-%m-%d'), 'decoded from video ID'
    elif src == 'ReliefWeb':
        date, kind, how = relief.get(url.rstrip('/').split('/')[-1], ''), 'report date', 'ReliefWeb date field'
    elif src == 'YouTube':
        date, kind = youtube.get(url, ''), 'upload date'
        how = 'yt-dlp metadata (fetched 2026-10-30)' if date else 'unavailable (removed or private)'
    year_ok = '' if not date or not r['year'] else str(int(float(r['year'])) == int(date[:4]))
    out.append({'source': src, 'title': r['title'], 'url': url, 'subcategory': r['subcategory'],
                'country': r['country'], 'date': date, 'date_type': kind, 'date_from': how,
                'database_year': r['year'][:4], 'year_matches_date': year_ok})
    n.setdefault(src, [0, 0])[0 if date else 1] += 1

with open(OUT_CSV, 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(out[0]))
    w.writeheader()
    w.writerows(out)
for src, (have, miss) in n.items():
    print(f'{src:<10} dated {have:>4}, missing {miss:>4}')
mism = [o for o in out if o['year_matches_date'] == 'False']
print(f'{len(mism)} entries whose database year differs from the exact date; '
      + ', '.join(sorted({o["source"] for o in mism})) if mism else 'all database years match')
print('->', os.path.relpath(OUT_CSV, ROOT))
