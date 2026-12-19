"""
Recount every number quoted in manuscript/manuscript_draft_v2_deduplicated.md
from database/sds_impacts_meta_deduped_v2.csv (working file) and write an old-vs-new table.

Output: manuscript/v2_recount_old_vs_new.csv
Prints the mismatches.
"""
import csv, collections, os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
META_CSV = os.path.join(ROOT, 'database', 'sds_impacts_meta_deduped_v2.csv')
PRE_CSV = os.path.join(ROOT, 'database', 'sds_impacts_meta.csv')
OUT_CSV = os.path.join(ROOT, 'manuscript', 'v2_recount_old_vs_new.csv')

SOURCE_GROUP = {
    'Scopus': 'Literature', 'ReliefWeb': 'Reports', 'GDELT': 'News',
    'YouTube': 'Social media', 'TikTok': 'Social media',
}
TYPES = ['Literature', 'Reports', 'News', 'Social media']
# Non-national place names present in the country column
REGIONS = {'Africa', 'Aral Sea', 'Caribbean', 'Gulf Coast', 'Middle East',
           'North Africa', 'North Atlantic'}
TERRITORIES = {'Hong Kong', 'Puerto Rico', 'Guadeloupe', 'U.S. Virgin Islands',
               'Palestine', 'French Guiana', 'Taiwan'}

with open(META_CSV, newline='', encoding='utf-8-sig') as f:
    rows = list(csv.DictReader(f))
with open(PRE_CSV, newline='', encoding='utf-8-sig') as f:
    pre_rows = list(csv.DictReader(f))
for r in rows:
    r['type'] = SOURCE_GROUP[r['source']]
    y = r['year'].strip()
    r['yr'] = int(float(y)) if y else None

N = len(rows)
pct = lambda a, b: round(100 * a / b, 1) if b else None
out = []


def add(section, claim, v2, new, note='', match=None):
    v2s, news = str(v2), str(new)
    if match is None:
        match = 'new' if v2s == 'not stated' else ('yes' if v2s == news else 'NO')
    out.append(dict(section=section, claim=claim, v2_value=v2s,
                    recount=news, match=match, note=note))


# ---- 3.1 overview ----
add('Abstract/3.1', 'Total entries', 1637, N)
src = collections.Counter(r['source'] for r in rows)
for s, v2n, v2p in [('Scopus', 1167, 71.3), ('GDELT', 211, 12.9), ('YouTube', 151, 9.2),
                    ('ReliefWeb', 65, 4.0), ('TikTok', 43, 2.6)]:
    add('3.1', f'{s} entries', v2n, src[s])
    add('3.1', f'{s} share %', v2p, pct(src[s], N))
typ = collections.Counter(r['type'] for r in rows)
for t, v2n, v2p in [('Literature', 1167, 71.3), ('News', 211, 12.9),
                    ('Social media', 194, 11.9), ('Reports', 65, 4.0)]:
    add('3.1', f'{t} entries', v2n, typ[t])
    add('3.1', f'{t} share %', v2p, pct(typ[t], N))
add('3.1', 'Duplicates removed', 155, len(pre_rows) - N)
add('2.6', 'Pre-dedup entries', 1792, len(pre_rows))
pre_src = collections.Counter(r['source'] for r in pre_rows)
removed = {s: pre_src[s] - src[s] for s in pre_src}
add('2.6', 'Removed duplicates concentrated in literature (Scopus removed / total removed)',
    'concentrated in literature', f"{removed.get('Scopus', 0)} of {len(pre_rows) - N}",
    'per source: ' + ', '.join(f'{k} {v}' for k, v in sorted(removed.items())),
    match='yes' if removed.get('Scopus', 0) > (len(pre_rows) - N) / 2 else 'NO')

years = [r['yr'] for r in rows if r['yr']]
add('Abstract/3.1', 'Year range', '1965–2026', f'{min(years)}–{max(years)}')
add('3.1', 'Entries with usable year', 1594, len(years))
add('3.1', 'Usable year %', 97.4, pct(len(years), N))

countries = {r['country'] for r in rows if r['country'].strip()}
nations = countries - REGIONS
add('Abstract/3.1', 'Unique countries or regions', 86, len(countries),
    f'includes {len(REGIONS & countries)} non-national regions ({", ".join(sorted(REGIONS & countries))})')
add('Abstract/3.1', 'Unique countries and territories (regions removed)', 86, len(nations),
    match='NO', note=f'v2 "86 countries and regions" counts regions as countries; of which territories/disputed: {", ".join(sorted(TERRITORIES & nations))}')
