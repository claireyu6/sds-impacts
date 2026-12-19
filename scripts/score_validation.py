"""
Score the blind validation sample (task 10, Dec 2026).

Joins a coded sheet (coder_* columns, record_id) to database/recode_ANSWER_KEY.csv on record_id.
The human coder is the reference; the database label is the prediction being validated.
Country labels in the key are first brought up to date with database/geo_corrections_log.csv
(e.g. three key rows labelled Greece that the Oct 30 review relabelled Cyprus).

Usage:
  python3 scripts/score_validation.py [coded_sheet] [--second other_coder_sheet] [--outdir DIR]
  coded_sheet defaults to database/recode_BLIND_sheet_CMY.xlsx, then .csv
  --self-test   scores the key against itself and against a copy with altered rows

Outputs (manuscript/validation/ by default):
  summary.csv            agreement on SDS-impact Y/N, category, subcategory, country: overall, by source type,
                         and a source-weighted overall (weights = source-type shares in the working file)
  per_category.csv       precision, recall, F1 per category (+ macro average)
  TableS10_confusion_category.csv, confusion_subcategory.csv   rows = coder, columns = database
  kappa.csv              Cohen's kappa between two coders (only with --second)
  methods_paragraph.md   the numbers in a draft Methods/Results paragraph
"""
import argparse, collections, csv, os, random, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
DB = os.path.join(ROOT, 'database')
KEY = os.path.join(DB, 'recode_ANSWER_KEY.csv')
GEO_LOG = os.path.join(DB, 'geo_corrections_log.csv')
WORKING = os.path.join(DB, 'sds_impacts_meta_deduped_v2.csv')
DOC_COUNTRIES = None  # filled on first use
TYPES = ['Literature', 'Reports', 'News', 'Social media']
FIELDS = [('is_sds_impact_YN', None), ('category', 'category'), ('subcategory', 'subcategory'), ('country', 'country')]


def norm(s):
    return ' '.join(str(s or '').strip().lower().replace('&', 'and').split())


def yn(s):
    s = norm(s)
    return 'Y' if s in ('y', 'yes', '1', 'true') else 'N' if s in ('n', 'no', '0', 'false') else ''


def match(r, k, field):
    global DOC_COUNTRIES
    if DOC_COUNTRIES is None:
        DOC_COUNTRIES = _doc_countries()
    """subcategory agrees if the database label equals either coder subcategory (coder_subcategory_2 is optional);
    subcategory_first uses the coder's first choice only"""
    if field == 'subcategory':
        return norm(k['subcategory']) in {norm(r.get('coder_subcategory')), norm(r.get('coder_subcategory_2'))} - {''}
    if field == 'subcategory_first':
        return norm(r['coder_subcategory']) == norm(k['subcategory'])
    if field == 'country_document':
        # the database splits a multi-country document into one entry per country; agree if the coder's
        # country is among that document's countries, or the entry's country is in the coder's list
        coder = {norm(c) for c in str(r.get('coder_country') or '').replace(' and ', ',').split(',')} - {''}
        doc = DOC_COUNTRIES.get(norm(k['title']), set()) | {norm(k['country'])} - {''}
        if not coder and not norm(k['country']):
            return True
        return bool(coder & doc) or norm(k['country']) in coder
    return norm(r['coder_' + field]) == norm(k[field])


def _doc_countries():
    d = collections.defaultdict(set)
    if os.path.exists(WORKING):
        with open(WORKING, newline='', encoding='utf-8-sig') as f:
            for row in csv.DictReader(f):
                if row['country']:
                    d[norm(row['title'])].add(norm(row['country']))
    return d


