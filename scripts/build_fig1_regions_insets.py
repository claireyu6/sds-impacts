"""
Fig. 1 v4/v5 (Claire, 2026-12-19). v5 (--big-key): zoomed insets b-d kept, no S1-S7 outlines, key ~7 pt and counts ~5.5 pt at 17 cm.
v4: the main NDVI icon map with white-fill icons, plus
  - dashed outlines of the seven regional-map extents (Figs. S1-S7), labelled S1-S7, computed exactly as in
    build_regional_maps_compare.py (same merge radius, padding and aspect), and
  - three zoomed insets for the most crowded areas (counted 2026-12-19 after an 8-degree merge: Middle East 76
    icons, contiguous US 59, East Asia 57), each outlined on the main map and drawn below it as panels b-d.
Same icons (mapping/icons_v2/png_badge_whitefill), category colours, placement code (map_icon_common.place_points)
and NDVI basemap as the v3 Fig. 1 (build_icon_maps_compare.py with SDS_* overrides); that script and its
outputs are not touched.

  /opt/miniconda3/bin/python3 scripts/build_fig1_regions_insets.py
Outputs: mapping/static_map_icons_by_subcategory_ndvi_v4_{print.png, web.png, gray.png}, .pdf
"""
import csv, os, sys, textwrap
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.offsetbox import OffsetImage, AnnotationBbox
from matplotlib.patches import Rectangle
from PIL import Image

from map_icon_common import (ICONS_DIR, OUTDIR, SUBCAT_HEX, CATEGORY_ORDER, SUBCATS_BY_CAT,
                             load_icon, aggregate, merge_same_unit, place_points, draw_count_labels)
from regional_definitions import REGIONS, TARGET_ASPECT, DATA_PAD_FRAC, fit_to_aspect, region_feats

plt.rcParams['font.family'] = 'Times New Roman'
HERE = os.path.dirname(os.path.abspath(__file__))
NDVI_PNG = os.path.join(HERE, '_cache', 'ndvi_equirect_native.png')
BADGE_DIR = os.path.join(HERE, '..', 'mapping', 'icons_v2', 'png_badge_whitefill')
# --big-key (v5, Claire 2026-12-19): key text ~7 pt and count numbers ~5.5 pt at 17 cm (0.39x), counts of 1 dropped.
BIG = '--big-key' in sys.argv
STEM = 'static_map_icons_by_subcategory_ndvi_' + ('v5' if BIG else 'v4')
COUNT_FS = 14 if BIG else None     # None: v4 labels (map_icon_common.draw_count_labels, 5 pt, ~2 pt in print)
ICON_IN = 0.24                     # same icon size as v3 (3.1 mm at 17 cm)
MAIN_XLIM, MAIN_YLIM = (-170, 180), (-72, 82)

with open(os.path.join(ICONS_DIR, 'icon_mapping.csv'), newline='', encoding='utf-8') as _f:
    ICON = {r['subcategory']: os.path.join(BADGE_DIR, r['filename_slug'] + '.png') for r in csv.DictReader(_f)}

# zoomed insets: letter, title, rough box (lon0, lon1, lat0, lat1) grown to TARGET_ASPECT, merge radius (deg)
INSETS = [
    ('b', 'Contiguous United States', (-126, -66, 23, 50), 3),
    ('c', 'Middle East', (30, 63, 12, 42), 4),
    ('d', 'East Asia', (98, 145, 20, 50), 3),
]
HALO = [pe.withStroke(linewidth=2.2, foreground='#1a1a1a')]


def regional_extent(subregions):
    """Same extent as build_regional_maps_compare.build_regional_map."""
    feats = region_feats(merge_same_unit(aggregate('subcategory'), radius_deg=6), subregions)
    lons, lats = [f['lon'] for f in feats], [f['lat'] for f in feats]
    lon0, lon1, lat0, lat1 = min(lons), max(lons), min(lats), max(lats)
    pl, pt = max(3.0, DATA_PAD_FRAC * (lon1 - lon0)), max(3.0, DATA_PAD_FRAC * (lat1 - lat0))
    return fit_to_aspect(lon0 - pl, lon1 + pl, lat0 - pt, lat1 + pt, TARGET_ASPECT)


