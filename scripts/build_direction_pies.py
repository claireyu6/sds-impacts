"""
Direction of effect as pie charts: one row per category (larger category pie on the left, then one pie per
subcategory), each showing the share of entries whose documented effect is negative / neutral / positive.

Direction per entry follows build_direction_bars.py (Fig. 3b) exactly: the specific impacts it matches
(classify_impacts) are positive if any is positive, neutral if all are neutral, otherwise negative; entries
matching no specific impact are left out and counted in the CSV. Colours = Fig. 3b (grayscale-safe, positive hatched).

Outputs: visualizations/fig_direction_pies{_300dpi.png,.pdf,_web.png,.csv}
"""
import ast, collections, csv, os, textwrap
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from build_impact_table import classify_impacts

HERE = os.path.dirname(os.path.abspath(__file__))
META_CSV = os.path.join(HERE, '..', 'database', 'sds_impacts_meta_deduped_v2.csv')
OUT = os.path.join(HERE, '..', 'visualizations', 'fig_direction_pies')
DIR_STYLE = {'Negative': ('#4D4D4D', ''), 'Neutral': ('#C8C8C8', ''), 'Positive': ('#2B6CB0', '////')}
PAL = '_soft' if os.environ.get('SDS_PALETTE', '').lower() == 'soft' else ''  # see chart_palette.py
if PAL:  # diverging pair + gray midpoint (Claire 2026-12-19: "not monochrome"); validated: CVD dE >= 8.2, normal >= 18.8 (negative lightened from #9E3D4F)
    DIR_STYLE = {'Negative': ('#C27482', ''), 'Neutral': ('#D6D6D6', ''), 'Positive': ('#3B93B8', '////')}
    OUT += PAL
CATEGORY_ORDER = ["Human Health", "Ecosystem Health", "Transportation and Safety", "Infrastructure and Energy",
                  "Socioeconomic Impacts", "Agriculture and Food Systems", "Animal Health"]
SMALL_N = 5  # pies below this n are drawn smaller (same colours, so a negative pie never looks neutral)
plt.rcParams['font.family'] = 'Times New Roman'
plt.rcParams['hatch.color'] = '#CFE7F3' if PAL else '#9EC5EC'
plt.rcParams['hatch.linewidth'] = 0.6

d = {}
for node in ast.walk(ast.parse(open(os.path.join(HERE, 'build_table3_direction_classification.py')).read())):
    if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') in ('POSITIVE', 'NEUTRAL'):
        d[node.targets[0].id] = ast.literal_eval(node.value)
direction = lambda l: 'Positive' if l in d['POSITIVE'] else 'Neutral' if l in d['NEUTRAL'] else 'Negative'

sub = collections.defaultdict(collections.Counter)
unmatched = collections.Counter()
with open(META_CSV, newline='', encoding='utf-8-sig') as f:
    for r in csv.DictReader(f):
        labels = [l for l in classify_impacts(r['category'], r['subcategory'], r['title']) if not l.startswith('Other/unspecified')]
        if not labels:
            unmatched[(r['category'], r['subcategory'])] += 1
            continue
        dirs = {direction(l) for l in labels}
        sub[(r['category'], r['subcategory'])]['Positive' if 'Positive' in dirs else 'Neutral' if dirs == {'Neutral'} else 'Negative'] += 1
cat = collections.defaultdict(collections.Counter)
for (c, s), cnt in sub.items():
    cat[c].update(cnt)
subs_of = {c: sorted([s for (cc, s) in sub if cc == c], key=lambda s: -sum(sub[(c, s)].values())) for c in CATEGORY_ORDER}

