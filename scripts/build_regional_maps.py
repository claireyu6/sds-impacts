"""
Regional zoomed-in versions of the subcategory icon map (static_map_icons_by_subcategory),
using the same shared pipeline as build_icon_maps.py (map_icon_common.py): same-unit
merge, land/country-aware non-overlapping placement, per-subcategory color shades,
color-matched count labels.

7 regions (see regional_definitions.py for the exact SUBREGION membership per region,
and the two gaps -- Southern Asia folded into Central Asia, Europe not covered by any
of the 7). Region membership is by country (Natural Earth's SUBREGION field), not a
lon/lat box, so there's no risk of the earlier Africa/Europe-style leakage bug.

The plotted extent for each map is computed from where the region's own matched points
actually are (tight bounding box + 18% padding), then grown on whichever axis is needed
to hit a shared TARGET_ASPECT so all 7 maps share the same width:height proportions --
growing, never cropping, so no point is ever pushed out of frame. The legend only lists
subcategories actually present in that region, not the full 30, so a region with few
subcategories doesn't carry a mostly-empty key.

Outputs land in summer_26/mapping/ as static_map_icons_by_subcategory_<region>.*
"""
import csv, textwrap, os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.offsetbox import OffsetImage, AnnotationBbox

from map_icon_common import (
    ICONS_DIR, OUTDIR, CATEGORY_HEX, SUBCAT_HEX, CATEGORY_ORDER, SUBCATS_BY_CAT,
    load_icon, aggregate, merge_same_unit, place_points,
    draw_basemap, draw_count_labels, is_on_land, country_at,
)
from regional_definitions import REGIONS, TARGET_ASPECT, DATA_PAD_FRAC, MAP_WIDTH_IN, fit_to_aspect, region_feats

plt.rcParams['font.family'] = 'Times New Roman'

# Optional overrides for variant maps (Dec 2026); defaults reproduce the approved maps.
#   SDS_BADGE_DIR=<folder of subcategory badge PNGs>  SDS_MAP_SUFFIX=_v3
BADGE_DIR = os.environ.get('SDS_BADGE_DIR', os.path.join(ICONS_DIR, 'png_badge'))
MAP_SUFFIX = os.environ.get('SDS_MAP_SUFFIX', '')
#   SDS_BASEMAP=ndvi  -> NASA NDVI raster (same as Fig. 1) instead of the flat basemap (Claire, 2026-12-19)
#   SDS_KEY_SCALE=1.7 -> larger key text/icons so the key prints at ~5.5 pt at 17 cm; SDS_KEY_MAXCOLS caps columns
BASEMAP = os.environ.get('SDS_BASEMAP', 'flat')
KEY_SCALE = float(os.environ.get('SDS_KEY_SCALE', '1'))
KEY_MAXCOLS = int(os.environ.get('SDS_KEY_MAXCOLS', '6'))
#   SDS_BIG_KEY=1 -> v5 layout (Claire, 2026-12-19): key text ~7 pt and count numbers ~5.5 pt at 17 cm (maps are
#                    13 in wide, 0.52x in print), counts of 1 dropped, key in five fixed column groups as in Fig. 1 v5
BIG_KEY = os.environ.get('SDS_BIG_KEY') == '1'
#   SDS_ONLY=<stem>  -> build just that region (e.g. oceania)
ONLY = os.environ.get('SDS_ONLY')
# v5: minimum frame per region (lon0, lon1, lat0, lat1), merged with the data extent, so a country whose points
# sit at its centroid is not cut off (Oceania: Western Australia was cropped once the Northland entry moved to NZ)
MIN_EXTENT = {'Oceania': (112.0, 179.0, -47.0, -10.0)} if BIG_KEY else {}
NDVI_PNG = os.path.join(os.path.dirname(os.path.abspath(__file__)), '_cache', 'ndvi_equirect_native.png')
with open(os.path.join(ICONS_DIR, 'icon_mapping.csv'), newline='', encoding='utf-8') as _f:
    SUBCAT_ICON_PATH = {r['subcategory']: os.path.join(BADGE_DIR, r['filename_slug'] + '.png')
                        for r in csv.DictReader(_f)}