with_c = sum(1 for r in rows if r['country'].strip())
add('3.1', 'Entries with a country', 1254, with_c)
add('3.1', 'Entries with a country %', 76.6, pct(with_c, N))
add('3.1/4.4', 'Entries with no country', 383, N - with_c)
add('3.1/4.4', 'Entries with no country %', 23.4, pct(N - with_c, N))
region_n = sum(1 for r in rows if r['country'] in REGIONS)
add('3.1', 'Entries assigned to a non-national region (counted as "country" in v2)',
    'not stated', region_n)

# ---- 3.2 categories ----
cat = collections.Counter(r['category'] for r in rows)
for c, v2n, v2p in [('Human Health', 963, 58.8), ('Ecosystem Health', 226, 13.8),
                    ('Transportation and Safety', 151, 9.2), ('Infrastructure and Energy', 129, 7.9),
                    ('Socioeconomic Impacts', 87, 5.3), ('Agriculture and Food Systems', 64, 3.9),
                    ('Animal Health', 17, 1.0)]:
    add('Abstract/3.2', f'{c} entries', v2n, cat[c])
    add('Abstract/3.2', f'{c} share %', v2p, pct(cat[c], N))
add('3.2', 'Category counts sum', 1637, sum(cat.values()))
add('3.2', 'Human Health > other six combined', 'yes',
    'yes' if cat['Human Health'] > N - cat['Human Health'] else 'no',
    f"{cat['Human Health']} vs {N - cat['Human Health']}")
add('3.2', 'Human Health ÷ Animal Health', 57, round(cat['Human Health'] / cat['Animal Health']))

sub = collections.Counter(r['subcategory'] for r in rows)
add('Methods 2.1', 'Subcategories present', 30, len(sub))
ranked = sub.most_common()
v2_top = [('Respiratory Health', 279), ('Infectious Disease and Bioaerosols', 181),
          ('Mortality and Injury', 164), ('Toxic and Environmental Exposures', 152),
          ('Marine Ecosystems', 135)]
for i, (s, v2n) in enumerate(v2_top):
    add('3.2', f'Top-5 #{i + 1}: {s}', v2n, sub[s],
        '' if ranked[i][0] == s else f'recount rank {i + 1} is {ranked[i][0]} ({ranked[i][1]})')
for s, v2n in [('Marine Transportation', 4), ('Tourism and Heritage Infrastructure', 4),
               ('Food Safety', 3), ('Education', 3), ('Plant Disease', 2),
               ('Companion Animal Health', 1)]:
    add('3.2', f'Bottom-6: {s}', v2n, sub[s])
add('3.2', 'Top-5 subcategories in Human Health', 4,
    sum(1 for s, _ in ranked[:5] if any(r['category'] == 'Human Health' for r in rows if r['subcategory'] == s)))
add('3.2', 'Largest ÷ smallest subcategory', 279, round(ranked[0][1] / ranked[-1][1]))

# ---- 3.3 cross-source ----
by_ct = collections.defaultdict(collections.Counter)
for r in rows:
    by_ct[r['category']][r['type']] += 1
v2_t3 = {
    'Human Health': (77.3, 3.0, 11.7, 8.0), 'Ecosystem Health': (92.0, 0.0, 1.8, 6.2),
    'Transportation and Safety': (31.1, 3.3, 41.7, 23.8), 'Infrastructure and Energy': (65.1, 0.0, 14.0, 20.9),
    'Socioeconomic Impacts': (29.9, 33.3, 5.7, 31.0), 'Agriculture and Food Systems': (73.4, 1.6, 10.9, 14.1),
    'Animal Health': (64.7, 5.9, 5.9, 23.5),
}
for c, vals in v2_t3.items():
    n = sum(by_ct[c].values())
    for t, v in zip(TYPES, vals):
        add('3.3 Table 3', f'{c}: % {t}', v, pct(by_ct[c][t], n))
for t, v2p in [('Literature', 63.8), ('News', 53.6), ('Reports', 44.6), ('Social media', 39.7)]:
    add('Abstract/3.3', f'Human Health share of {t} entries %', v2p,
        pct(by_ct['Human Health'][t], typ[t]))
hh_shares = [by_ct['Human Health'][t] / typ[t] for t in TYPES]
add('3.3', 'HH dominance range (max ÷ min share)', 1.6, round(max(hh_shares) / min(hh_shares), 1))
add('3.3', 'Human Health largest category in every source type', 'yes',
    'yes' if all(max(by_ct, key=lambda c: by_ct[c][t]) == 'Human Health' for t in TYPES) else 'no')