def read_sheet(path):
    if path.lower().endswith(('.xlsx', '.xls')):
        from openpyxl import load_workbook
        ws = load_workbook(path, read_only=True, data_only=True).active
        it = ws.iter_rows(values_only=True)
        head = [str(h).strip() for h in next(it)]
        return [dict(zip(head, ['' if v is None else v for v in row])) for row in it if any(v is not None for v in row)]
    with open(path, newline='', encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def load_key():
    key = {r['record_id']: dict(r) for r in read_sheet(KEY)}
    fixed = []
    if os.path.exists(GEO_LOG):
        log = [r for r in read_sheet(GEO_LOG) if r['field'] == 'country']
        for k in key.values():
            for g in log:
                if k['title'] == g['title'] and k['subcategory'] == g['subcategory'] and k['country'] == g['old']:
                    fixed.append((k['record_id'], g['old'], g['new']))
                    k['country'] = g['new']
                    break
    return key, fixed


def source_weights():
    c = collections.Counter(r['source_type'] for r in read_sheet(WORKING))
    n = sum(c.values())
    return {t: c[t] / n for t in TYPES}


def prf(truth, pred, labels):
    out = []
    for lab in labels:
        tp = sum(1 for t, p in zip(truth, pred) if t == lab and p == lab)
        fp = sum(1 for t, p in zip(truth, pred) if t != lab and p == lab)
        fn = sum(1 for t, p in zip(truth, pred) if t == lab and p != lab)
        prec = tp / (tp + fp) if tp + fp else float('nan')
        rec = tp / (tp + fn) if tp + fn else float('nan')
        f1 = 2 * prec * rec / (prec + rec) if tp else 0.0
        out.append({'label': lab, 'support_coder': tp + fn, 'predicted_db': tp + fp, 'precision': prec, 'recall': rec, 'f1': f1})
    return out


def kappa(a, b):
    pairs = [(x, y) for x, y in zip(a, b) if x and y]
    if not pairs:
        return float('nan'), 0
    n = len(pairs)
    po = sum(x == y for x, y in pairs) / n
    ca, cb = collections.Counter(x for x, _ in pairs), collections.Counter(y for _, y in pairs)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / n ** 2
    return ((po - pe) / (1 - pe) if pe < 1 else 1.0), n


def score(coded_rows, key, outdir, second_rows=None, quiet=False):
    os.makedirs(outdir, exist_ok=True)
    w = source_weights()
    joined, missing = [], []
    for r in coded_rows:
        rid = str(r.get('record_id', '')).strip()
        if rid.endswith('.0'):
            rid = rid[:-2]
        if rid in key:
            joined.append((r, key[rid]))
        else:
            missing.append(rid)
    coded = [(r, k) for r, k in joined if yn(r.get('coder_is_sds_impact_YN'))]
    if not coded:
        sys.exit('No coded rows yet (coder_is_sds_impact_YN is empty everywhere).')

    # agreement: Y/N against "every database record is an SDS impact"; labels among rows the coder kept (Y)
    def agree(rows, field):
        if field == 'is_sds_impact_YN':
            vals = [yn(r['coder_is_sds_impact_YN']) == 'Y' for r, _ in rows]
        else:
            # country: blank on both sides ("no country") counts as agreement; category/subcategory
            # are scored only where the coder gave a label
            col = {'subcategory_first': 'subcategory', 'country_document': 'country'}.get(field, field)
            vals = [match(r, k, field) for r, k in rows
                    if yn(r['coder_is_sds_impact_YN']) == 'Y' and (col == 'country' or norm(r['coder_' + col]))]
        return (sum(vals) / len(vals) if vals else float('nan')), len(vals)

    summary = []
    for field, _ in FIELDS + [('subcategory_first', None), ('country_document', None)]:
        overall, n = agree(coded, field)
        row = {'measure': field, 'overall': round(overall, 3), 'n': n}
        weighted, wsum = 0.0, 0.0
        for t in TYPES:
            sub = [(r, k) for r, k in coded if k['source_type'] == t]
            a, m = agree(sub, field)
            row[f'{t}'] = round(a, 3) if m else ''
            row[f'{t} n'] = m
            if m:
                weighted += w[t] * a; wsum += w[t]
        row['source_weighted'] = round(weighted / wsum, 3) if wsum else ''
        summary.append(row)
    write(os.path.join(outdir, 'summary.csv'), summary)

    kept = [(r, k) for r, k in coded if yn(r['coder_is_sds_impact_YN']) == 'Y' and norm(r['coder_category'])]
    truth = [norm(r['coder_category']) for r, _ in kept]
    pred = [norm(k['category']) for _, k in kept]
    labels = sorted(set(truth) | set(pred))
    per = prf(truth, pred, labels)
    valid = [p for p in per if p['support_coder']]
    per.append({'label': 'macro average', 'support_coder': sum(p['support_coder'] for p in valid), 'predicted_db': '',
                'precision': sum(p['precision'] for p in valid if p['precision'] == p['precision']) / len(valid),
                'recall': sum(p['recall'] for p in valid) / len(valid), 'f1': sum(p['f1'] for p in valid) / len(valid)})
    write(os.path.join(outdir, 'per_category.csv'), [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in p.items()} for p in per])
    confusion(kept, 'category', os.path.join(outdir, 'TableS10_confusion_category.csv'))
    confusion([(r, k) for r, k in kept if norm(r['coder_subcategory'])], 'subcategory', os.path.join(outdir, 'confusion_subcategory.csv'))

    kap = None
    if second_rows is not None:
        s2 = {str(r['record_id']).replace('.0', ''): r for r in second_rows}
        both = [(r, s2[str(r['record_id']).replace('.0', '')]) for r, _ in coded if str(r['record_id']).replace('.0', '') in s2]
        kap = []
        for field in ('is_sds_impact_YN', 'category', 'subcategory'):
            f = (lambda x: yn(x['coder_is_sds_impact_YN'])) if field == 'is_sds_impact_YN' else (lambda x, fl=field: norm(x['coder_' + fl]))
            k_, n = kappa([f(a) for a, _ in both], [f(b) for _, b in both])
            kap.append({'measure': field, 'cohens_kappa': round(k_, 3), 'n_double_coded': n})
        write(os.path.join(outdir, 'kappa.csv'), kap)

    s = {r['measure']: r for r in summary}
    macro = per[-1]
    para = (f"Of the {len(coded)} coded records (of {len(coded_rows)} in the sample), the coder judged "
            f"{s['is_sds_impact_YN']['overall']:.1%} to describe an SDS impact. Among those, the database category agreed with the "
            f"coder's in {s['category']['overall']:.1%} of records (source-weighted {s['category']['source_weighted']:.1%}), the "
            f"subcategory in {s['subcategory']['overall']:.1%} (either of the coder's subcategories; {s['subcategory_first']['overall']:.1%} on the first), and the country in {s['country']['overall']:.1%} of entries ({s['country_document']['overall']:.1%} at document level, where a multi-country document counts as agreeing if the coder's country is among its entries). Macro-averaged "
            f"precision, recall and F1 across categories were {macro['precision']:.2f}, {macro['recall']:.2f} and {macro['f1']:.2f} "
            f"(Table S10).")
    if kap:
        para += (f" On {kap[1]['n_double_coded']} records coded by both coders, Cohen's kappa was {kap[0]['cohens_kappa']:.2f} for the "
                 f"impact judgement and {kap[1]['cohens_kappa']:.2f} for category.")
    with open(os.path.join(outdir, 'methods_paragraph.md'), 'w', encoding='utf-8') as f:
        f.write(para + '\n')
    if not quiet:
        print(para)
        if missing:
            print(f'{len(missing)} record_ids not in the key: {missing[:5]}')
    return summary, per, kap


