"""
Table 1 (task 14, Dec 2026): sources, access, search design, dates, language and counts at each
stage. Facts are the verified ones in HANDOFF.md; counts match visualizations/prisma_flow_journal.dot.
Date ranges: publication year for Scopus; exact dates from database/event_dates_nonliterature.csv
for the others (TikTok entries carry no year in the database itself).

Outputs: manuscript/tables/Table1_sources.{csv,png,pdf}
--print17 -> Table1_sources_17cm_v2.{png,pdf} (2026-12-19, Claire: note says classification used NLP as well as the LLM; v1 Table1_sources_17cm kept)
"""
import csv, os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
OUT = os.path.join(ROOT, 'manuscript', 'tables')
os.makedirs(OUT, exist_ok=True)
plt.rcParams['font.family'] = 'Times New Roman'


def date_range(source):
    if source == 'Scopus':
        ys = [int(float(r['year'])) for r in csv.DictReader(open(os.path.join(ROOT, 'database', 'sds_impacts_meta_deduped_v2.csv'), encoding='utf-8-sig'))
              if r['source'] == 'Scopus' and r['year']]
        return f'{min(ys)}–{max(ys)} (publication year)'
    ds = sorted(r['date'] for r in csv.DictReader(open(os.path.join(ROOT, 'database', 'event_dates_nonliterature.csv'), encoding='utf-8'))
                if r['source'] == source and r['date'])
    m = lambda d: f"{['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][int(d[5:7]) - 1]} {d[:4]}"
    return f'{m(ds[0])} – {m(ds[-1])}'


ROWS = [
    {'Source': 'Scopus', 'Type': 'Literature', 'Access': 'Scopus web search (TITLE-ABS-KEY)',
     'Search design': '36 searches, each an SDS-term block AND one subcategory\'s terms (Table S2); run 16 Jun 2026, 3 re-run 24 Jun',
     'Language': 'English', 'Identified': '8,161 records (5,786 in scope; 3,378 DOIs)', 'Screened': '2,756 DOIs',
     'Included': '999 papers; 1,310 entries', 'Final': '1,167'},
    {'Source': 'ReliefWeb', 'Type': 'Reports', 'Access': 'ReliefWeb API',
     'Search design': '"dust storm" OR sandstorm OR "sand storm" (query reconstructed; original not logged)',
     'Language': 'English', 'Identified': '263 reports', 'Screened': '43 reports (45 records)',
     'Included': '40 reports; 65 entries', 'Final': '65'},
    {'Source': 'GDELT', 'Type': 'News', 'Access': 'GDELT DOC 2.0 API, monthly windows',
     'Search design': 'dust storm, sandstorm, sand storm, haboob; global',
     'Language': 'English queries; non-English titles via GDELT translation', 'Identified': '18,464 articles',
     'Screened': '552 articles', 'Included': '214 articles; 216 entries', 'Final': '211'},
    {'Source': 'YouTube', 'Type': 'Social media', 'Access': 'yt-dlp search (top 10 per query), 9 batches',
     'Search design': '2 SDS terms × 16 places × 119 specific-impact keywords',
     'Language': 'English', 'Identified': '29,975 results (12,784 unique videos)', 'Screened': '553 videos',
     'Included': '128 videos; 150 entries', 'Final': '150'},
    {'Source': 'TikTok', 'Type': 'Social media', 'Access': 'Scraping endpoint (per-country market), 2 pulls; Apify actor, 1 pull',
     'Search design': 'dust storm, sand storm (+ blowing dust, haboob in the Apify pull)',
     'Language': 'English queries; non-English captions machine-translated', 'Identified': '185 results (133 unique videos)',
     'Screened': '108 videos', 'Included': '38 videos; 50 entries', 'Final': '43'},
]
for r in ROWS:
    r['Dates of records'] = date_range(r['Source'])
COLS = ['Source', 'Type', 'Access', 'Search design', 'Dates of records', 'Language', 'Identified', 'Screened', 'Included', 'Final']

