"""
Fig. 2 redrawn at print size (17 cm wide), v3.

The journal PRISMA flow (prisma_flow_journal.dot) is 18.7 in wide, so its 9 pt text printed at ~3.2 pt in a
17 cm column. This version is drawn natively at 6.7 in with text >= 6 pt:
  (a) pipeline strip: sources -> keyword screening -> LLM classification -> geolocation -> review and validation;
  (b) screening flow transposed: one ROW per source, one COLUMN per stage, exclusion box under each step,
      all rows feeding the merged set, deduplication and the final database;
  a key box with the Scopus query design (Claire's search log, identical to
  scopus_lit_search/TableS2_scopus_queries.csv; full strings in Table S2); footnotes: ReliefWeb query, entry definition.
Counts are the same as prisma_flow_journal.dot (unchanged; v2 files are kept).

  /opt/miniconda3/bin/python3 scripts/build_fig2_prisma_17cm.py
Outputs: visualizations/fig2_pipeline_prisma_v3_300dpi.png, .pdf, _web.png
"""
import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from PIL import ImageFont
from panel_labels import PT
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
VIS = os.path.join(ROOT, 'visualizations')
S2 = os.path.join(ROOT, 'scopus_lit_search', 'TableS2_scopus_queries.csv')
FONTDIR = '/System/Library/Fonts/Supplemental/'
plt.rcParams['font.family'] = 'Times New Roman'

SLATE, PALE, GREY = '#5B6770', '#F4F6F8', '#9AA5AE'
FINAL_FILL, FINAL_LINE = '#E3F1E8', '#2E7D4F'
W = 6.7                        # in (17 cm)
FS, FS_SMALL, FS_NOTE = 6.6, 6.2, 6.0
PAD = 0.035                    # text padding inside boxes (in)

_fonts = {}


def width_in(text, size, bold=False):
    key = (size, bold)
    if key not in _fonts:   # measure with the same TrueType font at 10x size for precision
        _fonts[key] = ImageFont.truetype(FONTDIR + ('Times New Roman Bold.ttf' if bold else 'Times New Roman.ttf'), size * 10)
    return _fonts[key].getlength(text) / 10 / 72


def wrap(text, max_w, size, bold=False):
    """Greedy word wrap by measured width; explicit '\n' kept."""
    out = []
    for para in text.split('\n'):
        line = ''
        for word in para.split(' '):
            trial = (line + ' ' + word).strip()
            if line and width_in(trial, size, bold) > max_w:
                out.append(line); line = word
            else:
                line = trial
        out.append(line)
    return out


def lh(size):
    return size * 1.17 / 72


def box(ax, x, y, w, h, fill=PALE, edge=SLATE, lw=0.6, rounded=True):
    style = 'round,pad=0,rounding_size=0.035' if rounded else 'square,pad=0'
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=style, fc=fill, ec=edge, lw=lw))


def text_block(ax, x, y, lines, size, w=None, align='center', color='black', bold_first=False, bold_last=False):
    """lines drawn top-down starting at y (top); x is left edge (align left) or box left (center, needs w)."""
    for k, ln in enumerate(lines):
        bold = (bold_first and k == 0) or (bold_last and k == len(lines) - 1)
        xx = x + w / 2 if align == 'center' else x
        ax.text(xx, y + k * lh(size), ln, ha=align, va='top', fontsize=size, color=color,
                fontweight='bold' if bold else 'normal')


def arrow(ax, x0, y0, x1, y1, color=SLATE, lw=0.6):
    ax.annotate('', xy=(x1, y1), xytext=(x0, y0),
                arrowprops=dict(arrowstyle='-|>,head_length=0.35,head_width=0.18', color=color, lw=lw,
                                shrinkA=0, shrinkB=0))


# ---------------- content ----------------
STEPS = [
    ('1  Sources', 'Scopus (36 searches), ReliefWeb, GDELT DOC 2.0, YouTube, TikTok; searched 16 Jun – 15 Jul 2026',
     '57,048 results identified'),
    ('2  Keyword screening', 'metadata only (title, abstract, description); SDS, impact and negative keywords; GDELT classifier',
     'then manual eligibility review'),
    ('3  LLM classification', 'full taxonomy: 7 categories, 30 subcategories, impact anchors; multi-label, multi-location',
     '1,791 entries, 1,419 documents'),
    ('4  Geolocation', 'spaCy place names matched to the GeoNames gazetteer; checked in the LLM pass; ISO 3166-1 codes',
     '1,248 entries with a country'),
    ('5  Review and validation', 'every entry checked by hand; 155 exact duplicates removed; blind recode of 200 records',
     '1,636 entries; category agreement 85.6%'),
]

