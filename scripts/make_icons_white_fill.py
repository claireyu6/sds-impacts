"""
Approved icon set with a white badge fill (Claire, Dec 15 2026, after Dr. Tong's "logos not
distinct enough"): the same glyphs, subcategory shades and coloured ring as mapping/icons/
(make_all_icons.py), but the badge is filled white instead of a pale tint of its own colour,
so the coloured glyph stands out. Writes only to mapping/icons_v2/; mapping/icons/ is untouched.

  png_badge_whitefill/<slug>.png
  png_category_whitefill/<slug>.png
  contact_sheet_whitefill_print.png  (+ _gray)  badges at printed size on the current map (2.4 mm)
  contact_sheet_whitefill_3x.png     (+ _gray)  the same at 3x, labelled, old tint vs white fill
"""
import csv, os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
from PIL import Image, ImageDraw, ImageFont

import make_all_icons as v1  # approved glyphs and shades; importing it writes nothing

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', 'mapping', 'icons')
OUT = os.path.join(HERE, '..', 'mapping', 'icons_v2')
BADGE_DIR = os.path.join(OUT, 'png_badge_whitefill')
CAT_DIR = os.path.join(OUT, 'png_category_whitefill')
for d in (BADGE_DIR, CAT_DIR):
    os.makedirs(d, exist_ok=True)
PRINT_MM = 0.24 * 25.4 * (17 / 2.54) / 17  # 0.24 in icons on the 17 in map, printed 17 cm wide = 2.4 mm


def render_whitefill(shape_fn, color, path):
    fig, ax = v1.new_fig()
    ax.add_patch(Circle((50, 50), 48, facecolor='#FFFFFF', edgecolor=color, linewidth=7, zorder=1))
    shape_fn(ax, color, v1.WHITE)
    fig.savefig(path, dpi=100, transparent=True)
    plt.close(fig)


def sheets(rows):
    font = lambda s: ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf', s)
    by_cat = {}
    for r in rows:
        by_cat.setdefault(r['category'], []).append(r)
    for scale, name in ((1, 'contact_sheet_whitefill_print.png'), (3, 'contact_sheet_whitefill_3x.png')):
        px = round(PRINT_MM / 25.4 * 300 * scale)
        col_w = 60 if scale == 1 else 260
        row_h = px * (2 if scale > 1 else 1) + (24 if scale == 1 else 70)
        sheet = Image.new('RGB', (30 + col_w * 8, 40 + row_h * len(by_cat)), '#e8e6e0')  # map land colour
        d = ImageDraw.Draw(sheet)
        for i, (cat, subs) in enumerate(by_cat.items()):
            y = 34 + i * row_h
            for j, r in enumerate(subs):
                x = 20 + col_w * j
                new = Image.open(os.path.join(BADGE_DIR, r['filename_slug'] + '.png')).convert('RGBA').resize((px, px), Image.LANCZOS)
                sheet.paste(new, (x, y), new)
                if scale > 1:  # approved (tint) version underneath, for comparison
                    old = Image.open(os.path.join(SRC, 'png_badge', r['filename_slug'] + '.png')).convert('RGBA').resize((px, px), Image.LANCZOS)
                    sheet.paste(old, (x, y + px + 4), old)
                    d.text((x + px + 8, y + 4), r['subcategory'][:22], fill='black', font=font(15))
        d.text((20, 6), 'White-fill badges on the map land colour, ' +
               (f'{PRINT_MM:.1f} mm (printed size)' if scale == 1 else 'shown at 3x; approved tint version below each'),
               fill='black', font=font(13 if scale == 1 else 20))
        sheet.save(os.path.join(OUT, name))
        sheet.convert('L').save(os.path.join(OUT, name.replace('.png', '_gray.png')))


if __name__ == '__main__':
    with open(os.path.join(SRC, 'icon_mapping.csv'), newline='', encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        render_whitefill(v1.SUBCAT_SHAPE[r['subcategory']], v1.SUBCAT_HEX[r['subcategory']],
                         os.path.join(BADGE_DIR, r['filename_slug'] + '.png'))
    for cat, shape_fn in v1.CATEGORY_SHAPE.items():
        render_whitefill(shape_fn, v1.CATEGORY_HEX[cat], os.path.join(CAT_DIR, v1.CATEGORY_SLUG[cat] + '.png'))
    sheets(rows)
    print(f'{len(rows)} subcategory + {len(v1.CATEGORY_SHAPE)} category white-fill badges -> mapping/icons_v2/')