def draw_icon_key_subcategory(legend_ax, present_subcats, n_cols):
    legend_ax.axis('off')
    N_COLS = n_cols
    items = []
    for cat in CATEGORY_ORDER:
        subs_here = sorted(s for s in SUBCATS_BY_CAT.get(cat, []) if s in present_subcats)
        if not subs_here:
            continue
        items.append(('header', cat))
        for sub in subs_here:
            items.append(('item', sub))

    blocks = []
    cur_cat, buf = None, []
    for kind, payload in items:
        if kind == 'header':
            if buf:
                blocks.append((cur_cat, buf))
            cur_cat = payload
            buf = []
        else:
            buf.append(payload)
    if buf:
        blocks.append((cur_cat, buf))

    col_loads = [0]*N_COLS
    col_content = [[] for _ in range(N_COLS)]
    for cat, subs in blocks:
        target = min(range(N_COLS), key=lambda c: col_loads[c])
        col_content[target].append((cat, subs))
        col_loads[target] += len(subs) + 1

    x0, x1 = 0.015, 0.99
    col_w = (x1-x0)/N_COLS
    row_h = 0.105
    header_gap = 0.13
    if KEY_SCALE != 1:  # fixed spacing in inches, so more rows never run off the key
        h_in = legend_ax.get_position().height * legend_ax.figure.get_size_inches()[1]
        row_h, header_gap = 0.28 * KEY_SCALE / h_in, 0.34 * KEY_SCALE / h_in
    for ci, col in enumerate(col_content):
        x = x0 + ci*col_w
        y = 0.95
        for cat, subs in col:
            legend_ax.text(x, y, cat, fontsize=7.6 * KEY_SCALE, fontweight='bold', color='#000000',
                            transform=legend_ax.transAxes, va='top')
            y -= header_gap
            for sub in subs:
                arr = load_icon(SUBCAT_ICON_PATH.get(sub))
                if arr is not None:
                    im = OffsetImage(arr, zoom=0.075 * KEY_SCALE)
                    ab = AnnotationBbox(im, (x + 0.009 * KEY_SCALE * 6 / N_COLS, y), frameon=False, xycoords='axes fraction',
                                         box_alignment=(0.5, 0.5))
                    legend_ax.add_artist(ab)
                label = sub if KEY_SCALE == 1 else '\n'.join(textwrap.wrap(sub, 24, break_on_hyphens=False))
                legend_ax.text(x + 0.018 + 0.015 * KEY_SCALE * 6 / N_COLS, y, label, fontsize=6.3 * KEY_SCALE, linespacing=0.95, color='#000000',
                                transform=legend_ax.transAxes, va='center')
                y -= row_h

def legend_big(lax, w_in, present):
    """Same layout as Fig. 1 v5 (build_fig1_regions_insets.legend_big), only subcategories present in the region.
    The maps print at ~0.65x (about 10.3 in wide after cropping, shown 17 cm wide): text 11 pt (~7 pt in print),
    icons 0.32 in. w_in must be the key axes' real width. Returns height used (in)."""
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
    groups = [['Human Health'], ['Animal Health', 'Ecosystem Health'], ['Agriculture and Food Systems', 'Infrastructure and Energy'],
              ['Socioeconomic Impacts'], ['Transportation and Safety']]
    cols = [[c for c in g if any(s_ in present for s_ in SUBCATS_BY_CAT.get(c, []))] for g in groups]
    cols = [c for c in cols if c]
    fs, fs_h, icon = 11, 12, 0.32
    cw = w_in / 5
    lead = fs * 1.05 / 72
    items, used = [], 0
    for k, cats in enumerate(cols):
        x, y = k * cw, 0.0
        for cat in cats:
            for hl in wrap(cat, cw - 0.1, fs_h):
                items.append(('h', x, y, hl)); y += fs_h * 1.1 / 72
            y += 0.14
            for s_ in sorted(x_ for x_ in SUBCATS_BY_CAT[cat] if x_ in present):
                lines = wrap(s_, cw - icon - 0.2, fs)
                rh = max(icon, len(lines) * lead) + 0.09
                items.append(('i', x, y + rh / 2, (s_, lines))); y += rh
            y += 0.14
        used = max(used, y)
    lax.axis('off'); lax.set_xlim(0, w_in); lax.set_ylim(used, 0)
    for kind, x, y, v in items:
        if kind == 'h':
            lax.text(x, y, v, fontsize=fs_h, fontweight='bold', va='top', ha='left')
        else:
            s_, lines = v
            arr = load_icon(SUBCAT_ICON_PATH.get(s_))
            lax.add_artist(AnnotationBbox(OffsetImage(arr, zoom=icon * 72 / arr.shape[0]), (x + icon / 2, y),
                                          frameon=False, box_alignment=(0.5, 0.5), pad=0))
            lax.text(x + icon + 0.08, y, '\n'.join(lines), fontsize=fs, va='center', ha='left', linespacing=1.0)
    return used


