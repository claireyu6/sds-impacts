"""Count ReliefWeb website search hits for candidate queries and check coverage of the 45 stored reports.

Run 2026-10-29 because the API now requires an approved appname (403 without one).
Usage: python3 reliefweb_count_check.py gov_searches/reliefweb_sds_reports.csv gov_searches/reliefweb_count_check_<date>.json
"""
import csv, re, sys, time, urllib.parse, urllib.request, json

STORED = sys.argv[1]
OUT = sys.argv[2]
CUTOFF = '2026-07-15'  # searches finished 2026-07-15
QUERIES = {
    'A': '"dust storm"',
    'B': '"dust storm" OR sandstorm OR "sand storm"',
    'C': '"dust storm" OR sandstorm OR "sand storm" OR haboob OR "sand and dust storm" OR "dust storms" OR sandstorms',
}

stored = {re.sub(r'[a-z]$', '', r['report_id']) for r in csv.DictReader(open(STORED, encoding='utf-8-sig'))}  # 348976a/b = one report split
art = re.compile(r'<article[^>]*data-id="(\d+)"(.*?)</article>', re.S)
tm = re.compile(r'<time datetime="([0-9-]{10})')
res = {}
for key, q in QUERIES.items():
    hits, page = {}, 0
    while True:
        url = 'https://reliefweb.int/updates?' + urllib.parse.urlencode({'search': q, 'page': page})
        html = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (research count check)'}), timeout=60).read().decode('utf-8', 'replace')
        if page == 0:
            m = re.search(r'Showing [\d,]+ - [\d,]+ of ([\d,]+) results', html)
            total = int(m.group(1).replace(',', '')) if m else None
        found = art.findall(html)
        if not found:
            break
        for nid, body in found:
            d = tm.findall(body)
            hits[nid] = d[0] if d else ''  # first <time> is the posted date
        page += 1
        time.sleep(1.5)
    before = {k for k, d in hits.items() if d and d <= CUTOFF}
    res[key] = dict(query=q, site_total=total, scraped=len(hits), dated_on_or_before_cutoff=len(before),
                    stored_found=len(stored & set(hits)), stored_missing=sorted(stored - set(hits)), ids=sorted(hits))
    print(key, json.dumps({k: v for k, v in res[key].items() if k != 'ids'}), flush=True)
json.dump(res, open(OUT, 'w'), indent=1)
