"""
Taxonomy treemap (paper outline v3, Fig. 3): one tile per subcategory, sized by
entries in the working file and grouped by category, in the category palette
shared with the source-comparison figures.

Outputs: visualizations/fig3_taxonomy_treemap.{pdf,_300dpi.png,_web.png}
"""
import collections, csv, os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
META_CSV = os.path.join(HERE, '..', 'database', 'sds_impacts_meta_deduped_v2.csv')
OUTDIR = os.path.join(HERE, '..', 'visualizations')

CATEGORY_COLORS = {  # same as build_source_comparison_figures.py and the map icons (icon_mapping.csv)
    "Human Health": "#d62828", "Ecosystem Health": "#27a04f",
    "Transportation and Safety": "#1b556d", "Agriculture and Food Systems": "#f39a16",
    "Infrastructure and Energy": "#6a4c93", "Socioeconomic Impacts": "#b5179e",
    "Animal Health": "#f77f00",
}
from chart_palette import palette  # SDS_PALETTE=soft -> soft colours, outputs suffixed _soft
CATEGORY_COLORS, PAL = palette(CATEGORY_COLORS)
plt.rcParams['font.family'] = 'Times New Roman'


def squarify(values, x, y, w, h):
    """Squarified treemap layout (Bruls et al. 2000). values sorted descending; returns (x, y, w, h) per value."""
    total = sum(values)
    values = [v * w * h / total for v in values]
    rects, row = [], []

    def worst(row, side):
        s = sum(row)
        return max(max(side ** 2 * r / s ** 2, s ** 2 / (side ** 2 * r)) for r in row)

    def layout(row, x, y, w, h):
        s = sum(row)
        if w >= h:  # stack the row vertically in a column on the left
            cw = s / h
            yy = y
            for r in row:
                rects.append((x, yy, cw, r / cw))
                yy += r / cw
            return x + cw, y, w - cw, h
        rh = s / w  # otherwise along the top
        xx = x
        for r in row:
            rects.append((xx, y, r / rh, rh))
            xx += r / rh
        return x, y + rh, w, h - rh

    for v in values:
        side = min(w, h)
        if not row or worst(row + [v], side) <= worst(row, side):
            row.append(v)
        else:
            x, y, w, h = layout(row, x, y, w, h)
            row = [v]
    if row:
        layout(row, x, y, w, h)
    return rects


def rel_lum(hex_color):
    c = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def label_color(bg):
    """white text where it reaches 3:1 on the tile (large-text threshold), else near-black"""
    return 'white' if 1.05 / (rel_lum(bg) + 0.05) >= 3 else '#222222'


def lighten(hex_color, f):
    c = [int(hex_color[i:i + 2], 16) for i in (1, 3, 5)]
    return '#' + ''.join(f'{int(v + (255 - v) * f):02x}' for v in c)


with open(META_CSV, newline='', encoding='utf-8-sig') as f:
    rows = list(csv.DictReader(f))
by_cat = collections.defaultdict(collections.Counter)
for r in rows:
    by_cat[r['category']][r['subcategory']] += 1
# Size order, except Agriculture moves up two places: in pure size order the two orange
# categories (Agriculture, Animal Health) are the smallest and always end up side by side.
CAT_ORDER = ["Human Health", "Ecosystem Health", "Transportation and Safety", "Agriculture and Food Systems",
             "Infrastructure and Energy", "Socioeconomic Impacts", "Animal Health"]
cats = [c for c in CAT_ORDER if c in by_cat]
N = len(rows)

# Default: the original 16 x 9 in canvas (approved v3). --print17 draws at print size (17 cm = 6.7 in wide) so the
# labels print at their real size in Fig. 3; fonts and text paddings scale with F, outputs get a _17cm suffix.
import sys, textwrap
PRINT17 = '--print17' in sys.argv
W, H = (6.7, 3.9) if PRINT17 else (16.0, 9.0)
F = 0.72 if PRINT17 else 1.0   # font scale (9.5 pt max tile label -> 6.8 pt)
G = F                          # text padding scale (inches)
SUFFIX = ('_17cm' if PRINT17 else '') + PAL
fig = plt.figure(figsize=(W, H))
ax = fig.add_axes([0, 0, 1, 1])  # 1 data unit = 1 inch, so text can be fitted to tiles
ax.set_xlim(0, W); ax.set_ylim(H, 0); ax.axis('off')
renderer = fig.canvas.get_renderer()


def fit_text(x, y, lines, maxw, maxh, fs_max, fs_min=6.5, **kw):
    fs_max, fs_min = fs_max * F, max(5.0, fs_min * F)
    """Place text at the largest size in [fs_min, fs_max] that fits maxw x maxh inches; None if it never fits."""
    fs = fs_max
    while fs >= fs_min:
        t = ax.text(x, y, '\n'.join(lines), fontsize=fs, va='top', ha='left', **kw)
        bb = t.get_window_extent(renderer)
        if bb.width / fig.dpi <= maxw and bb.height / fig.dpi <= maxh:
            return t
        t.remove()
        fs -= 0.25
    return None