def background(ax, img, xlim, ylim):
    ax.imshow(img, extent=(-180, 180, -90, 90), zorder=0, aspect='auto', interpolation='bilinear')
    ax.set_xlim(*xlim); ax.set_ylim(*ylim)
    ax.set_xticks([]); ax.set_yticks([])


def draw_icons(ax, feats, xlim, ylim, ax_w_in, ax_h_in, group_deg, clamp=False, no_count_boxes=()):
    xdeg, ydeg = (xlim[1] - xlim[0]) / ax_w_in, (ylim[1] - ylim[0]) / ax_h_in
    jp = place_points(feats, xdeg, ydeg, ICON_IN, group_deg)
    if clamp:   # keep inset icons inside the panel, as the regional maps do
        mx, mt, mb = ICON_IN * 0.6 * xdeg, (ICON_IN * 0.5 + 0.12) * ydeg, ICON_IN * 0.6 * ydeg
        for f in jp:
            f['jlon'] = min(max(f['jlon'], xlim[0] + mx), xlim[1] - mx)
            f['jlat'] = min(max(f['jlat'], ylim[0] + mb), ylim[1] - mt)
    for f in jp:
        arr = load_icon(ICON.get(f['subcategory']))
        ab = AnnotationBbox(OffsetImage(arr, zoom=ICON_IN * 72 / arr.shape[0]), (f['jlon'], f['jlat']),
                            frameon=False, zorder=4, pad=0)
        ax.add_artist(ab)
    if COUNT_FS is None:
        draw_count_labels(ax, jp, ICON_IN, ydeg, lambda f: SUBCAT_HEX.get(f['subcategory'], '#888'))
    else:   # dark number with a white outline at the icon's top-right corner; single entries unnumbered
        for f in jp:
            if f['count'] < 2 or any(a <= f['lon'] <= b and c <= f['lat'] <= d for a, b, c, d in no_count_boxes):
                continue
            t = ax.text(f['jlon'] + ICON_IN * 0.30 * xdeg, f['jlat'] + ICON_IN * 0.22 * ydeg, str(f['count']),
                        ha='left', va='bottom', fontsize=COUNT_FS, fontweight='bold', color='#1a1a1a', zorder=6)
            t.set_path_effects([pe.withStroke(linewidth=3.2, foreground='white')])
    return len(jp)


def outline(ax, ext, label, dashed, lw, corner='tl', fs=16, outside=False):
    lon0, lon1, lat0, lat1 = ext
    r = Rectangle((lon0, lat0), lon1 - lon0, lat1 - lat0, fill=False, ec='white', lw=lw,
                  ls=(0, (5, 3)) if dashed else '-', zorder=3)
    r.set_path_effects([pe.withStroke(linewidth=lw + 1.6, foreground='#1a1a1a')])
    ax.add_patch(r)
    x = lon0 + 0.6 if corner[1] == 'l' else lon1 - 0.6
    y = lat1 - 0.6 if corner[0] == 't' else lat0 + 0.6
    va = 'top' if corner[0] == 't' else 'bottom'
    if outside:  # just above (or below) the box edge
        y = lat1 + 0.8 if corner[0] == 't' else lat0 - 0.8
        va = 'bottom' if corner[0] == 't' else 'top'
    t = ax.text(x, y, label, ha='left' if corner[1] == 'l' else 'right', va=va,
                fontsize=fs, fontweight='bold', color='white', zorder=7)
    t.set_path_effects(HALO)


def legend(lax, w_in, h_in):
    """Subcategory key, one category per column, sized so text prints at ~5.5 pt at 17 cm (0.39x)."""
    import textwrap
    lax.axis('off'); lax.set_xlim(0, w_in); lax.set_ylim(h_in, 0)
    cats = [c for c in CATEGORY_ORDER if c in SUBCATS_BY_CAT]
    cw = w_in / len(cats)
    icon, row, fs_h, fs = 0.32, 0.43, 15, 13.5
    for k, cat in enumerate(cats):
        x = k * cw
        lax.text(x, 0, '\n'.join(textwrap.wrap(cat, 17)), fontsize=fs_h, fontweight='bold', va='top', ha='left')
        y = 0.62
        for s_ in sorted(SUBCATS_BY_CAT[cat]):
            arr = load_icon(ICON.get(s_))
            lax.add_artist(AnnotationBbox(OffsetImage(arr, zoom=icon * 72 / arr.shape[0]), (x + icon / 2, y + icon / 2),
                                          frameon=False, box_alignment=(0.5, 0.5), pad=0))
            lax.text(x + icon + 0.07, y + icon / 2, '\n'.join(textwrap.wrap(s_, 21, break_on_hyphens=False)), fontsize=fs, va='center', ha='left',
                     linespacing=0.95)
            y += row


