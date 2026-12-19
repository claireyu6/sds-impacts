"""
Summary statistics for summer_26/database/sds_impacts_meta_deduped_v2.csv, plus a
validation check comparing the original rule-based (keyword/confidence-score)
classifier against the LLM-reviewed reclassification pass that was run on the
GDELT and Scopus source files before they were merged into the meta database.

Prints plain-text output; no figures produced.
"""
import csv, collections, os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
META_CSV = os.path.join(ROOT, 'database', 'sds_impacts_meta_deduped_v2.csv')

SOURCE_GROUP = {
    'Scopus': 'Literature', 'ReliefWeb': 'Reports', 'GDELT': 'News',
    'YouTube': 'Social Media', 'TikTok': 'Social Media',
}

with open(META_CSV, newline='', encoding='utf-8') as f:
    rows = list(csv.DictReader(f))

print('=' * 70)
print('1. OVERVIEW')
print('=' * 70)
print(f'Total entries: {len(rows)}')

src_counts = collections.Counter(r['source'] for r in rows)
print('\nBy source (raw):')
for s, n in src_counts.most_common():
    print(f'  {s:<12} {n:>5}  ({100*n/len(rows):.1f}%)')

grp_counts = collections.Counter(SOURCE_GROUP.get(r['source'], r['source']) for r in rows)
print('\nBy source group:')
for s, n in grp_counts.most_common():
    print(f'  {s:<14} {n:>5}  ({100*n/len(rows):.1f}%)')

years = []
for r in rows:
    y = r['year'].strip()
    if y:
        try:
            years.append(int(float(y)))
        except ValueError:
            pass
print(f'\nDate range: {min(years)}-{max(years)}  ({len(years)}/{len(rows)} records with a usable year)')

countries = [r['country'].strip() for r in rows if r['country'].strip()]
n_countries = len(set(countries))
n_missing_country = len(rows) - len(countries)
print(f'\nCountries/regions represented: {n_countries} unique  '
      f'({len(countries)}/{len(rows)} records geolocated to a country; {n_missing_country} without a country)')

print()
print('=' * 70)
print('2. CATEGORY / SUBCATEGORY REPRESENTATION')
print('=' * 70)
cat_counts = collections.Counter(r['category'] for r in rows if r['category'].strip())
print(f'\nCategories (n={len(cat_counts)}), best to worst represented:')
for c, n in cat_counts.most_common():
    print(f'  {c:<32} {n:>5}  ({100*n/len(rows):.1f}%)')

subcat_counts = collections.Counter((r['category'], r['subcategory']) for r in rows if r['subcategory'].strip())
print(f'\nSubcategories (n={len(subcat_counts)}), best to worst represented:')
ranked = subcat_counts.most_common()
for (cat, sub), n in ranked[:5]:
    print(f'  TOP    {sub:<38} [{cat}]  n={n}')
for (cat, sub), n in ranked[-5:]:
    print(f'  BOTTOM {sub:<38} [{cat}]  n={n}')

print()
print('=' * 70)
print('3. SOURCE COMPOSITION BY CATEGORY / SUBCATEGORY')
print('=' * 70)
for r in rows:
    r['source_group'] = SOURCE_GROUP.get(r['source'], r['source'])

cat_src = {c: collections.Counter() for c in cat_counts}
for r in rows:
    if r['category'] in cat_src:
        cat_src[r['category']][r['source_group']] += 1

print('\nCategory composition by source group (% of category total):')
print(f'  {"Category":<32}{"Literature":>12}{"Reports":>10}{"News":>8}{"Social Media":>14}')
for c, _ in cat_counts.most_common():
    tot = sum(cat_src[c].values())
    lit = 100*cat_src[c].get('Literature',0)/tot
    rep = 100*cat_src[c].get('Reports',0)/tot
    news = 100*cat_src[c].get('News',0)/tot
    sm = 100*cat_src[c].get('Social Media',0)/tot
    print(f'  {c:<32}{lit:>11.1f}%{rep:>9.1f}%{news:>7.1f}%{sm:>13.1f}%')

# subcategory-level: which subcats are most "supplemented" (non-literature-heavy)
# vs most literature-dominant
subcat_src = {}
subcat_total = collections.Counter()
subcat_cat = {}
for r in rows:
    if r['subcategory'].strip():
        key = r['subcategory']
        subcat_src.setdefault(key, collections.Counter())[r['source_group']] += 1
        subcat_total[key] += 1
        subcat_cat[key] = r['category']

MIN_N = 8  # ignore tiny subcategories for the ranking (noisy %)
lit_share = {}
for sub, n in subcat_total.items():
    if n >= MIN_N:
        lit_share[sub] = subcat_src[sub].get('Literature', 0) / n

