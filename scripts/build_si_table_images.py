"""
Print-ready 17 cm images of the short supplementary tables (Claire, 2026-12-19: "make the other tables bigger").
Same style as Tables 1 and 3 (--print17): Times New Roman, 7 pt body, rules only, drawn at print size.
The CSVs stay the source of truth; these are renderings of them.

  S5  entries by category, source and source type     manuscript/SI/TableS5_entries_by_category_source.csv
  S6  category composition by source type             manuscript/SI/TableS6_category_by_source_type.csv
  S10 validation: agreement, per-category P/R/F1,     manuscript/validation/{summary,per_category,TableS10_confusion_category}.csv
      category confusion matrix
  S12 entries without a country, by source and        manuscript/analysis/no_country_by_{source,category}.csv
      by category

  /opt/miniconda3/bin/python3 scripts/build_si_table_images.py
Outputs: manuscript/SI/images/TableS{5,6,10,12}_17cm.{png,pdf}
--v6: titles and file names use the draft v8 numbering since 2026-12-28 (first-citation order: S5->S8, S6->S9,
  S10->S5, S12->S7) -> TableS{8,9,5,7}_..._v8_17cm.{png,pdf}; the default (v5 numbering) outputs are unchanged.
"""
import csv, os, re, sys
V6 = '--v6' in sys.argv
V6_NUM = {'5': '8', '6': '9', '10': '5', '12': '7'}  # v5 -> v8 Table S numbers (2026-12-28)
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from PIL import ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
SI = os.path.join(ROOT, 'manuscript', 'SI')
VAL = os.path.join(ROOT, 'manuscript', 'validation')
AN = os.path.join(ROOT, 'manuscript', 'analysis')
OUT = os.path.join(SI, 'images')
os.makedirs(OUT, exist_ok=True)
plt.rcParams['font.family'] = 'Times New Roman'
FD = '/System/Library/Fonts/Supplemental/'
W = 6.7
FS, FH, FN, FT = 7.0, 7.2, 6.5, 8.0
P = 0.04
LH = lambda s: s * 1.18 / 72
_f = {}


def tw(t, size, bold=False, italic=False):
    k = (size, bold, italic)
    if k not in _f:
        name = 'Times New Roman' + (' Bold' if bold else '') + (' Italic' if italic else '') + '.ttf'
        _f[k] = ImageFont.truetype(FD + name.replace('Roman Bold Italic', 'Roman Bold Italic'), size * 10)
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


def read(path):
    with open(path, newline='', encoding='utf-8-sig') as f:
        return list(csv.reader(f))


def pct(x, d=1):
    return f'{float(x) * 100:.{d}f}'


def fmt_int(x):
    return f'{int(float(x)):,}' if str(x).strip() not in ('', 'nan') else ''


