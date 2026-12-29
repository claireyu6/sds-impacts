"""
"Table 3": a standalone classification reference (no country dimension,
unlike Tables 1-2) that assigns every specific impact in the taxonomy to one
of three realms -- Positive, Neutral, or Negative.

  Positive  -- inherently beneficial (nutrient-fertilization effects, positive
               aesthetic/scenic experience)
  Neutral   -- no inherent valence: purely descriptive/mechanistic phenomena
               (e.g. microbial transport, biomarker measurement), or response/
               adaptation activity (e.g. disaster relief, preparedness)
  Negative  -- adverse (disease, mortality, damage, disruption, contamination,
               loss, degradation) -- the large majority of the taxonomy

Covers the full taxonomy (167 specific impacts), including specific impacts
with zero occurrences in the current database. Laid out as N_BLOCKS
side-by-side column blocks (categories kept intact, never split across a
block boundary) so the figure reads wide rather than long.

Monochrome: black text/borders only; light gray used solely for category
shading (not color). Times New Roman throughout.

Outputs (PDF, 300dpi PNG, web PNG) land in summer_26/visualizations/.
"""
import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

from build_impact_table import TAXONOMY

plt.rcParams['font.family'] = 'Times New Roman'
plt.rcParams['pdf.fonttype'] = 42  # embed as TrueType, not Type 3 bitmap -- searchable/selectable text

HERE = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.path.join(HERE, '..', 'visualizations')
os.makedirs(OUTDIR, exist_ok=True)

CATEGORY_ORDER = [
    "Human Health", "Animal Health", "Ecosystem Health", "Transportation and Safety",
    "Agriculture and Food Systems", "Infrastructure and Energy", "Socioeconomic Impacts",
]

POSITIVE = {
    "Increased phytoplankton biomass / blooms",
    "Ocean fertilization / iron supply",
    "Ocean carbon sequestration enhancement",
    "Forest fertilization",
    "Soil fertilization",
    "Soil/foliar nutrient enhancement (positive)",
    "Positive aesthetic/scenic experiences",
}
NEUTRAL = {
    "General aquatic-ecosystem effects (unspecified)",
    "General marine-ecosystem effects (unspecified)",
    "General terrestrial-ecosystem effects (unspecified)",
    "Marine community composition change",
    "Microorganism/aerobiome transport (general)",
    "Cardiovascular biomarkers (mechanistic)",
    "Livestock production/welfare impacts",
    "General economic impact (unspecified)",
    "Humanitarian/disaster relief response",
    "Health system preparedness",
}

def direction_of(label):
    if label in POSITIVE:
        return 'Positive'
    if label in NEUTRAL:
        return 'Neutral'
    return 'Negative'

items_by_cat = {cat: [] for cat in CATEGORY_ORDER}
for cat in CATEGORY_ORDER:
    subs_in_cat = sorted({s for (c, s) in TAXONOMY if c == cat})
    for sub in subs_in_cat:
        for label, kw in TAXONOMY[(cat, sub)]:
            items_by_cat[cat].append((sub, label, direction_of(label)))

all_items = [(cat, sub, label, d) for cat in CATEGORY_ORDER for sub, label, d in items_by_cat[cat]]
n_pos = sum(1 for *_, d in all_items if d == 'Positive')
n_neu = sum(1 for *_, d in all_items if d == 'Neutral')
n_neg = sum(1 for *_, d in all_items if d == 'Negative')
print(f'Specific impacts: {len(all_items)} total -- {n_pos} Positive, {n_neu} Neutral, {n_neg} Negative')

# =========================================================================
BLACK = '#000000'
GRID_THIN = '#cccccc'
GRAY_FILL = '#f0f0f0'

ROW_H = 0.165
HEADER_H = 0.28
CAT_ROW_H = 0.26
TITLE_H = 0.42
BLOCK_GAP = 0.35

CAT_COL_W = 1.75
SUB_COL_W = 1.9
LABEL_COL_W = 2.75
DIR_COL_W = 0.9
BLOCK_W = CAT_COL_W + SUB_COL_W + LABEL_COL_W + DIR_COL_W

# ---- greedy-balance categories into N_BLOCKS side-by-side column blocks,
# never splitting a category across a block boundary. Balance and size by
# actual inches, not row *counts* -- a category's own header band is
# CAT_ROW_H tall, taller than an item row's ROW_H, so counting them as
# equivalent "rows" undershoots the true height of blocks with more
# categories (and clips their last row against the figure edge).
N_BLOCKS = 3
cat_height_in = {cat: CAT_ROW_H + len(items_by_cat[cat]) * ROW_H for cat in CATEGORY_ORDER}
total_height_in = sum(cat_height_in.values())
target_per_block = total_height_in / N_BLOCKS

