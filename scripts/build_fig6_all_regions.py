"""
Fig. 6 v6 (global impact map; Fig. 1 in older drafts), Claire 2026-12-20: "show panels besides the global one for all
regions (by continent)". World map (a) plus one zoomed panel per region: the seven regions of the regional maps
(regional_definitions.REGIONS, Figs. S1-S7) and Europe (regional_definitions.EUROPE). Same white-fill icons on NDVI,
key (~7 pt at 17 cm) and count numbers (~5.5 pt, single entries unnumbered) as Fig. 1 v5
(build_fig1_regions_insets.py --big-key, whose key and helpers are reused; that script and its outputs are untouched).

Panel membership follows the regional maps: a panel shows the points of its region's countries that fall inside its
frame. Frames are the regional-map frames (same merge, padding and aspect; Oceania's minimum frame as in
build_regional_maps.py v5); Europe is bounded to the continent (Russia's points sit at its Siberian centroid and are
shown on the world map only). On the world map, numbers are given only for points not shown in any panel.

Two layouts, so Claire can choose:
  --layout one    one page: world map, 4 x 2 panels, key            -> ..._ndvi_v6_onepage
  --layout split  page 1: world map + key; page 2: 3 x 3 panel grid  -> ..._ndvi_v6_split_p1, ..._ndvi_v6_split_p2
  --layout split2 page 2 only, as 2 x 4 larger panels (22.5 cm tall)  -> ..._ndvi_v6_split_p2_2col (page 1 as split)

  /opt/miniconda3/bin/python3 scripts/build_fig6_all_regions.py --layout split
"""
import os, sys, textwrap
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.offsetbox import OffsetImage, AnnotationBbox
from PIL import Image

from map_icon_common import OUTDIR, load_icon, aggregate, merge_same_unit, place_points
from regional_definitions import (REGIONS, EUROPE, EUROPE_FRAME, TARGET_ASPECT, DATA_PAD_FRAC, fit_to_aspect,
                                  region_feats, COUNTRY_SUBREGION)
import build_fig1_regions_insets as f1

plt.rcParams['font.family'] = 'Times New Roman'
HERE = os.path.dirname(os.path.abspath(__file__))
LAYOUT = sys.argv[sys.argv.index('--layout') + 1] if '--layout' in sys.argv else 'split'
ICON_IN = f1.ICON_IN
COUNT_FS = 14            # ~5.5 pt at 17 cm (figure drawn 17 in wide)
W = 17.0
MAIN_XLIM, MAIN_YLIM = f1.MAIN_XLIM, f1.MAIN_YLIM
OCEANIA_MIN = (112.0, 179.0, -47.0, -10.0)      # as build_regional_maps.MIN_EXTENT (v5)

# panel order: letter, title, region tuple
ORDER = ['North America', 'South America', 'Europe', 'Africa', 'Middle East', 'Central Asia', 'East Asia', 'Oceania']
TITLES = {'Central Asia': 'Central and South Asia'}   # Oceania panel titled just 'Oceania' (Claire)
ALL = {r[0]: r for r in REGIONS + [EUROPE]}


def frame(name, subs):
    if name == 'Europe':
        return fit_to_aspect(*EUROPE_FRAME, TARGET_ASPECT)
    feats = region_feats(merge_same_unit(aggregate('subcategory'), radius_deg=6), subs)
    lons, lats = [f['lon'] for f in feats], [f['lat'] for f in feats]
    lon0, lon1, lat0, lat1 = min(lons), max(lons), min(lats), max(lats)
    pl, pt = max(3.0, DATA_PAD_FRAC * (lon1 - lon0)), max(3.0, DATA_PAD_FRAC * (lat1 - lat0))
    lon0, lon1, lat0, lat1 = lon0 - pl, lon1 + pl, lat0 - pt, lat1 + pt
    if name == 'Oceania':
        m = OCEANIA_MIN
        lon0, lon1, lat0, lat1 = min(lon0, m[0]), max(lon1, m[1]), min(lat0, m[2]), max(lat1, m[3])
    return fit_to_aspect(lon0, lon1, lat0, lat1, TARGET_ASPECT)


def background(ax, img, xlim, ylim):
    for shift in (-360, 0, 360):    # tiled so frames past the date line are filled
        ax.imshow(img, extent=(-180 + shift, 180 + shift, -90, 90), zorder=0, aspect='auto', interpolation='bilinear')
    ax.set_xlim(*xlim); ax.set_ylim(*ylim)
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_edgecolor('#1a1a1a'); s.set_linewidth(1.2)