def confusion(rows, field, path):
    truth = [norm(r['coder_' + field]) for r, _ in rows]
    pred = [norm(k[field]) for _, k in rows]
    labels = sorted(set(truth) | set(pred))
    c = collections.Counter(zip(truth, pred))
    with open(path, 'w', newline='', encoding='utf-8') as f:
        wr = csv.writer(f)
        wr.writerow(['coder \\ database'] + labels)
        for t in labels:
            wr.writerow([t] + [c[(t, p)] for p in labels])


def write(path, rows):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0]))
        wr.writeheader(); wr.writerows(rows)


def self_test():
    key, fixed = load_key()
    perfect = [{'record_id': rid, 'coder_is_sds_impact_YN': 'Y', 'coder_category': k['category'],
                'coder_subcategory': k['subcategory'], 'coder_country': k['country']} for rid, k in key.items()]
    out = os.path.join(ROOT, 'scripts', '_cache', 'validation_selftest')
    summ, per, kap = score(perfect, key, out, second_rows=perfect, quiet=True)
    assert all(r['overall'] == 1.0 for r in summ), summ
    assert abs(per[-1]['f1'] - 1) < 1e-9 and all(k['cohens_kappa'] == 1.0 for k in kap), (per[-1], kap)
    print('self-test 1 passed: key vs itself -> all agreement 1.0, macro F1 = 1.0, kappa = 1.0')
    altered = [dict(r) for r in perfect]
    rng = random.Random(1)
    ids = rng.sample(range(len(altered)), 10)
    cats = sorted({k['category'] for k in key.values()})
    for i in ids[:5]:  # 5 wrong categories
        altered[i]['coder_category'] = next(c for c in cats if c != altered[i]['coder_category'])
    for i in ids[5:8]:  # 3 judged not an impact
        altered[i]['coder_is_sds_impact_YN'] = 'N'
    for i in ids[8:]:  # 2 wrong countries
        altered[i]['coder_country'] = 'Atlantis'
    summ, per, kap = score(altered, key, out, second_rows=perfect, quiet=True)
    s = {r['measure']: r for r in summ}
    assert s['is_sds_impact_YN']['overall'] == round(197 / 200, 3), s['is_sds_impact_YN']
    assert s['category']['overall'] == round(192 / 197, 3), s['category']
    assert s['country']['overall'] == round(195 / 197, 3), s['country']
    assert per[-1]['f1'] < 1 and kap[1]['cohens_kappa'] < 1
    print(f"self-test 2 passed: 5 wrong categories, 3 'N', 2 wrong countries -> Y/N {s['is_sds_impact_YN']['overall']}, "
          f"category {s['category']['overall']}, country {s['country']['overall']}, macro F1 {per[-1]['f1']:.3f}, "
          f"category kappa {kap[1]['cohens_kappa']}")
    print(f'key country labels updated from the geo-corrections log: {fixed}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('coded', nargs='?')
    ap.add_argument('--second')
    ap.add_argument('--outdir', default=os.path.join(ROOT, 'manuscript', 'validation'))
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        self_test(); sys.exit()
    path = a.coded or next((p for p in (os.path.join(DB, 'recode_BLIND_sheet_CMY.xlsx'), os.path.join(DB, 'recode_BLIND_sheet_CMY.csv'))
                            if os.path.exists(p)), None)
    if not path:
        sys.exit('No coded sheet found (expected database/recode_BLIND_sheet_CMY.xlsx or .csv).')
    key, fixed = load_key()
    if fixed:
        print(f'Key countries updated from the geo-corrections log: {fixed}')
    score(read_sheet(path), key, a.outdir, read_sheet(a.second) if a.second else None)