blocks = [[] for _ in range(N_BLOCKS)]
block_loads = [0.0] * N_BLOCKS
bi = 0
for cat in CATEGORY_ORDER:
    if bi < N_BLOCKS - 1 and block_loads[bi] > 0 and block_loads[bi] + cat_height_in[cat] > target_per_block * 1.15:
        bi += 1
    blocks[bi].append(cat)
    block_loads[bi] += cat_height_in[cat]

for i, b in enumerate(blocks):
    print(f'Block {i+1}: {b}  ({block_loads[i]:.2f}in)')

n_blocks_used = sum(1 for b in blocks if b)
max_block_content_h = max(block_loads) if block_loads else 0
table_h = HEADER_H + max_block_content_h

fig_w = n_blocks_used * BLOCK_W + (n_blocks_used - 1) * BLOCK_GAP
fig_h = TITLE_H + table_h + 0.15

fig = plt.figure(figsize=(fig_w, fig_h), dpi=300)
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, fig_w)
ax.set_ylim(0, fig_h)
ax.invert_yaxis()
ax.axis('off')

ax.text(fig_w / 2, TITLE_H / 2,
        'Table 3. Direction-of-Effect Classification of Specific Impacts',
        ha='center', va='center', fontsize=12, fontweight='bold', color=BLACK)

headers = ['Category', 'Subcategory', 'Specific Impact', 'Direction']
widths = [CAT_COL_W, SUB_COL_W, LABEL_COL_W, DIR_COL_W]

y0 = TITLE_H
for bidx, block_cats in enumerate(blocks):
    if not block_cats:
        continue
    x0 = bidx * (BLOCK_W + BLOCK_GAP)
    xs = [x0]
    for w in widths:
        xs.append(xs[-1] + w)

    y = y0
    for h, xL, xR in zip(headers, xs[:-1], xs[1:]):
        ax.add_patch(Rectangle((xL, y), xR - xL, HEADER_H, facecolor=GRAY_FILL, edgecolor=BLACK, linewidth=0.7))
        ax.text((xL + xR) / 2, y + HEADER_H / 2, h, ha='center', va='center', fontsize=8.5, fontweight='bold', color=BLACK)
    y += HEADER_H

    for cat in block_cats:
        rows = items_by_cat[cat]
        ax.add_patch(Rectangle((x0, y), BLOCK_W, CAT_ROW_H, facecolor=GRAY_FILL, edgecolor=BLACK, linewidth=0.6))
        ax.text(x0 + 0.06, y + CAT_ROW_H / 2, cat, ha='left', va='center', fontsize=8, fontweight='bold', color=BLACK)
        y += CAT_ROW_H
        for i, (sub, label, direction) in enumerate(rows):
            if i % 2 == 1:
                ax.add_patch(Rectangle((x0, y), BLOCK_W, ROW_H, facecolor=GRAY_FILL, edgecolor='none', zorder=0))
            ax.text(x0 + CAT_COL_W + 0.06, y + ROW_H / 2, sub, ha='left', va='center', fontsize=6.8, color=BLACK)
            ax.text(x0 + CAT_COL_W + SUB_COL_W + 0.06, y + ROW_H / 2, label, ha='left', va='center', fontsize=6.8, color=BLACK)
            dir_x = x0 + CAT_COL_W + SUB_COL_W + LABEL_COL_W
            ax.text(dir_x + DIR_COL_W / 2, y + ROW_H / 2, direction, ha='center', va='center', fontsize=6.8, color=BLACK)
            ax.plot([x0, x0 + BLOCK_W], [y, y], color=GRID_THIN, linewidth=0.3, zorder=1)
            y += ROW_H

    ax.add_patch(Rectangle((x0, y0 + HEADER_H), BLOCK_W, y - (y0 + HEADER_H), facecolor='none', edgecolor=BLACK, linewidth=0.8))
    for xL in xs:
        ax.plot([xL, xL], [y0, y], color=BLACK, linewidth=0.5, zorder=4)

def savefig(stem):
    fig.savefig(f'{OUTDIR}/{stem}_300dpi.png', dpi=300, bbox_inches='tight', facecolor='white')
    print(f'Saved {stem}_300dpi.png  [{fig_w:.1f}in x {fig_h:.1f}in]')
    fig.savefig(f'{OUTDIR}/{stem}_web.png', dpi=110, bbox_inches='tight', facecolor='white')
    print(f'Saved {stem}_web.png')
    try:
        fig.savefig(f'{OUTDIR}/{stem}.pdf', bbox_inches='tight', facecolor='white')
        print(f'Saved {stem}.pdf')
    except Exception as e:
        print(f'PDF export failed ({e}); PNG outputs are still saved.')

savefig('table3_direction_classification')
plt.close(fig)