def big_key_height(w_in, present):
    f = plt.figure(figsize=(w_in, 10)); h = legend_big(f.add_axes([0, 0, 1, 1]), w_in, present); plt.close(f)
    return h


def build_regional_map(region_name, stem, subregions,
                        uniform_icon_inches=0.42, same_unit_merge_deg=6, hotspot_group_deg=4):
    feats = aggregate('subcategory')
    n_world = len(feats)
    feats = merge_same_unit(feats, radius_deg=same_unit_merge_deg)
    feats = region_feats(feats, subregions)
    n_region = len(feats)
    print(f'{region_name}: {n_region} subcategory-location points in region (of {n_world} world total after merge)')
    if not feats:
        print(f'{region_name}: no records in this region, skipping')
        return

    present_subcats = {f['subcategory'] for f in feats}
    print(f'{region_name}: {len(present_subcats)} distinct subcategories present')

    # zoom tightly to where this region's own points actually are, then grow (never
    # crop) to the shared TARGET_ASPECT so all 7 maps share the same proportions
    lons = [f['lon'] for f in feats]
    lats = [f['lat'] for f in feats]
    lon0, lon1 = min(lons), max(lons)
    lat0, lat1 = min(lats), max(lats)
    pad_lon = max(3.0, DATA_PAD_FRAC * (lon1 - lon0))
    pad_lat = max(3.0, DATA_PAD_FRAC * (lat1 - lat0))
    lon0, lon1, lat0, lat1 = lon0 - pad_lon, lon1 + pad_lon, lat0 - pad_lat, lat1 + pad_lat
    if region_name in MIN_EXTENT:
        m = MIN_EXTENT[region_name]
        lon0, lon1, lat0, lat1 = min(lon0, m[0]), max(lon1, m[1]), min(lat0, m[2]), max(lat1, m[3])
    lon0, lon1, lat0, lat1 = fit_to_aspect(lon0, lon1, lat0, lat1, TARGET_ASPECT)
    xlim, ylim = (lon0, lon1), (lat0, lat1)
    map_h_in = MAP_WIDTH_IN / TARGET_ASPECT
    figsize = (MAP_WIDTH_IN, map_h_in)
    print(f'{region_name}: plotted extent lon[{lon0:.1f},{lon1:.1f}] lat[{lat0:.1f},{lat1:.1f}], '
          f'figsize {figsize[0]:.1f}x{figsize[1]:.1f}in')

    # legend height and column count both scale with how much content there actually
    # is, so a region with only a handful of subcategories doesn't carry a mostly-
    # empty key sized for all 30
    n_legend_items = len(present_subcats) + len({c for c in CATEGORY_ORDER
                                                    if any(s in present_subcats for s in SUBCATS_BY_CAT.get(c, []))})
    n_cols = max(2, min(KEY_MAXCOLS, round(n_legend_items / 8)))
    legend_rows = -(-n_legend_items // n_cols)  # ceil
    legend_h_in = max(2.0, (legend_rows * 0.28 + 0.6) * KEY_SCALE)
    if BIG_KEY:   # key width = the axes' real width under the default subplot margins
        key_w = MAP_WIDTH_IN * (plt.rcParams['figure.subplot.right'] - plt.rcParams['figure.subplot.left'])
        key_h = big_key_height(key_w, present_subcats)
        legend_h_in = key_h + 0.6

    fig = plt.figure(figsize=(figsize[0], figsize[1] + legend_h_in), dpi=300)
    gs = fig.add_gridspec(2, 1, height_ratios=[figsize[1], legend_h_in], hspace=0.02)
    ax = fig.add_subplot(gs[0])
    legend_ax = fig.add_subplot(gs[1])
    if BASEMAP == 'ndvi':
        ndvi = plt.imread(NDVI_PNG)[:, 1:-1]   # drop the edge columns so tiled copies meet without a seam at 180°
        for shift in (-360, 0, 360):   # wrapped copies so extents past the date line (Oceania) are not blank
            ax.imshow(ndvi, extent=(-180 + shift, 180 + shift, -90, 90), zorder=0, aspect='auto', interpolation='bilinear')
        ax.set_xlim(*xlim); ax.set_ylim(*ylim); ax.set_xticks([]); ax.set_yticks([])
    else:
        draw_basemap(ax, xlim=xlim, ylim=ylim)

    pos = ax.get_position()
    fig_w_in, fig_h_in = fig.get_size_inches()
    ax_w_in = pos.width * fig_w_in
    ax_h_in = pos.height * fig_h_in
    xdeg_per_in = (xlim[1]-xlim[0]) / ax_w_in
    ydeg_per_in = (ylim[1]-ylim[0]) / ax_h_in

    jp = place_points(feats, xdeg_per_in, ydeg_per_in, uniform_icon_inches, hotspot_group_deg)

    n_country_violations = sum(1 for f in jp if f.get('placement_mode') == 'country'
                                and country_at(f['jlon'], f['jlat']) != f.get('true_country'))
    print(f'{region_name}: {n_country_violations} points ended up outside their true country')

    # a crowded corner can push the country-constrained search far enough that a
    # point's final jlon/jlat lands outside this region's own plotted bounds --
    # matplotlib doesn't clip AnnotationBbox/text by default, so that icon or its
    # count label would otherwise float in the white margin above/beside the map.
    # Clamp with enough margin for the icon's own footprint and its label above it.
    margin_x = uniform_icon_inches * 0.6 * xdeg_per_in
    margin_y_top = (uniform_icon_inches * 0.5 + 0.28) * ydeg_per_in
    margin_y_bot = uniform_icon_inches * 0.6 * ydeg_per_in
    n_clamped = 0
    for f in jp:
        clon = min(max(f['jlon'], xlim[0] + margin_x), xlim[1] - margin_x)
        clat = min(max(f['jlat'], ylim[0] + margin_y_bot), ylim[1] - margin_y_top)
        if clon != f['jlon'] or clat != f['jlat']:
            n_clamped += 1
        f['jlon'], f['jlat'] = clon, clat
    if n_clamped:
        print(f'{region_name}: {n_clamped} points clamped back within the plotted region bounds')

    missing = set()
    for f in jp:
        path = SUBCAT_ICON_PATH.get(f['subcategory'])
        arr = load_icon(path) if path else None
        if arr is None:
            missing.add(path)
            ax.scatter(f['jlon'], f['jlat'], s=40, c=SUBCAT_HEX.get(f['subcategory'], '#888'),
                       edgecolors='white', linewidths=0.5, zorder=3)
            continue
        zoom = uniform_icon_inches * 72 / arr.shape[0]
        im = OffsetImage(arr, zoom=zoom)
        ab = AnnotationBbox(im, (f['jlon'], f['jlat']), frameon=False, zorder=4, pad=0)
        ax.add_artist(ab)
    if missing:
        print('WARNING missing icon files:', missing)

    if BIG_KEY:   # dark number, white outline, icon's top-right corner; single entries unnumbered
        import matplotlib.patheffects as pe
        for f in jp:
            if f['count'] < 2:
                continue
            t = ax.text(f['jlon'] + uniform_icon_inches * 0.30 * xdeg_per_in, f['jlat'] + uniform_icon_inches * 0.22 * ydeg_per_in,
                        str(f['count']), ha='left', va='bottom', fontsize=9, fontweight='bold', color='#1a1a1a', zorder=6)
            t.set_path_effects([pe.withStroke(linewidth=2.2, foreground='white')])
    else:
        draw_count_labels(ax, jp, uniform_icon_inches, ydeg_per_in,
                           lambda f: SUBCAT_HEX.get(f['subcategory'], '#888'))

    ax.set_title(f'SDS Impacts — Static Map by Subcategory: {region_name}',
                 fontsize=16, fontweight='bold', pad=14)

    if BIG_KEY:
        pos = legend_ax.get_position(); fh = fig.get_size_inches()[1]
        top = ax.get_position().y0 - 0.25 / fh
        legend_ax.set_position([pos.x0, top - key_h / fh, pos.width, key_h / fh])
        legend_big(legend_ax, key_w, present_subcats)
        fig.text(pos.x0, top - (key_h + 0.12) / fh, 'Numbers: entries in that subcategory at that location; icons without a number are single entries.',
                 fontsize=10.5, color='#333333', va='top')
    else:
        draw_icon_key_subcategory(legend_ax, present_subcats, n_cols)

    fig.savefig(f'{OUTDIR}/static_map_icons_by_subcategory_{stem}{MAP_SUFFIX}_print.png', dpi=300, bbox_inches='tight', facecolor='white')
    fig.savefig(f'{OUTDIR}/static_map_icons_by_subcategory_{stem}{MAP_SUFFIX}.pdf', bbox_inches='tight', facecolor='white')
    fig.savefig(f'{OUTDIR}/static_map_icons_by_subcategory_{stem}{MAP_SUFFIX}_web.png', dpi=110, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f'Saved static_map_icons_by_subcategory_{stem}{MAP_SUFFIX} (print/pdf/web)')

for region_name, stem, subregions in REGIONS:
    if ONLY and stem != ONLY:
        continue
    build_regional_map(region_name, stem, subregions)

print('Done.')
