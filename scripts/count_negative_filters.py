"""
Records affected by each negative-keyword list (SI Table S4, removal counts).

Re-applies each list, as coded in its collection script, to the stage file it
ran on and compares with the next stage's file.

Output: manuscript/SI/TableS4_removal_counts.csv
"""
import collections, csv, glob, os, re
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
OUT_CSV = os.path.join(ROOT, 'manuscript', 'SI', 'TableS4_removal_counts.csv')
p = lambda *a: os.path.join(ROOT, *a)
rows = []


def add(list_name, source, stage, effect, n_in, n_hit, n_removed, note):
    rows.append({'List': list_name, 'Source': source, 'Stage': stage, 'Effect': effect,
                 'Records at stage': n_in, 'Records containing a term': n_hit,
                 'Records removed': n_removed, 'Note': note})


def top(counter, k=5):
    return ', '.join(f'{t} {n}' for t, n in counter.most_common(k))


# ---- Scopus: astronomy list, filtered_csv (in scope) -> split_by_category ----
SCOPUS_EX = ["mars", "martian", "moon", "lunar", "interplanetary", "cosmic dust",
             "extraterrestrial", "space dust", "astronomical"]  # georeferenced_impacts.py
files = [f for f in glob.glob(p('scopus_lit_search', 'filtered_csv', '**', '*.csv'), recursive=True)
         if 'weather_climate' not in f and 'cryosphere' not in f]
fc = pd.concat([pd.read_csv(f, dtype=str, keep_default_na=False) for f in files])
sc = pd.concat([pd.read_csv(f, dtype=str, keep_default_na=False)
                for f in glob.glob(p('scopus_lit_search', 'split_by_category', '*.csv'))])
fc['d'] = fc['DOI'].str.strip().str.lower()
kept = set(sc['DOI'].str.strip().str.lower()) - {''}
fc = fc[fc['d'] != ''].drop_duplicates('d')
text = fc[['Title', 'Abstract', 'Author Keywords', 'Index Keywords']].agg(' '.join, axis=1).str.lower()
sub = text.apply(lambda t: [k for k in SCOPUS_EX if k in t])
whole = text.apply(lambda t: [k for k in SCOPUS_EX if re.search(r'\b' + re.escape(k) + r'\b', t)])
removed = ~fc['d'].isin(kept)
hit = sub.str.len() > 0
add('EXCLUDE_KEYWORDS (astronomy)', 'Scopus', 'Astronomy filter + keyword scoring (2,879 → 2,756 DOIs)',
    'removal', len(fc), int(hit.sum()), int((hit & removed).sum()),
    f'{int(removed.sum())} DOIs removed at this stage in total, {int((removed & ~hit).sum())} without any list term '
    f'(keyword scoring); {int((hit & ~removed).sum())} DOIs containing a term were kept, so the list was not the only rule. '
    f'Substring matching: {int((hit & removed & (whole.str.len() == 0)).sum())} of the removals match only inside another word '
    f'(e.g. "marshes", "Hamoon"). Terms among removals: {top(collections.Counter(k for l in sub[removed] for k in l))}')

# ---- GDELT: keyword-pass negatives (global + per-impact), confidence penalty ----
g = {n: pd.read_csv(p(*f), dtype=str, keep_default_na=False) for n, f in [
    ('all', ('raw', 'gdelt_searches', 'gdelt_classified_final.csv')),
    ('sds', ('raw', 'gdelt_searches', 'gdelt_classified_final_sds_filtered.csv')),
    ('clf', ('news_searches', 'gdelt_classified_final_sds_filtered_classified_conf50_sdsfiltered_excluded.csv')),
    ('final', ('news_searches', 'gdelt_impacts_final_deduped.csv'))]}
has_neg = {k: int((v['negative_hits'] != '').sum()) for k, v in g.items()}
terms = collections.Counter(t.strip() for v in g['all']['negative_hits'] for t in v.split(',') if t.strip())
add('DEFAULT_NEGATIVE_KEYWORDS + per-impact Negative Keywords', 'GDELT', 'Provisional keyword pass (18,464 articles)',
    'confidence penalty (−2 per hit), not removal', len(g['all']), has_neg['all'], 0,
    f'Articles carrying a hit: {has_neg["sds"]} of {len(g["sds"])} after the SDS-term filter, {has_neg["clf"]} of {len(g["clf"])} '
    f'after the classifier, {has_neg["final"]} of {len(g["final"])} after the manual check. The recorded hits include per-impact terms '
    f'(air quality, pollution), so that column was applied in the run that produced the data, although the surviving script looks for a '
    f'differently named column. Substring matching inflates "rat" (e.g. in "rate"). Terms: {top(terms, 6)}')

# ---- GDELT: classifier exclusion list, SDS-filtered (3,455) -> classifier input ----
GDELT_EX = ['Sandstorm Gold', 'Gold Corp', 'Luna Gold', 'mining company', 'acquisition', 'merger',
            'stock price', 'share price', 'Gold Ltd', 'Gold Mines', 'Gold Resources', 'Gold Mining']  # classify_simple.py
s = g['sds']
ex = (s['text_preview'] + ' ' + s['title']).apply(lambda t: [k for k in GDELT_EX if re.search(k, t, re.I)])
retained_with = int((g['clf']['has_exclude'] == 'True').sum())
add('EXCLUDE_KEYWORDS (false positives)', 'GDELT', 'Before relevance classifier (3,455 articles)', 'removal',
    len(s), int((ex.str.len() > 0).sum()), int((ex.str.len() > 0).sum()),
    f'{retained_with} of the {len(g["clf"])} retained articles contain a term. '
    f'Terms (articles): {top(collections.Counter(k for l in ex for k in set(l)), 6)}')

# ---- YouTube: Mars list in discovery search ----
add('MARTIAN_KEYWORDS', 'YouTube', 'Discovery search (discovery_youtube.py)', 'removal', '', '', '',
    'Not applied to the final data: the discovery output (youtube_impacts_discovery.csv) is not in the file chain; '
    'the final YouTube data come from youtube_search_batch.py, which has no negative list.')

# ---- YouTube / TikTok title classification ----
add('per-impact Negative Keywords', 'YouTube, TikTok', 'Title / caption keyword classification', 'none found', '', '', '',
    'classify_youtube_by_title.py and merge_tiktok_init.py contain no negative-keyword step.')

with open(OUT_CSV, 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
for r in rows:
    print(f"{r['Source']:<14} {r['List'][:40]:<40} in={r['Records at stage']} hit={r['Records containing a term']} removed={r['Records removed']}")
print('->', os.path.relpath(OUT_CSV, ROOT))
