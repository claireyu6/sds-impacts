"""
Fetch upload dates for the YouTube videos in the working database (the flat search
used for collection did not return them). Metadata only, no downloads; resumable.

Output: social_media/youtube_working/youtube_upload_dates.csv  (url, upload_date, status, fetched_at)
"""
import csv, datetime as dt, os, random, time
from pathlib import Path as _Path
import yt_dlp

ROOT = _Path(__file__).resolve().parents[3]  # summer_26/
META_CSV = ROOT / 'database' / 'sds_impacts_meta_deduped_v2.csv'
OUT_CSV = ROOT / 'social_media' / 'youtube_working' / 'youtube_upload_dates.csv'

with open(META_CSV, newline='', encoding='utf-8-sig') as f:
    urls = sorted({r['doi_url'].strip() for r in csv.DictReader(f) if r['source'] == 'YouTube'})
done = {}
if OUT_CSV.exists():
    with open(OUT_CSV, newline='', encoding='utf-8') as f:
        done = {r['url']: r for r in csv.DictReader(f) if r['status'] == 'ok'}
todo = [u for u in urls if u not in done]
print(f'{len(urls)} videos, {len(done)} already fetched, {len(todo)} to fetch')

opts = {'quiet': True, 'no_warnings': True, 'skip_download': True, 'noplaylist': True}
rows = list(done.values())
with yt_dlp.YoutubeDL(opts) as ydl:
    for i, url in enumerate(todo, 1):
        try:
            info = ydl.extract_info(url, download=False)
            d = info.get('upload_date') or ''
            rows.append({'url': url, 'upload_date': f'{d[:4]}-{d[4:6]}-{d[6:]}' if d else '',
                         'status': 'ok' if d else 'no date', 'fetched_at': dt.date.today().isoformat()})
        except Exception as e:  # removed, private, region-blocked
            rows.append({'url': url, 'upload_date': '', 'status': f'error: {str(e)[:120]}',
                         'fetched_at': dt.date.today().isoformat()})
        if i % 10 == 0:
            print(f'  {i}/{len(todo)}', flush=True)
        time.sleep(random.uniform(1.5, 3.0))

with open(OUT_CSV, 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=['url', 'upload_date', 'status', 'fetched_at'])
    w.writeheader()
    w.writerows(rows)
ok = sum(r['status'] == 'ok' for r in rows)
print(f'{ok} of {len(urls)} dated -> {OUT_CSV.relative_to(ROOT)}')