def legend_big(lax, w_in):
    """v5 key: five columns (Human Health | Animal + Ecosystem | Agriculture + Infrastructure | Socioeconomic |
    Transportation), text 18 pt (~7 pt at 17 cm), icons 0.46 in (~4.6 mm). Returns the height used (in)."""
    from PIL import ImageFont
    font = ImageFont.truetype('/System/Library/Fonts/Supplemental/Times New Roman.ttf', 180)
    def wid(t, fs): return font.getlength(t) / 180 * fs / 72
    def wrap(t, max_w, fs):
        lines, line = [], ''
        for w in t.split(' '):
            trial = (line + ' ' + w).strip()
            if line and wid(trial, fs) > max_w:
                lines.append(line); line = w
            else:
                line = trial
        return lines + [line]
    cols = [['Human Health'], ['Animal Health', 'Ecosystem Health'], ['Agriculture and Food Systems', 'Infrastructure and Energy'],
            ['Socioeconomic Impacts'], ['Transportation and Safety']]
    fs, fs_h, icon = 18, 19, 0.46
    cw = w_in / len(cols)
    lead = fs * 1.05 / 72
    items, used = [], 0
    for k, cats in enumerate(cols):
        x, y = k * cw, 0.0
        for cat in cats:
            for hl in wrap(cat, cw - 0.15, fs_h):
                items.append(('h', x, y, hl)); y += fs_h * 1.1 / 72
            y += 0.2
            for s_ in sorted(SUBCATS_BY_CAT[cat]):
                lines = wrap(s_, cw - icon - 0.22, fs)
                rh = max(icon, len(lines) * lead) + 0.12
                items.append(('i', x, y + rh / 2, (s_, lines))); y += rh
            y += 0.16
        used = max(used, y)
    lax.axis('off'); lax.set_xlim(0, w_in); lax.set_ylim(used, 0)
    for kind, x, y, v in items:
        if kind == 'h':
            lax.text(x, y, v, fontsize=fs_h, fontweight='bold', va='top', ha='left')
        else:
            s_, lines = v
            arr = load_icon(ICON.get(s_))
            lax.add_artist(AnnotationBbox(OffsetImage(arr, zoom=icon * 72 / arr.shape[0]), (x + icon / 2, y),
                                          frameon=False, box_alignment=(0.5, 0.5), pad=0))
            lax.text(x + icon + 0.1, y, '\n'.join(lines), fontsize=fs, va='center', ha='left', linespacing=1.0)
    return used


def key_height(w_in):
    """Height the big key needs, measured on a throwaway figure."""
    f = plt.figure(figsize=(w_in, 10)); h = legend_big(f.add_axes([0, 0, 1, 1]), w_in); plt.close(f)
    return h