with open(os.path.join(OUT, 'Table1_sources.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); w.writerows(ROWS)
    w.writerow({c: '' for c in COLS} | {'Source': 'Total', 'Included': '1,791 entries', 'Final': '1,636 (−155 exact duplicates)'})

import sys
if '--print17' in sys.argv:
    # 17 cm portrait version (Claire 2026-12-19: "more visible"): drawn at print size, body 7 pt, Source and Type merged
    from PIL import ImageFont
    FD = '/System/Library/Fonts/Supplemental/'
    _f = {}

    def tw(t, size, bold=False):
        k = (size, bold)
        if k not in _f:
            _f[k] = ImageFont.truetype(FD + ('Times New Roman Bold.ttf' if bold else 'Times New Roman.ttf'), size * 10)
        return _f[k].getlength(t) / 720

    def wrapw(t, maxw, size, bold=False):
        out, line = [], ''
        for word in str(t).split(' '):
            trial = (line + ' ' + word).strip()
            if line and tw(trial, size, bold) > maxw:
                out.append(line); line = word
            else:
                line = trial
        return out + [line]

    FS, FH, FN, P = 7.0, 7.2, 6.5, 0.035
    LH = lambda sz: sz * 1.16 / 72
    COLS17 = [('Source', None), ('Access', 'Access'), ('Search design', 'Search design'), ('Dates of records', 'Dates of records'),
              ('Language', 'Language'), ('Identified', 'Identified'), ('Screened', 'Screened'), ('Included', 'Included'), ('Final', 'Final')]
    widths = [0.62, 0.9, 1.3, 0.68, 0.78, 0.85, 0.6, 0.62, 0.35]
    W = sum(widths)
    xs = [sum(widths[:i]) for i in range(len(widths))]
    cells = []
    for r in ROWS:
        row = []
        for (h, key), w in zip(COLS17, widths):
            if key is None:
                row.append([(r['Source'], True)] + [(l, False) for l in wrapw(r['Type'], w - 2 * P, FS)])
            else:
                row.append([(l, False) for l in wrapw(r[key], w - 2 * P, FS)])
        cells.append(row)
    heads = [wrapw(h, w - 2 * P, FH, True) for (h, _), w in zip(COLS17, widths)]
    head_h = max(len(h) for h in heads) * LH(FH) + 2 * P + 0.02
    row_h = [max(len(c) for c in row) * LH(FS) + 2 * P + 0.03 for row in cells]
    note = ('Identified = returned by the search; Screened = after automated screening; Included = after manual review and '
            'classification into the impact taxonomy, which combined natural language processing (spaCy place-name extraction, keyword '
            'matching against the taxonomy keyword tables and, for GDELT, a sentence-embedding relevance classifier) with a large language '
            'model (LLM) pass that assigned the final category, subcategory and location (entries = document × subcategory × location); '
            'Final = after removing 155 exact duplicate entries. Searches ran 16 Jun – 15 Jul 2026. Counts match Fig. 1. '
            'Full Scopus query strings: Table S2.')
    nl = wrapw(note, W - 2 * P, FN)
    tot_h = LH(FS) + 2 * P + 0.03
    H = head_h + sum(row_h) + tot_h + 0.06 + len(nl) * LH(FN) + 0.06
    fig = plt.figure(figsize=(W, H), dpi=300)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(H, 0); ax.axis('off')
    for x, h in zip(xs, heads):
        for j, l in enumerate(h):
            ax.text(x + P, head_h - P - (len(h) - j) * LH(FH), l, fontsize=FH, fontweight='bold', va='top')
    ax.plot([0, W], [head_h, head_h], color='black', lw=0.8)
    y = head_h
    for row, h in zip(cells, row_h):
        for x, c in zip(xs, row):
            for j, (l, b) in enumerate(c):
                ax.text(x + P, y + P + 0.015 + j * LH(FS), l, fontsize=FS, va='top', fontweight='bold' if b else 'normal')
        y += h
        ax.plot([0, W], [y, y], color='#BBBBBB', lw=0.4)
    ax.text(xs[0] + P, y + P + 0.015, 'Total', fontsize=FS, fontweight='bold', va='top')
    ax.text(xs[7] + P, y + P + 0.015, '1,791 entries', fontsize=FS, va='top')
    ax.text(xs[8] + P, y + P + 0.015, '1,636', fontsize=FS, fontweight='bold', va='top')
    y += tot_h
    ax.plot([0, W], [y, y], color='black', lw=0.8)
    y += 0.06
    for l in nl:
        ax.text(P, y, l, fontsize=FN, color='#444444', va='top'); y += LH(FN)
    for ext, kw in (('png', {'dpi': 300}), ('pdf', {})):
        fig.savefig(os.path.join(OUT, f'Table1_sources_17cm_v2.{ext}'), facecolor='white', **kw)
    print(f'Saved manuscript/tables/Table1_sources_17cm_v2.{{png,pdf}}: {W * 2.54:.1f} x {H * 2.54:.1f} cm, body {FS} pt')
    raise SystemExit

# landscape page, 24 cm wide
widths = [0.8, 0.75, 1.45, 2.05, 1.15, 1.25, 1.25, 0.95, 1.05, 0.7]
wrap = [11, 12, 24, 36, 18, 21, 21, 16, 17, 9]
W = sum(widths)
lines = [[textwrap.wrap(str(r[c]), wch) or [''] for c, wch in zip(COLS, wrap)] for r in ROWS]
row_h = [0.13 * max(len(x) for x in cells) + 0.08 for cells in lines]
head_h, foot_h = 0.32, 0.5
H = head_h + sum(row_h) + 0.25 + foot_h
fig = plt.figure(figsize=(W, H), dpi=300)
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(H, 0); ax.axis('off')
xs = [sum(widths[:i]) for i in range(len(widths))]
for x, c in zip(xs, COLS):
    ax.text(x + 0.04, head_h - 0.06, c, fontsize=7.5, fontweight='bold', va='bottom')
ax.plot([0, W], [head_h, head_h], color='black', lw=0.8)
y = head_h
for cells, h in zip(lines, row_h):
    for x, txt in zip(xs, cells):
        ax.text(x + 0.04, y + 0.05, '\n'.join(txt), fontsize=7, va='top', linespacing=1.15)
    y += h
    ax.plot([0, W], [y, y], color='#BBBBBB', lw=0.4)
ax.text(xs[0] + 0.04, y + 0.06, 'Total', fontsize=7, fontweight='bold', va='top')
ax.text(xs[8] + 0.04, y + 0.06, '1,791 entries', fontsize=7, va='top')
ax.text(xs[9] + 0.04, y + 0.06, '1,636', fontsize=7, fontweight='bold', va='top')
y += 0.25
ax.plot([0, W], [y, y], color='black', lw=0.8)
ax.text(0.04, y + 0.08, '\n'.join(textwrap.wrap(
    'Identified = returned by the search; Screened = after automated screening; Included = after manual review and the LLM '
    'classification pass (entries = document × subcategory × location); Final = after removing 155 exact duplicate entries. '
    'Searches ran 16 Jun – 15 Jul 2026. Counts match Fig. 2.', 210)), fontsize=6.5, color='#444444', va='top')
for ext, kw in (('png', {'dpi': 300}), ('pdf', {})):
    fig.savefig(os.path.join(OUT, f'Table1_sources.{ext}'), facecolor='white', **kw)
print('Saved manuscript/tables/Table1_sources.{csv,png,pdf}')