with open(OUT + '.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['category', 'subcategory', 'n_matched', 'negative', 'neutral', 'positive', 'pct_negative', 'pct_neutral', 'pct_positive', 'n_unmatched'])
    for c in CATEGORY_ORDER:
        for s, cnt in [('(all)', cat[c])] + [(s, sub[(c, s)]) for s in subs_of[c]]:
            n = sum(cnt.values())
            um = sum(v for (cc, ss), v in unmatched.items() if cc == c and (s == '(all)' or ss == s))
            w.writerow([c, s, n] + [cnt[k] for k in DIR_STYLE] + [round(100 * cnt[k] / n, 1) for k in DIR_STYLE] + [um])


def pie(ax, cnt, big=False):
    n = sum(cnt.values())
    vals = [(k, cnt[k]) for k in DIR_STYLE if cnt[k]]
    radius = 1.0 if n >= SMALL_N else 0.6
    wedges, _ = ax.pie([v for _, v in vals], startangle=90, counterclock=False,
                       colors=[DIR_STYLE[k][0] for k, _ in vals], radius=radius,
                       wedgeprops=dict(edgecolor='white', linewidth=1.2 if big else 0.8))
    for wdg, (k, _) in zip(wedges, vals):
        wdg.set_hatch(DIR_STYLE[k][1])
    ax.set_aspect('equal'); ax.set_xlim(-1.05, 1.05); ax.set_ylim(-1.05, 1.05)
    # shares under the pie only when it is mixed; a single-direction pie says it in words
    if len(vals) == 1:
        share = f'100% {vals[0][0].lower()}'
    else:
        share = ' / '.join(f'{round(100 * cnt[k] / n)}' for k in DIR_STYLE) + '%'
    return n, share


# ---- layout: one block per category (category pie left, subcategory pies wrapping in rows of SUB_COLS),
# blocks stacked in two page columns; the legend and notes fill the empty slot at the bottom left
SUB_COLS = 4
PAGE_COLS = [["Human Health", "Ecosystem Health", "Transportation and Safety"],
             ["Infrastructure and Energy", "Socioeconomic Impacts", "Agriculture and Food Systems", "Animal Health"]]
rows_of = {c: -(-len(subs_of[c]) // SUB_COLS) for c in CATEGORY_ORDER}
NROW = max(sum(rows_of[c] for c in col) for col in PAGE_COLS)
BLOCK = 1 + SUB_COLS
fig = plt.figure(figsize=(6.7, 5.3), dpi=300)  # 17 cm wide
gs = fig.add_gridspec(NROW, 2 * BLOCK + 1, width_ratios=[1.15] + [1] * SUB_COLS + [0.22] + [1.15] + [1] * SUB_COLS,
                      left=0.005, right=0.995, top=0.925, bottom=0.07, wspace=0.18, hspace=1.15)
for pc, col in enumerate(PAGE_COLS):
    c0 = pc * (BLOCK + 1)
    r = 0
    for c in col:
        nr = rows_of[c]
        ax = fig.add_subplot(gs[r:r + nr, c0])
        n, share = pie(ax, cat[c], big=True)
        ax.set_title('\n'.join(textwrap.wrap(c, 15, break_long_words=False)), fontsize=6.8, fontweight='bold', pad=2)
        ax.text(0, -1.22, f'n = {n}\n{share}', ha='center', va='top', fontsize=5.8, fontweight='bold')
        for k, s_ in enumerate(subs_of[c]):
            ax = fig.add_subplot(gs[r + k // SUB_COLS, c0 + 1 + k % SUB_COLS])
            n, share = pie(ax, sub[(c, s_)])
            ax.set_title('\n'.join(textwrap.wrap(s_, 14, break_long_words=False)), fontsize=5.5, pad=2,
                         color='#222222' if n >= SMALL_N else '#666666')
            ax.text(0, -1.22, f'n = {n}\n{share}', ha='center', va='top', fontsize=5.2, color='#333333' if n >= SMALL_N else '#666666')
        # thin rule between blocks, in the gap above the block's titles
        if r:
            top = gs[r, c0].get_position(fig); right = gs[r, c0 + BLOCK - 1].get_position(fig)
            y = top.y1 + 0.056
            fig.add_artist(plt.Line2D([top.x0, right.x1], [y, y], color='#BBBBBB', lw=0.6))
        r += nr
    free_row = r  # first empty slot in this page column, if any
    if free_row < NROW:
        x0 = gs[free_row, c0].get_position(fig).x0; y1 = gs[free_row, c0].get_position(fig).y1 + 0.03
        handles = [plt.Rectangle((0, 0), 1, 1, facecolor=fc, hatch=h, edgecolor='white') for fc, h in DIR_STYLE.values()]
        fig.legend(handles, ['Negative effect', 'Neutral', 'Positive effect'], loc='upper left', bbox_to_anchor=(x0, y1),
                   ncol=3, frameon=False, fontsize=7, handlelength=1.4, columnspacing=1.2)
        n_um = sum(unmatched.values())
        fig.text(x0 + 0.005, y1 - 0.055,
                 'Bold pie: whole category; others: its subcategories,\nlargest first. Mixed pies list negative / neutral /\n'
                 f'positive shares. Small pies: n < {SMALL_N}.\n\n'
                 f'Entries are classed by the specific impacts they\nmatch: {sum(sum(v.values()) for v in sub.values()):,} entries; '
                 f'{n_um} match no specific\nimpact and are not shown.', fontsize=5.9, color='#444444', va='top', linespacing=1.35)
for ext, kw in (('_300dpi.png', {'dpi': 300}), ('.pdf', {}), ('_web.png', {'dpi': 110})):
    fig.savefig(OUT + ext, facecolor='white', **kw)
print(f'Saved fig_direction_pies: {len(CATEGORY_ORDER)} categories, {len(sub)} subcategories, {n_um} unmatched entries')

# ---- Fig. 3 v4: treemap (a) above the direction pies (b); pies rendered at the treemap's pixel width ----
import io
import numpy as np
from PIL import Image, ImageDraw, ImageFont
VIS = os.path.dirname(OUT)
a = Image.open(os.path.join(VIS, f'fig3_taxonomy_treemap_17cm{PAL}_300dpi.png')).convert('RGB')  # drawn at print size (build_taxonomy_treemap.py --print17)
buf = io.BytesIO(); fig.savefig(buf, format='png', dpi=a.width / fig.get_figwidth(), facecolor='white'); buf.seek(0)
b = Image.open(buf).convert('RGB')
b = b.resize((a.width, round(b.height * a.width / b.width)), Image.LANCZOS)  # rounding only
gap = round(a.width * 0.025)
out = Image.new('RGB', (a.width, a.height + gap + b.height), 'white')
out.paste(a, (0, 0)); out.paste(b, (0, a.height + gap))
draw = ImageDraw.Draw(out)
fs = round(a.width * 0.022)  # ~10 pt at 17 cm
font = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Bold.ttf', fs)
out = out.crop((0, 0, out.width, out.height)); pad = Image.new('RGB', (out.width + fs, out.height), 'white'); pad.paste(out, (fs, 0)); out = pad
draw = ImageDraw.Draw(out)
draw.text((0, 0), 'a', fill='black', font=font); draw.text((0, a.height + gap - fs // 2), 'b', fill='black', font=font)
stem3 = os.path.join(VIS, 'fig3_taxonomy_direction_v4' + PAL)
dpi = round(a.width / (17 / 2.54))  # prints 17 cm wide
out.save(stem3 + '_300dpi.png', dpi=(dpi, dpi))
fp = plt.figure(figsize=(out.width / dpi, out.height / dpi), dpi=dpi); fp.figimage(np.asarray(out), resize=False)
fp.savefig(stem3 + '.pdf', dpi=dpi); plt.close(fp)
out.resize((out.width * 110 // dpi * 1, out.height * 110 // dpi), Image.LANCZOS).save(stem3 + '_web.png')
print(f'Saved fig3_taxonomy_direction_v4: {out.width}x{out.height} px, {17 * out.height / out.width:.1f} cm tall at 17 cm wide')