def main():
    img = plt.imread(NDVI_PNG)
    W = 17.0
    mw = W - 0.4
    mh = mw * (MAIN_YLIM[1] - MAIN_YLIM[0]) / (MAIN_XLIM[1] - MAIN_XLIM[0])
    gap, iw = 0.25, (W - 0.4 - 2 * 0.25) / 3
    ih = iw / TARGET_ASPECT
    insets = INSETS
    n_max = max(len(SUBCATS_BY_CAT[c]) for c in CATEGORY_ORDER if c in SUBCATS_BY_CAT)
    lh = 0.62 + n_max * 0.43 + 0.75
    if BIG:
        kh = key_height(mw)
        lh = kh + 0.2 + 0.95
    H = 0.25 + mh + (0.45 + ih if insets else 0) + 0.35 + lh
    fig = plt.figure(figsize=(W, H), dpi=300)
    y_main = H - 0.25 - mh
    ax = fig.add_axes([0.2 / W, y_main / H, mw / W, mh / H])
    background(ax, img, MAIN_XLIM, MAIN_YLIM)
    # v5: counts inside the b-d outlines are left to the zoomed panels (too crowded at world scale)
    boxes = [fit_to_aspect(*bx, TARGET_ASPECT) for _, _, bx, _ in INSETS] if BIG else ()
    n_main = draw_icons(ax, merge_same_unit(aggregate('subcategory'), radius_deg=8), MAIN_XLIM, MAIN_YLIM, mw, mh, 5,
                        no_count_boxes=boxes)
    # S1-S7 outlines (dashed) and inset boxes (solid)
    corners = {'Middle East': 'br', 'Central Asia': 'tl', 'East Asia': 'tl', 'Africa': 'bl', 'Oceania': 'bl',
               'North America': 'tl', 'South America': 'bl'}
    for i, (name, stem, subs) in enumerate([] if BIG else REGIONS, start=1):   # v5: no S1-S7 outlines (Claire)
        outline(ax, regional_extent(subs), f'S{i}', dashed=True, lw=0.9, corner=corners.get(name, 'tl'), fs=16,
                outside=name == 'Central Asia')
    inset_ext = {}
    for letter, title, (a, b, c, d), _ in insets:
        ext = fit_to_aspect(a, b, c, d, TARGET_ASPECT)
        inset_ext[letter] = ext
        outline(ax, ext, letter, dashed=False, lw=1.8, corner='tr', fs=20, outside=True)
    if insets:
        ax.text(-0.004, 1.0, 'a', transform=ax.transAxes, ha='right', va='top', fontsize=21, fontweight='bold', family='Arial')
    # insets
    y_in = y_main - 0.45 - ih
    counts = {}
    for k, (letter, title, _, merge) in enumerate(insets):
        x = 0.2 + k * (iw + gap)
        iax = fig.add_axes([x / W, y_in / H, iw / W, ih / H])
        lon0, lon1, lat0, lat1 = inset_ext[letter]
        background(iax, img, (lon0, lon1), (lat0, lat1))
        feats = [f for f in merge_same_unit(aggregate('subcategory'), radius_deg=merge)
                 if lon0 <= f['lon'] <= lon1 and lat0 <= f['lat'] <= lat1]
        counts[letter] = draw_icons(iax, feats, (lon0, lon1), (lat0, lat1), iw, ih, merge, clamp=True)
        for s in iax.spines.values():
            s.set_edgecolor('#1a1a1a'); s.set_linewidth(1.2)
        iax.text(0, 1.015, letter, transform=iax.transAxes, ha='left', va='bottom', fontsize=21, fontweight='bold', family='Arial')
        iax.text(0.05, 1.015, title, transform=iax.transAxes, ha='left', va='bottom', fontsize=16)
    if BIG:
        lax = fig.add_axes([0.2 / W, 0.1 / H, mw / W, kh / H])
        legend_big(lax, mw)
        note = ('Solid outlines: zoomed panels b–d. Numbers: entries in that subcategory at that location; icons without '
                'a number are single entries. In a, numbers inside the b–d outlines are given in the zoomed panels.')
        fig.text(0.2 / W, (lh - 0.05) / H, '\n'.join(textwrap.wrap(note, 150)), fontsize=17, color='#333333', va='top')
    else:
        lax_h = lh - 0.75
        lax = fig.add_axes([0.2 / W, 0.1 / H, mw / W, lax_h / H])
        legend(lax, mw, lax_h)
        fig.text(0.2 / W, (lh - 0.05) / H,
                 'Dashed outlines: areas of the regional maps (Figs. S1–S7). Solid outlines: zoomed panels b–d. '
                 'Numbers above icons: entries in that subcategory at that location.', fontsize=15, color='#333333', va='top')
    fig.savefig(f'{OUTDIR}/{STEM}_print.png', dpi=300, facecolor='white')
    fig.savefig(f'{OUTDIR}/{STEM}.pdf', facecolor='white')
    fig.savefig(f'{OUTDIR}/{STEM}_web.png', dpi=110, facecolor='white')
    plt.close(fig)
    Image.open(f'{OUTDIR}/{STEM}_web.png').convert('L').save(f'{OUTDIR}/{STEM}_gray.png')
    print(f'{STEM}: {W} x {H:.1f} in (at 17 cm wide: {H / W * 17:.1f} cm tall); main {n_main} icons; '
          f'insets ' + ', '.join(f'{k} {v}' for k, v in counts.items()))


if __name__ == '__main__':
    main()