for c, v2p in [('Transportation and Safety', 69), ('Socioeconomic Impacts', 70)]:
    n = sum(by_ct[c].values())
    add('5', f'{c}: % non-literature', v2p, round(100 * (n - by_ct[c]['Literature']) / n))
lr = typ['Literature'] + typ['Reports']
add('4.4', 'Literature + reports share of entries %', 75, round(100 * lr / N),
    'v2 ties this to English-only retrieval; GDELT/YouTube/TikTok queries were also English-only')

by_st = collections.defaultdict(collections.Counter)
for r in rows:
    by_st[r['subcategory']][r['type']] += 1
big = {s: c for s, c in by_st.items() if sum(c.values()) >= 15}
lit_share = sorted(big, key=lambda s: big[s]['Literature'] / sum(big[s].values()))
v2_low = ['Road Transportation', 'Community and Well-Being', 'Buildings and Infrastructure']
v2_high = ['Cardiovascular Health', 'Toxic and Environmental Exposures', 'Marine Ecosystems']
add('3.3', 'Three least literature-reliant subcategories (n ≥ 15)', '; '.join(v2_low),
    '; '.join(lit_share[:3]))
add('3.3', 'Three most literature-reliant subcategories (n ≥ 15)', '; '.join(sorted(v2_high)),
    '; '.join(sorted(lit_share[-3:])))
v2_sub = {
    'Road Transportation': (90, 21.1, None, 46.7, 31.1),
    'Community and Well-Being': (36, 22.2, 33.3, None, 38.9),
    'Buildings and Infrastructure': (17, 23.5, None, 29.4, 47.1),
    'Cardiovascular Health': (92, 96.7, None, None, None),
    'Toxic and Environmental Exposures': (152, 94.1, None, None, None),
    'Marine Ecosystems': (135, 93.3, None, None, None),
}
for s, (n2, *vals) in v2_sub.items():
    n = sum(by_st[s].values())
    add('3.3', f'{s}: n', n2, n)
    for t, v in zip(TYPES, vals):
        if v is not None:
            add('3.3/4.2', f'{s}: % {t}', v, pct(by_st[s][t], n))
for s, v2n in [('Road Transportation', 19), ('Community and Well-Being', 8),
               ('Buildings and Infrastructure', 4)]:
    add('3.3', f'{s}: literature-only count', v2n, by_st[s]['Literature'])

largest = {s: max(TYPES, key=lambda t: c[t]) for s, c in by_st.items()}
sm_lead = sorted(s for s, t in largest.items() if t == 'Social media')
add('3.3', 'Subcategories where social media is largest contributor',
    'Buildings and Infrastructure; Community and Well-Being; Environmental Justice', '; '.join(sm_lead))
add('3.3', 'Public Services: reports / total', '9 of 15',
    f"{by_st['Public Services']['Reports']} of {sum(by_st['Public Services'].values())}",
    f"largest contributor: {largest.get('Public Services')}")
add('4.2', 'Public Services: % reports', 60.0,
    pct(by_st['Public Services']['Reports'], sum(by_st['Public Services'].values())))
add('3.3', 'Road Transportation: news / total', '42 of 90',
    f"{by_st['Road Transportation']['News']} of {sum(by_st['Road Transportation'].values())}")

empty = sum(1 for s in sub for t in TYPES if by_st[s][t] == 0)
add('3.3/Fig 3', 'Empty subcategory × source-type cells', 38, empty)
add('3.3/Fig 3', 'Empty cells % of 120', 31.7, pct(empty, len(sub) * 4))
for t, v2n in [('Reports', 10), ('News', 18), ('Social media', 25), ('Literature', 29)]:
    add('3.3/Fig 3', f'Subcategories covered by {t}', v2n, sum(1 for s in sub if by_st[s][t]))
add('3.3', 'Subcategory missing from literature', 'Education',
    '; '.join(sorted(s for s in sub if by_st[s]['Literature'] == 0)))

# ---- 3.4 geography ----
cc = collections.Counter(r['country'] for r in rows if r['country'].strip())
top3 = sum(cc[c] for c in ['United States', 'China', 'Iran'])
add('3.4', 'US + China + Iran entries', 594, top3)
add('3.4', 'US + China + Iran % of geolocated', 47.4, pct(top3, with_c))
for c, v2n in [('United States', 295), ('China', 152), ('Iran', 147), ('Japan', 47),
               ('India', 46), ('Australia', 45), ('Taiwan', 41), ('Iraq', 38), ('Spain', 36),
               ('Kuwait', 35), ('Israel', 26), ('Greece', 25), ('Saudi Arabia', 24)]:
    add('3.4', f'{c} entries', v2n, cc[c])