ranked_lit = sorted(lit_share.items(), key=lambda kv: kv[1])
print(f'\nSubcategories with n>={MIN_N} records, ranked by literature share (low -> high):')
print('(low literature share = most reliant on / supplemented by non-literature sources)')
print(f'  {"Subcategory":<38}{"n":>5}{"Lit%":>8}{"Reports%":>10}{"News%":>8}{"SocMed%":>9}')
for sub, share in ranked_lit[:6]:
    n = subcat_total[sub]
    c = subcat_src[sub]
    print(f'  {sub:<38}{n:>5}{100*c.get("Literature",0)/n:>7.1f}%{100*c.get("Reports",0)/n:>9.1f}%'
          f'{100*c.get("News",0)/n:>7.1f}%{100*c.get("Social Media",0)/n:>8.1f}%')
print('  ...')
for sub, share in ranked_lit[-6:]:
    n = subcat_total[sub]
    c = subcat_src[sub]
    print(f'  {sub:<38}{n:>5}{100*c.get("Literature",0)/n:>7.1f}%{100*c.get("Reports",0)/n:>9.1f}%'
          f'{100*c.get("News",0)/n:>7.1f}%{100*c.get("Social Media",0)/n:>8.1f}%')

# headline number: socioeconomic impacts specifically, since it's a common
# "supplemented by news/social" example category
if 'Socioeconomic Impacts' in cat_src:
    tot = sum(cat_src['Socioeconomic Impacts'].values())
    lit = cat_src['Socioeconomic Impacts'].get('Literature', 0)
    nonlit = tot - lit
    print(f'\nHeadline: Socioeconomic Impacts — {nonlit}/{tot} records ({100*nonlit/tot:.1f}%) come from '
          f'News/Reports/Social Media rather than peer-reviewed literature.')

print()
print('=' * 70)
print('4. VALIDATION: ORIGINAL AUTO-CLASSIFIER vs LLM-REVIEWED RECLASSIFICATION')
print('=' * 70)
print('''
Two of the four source pipelines (GDELT news and Scopus literature) were run
through a two-stage classification process before being merged into the meta
database: an initial rule-based/keyword classifier ("orig_category" /
"orig_subcategory", with a numeric confidence score) was then checked by an
LLM reclassification pass ("llm_category" / "llm_subcategory") that recorded
a short rationale for each record. This is not a blind human-labeled ground
truth set, but it is the project's actual second-pass review step, and the
llm_* fields are what fed into the categories used in the final meta CSV.
Agreement rate here = the share of records where the first-pass classifier's
label already matched the reviewed label.
''')

def compare(path, label):
    with open(path, newline='', encoding='utf-8') as f:
        recs = list(csv.DictReader(f))
    n = len(recs)
    cat_match = sum(1 for r in recs if r['orig_category'].strip() == r['llm_category'].strip())
    sub_match = sum(1 for r in recs if r['orig_subcategory'].strip() == r['llm_subcategory'].strip())
    both_match = sum(1 for r in recs if r['orig_category'].strip() == r['llm_category'].strip()
                      and r['orig_subcategory'].strip() == r['llm_subcategory'].strip())
    print(f'{label} (n={n}):')
    print(f'  Category agreement:            {cat_match}/{n}  ({100*cat_match/n:.1f}%)')
    print(f'  Subcategory agreement:         {sub_match}/{n}  ({100*sub_match/n:.1f}%)')
    print(f'  Both category+subcategory:     {both_match}/{n}  ({100*both_match/n:.1f}%)')

    # most common category-level disagreements
    disagreements = collections.Counter(
        (r['orig_category'].strip(), r['llm_category'].strip())
        for r in recs if r['orig_category'].strip() != r['llm_category'].strip()
    )
    print(f'  Top category-level reassignments (orig -> llm):')
    for (o, l), n_d in disagreements.most_common(3):
        print(f'    {o!r:<32} -> {l!r:<32} x{n_d}')
    print()
    return n, cat_match, sub_match

gdelt_path = os.path.join(ROOT, 'news_searches', 'gdelt_impacts_llm_reclassified.csv')
scopus_path = os.path.join(ROOT, 'scopus_lit_search', 'final_files', 'scopus_merged_deduped_llm_reclassified.csv')

n1, c1, s1 = compare(gdelt_path, 'GDELT (News)')
n2, c2, s2 = compare(scopus_path, 'Scopus (Literature)')

n_tot = n1 + n2
c_tot = c1 + c2
s_tot = s1 + s2
print(f'Combined across both reviewed pipelines (n={n_tot}):')
print(f'  Category agreement:    {c_tot}/{n_tot}  ({100*c_tot/n_tot:.1f}%)')
print(f'  Subcategory agreement: {s_tot}/{n_tot}  ({100*s_tot/n_tot:.1f}%)')