cat_rects = squarify([sum(by_cat[c].values()) for c in cats], 0, 0, W, H)
small, keyed = [], []
for cat, (cx, cy, cw, ch) in zip(cats, cat_rects):
    color = CATEGORY_COLORS[cat]
    subs = by_cat[cat].most_common()
    pad = 0.05 * G
    n_cat = sum(n for _, n in subs)
    head_txt = f'{cat}  ({n_cat:,}; {100 * n_cat / N:.1f}%)'
    hc = label_color(color)
    ax.add_patch(Rectangle((cx, cy), cw, ch, facecolor=color, edgecolor='white', linewidth=3 * G))
    # header on one line if it fits; a narrow category gets a taller header with the name wrapped
    head = 0.32 * G
    if not fit_text(cx + 0.08 * G, cy + 0.05 * G, [head_txt], cw - 0.16 * G, head - 0.06 * G, 10.5, 7, fontweight='bold', color=hc):
        words = cat.split()
        lines = next(([' '.join(words[:k]), ' '.join(words[k:])] for k in range(len(words) - 1, 0, -1)
                      if fit_text(cx + 0.08 * G, cy + 0.05 * G, [' '.join(words[:k])], cw - 0.16 * G, 1, 9, 7, alpha=0) is not None), [cat])
        for t in list(ax.texts):
            if t.get_alpha() == 0:
                t.remove()
        lines = [l for l in lines if l] + [f'({n_cat:,}; {100 * n_cat / N:.1f}%)']
        head = (0.18 * len(lines) + 0.08) * G
        if not fit_text(cx + 0.08 * G, cy + 0.05 * G, lines, cw - 0.16 * G, head - 0.06 * G, 9, 6.5, fontweight='bold', color=hc):
            for wdt in (12, 10, 8):
                lines = textwrap.wrap(cat, wdt, break_long_words=False) + [f'({n_cat:,}; {100 * n_cat / N:.1f}%)']
                head = (0.18 * len(lines) + 0.08) * G
                if fit_text(cx + 0.08 * G, cy + 0.05 * G, lines, cw - 0.16 * G, head - 0.06 * G, 9, 6.5, fontweight='bold', color=hc):
                    break
            else:
                head = 0.32 * G
                fit_text(cx + 0.08 * G, cy + 0.05 * G, [f'{n_cat:,}'], cw - 0.16 * G, head - 0.06 * G, 8, 6, fontweight='bold', color=hc)
                small.append(f'category {cat} ({n_cat}; {100 * n_cat / N:.1f}%)')
    sub_rects = squarify([n for _, n in subs], cx + pad, cy + head, cw - 2 * pad, ch - head - pad)
    for i, ((sub, n), (sx, sy, sw, sh)) in enumerate(zip(subs, sub_rects)):
        tile = lighten(color, 0.12 + 0.05 * (i % 3))
        ax.add_patch(Rectangle((sx, sy), sw, sh, facecolor=tile, edgecolor='white', linewidth=1 * G))
        words = sub.split()
        options = [[sub, str(n)]] + [[' '.join(words[:k]), ' '.join(words[k:]), str(n)] for k in range(1, len(words))]
        if PRINT17:  # narrow tiles at print size: deeper wraps, then the count on the last line of the name
            for wdt in (14, 11, 9, 7):
                ls = textwrap.wrap(sub, wdt, break_long_words=False)
                options += [ls + [str(n)], ls[:-1] + [f'{ls[-1]} ({n})']]
        if not any(fit_text(sx + 0.06 * G, sy + 0.05 * G, o, sw - 0.12 * G, sh - 0.08 * G, 9.5, color=label_color(tile)) for o in options):
            # print size: a key number in the tile, named in the note
            if PRINT17 and fit_text(sx + 0.03, sy + 0.02, [str(len(keyed) + 1)], sw - 0.04, sh - 0.03, 7, 5, color=label_color(tile), fontweight='bold'):
                keyed.append(f'{len(keyed) + 1} {sub} ({n})')
            else:
                small.append(f'{sub} ({n})')

note = (f'n = {N:,} entries. Tile area is proportional to entries per subcategory; categories are grouped by colour. '
        + (f'Numbered tiles: ' + '; '.join(keyed) + '. ' if keyed else '')
        + (f'Tiles too small to label: ' + '; '.join(small) + '.' if small else ''))
ax.text(0, H + 0.12 * G, '\n'.join(textwrap.wrap(note, 150 if PRINT17 else 230)), fontsize=8 * F if not PRINT17 else 5.8, color='#666666', ha='left', va='top')
for ext, kw in [('pdf', {}), ('_300dpi.png', {'dpi': 300}), ('_web.png', {'dpi': 110})]:
    sep = '.' if ext == 'pdf' else ''
    fig.savefig(os.path.join(OUTDIR, f'fig3_taxonomy_treemap{SUFFIX}{sep}{ext}'), bbox_inches='tight', facecolor='white', **kw)
print(f'Saved fig3_taxonomy_treemap{SUFFIX}; {len(keyed)} numbered, {len(small)} unlabeled: {small}')