def draw_icons(ax, feats, xlim, ylim, w_in, h_in, group_deg, clamp, numbered=lambda f: True):
    xdeg, ydeg = (xlim[1] - xlim[0]) / w_in, (ylim[1] - ylim[0]) / h_in
    jp = place_points(feats, xdeg, ydeg, ICON_IN, group_deg)
    if clamp:
        mx, mt, mb = ICON_IN * 0.6 * xdeg, (ICON_IN * 0.5 + 0.12) * ydeg, ICON_IN * 0.6 * ydeg
        for f in jp:
            f['jlon'] = min(max(f['jlon'], xlim[0] + mx), xlim[1] - mx)
            f['jlat'] = min(max(f['jlat'], ylim[0] + mb), ylim[1] - mt)
    for f in jp:
        arr = load_icon(f1.ICON.get(f['subcategory']))
        ax.add_artist(AnnotationBbox(OffsetImage(arr, zoom=ICON_IN * 72 / arr.shape[0]), (f['jlon'], f['jlat']),
                                     frameon=False, zorder=4, pad=0))
    for f in jp:
        if f['count'] < 2 or not numbered(f):
            continue
        t = ax.text(f['jlon'] + ICON_IN * 0.30 * xdeg, f['jlat'] + ICON_IN * 0.22 * ydeg, str(f['count']),
                    ha='left', va='bottom', fontsize=COUNT_FS, fontweight='bold', color='#1a1a1a', zorder=6)
        t.set_path_effects([pe.withStroke(linewidth=3.2, foreground='white')])
    return len(jp)


def panel_feats(name, subs, ext, merge):
    lon0, lon1, lat0, lat1 = ext
    out = []
    for f in region_feats(merge_same_unit(aggregate('subcategory'), radius_deg=merge), subs):
        lon = f['lon'] + (360 if lon0 > 0 and f['lon'] < lon1 - 360 else 0)
        if lon0 <= lon <= lon1 and lat0 <= f['lat'] <= lat1:
            out.append(dict(f, lon=lon))
    return out


def in_some_panel(f, exts):
    sub = COUNTRY_SUBREGION.get(f.get('true_country'))
    for name in ORDER:
        if sub in ALL[name][2]:
            lon0, lon1, lat0, lat1 = exts[name]
            return lon0 <= f['lon'] <= lon1 and lat0 <= f['lat'] <= lat1
    return False


def draw_panel(fig, img, x, y, pw, ph, letter, name, ext):
    ax = fig.add_axes([x / W, y / FIG_H[0], pw / W, ph / FIG_H[0]])
    background(ax, img, ext[:2], ext[2:])
    xdeg = (ext[1] - ext[0]) / pw
    merge = min(8, max(1.5, round(ICON_IN * xdeg, 1)))    # about one icon width, in degrees
    n = draw_icons(ax, panel_feats(name, ALL[name][2], ext, merge), ext[:2], ext[2:], pw, ph, merge, clamp=True)
    ax.text(0, 1.02, letter, transform=ax.transAxes, ha='left', va='bottom', fontsize=21, fontweight='bold', family='Arial')
    ax.text(0.075 if pw < 4.5 else 0.055, 1.02, TITLES.get(name, name), transform=ax.transAxes, ha='left', va='bottom', fontsize=16)
    return n


FIG_H = [0.0]   # current figure height (in), read by draw_panel


def world(fig, img, y, exts, mw, mh, label=True):
    ax = fig.add_axes([0.2 / W, y / FIG_H[0], mw / W, mh / FIG_H[0]])
    background(ax, img, MAIN_XLIM, MAIN_YLIM)
    n = draw_icons(ax, merge_same_unit(aggregate('subcategory'), radius_deg=8), MAIN_XLIM, MAIN_YLIM, mw, mh, 5,
                   clamp=False, numbered=lambda f: not in_some_panel(f, exts))
    if label:
        ax.text(-0.004, 1.0, 'a', transform=ax.transAxes, ha='right', va='top', fontsize=21, fontweight='bold', family='Arial')
    return n


NOTE = ('Numbers: entries in that subcategory at that location; icons without a number are single entries. '
        'Panels b–i show each region\'s own points at a larger scale and carry their numbers; in a, numbers are '
        'given only for points that appear in no panel.')


def save(fig, stem):
    fig.savefig(f'{OUTDIR}/{stem}_print.png', dpi=300, facecolor='white')
    fig.savefig(f'{OUTDIR}/{stem}.pdf', facecolor='white')
    fig.savefig(f'{OUTDIR}/{stem}_web.png', dpi=110, facecolor='white')
    plt.close(fig)
    Image.open(f'{OUTDIR}/{stem}_web.png').convert('L').save(f'{OUTDIR}/{stem}_gray.png')