ranked_c = [c for c, _ in cc.most_common(13)]
add('3.4', 'Top-13 country order', 'US, China, Iran, Japan, India, Australia, Taiwan, Iraq, Spain, Kuwait, Israel, Greece, Saudi Arabia',
    ', '.join(ranked_c).replace('United States', 'US'))
for c in ['Chad', 'Niger', 'Mali', 'Mauritania', 'Burkina Faso']:
    add('3.4', f'{c} entries (v2: "single digits or not at all")', '<10', cc[c],
        match='yes' if cc[c] < 10 else 'NO')

# ---- 3.5 temporal ----
w = sum(1 for y in years if 1990 <= y <= 2025)
add('3.5/Fig 4', 'Entries dated 1990–2025', 1497, w)
add('3.5', '1990–2025 % of dated', 93.9, pct(w, len(years)))
add('3.5', 'Entries dated 2026', 84, sum(1 for y in years if y == 2026))
add('3.5', 'Entries dated before 1990', 'not stated', sum(1 for y in years if y < 1990))
gd = [r['yr'] for r in rows if r['source'] == 'GDELT' and r['yr']]
add('3.5', 'GDELT earliest year (v2 says query window begins 2015-01-01)', 2015, min(gd),
    'HANDOFF: GDELT dates April 2017 – July 2026')

# ---- 2.6 multi-label ----
title_subs = collections.defaultdict(set)
for r in rows:
    title_subs[r['title']].add(r['subcategory'])
add('2.6', 'Titles with ≥ 2 distinct subcategories', 106,
    sum(1 for v in title_subs.values() if len(v) >= 2))
add('2.6', 'Unique titles (source documents, approx.)', 'not stated', len(title_subs))

# ---- Methods numbers that come from pipeline files, not the final database ----
# Checked against HANDOFF.md "Verified facts" (2026-10-29) and database/VERIFY_findings_from_data.md
PIPE = 'not in final CSV'
add('2.2', 'GDELT access method', 'GKG via BigQuery; DOC 2.0 API not used', 'DOC 2.0 API', 'HANDOFF: GKG pull was an unused test', 'NO')
add('2.2', 'GDELT search terms', '7 terms incl. blowing dust, dust plume, desert dust',
    'dust storm, sandstorm, sand storm, haboob', 'HANDOFF', 'NO')
add('2.2', 'YouTube query design', 'sector × SDS term × ISO 3166-1 country; 3,744 queries',
    '2 terms × 16 places × 119 impacts; 1,670 combinations returned results', 'HANDOFF', 'NO')
add('2.2', 'YouTube raw result rows', '29,810', '29,975 raw (29,810 rows after cleaning, 12,784 unique)', 'README / HANDOFF', 'NO')
add('4.4', 'YouTube screened to', '1,365 of 12,580 (10.9%)', '553 (title score ≥ 2 + causality filter) → 539 checked → 129',
    'HANDOFF; 553 = 4.4% of 12,580', 'NO')
add('4.4', 'Retrieval multilingual for news and social media', 'yes', 'no: English-only queries everywhere',
    'HANDOFF: drop the 13-language claim', 'NO')
add('2.4', 'LLM changed news subcategory', '68.3% (136/199)', PIPE,
    'VERIFY_findings: computed on 199 matched news records, not the 216 LLM-pass / 211 final; state the denominator', 'check')
add('2.4', 'LLM changed YouTube subcategory', '54.3% (82/151)', PIPE, 'VERIFY_findings', 'check')
add('2.4', 'News model confidence High/Medium/Low', '166/47/8', PIPE,
    'sums to 221, not 216 LLM-pass or 211 final entries; state which file', 'check')
add('2.5', 'News geolocation confidence High/Med/Low/none', '170/24/14/13', PIPE,
    'sums to 221; same denominator issue', 'check')

with open(OUT_CSV, 'w', newline='', encoding='utf-8') as f:
    wr = csv.DictWriter(f, fieldnames=list(out[0]))
    wr.writeheader()
    wr.writerows(out)

bad = [o for o in out if o['match'] != 'yes']
print(f'{len(out)} claims checked, {len(bad)} differ or need a check -> {os.path.relpath(OUT_CSV, ROOT)}')
for o in bad:
    print(f"[{o['section']}] {o['claim']}: v2 {o['v2_value']} | recount {o['recount']}"
          + (f"  ({o['note']})" if o['note'] else ''))