class Page:
    """Stack of titled sub-tables drawn top-down on one 17 cm page."""

    def __init__(self, title):
        if V6:
            title = re.sub(r'^Table S(\d+)', lambda m: 'Table S' + V6_NUM.get(m.group(1), m.group(1)), title)
        self.items = [('title', title)]

    def table(self, heads, rows, widths, align=None, bold_rows=(), italic_rows=(), sub=None, group_rows=()):
        self.items.append(('table', dict(heads=heads, rows=rows, widths=widths, align=align, bold_rows=set(bold_rows),
                                         italic_rows=set(italic_rows), sub=sub, group_rows=set(group_rows))))

    def note(self, text):
        self.items.append(('note', text))

    def render(self, stem):
        if V6:
            stem = re.sub(r'^TableS(\d+)', lambda m: 'TableS' + V6_NUM.get(m.group(1), m.group(1)), stem) + '_v8'
        fig = plt.figure(figsize=(W, 20))
        ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.axis('off')
        y = 0.04
        for kind, it in self.items:
            if kind == 'title':
                for ln in wrapw(it, W - 2 * P, FT, True):
                    ax.text(P, y, ln, fontsize=FT, fontweight='bold', va='top'); y += LH(FT)
                y += 0.06
            elif kind == 'note':
                y += 0.02
                for ln in wrapw(it, W - 2 * P, FN):
                    ax.text(P, y, ln, fontsize=FN, color='#444444', va='top'); y += LH(FN)
                y += 0.04
            else:
                y = self._table(ax, y, **it) + 0.12
        H = y + 0.02
        fig.set_size_inches(W, H); ax.set_ylim(H, 0)
        for ext, kw in (('png', {'dpi': 300}), ('pdf', {})):
            fig.savefig(os.path.join(OUT, f'{stem}_17cm.{ext}'), facecolor='white', **kw)
        plt.close(fig)
        print(f'Saved manuscript/SI/images/{stem}_17cm: {W * 2.54:.1f} x {H * 2.54:.1f} cm')

    def _table(self, ax, y, heads, rows, widths, align, bold_rows, italic_rows, sub, group_rows):
        scale = (W - 2 * P) / sum(widths)
        widths = [w * scale for w in widths]
        xs = [P + sum(widths[:i]) for i in range(len(widths))]
        align = align or (['left'] + ['right'] * (len(heads) - 1))
        if sub:
            ax.text(P, y, sub, fontsize=FH, fontstyle='italic', va='top'); y += LH(FH) + 0.04
        hl = [wrapw(h, w - 2 * P, FH, True) for h, w in zip(heads, widths)]
        hh = max(len(h) for h in hl) * LH(FH) + 0.06
        ax.plot([P, W - P], [y, y], color='black', lw=0.8)
        for x, w, h, a in zip(xs, widths, hl, align):
            for j, ln in enumerate(h):
                yy = y + 0.04 + (hh - 0.06 - len(h) * LH(FH)) + j * LH(FH)
                ax.text(x + (w - P if a == 'right' else P), yy, ln, fontsize=FH, fontweight='bold', va='top',
                        ha='right' if a == 'right' else 'left')
        y += hh + 0.02
        ax.plot([P, W - P], [y, y], color='black', lw=0.5)
        y += 0.03
        for ri, row in enumerate(rows):
            if ri in group_rows:   # group label spanning the row
                y += 0.03
                ax.text(xs[0] + P, y, row[0], fontsize=FS, fontstyle='italic', va='top', color='#333333')
                y += LH(FS) + 0.01
                continue
            cl = [wrapw(c, w - 2 * P, FS) for c, w in zip(row, widths)]
            for x, w, c, a in zip(xs, widths, cl, align):
                for j, ln in enumerate(c):
                    ax.text(x + (w - P if a == 'right' else P), y + j * LH(FS), ln, fontsize=FS, va='top',
                            ha='right' if a == 'right' else 'left',
                            fontweight='bold' if ri in bold_rows else 'normal',
                            fontstyle='italic' if ri in italic_rows else 'normal')
            y += max(len(c) for c in cl) * LH(FS) + 0.035
        ax.plot([P, W - P], [y, y], color='black', lw=0.8)
        return y


# ---------------- S5 ----------------
rows = read(os.path.join(SI, 'TableS5_entries_by_category_source.csv'))[1:]
pg = Page('Table S5. Entries by category, source and source type')
body, groups, last = [], [], None
for g, v, n, s in rows:
    if g != last:
        groups.append(len(body)); body.append([{'Category': 'By category', 'Source': 'By source', 'Source type': 'By source type'}[g], '', '']); last = g
    body.append([v, fmt_int(n), s])
pg.table(['', 'Entries', 'Share of database (%)'], body, [3.0, 1.0, 1.6], group_rows=groups)
pg.note('n = 1,636 entries (one per source document × subcategory × location). Literature = Scopus; Reports = ReliefWeb; '
        'News = GDELT; Social media = YouTube + TikTok.')
pg.render('TableS5_entries_by_category_source')

# ---------------- S6 ----------------
rows = read(os.path.join(SI, 'TableS6_category_by_source_type.csv'))
pg = Page('Table S6. Category composition by source type (% of each category\'s entries)')
pg.table(['Category', 'Literature (%)', 'Reports (%)', 'News (%)', 'Social media (%)', 'Entries'],
         [r[:5] + [fmt_int(r[5])] for r in rows[1:]], [2.4, 1, 1, 1, 1.1, 0.8])
pg.note('Rows sum to 100%. Literature = Scopus; Reports = ReliefWeb; News = GDELT; Social media = YouTube + TikTok.')
pg.render('TableS6_category_by_source_type')