STAGES = ['Identification', 'Duplicates and scope', 'Screening: metadata', 'Screening: automated relevance',
          'Eligibility: manual review', 'Classification (LLM pass)']

# per source: stage index -> (main text, exclusion text or None)
FLOW = {
    'Scopus†': {
        0: ('Scopus†\n36 searches\n8,161 records', None),
        1: ('5,786 records\n3,378 unique DOIs', '−4,783: out of scope by design (weather/climate, cryosphere) 2,375; duplicates across searches 2,408'),
        2: ('2,879 DOIs', '−499: not an article, review or letter'),
        3: ('2,756 DOIs', '−123: astronomy terms 33; low impact-keyword score 90'),
        4: ('1,000 papers', '−1,756: no explicit dust-attributable impact, or not about SDS (e.g. Martian dust)'),
        5: ('999 papers\n1,310 entries', '−1: legacy label, removed at label cleanup'),
    },
    'ReliefWeb*': {
        0: ('ReliefWeb*\n263 reports', None),
        3: ('43 reports\n(45 records)', '−220: not focused on SDS, or no dust-related impact'),
        5: ('40 reports\n65 entries', '−3: removed at LLM pass and review'),
    },
    'GDELT': {
        0: ('GDELT DOC 2.0\n18,464 articles', None),
        2: ('3,455 articles', '−15,009: no SDS term in title'),
        3: ('552 articles', '−2,903: false-positive terms (e.g. Sandstorm Gold) 454; classifier “other” or confidence < 0.5: 2,449'),
        4: ('219 articles', '−333: no dust-related impact, not about SDS, or duplicate URL'),
        5: ('214 articles\n216 entries', '−5: removed at LLM pass'),
    },
    'YouTube': {
        0: ('YouTube\n9 batches\n29,975 results', None),
        1: ('12,784 unique videos', '−17,191: duplicate results'),
        2: ('12,580 unique titles', '−204: duplicate titles'),
        3: ('553 videos', '−12,027: title keyword score < 2, or no causal link'),
        4: ('539 videos checked', '−14: not checked'),
        5: ('128 videos\n150 entries', '−411: no dust-related impact, or not about SDS'),
    },
    'TikTok': {
        0: ('TikTok\n3 pulls\n185 results', None),
        1: ('133 unique videos', '−52: duplicate results'),
        3: ('108 videos', '−25: no dust-related impact (no impact keywords)'),
        5: ('38 videos\n50 entries', '−70: no dust-related impact, or not about SDS'),
    },
}


def scopus_key():
    """Scopus search design (Claire's search log = scopus_lit_search/TableS2_scopus_queries.csv)."""
    s2 = pd.read_csv(S2)
    assert len(s2) == 36 and s2['Records_returned'].sum() == 8161, 'Table S2 changed: update the Scopus key'
    per = s2.groupby('Category', sort=False).size()
    short = {'Transportation and Safety': 'Transportation', 'Agriculture and Food Systems': 'Agriculture',
             'Infrastructure and Energy': 'Infrastructure', 'Socioeconomic Impacts': 'Socioeconomic'}
    cats = ' · '.join(f'{short.get(c, c)} {n}' for c, n in per.items())
    return [
        ('b', '† Scopus searches: one per subcategory, 36 in all (full strings in Table S2)'),
        ('q', 'TITLE-ABS-KEY( SDS block AND subcategory terms )'),
        ('n', 'SDS block: "sand storm*" OR "dust storm*" OR "desert dust" OR "aeolian dust" OR "dust outbreak*"'),
        ('n', 'Example, Cardiovascular Health: SDS block AND ("cardio*"); Respiratory Health: SDS block AND ("respiratory" '
              'OR "asthma" OR "copd" OR "bronch*" OR "breath*" OR "cough" OR …)'),
        ('n', f'Searches per category: {cats}'),
        ('n', 'Aviation and energy add AND NOT ("mars" OR "martian"). Run 16 Jun 2026; companion animal, tourism and a '
              'second rail search 24 Jun. Limited to articles, reviews and letters.'),
        ('n', 'Excluded by design: weather/climate (2,346 records) and cryosphere (29); contaminant deposition (4) '
              'merged into other subcategories.'),
    ]


NOTES = [
    '* ReliefWeb: query reconstructed 2026-10-29 ("dust storm" OR sandstorm OR "sand storm"; reports posted on or before '
    '15 July 2026); the original query string was not recorded.',
    'Entries: one record per source document × subcategory × location. 45 ReliefWeb records come from 43 reports (two split into two records each).',
]