def main():
    img = plt.imread(os.path.join(HERE, '_cache', 'ndvi_equirect_native.png'))[:, 1:-1]
    exts = {n: frame(n, ALL[n][2]) for n in ORDER}
    mw = W - 0.4
    mh = mw * (MAIN_YLIM[1] - MAIN_YLIM[0]) / (MAIN_XLIM[1] - MAIN_XLIM[0])
    kh = f1.key_height(mw)
    note_h = 0.95
    letters = 'bcdefghi'
    counts = {}
    base = 'static_map_icons_by_subcategory_ndvi_v6'
    if LAYOUT == 'one':
        cols, gap, tgap = 4, 0.25, 0.45
        pw = (mw - (cols - 1) * gap) / cols; ph = pw / TARGET_ASPECT
        H = 0.25 + mh + 2 * (tgap + ph) + 0.35 + note_h + kh + 0.15
        FIG_H[0] = H
        fig = plt.figure(figsize=(W, H), dpi=300)
        y_main = H - 0.25 - mh
        n_main = world(fig, img, y_main, exts, mw, mh)
        for i, name in enumerate(ORDER):
            r, c = divmod(i, cols)
            y = y_main - (r + 1) * (tgap + ph)
            counts[letters[i]] = draw_panel(fig, img, 0.2 + c * (pw + gap), y, pw, ph, letters[i], name, exts[name])
        f1.legend_big(fig.add_axes([0.2 / W, 0.15 / H, mw / W, kh / H]), mw)
        fig.text(0.2 / W, (0.15 + kh + note_h - 0.1) / H, '\n'.join(textwrap.wrap(NOTE, 150)), fontsize=17, color='#333333', va='top')
        save(fig, base + '_onepage')
        print(f'{base}_onepage: {W} x {H:.1f} in (17 cm wide -> {H / W * 17:.1f} cm tall); panel {pw:.2f} x {ph:.2f} in; '
              f'world {n_main}; ' + ', '.join(f'{k} {v}' for k, v in counts.items()))
    else:
        # page 1: world map + key + note
        H = 0.25 + mh + 0.35 + note_h + kh + 0.15
        FIG_H[0] = H
        fig = plt.figure(figsize=(W, H), dpi=300)
        n_main = world(fig, img, H - 0.25 - mh, exts, mw, mh)
        f1.legend_big(fig.add_axes([0.2 / W, 0.15 / H, mw / W, kh / H]), mw)
        fig.text(0.2 / W, (0.15 + kh + note_h - 0.1) / H, '\n'.join(textwrap.wrap(NOTE, 150)), fontsize=17, color='#333333', va='top')
        if LAYOUT == 'split':
            save(fig, base + '_split_p1')
        else:
            plt.close(fig)
        h1 = H
        # page 2: 3 x 3 grid (8 panels)
        cols, gap, tgap = (3, 0.25, 0.45) if LAYOUT == 'split' else (2, 0.35, 0.45)
        pw = (mw - (cols - 1) * gap) / cols; ph = pw / TARGET_ASPECT
        if cols == 2:   # four rows; fit a 22.5 cm page (17 cm wide) and centre the two columns
            ph = (22.5 - 0.15) / 4 - tgap; pw = ph * TARGET_ASPECT
        x0 = (W - (cols * pw + (cols - 1) * gap)) / 2
        rows = -(-len(ORDER) // cols)
        H = rows * (tgap + ph) + 0.15
        FIG_H[0] = H
        fig = plt.figure(figsize=(W, H), dpi=300)
        for i, name in enumerate(ORDER):
            r, c = divmod(i, cols)
            y = H - (r + 1) * (tgap + ph)
            counts[letters[i]] = draw_panel(fig, img, x0 + c * (pw + gap), y, pw, ph, letters[i], name, exts[name])
        if cols == 3:
          fig.text((0.2 + 2 * (pw + gap)) / W, (ph * 0.95) / H,
                 '\n'.join(textwrap.wrap('Figure 6 (continued). Regional panels b–i; key and notes as in a.', 30)),
                 fontsize=17, color='#333333', va='top')
        save(fig, base + ('_split_p2' if cols == 3 else '_split_p2_2col'))
        print(f'{base}_split: p1 {W} x {h1:.1f} in ({h1 / W * 17:.1f} cm), p2 {W} x {H:.1f} in ({H / W * 17:.1f} cm); '
              f'panel {pw:.2f} x {ph:.2f} in; world {n_main}; ' + ', '.join(f'{k} {v}' for k, v in counts.items()))


if __name__ == '__main__':
    main()