# ---------------- S10 ----------------
summ = read(os.path.join(VAL, 'summary.csv'))
labels = {'is_sds_impact_YN': 'SDS impact (Y/N)', 'category': 'Category', 'subcategory': 'Subcategory (either coder choice)',
          'subcategory_first': 'Subcategory (first choice only)', 'country': 'Country (per entry)',
          'country_document': 'Country (per document)'}
order = ['is_sds_impact_YN', 'category', 'subcategory', 'subcategory_first', 'country', 'country_document']
d = {r[0]: r for r in summ[1:]}
h = summ[0]
ix = {k: h.index(k) for k in h}
body = []
for k in order:
    r = d[k]
    body.append([labels[k], f"{pct(r[ix['overall']])} ({r[ix['n']]})"] +
                [f"{pct(r[ix[s]])} ({r[ix[s + ' n']]})" for s in ('Literature', 'Reports', 'News', 'Social media')] +
                [pct(r[ix['source_weighted']])])
pg = Page('Table S10. Validation of the database labels against a blind recode of 200 entries')
pg.table(['Measure', 'Overall % (n)', 'Literature % (n)', 'Reports % (n)', 'News % (n)', 'Social media % (n)', 'Source-weighted %'],
         body, [2.2, 1.0, 1.05, 1.0, 0.95, 1.1, 1.0], sub='a. Agreement, overall and by source type')
pc = read(os.path.join(VAL, 'per_category.csv'))[1:]
cap = lambda s: 'Macro average' if s == 'macro average' else ' '.join(w if w == 'and' else w.capitalize() for w in s.split())
body = [[cap(r[0]), r[1], r[2], f'{float(r[3]):.2f}' if r[3] else '', f'{float(r[4]):.2f}', f'{float(r[5]):.2f}'] for r in pc]
pg.table(['Category', 'Coder (support)', 'Database (predicted)', 'Precision', 'Recall', 'F1'], body, [2.6, 1, 1.1, 0.8, 0.8, 0.7],
         bold_rows=[len(body) - 1], sub='b. Per-category precision, recall and F1 (coder = reference)')
cm = read(os.path.join(VAL, 'TableS10_confusion_category.csv'))
short = {'agriculture and food systems': 'Agric. & Food', 'animal health': 'Animal Health', 'ecosystem health': 'Ecosystem Health',
         'human health': 'Human Health', 'infrastructure and energy': 'Infrastr. & Energy', 'socioeconomic impacts': 'Socio-economic',
         'transportation and safety': 'Transport. & Safety'}
body = [[short[r[0]]] + [('' if v == '0' else v) for v in r[1:]] for r in cm[1:]]
pg.table(['Coder ↓  Database →'] + [short[c] for c in cm[0][1:]], body, [1.7] + [0.9] * 7, align=['left'] + ['center'] * 7,
         sub='c. Category confusion matrix (rows: coder; columns: database label; blank = 0)')
pg.note('Coder: first author, coding from metadata without seeing the database labels (scripts/score_validation.py). Entries the coder '
        'judged not to be SDS impacts (26) count only in the Y/N row. Source-weighted: weighted by each source type\'s share of the '
        'database. Cohen\'s κ requires a second coder.')
pg.render('TableS10_validation')

# ---------------- S12 ----------------
pg = Page('Table S12. Entries without a country, by source and by category')
for path, first, sub in (('no_country_by_source.csv', 'Source', 'a. By source'), ('no_country_by_category.csv', 'Category', 'b. By category')):
    rows = read(os.path.join(AN, path))[1:]
    pg.table([first, 'Entries', 'With country', 'Without country', 'Without country (%)'],
             [[r[0], fmt_int(r[1]), fmt_int(r[2]), fmt_int(r[3]), r[4]] for r in rows], [2.4, 0.9, 1.0, 1.1, 1.3], sub=sub)
pg.note('A country (or territory) is assigned to 1,248 of 1,636 entries; region-level entries count as without country. '
        'By source χ² = 84.1, df = 4, p < 0.001; by category χ² = 73.3, df = 6, p < 0.001.')
pg.render('TableS12_entries_without_country')