def main():
    fig = plt.figure(figsize=(W, 11))      # height trimmed after layout
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.axis('off')
    L = 0.22                               # left margin for panel letters
    y = 0.06

    # ---------- (a) pipeline strip ----------
    n, g = len(STEPS), 0.16
    bw = (W - L - 0.03 - g * (n - 1)) / n
    blocks = []
    for t, body, o in STEPS:
        lines = [t] + wrap(body, bw - 2 * PAD, FS_SMALL) + wrap(o, bw - 2 * PAD, FS_SMALL, bold=True)
        blocks.append((lines, len(wrap(o, bw - 2 * PAD, FS_SMALL, bold=True))))
    bh = max(len(b[0]) for b in blocks) * lh(FS_SMALL) + 2 * PAD + 0.01
    for k, (lines, nout) in enumerate(blocks):
        x = L + k * (bw + g)
        last = k == n - 1
        box(ax, x, y, bw, bh, fill=FINAL_FILL if last else PALE, edge=FINAL_LINE if last else SLATE)
        ax.text(x + PAD, y + PAD, lines[0], ha='left', va='top', fontsize=FS, fontweight='bold')
        for j, ln in enumerate(lines[1:-nout]):
            ax.text(x + PAD, y + PAD + (j + 1) * lh(FS_SMALL) + 0.01, ln, ha='left', va='top', fontsize=FS_SMALL)
        for j, ln in enumerate(lines[-nout:]):
            ax.text(x + PAD, y + bh - PAD - (nout - j) * lh(FS_SMALL), ln, ha='left', va='top', fontsize=FS_SMALL, fontweight='bold')
        if k < n - 1:
            arrow(ax, x + bw, y + bh / 2, x + bw + g, y + bh / 2, lw=0.8)
    ax.text(0.02, y - 0.01, '(a)', ha='left', va='top', fontsize=PT, fontweight='bold')
    y += bh + 0.12
    ax.plot([L, W - 0.03], [y, y], color='#BBBBBB', lw=0.5)
    y += 0.1
    top_b = y

    # ---------- (b) screening flow ----------
    ncol, gx, mw = 6, 0.12, 0.62           # stage columns, gap, merged-column width
    cw = (W - L - 0.03 - mw - gx * ncol) / ncol
    xs = [L + k * (cw + gx) for k in range(ncol)]
    xm = xs[-1] + cw + gx
    # header row
    hl = [wrap(s, cw - 2 * PAD, FS_SMALL, bold=True) for s in STAGES] + [['Included']]
    hh = max(len(h) for h in hl) * lh(FS_SMALL) + 2 * PAD
    for k, h in enumerate(hl):
        x, w_ = (xs[k], cw) if k < ncol else (xm, mw)
        box(ax, x, y, w_, hh, fill=SLATE, edge=SLATE, rounded=False)
        y0 = y + (hh - len(h) * lh(FS_SMALL)) / 2
        for j, ln in enumerate(h):
            ax.text(x + w_ / 2, y0 + j * lh(FS_SMALL), ln, ha='center', va='top', fontsize=FS_SMALL, fontweight='bold', color='white')
    ax.text(0.02, y - 0.01, '(b)', ha='left', va='top', fontsize=PT, fontweight='bold')
    y += hh + 0.08
    rows_top = y
    row_mid = []
    for src, cells in FLOW.items():
        mains = {k: wrap(m, cw - 2 * PAD, FS) for k, (m, _) in cells.items()}
        excls = {k: wrap(e, cw - 2 * PAD, FS_SMALL) for k, (_, e) in cells.items() if e}
        mh = max(len(v) for v in mains.values()) * lh(FS) + 2 * PAD
        eh = max([len(v) for v in excls.values()] + [0]) * lh(FS_SMALL) + 2 * PAD
        ks = sorted(cells)
        for k in ks:
            first = k == 0
            box(ax, xs[k], y, cw, mh)
            lines = mains[k]
            y0 = y + (mh - len(lines) * lh(FS)) / 2
            for j, ln in enumerate(lines):
                ax.text(xs[k] + cw / 2, y0 + j * lh(FS), ln, ha='center', va='top', fontsize=FS,
                        fontweight='bold' if first and j == 0 else 'normal')
            if k in excls:
                ey = y + mh + 0.07
                e_lines = excls[k]
                box(ax, xs[k], ey, cw, len(e_lines) * lh(FS_SMALL) + 2 * PAD, fill='white', edge=GREY, rounded=False)
                for j, ln in enumerate(e_lines):
                    ax.text(xs[k] + PAD, ey + PAD + j * lh(FS_SMALL), ln, ha='left', va='top', fontsize=FS_SMALL, color='#222222')
                arrow(ax, xs[k] + cw / 2, y + mh, xs[k] + cw / 2, ey, color=GREY, lw=0.5)
        for a_, b_ in zip(ks, ks[1:]):
            arrow(ax, xs[a_] + cw, y + mh / 2, xs[b_], y + mh / 2)
        arrow(ax, xs[ks[-1]] + cw, y + mh / 2, xm, y + mh / 2)
        row_mid.append(y + mh / 2)
        y += mh + (0.07 + eh if eh > 2 * PAD else 0) + 0.12
    rows_bot = y - 0.12
    # merged column: one tall box receiving every row
    box(ax, xm, rows_top, mw, rows_bot - rows_top)
    mtxt = ['Merged', '1,791', 'entries']
    for j, ln in enumerate(mtxt):
        ax.text(xm + mw / 2, (rows_top + rows_bot) / 2 - 1.5 * lh(FS) + j * lh(FS), ln, ha='center', va='top', fontsize=FS,
                fontweight='bold' if j == 1 else 'normal')
    # deduplication and final database, under the merged column
    fy = rows_bot + 0.52
    fw = 2.1
    fx = xm + mw - fw
    flines = ['Final database: 1,636 entries', '1,404 source documents', '78 countries and territories + 5 regions',
              'Scopus 1,167 · GDELT 211 · YouTube 150 · ReliefWeb 65 · TikTok 43']
    flines = [l for f in flines for l in wrap(f, fw - 2 * PAD, FS)]
    fh = len(flines) * lh(FS) + 2 * PAD
    box(ax, fx, fy, fw, fh, fill=FINAL_FILL, edge=FINAL_LINE)
    for j, ln in enumerate(flines):
        ax.text(fx + fw / 2, fy + PAD + j * lh(FS), ln, ha='center', va='top', fontsize=FS, fontweight='bold' if j == 0 else 'normal')
    ax_x = xm + mw / 2
    arrow(ax, ax_x, rows_bot, ax_x, fy)
    dw = 1.5
    dl = wrap('−155: exact duplicate entries (Scopus 143, TikTok 7, GDELT 5)', dw - 2 * PAD, FS_SMALL)
    dh = len(dl) * lh(FS_SMALL) + 2 * PAD
    dx, dy = ax_x - 0.1 - dw, rows_bot + 0.52 / 2 - dh / 2
    box(ax, dx, dy, dw, dh, fill='white', edge=GREY, rounded=False)
    for j, ln in enumerate(dl):
        ax.text(dx + PAD, dy + PAD + j * lh(FS_SMALL), ln, ha='left', va='top', fontsize=FS_SMALL, color='#222222')
    arrow(ax, ax_x, dy + dh / 2, dx + dw, dy + dh / 2, color=GREY, lw=0.5)
    # Scopus search key, bottom left beside the final database
    kx, ky, kw = L, rows_bot + 0.1, fx - 0.12 - L
    klines = []
    for kind, t in scopus_key():
        for ln in wrap(t, kw - 2 * PAD - 0.02, FS_SMALL, bold=kind in 'bq'):
            klines.append((kind, ln))
    kh = len(klines) * lh(FS_SMALL) + 2 * PAD
    box(ax, kx, ky, kw, kh, fill='white', edge=GREY, rounded=False)
    for j, (kind, ln) in enumerate(klines):
        ax.text(kx + PAD + (0.08 if kind == 'q' else 0), ky + PAD + j * lh(FS_SMALL), ln, ha='left', va='top',
                fontsize=FS_SMALL, fontweight='bold' if kind in 'bq' else 'normal', color='#222222')
    # footnotes, full width under everything
    y = max(fy + fh, ky + kh) + 0.12
    for note in NOTES:
        for ln in wrap(note, W - L - 0.03, FS_NOTE):
            ax.text(L, y, ln, ha='left', va='top', fontsize=FS_NOTE, color='#333333')
            y += lh(FS_NOTE)
        y += 0.03
    H = y + 0.05
    fig.set_size_inches(W, H)
    ax.set_ylim(H, 0)
    base = os.path.join(VIS, 'fig2_pipeline_prisma_v3')
    fig.savefig(base + '_300dpi.png', dpi=300)
    fig.savefig(base + '.pdf')
    fig.savefig(base + '_web.png', dpi=1600 / W)
    print(f'{base}: {W * 2.54:.1f} x {H * 2.54:.1f} cm; smallest text {FS_NOTE} pt')


if __name__ == '__main__':
    main()
