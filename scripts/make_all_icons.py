"""
Full redesign of the icon set (30 subcategory + 7 category icons) as bold,
single-silhouette pictograms -- in the spirit of NOAA's billion-dollar
disaster map icons -- so each is recognizable at a glance on the map, not
just distinguishable on close inspection. Every icon is hand-drawn from
matplotlib patches (no lucide path lookups), prioritizing one strong
recognizable shape over fine detail.

Design choices made to fix the worst confusions in the previous set:
  - Respiratory Health (was thin "wind" lines) -> LUNGS. It was visually
    almost identical to Marine Ecosystems' wave lines at map scale.
  - Marine Ecosystems (was thin wave lines) -> a bold solid wave-crest shape.
  - Mortality and Injury (was a plain cross) -> SKULL, a stronger, more
    specific "mortality" signal; freed up the cross for Other Health.
  - Toxic and Environmental Exposures (was a skull, duplicating Mortality's
    old icon) -> a hazard WARNING TRIANGLE.
  - Companion Animal Health (was the same paw-print as the category-level
    Animal Health icon) -> a CAT FACE.
  - Livestock Health (was an abstract cut of meat) -> a COW HEAD.

Overwrites the existing asset paths so build_icon_maps.py / build_icon_maps_flat.py
need no changes: mapping/icons/png_badge/, png_flat/, png_category/, png_category_flat/.
"""
import csv, os, math, colorsys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Ellipse, Rectangle, Polygon, FancyBboxPatch, Wedge

HERE = os.path.dirname(os.path.abspath(__file__))
ICONS_DIR = os.path.join(HERE, '..', 'mapping', 'icons')
BADGE_DIR = os.path.join(ICONS_DIR, 'png_badge')
FLAT_DIR = os.path.join(ICONS_DIR, 'png_flat')
CAT_BADGE_DIR = os.path.join(ICONS_DIR, 'png_category')
CAT_FLAT_DIR = os.path.join(ICONS_DIR, 'png_category_flat')
for d in (BADGE_DIR, FLAT_DIR, CAT_BADGE_DIR, CAT_FLAT_DIR):
    os.makedirs(d, exist_ok=True)

with open(os.path.join(ICONS_DIR, 'icon_mapping.csv'), newline='', encoding='utf-8') as f:
    ICON_ROWS = list(csv.DictReader(f))

CATEGORY_HEX = {r['category']: r['color_hex'] for r in ICON_ROWS}
CATEGORY_SLUG = {
    "Human Health": "human_health", "Animal Health": "animal_health",
    "Ecosystem Health": "ecosystem_health", "Agriculture and Food Systems": "agriculture_and_food_systems",
    "Infrastructure and Energy": "infrastructure_and_energy", "Socioeconomic Impacts": "socioeconomic_impacts",
    "Transportation and Safety": "transportation_and_safety",
}

def _rotate(points, angle_deg, center=(50, 50)):
    a = math.radians(angle_deg)
    cx, cy = center
    out = []
    for x, y in points:
        dx, dy = x - cx, y - cy
        out.append((cx + dx*math.cos(a) - dy*math.sin(a), cy + dx*math.sin(a) + dy*math.cos(a)))
    return out

def lighten(hex_color, amount=0.5):
    """blend hex_color toward white; amount=0 returns the original color, 1 returns white"""
    h = hex_color.lstrip('#')
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    r2 = round(r + (255-r)*amount)
    g2 = round(g + (255-g)*amount)
    b2 = round(b + (255-b)*amount)
    return '#%02x%02x%02x' % (r2, g2, b2)

def darken(hex_color, factor=0.62):
    h = hex_color.lstrip('#')
    r, g, b = int(h[0:2], 16)/255, int(h[2:4], 16)/255, int(h[4:6], 16)/255
    hh, ll, ss = colorsys.rgb_to_hls(r, g, b)
    r2, g2, b2 = colorsys.hls_to_rgb(hh, ll*factor, ss)
    return '#%02x%02x%02x' % (round(r2*255), round(g2*255), round(b2*255))

def new_fig():
    fig = plt.figure(figsize=(5.12, 5.12), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100); ax.set_ylim(0, 100)
    ax.set_aspect('equal'); ax.axis('off')
    return fig, ax

WHITE = '#FFFFFF'

# =========================================================================
# shape library -- every function draws centered on a 0-100 canvas and
# takes (ax, fill, accent): `fill` is the main glyph color (white on a
# badge, the category color on a flat icon); `accent` is the color used for
# any internal contrast detail (pupils, exclamation marks, windows) and is
# always the opposite of `fill` so it stays visible on both variants.
# =========================================================================

def sh_eye(ax, fill, accent):
    ax.add_patch(Ellipse((50, 50), 56, 30, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Circle((50, 50), 10, facecolor=accent, edgecolor='none', zorder=3))

def sh_heart(ax, fill, accent):
    ax.add_patch(Circle((38, 60), 16, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Circle((62, 60), 16, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Polygon([(21, 58), (79, 58), (50, 18)], closed=True, facecolor=fill, edgecolor='none', zorder=2))

def sh_biohazard(ax, fill, accent):
    """germ/virus cell: round body ringed with spikes, reads clearly at small size"""
    ax.add_patch(Circle((50, 50), 21, facecolor=fill, edgecolor='none', zorder=2))
    for i in range(8):
        ang = math.radians(i * 45)
        cx = 50 + 27*math.cos(ang)
        cy = 50 + 27*math.sin(ang)
        ax.add_patch(Circle((cx, cy), 6, facecolor=fill, edgecolor='none', zorder=2))
    for (dx, dy) in [(-7, 5), (6, 6), (-2, -8)]:
        ax.add_patch(Circle((50+dx, 50+dy), 3.4, facecolor=accent, edgecolor='none', zorder=3))

def sh_bottle(ax, fill, accent):
    ax.add_patch(FancyBboxPatch((30, 16), 40, 46, boxstyle='round,pad=0,rounding_size=8',
                                 facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Rectangle((42, 62), 16, 10, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Ellipse((50, 76), 20, 11, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Rectangle((40, 30), 20, 4, facecolor=accent, edgecolor='none', zorder=3))

def sh_skull(ax, fill, accent):
    ax.add_patch(Circle((50, 60), 25, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(FancyBboxPatch((36, 24), 28, 22, boxstyle='round,pad=0,rounding_size=5',
                                 facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Ellipse((41, 58), 11, 15, facecolor=accent, edgecolor='none', zorder=3))
    ax.add_patch(Ellipse((59, 58), 11, 15, facecolor=accent, edgecolor='none', zorder=3))
    ax.add_patch(Polygon([(50, 48), (45, 39), (55, 39)], closed=True, facecolor=accent, edgecolor='none', zorder=3))
    for i in range(4):
        ax.add_patch(Rectangle((39 + i*6, 24), 3.2, 8, facecolor=accent, edgecolor='none', zorder=3))

def sh_lungs(ax, fill, accent):
    """two bold separated lobes + a stem -- the old version used thin branching
    lines and nearly-touching wedges that merged into an unreadable blob once
    downscaled to actual map size; this uses only large solid fills with a
    wide gap between the lobes so "two lobes" survives at tiny sizes"""
    ax.add_patch(Ellipse((27, 40), 32, 52, angle=10, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Ellipse((73, 40), 32, 52, angle=-10, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Rectangle((44, 60), 12, 26, facecolor=fill, edgecolor='none', zorder=2))

def sh_warning_triangle(ax, fill, accent):
    ax.add_patch(Polygon([(50, 84), (13, 20), (87, 20)], closed=True, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Rectangle((46.5, 34), 7, 24, facecolor=accent, edgecolor='none', zorder=3))
    ax.add_patch(Circle((50, 27), 4.2, facecolor=accent, edgecolor='none', zorder=3))

def sh_cat_face(ax, fill, accent):
    ax.add_patch(Polygon([(28, 58), (36, 82), (48, 62)], closed=True, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Polygon([(72, 58), (64, 82), (52, 62)], closed=True, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Circle((50, 48), 26, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Circle((41, 48), 4, facecolor=accent, edgecolor='none', zorder=3))
    ax.add_patch(Circle((59, 48), 4, facecolor=accent, edgecolor='none', zorder=3))
    ax.add_patch(Polygon([(50, 40), (46, 34), (54, 34)], closed=True, facecolor=accent, edgecolor='none', zorder=3))

def sh_cow_head(ax, fill, accent):
    ax.add_patch(Polygon([(26, 62), (14, 82), (34, 70)], closed=True, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Polygon([(74, 62), (86, 82), (66, 70)], closed=True, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Ellipse((21, 52), 15, 11, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Ellipse((79, 52), 15, 11, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(FancyBboxPatch((28, 20), 44, 46, boxstyle='round,pad=0,rounding_size=14',
                                 facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Circle((41, 47), 4, facecolor=accent, edgecolor='none', zorder=3))
    ax.add_patch(Circle((59, 47), 4, facecolor=accent, edgecolor='none', zorder=3))
    ax.add_patch(Circle((44, 28), 3, facecolor=accent, edgecolor='none', zorder=3))
    ax.add_patch(Circle((56, 28), 3, facecolor=accent, edgecolor='none', zorder=3))

def sh_bird(ax, fill, accent):
    ax.add_patch(Ellipse((42, 44), 46, 26, angle=-8, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Circle((70, 58), 12, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Polygon([(80, 58), (92, 55), (80, 51)], closed=True, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Polygon([(20, 42), (5, 30), (30, 34)], closed=True, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Polygon([(35, 50), (18, 62), (44, 58)], closed=True, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Circle((74, 60), 2.4, facecolor=accent, edgecolor='none', zorder=3))

def sh_fish(ax, fill, accent):
    ax.add_patch(Ellipse((42, 50), 50, 28, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Polygon([(64, 50), (88, 32), (88, 68)], closed=True, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Circle((24, 50), 3.2, facecolor=accent, edgecolor='none', zorder=3))
    ax.add_patch(Wedge((42, 58), 12, 20, 160, width=5, facecolor=accent, edgecolor='none', zorder=3))

def sh_wave(ax, fill, accent):
    for cx in (24, 50, 76):
        ax.add_patch(Wedge((cx, 40), 17, 0, 180, width=10, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Rectangle((5, 20), 90, 14, facecolor=fill, edgecolor='none', zorder=2))

def sh_tree(ax, fill, accent):
    ax.add_patch(Rectangle((45, 12), 10, 20, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Polygon([(50, 88), (26, 58), (74, 58)], closed=True, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Polygon([(50, 70), (22, 40), (78, 40)], closed=True, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Polygon([(50, 52), (18, 22), (82, 22)], closed=True, facecolor=fill, edgecolor='none', zorder=2))

def sh_tractor(ax, fill, accent):
    ax.add_patch(Circle((33, 26), 17, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Circle((33, 26), 7, facecolor=accent, edgecolor='none', zorder=3))
    ax.add_patch(Circle((72, 23), 9, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Circle((72, 23), 3.5, facecolor=accent, edgecolor='none', zorder=3))
    ax.add_patch(FancyBboxPatch((28, 40), 26, 26, boxstyle='round,pad=0,rounding_size=3',
                                 facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Rectangle((22, 62), 6, 20, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Polygon([(54, 44), (80, 32), (80, 44)], closed=True, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Rectangle((36, 66), 5, 12, facecolor=accent, edgecolor='none', zorder=3))

def sh_wheat(ax, fill, accent):
    ax.add_patch(Rectangle((48.5, 18), 3, 58, facecolor=fill, edgecolor='none', zorder=2))
    for y in (30, 40, 50, 60, 70):
        ax.add_patch(Polygon([(50, y), (34, y+9), (34, y+2)], closed=True, facecolor=fill, edgecolor='none', zorder=2))
        ax.add_patch(Polygon([(50, y), (66, y+9), (66, y+2)], closed=True, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Circle((50, 78), 5, facecolor=fill, edgecolor='none', zorder=2))

def sh_apple(ax, fill, accent):
    """bigger bite (was too small to survive downscaling) and no leaf --
    the leaf was the same color as the body and just added blob-like noise.
    Bite uses a darkened fill, not accent -- accent is WHITE on the main
    badge style, and a stark white bite circle read as a floating white blob
    against that badge's light (but not pure-white) tinted background."""
    ax.add_patch(Circle((48, 40), 28, facecolor=fill, edgecolor='none', zorder=2))
    bx, by = 48 + 28*math.cos(math.radians(32)), 40 + 28*math.sin(math.radians(32))
    ax.add_patch(Circle((bx, by), 17, facecolor=darken(fill, 0.7), edgecolor='none', zorder=3))
    ax.add_patch(Rectangle((45, 65), 6, 17, facecolor=fill, edgecolor='none', zorder=2))

def sh_leaf_spot(ax, fill, accent):
    """bold pointed-leaf silhouette (single polygon, no thin vein/stem lines --
    those vanished at map scale) with one large, clearly offset disease spot"""
    base = [(50, 88), (74, 60), (70, 30), (50, 10), (30, 30), (26, 60)]
    pts = _rotate(base, -35)
    ax.add_patch(Polygon(pts, closed=True, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Circle((58, 50), 9, facecolor=accent, edgecolor='none', zorder=3))

def sh_building(ax, fill, accent):
    ax.add_patch(Rectangle((28, 15), 44, 70, facecolor=fill, edgecolor='none', zorder=2))
    for row in range(4):
        for col in range(3):
            ax.add_patch(Rectangle((34 + col*11, 22 + row*15), 7, 9, facecolor=accent, edgecolor='none', zorder=3))

def sh_bolt(ax, fill, accent):
    pts = [(58, 88), (30, 48), (46, 48), (38, 12), (74, 56), (58, 56)]
    ax.add_patch(Polygon(pts, closed=True, facecolor=fill, edgecolor='none', zorder=2))

def sh_columns(ax, fill, accent):
    ax.add_patch(Rectangle((14, 14), 72, 8, facecolor=fill, edgecolor='none', zorder=2))
    for x in (20, 36, 52, 68):
        ax.add_patch(Rectangle((x, 24), 8, 38, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Rectangle((14, 62), 72, 6, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Polygon([(12, 68), (88, 68), (50, 90)], closed=True, facecolor=fill, edgecolor='none', zorder=2))

def sh_users(ax, fill, accent):
    ax.add_patch(Circle((39, 60), 9, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Wedge((39, 30), 17, 0, 180, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Circle((63, 56), 8, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Wedge((63, 28), 15, 0, 180, facecolor=fill, edgecolor='none', zorder=2))

def sh_dollar(ax, fill, accent):
    """banknote (rectangle + center seal) instead of a '$' glyph -- font strokes,
    even bold ones, are thin enough to disappear once downscaled to map size"""
    ax.add_patch(FancyBboxPatch((14, 32), 72, 36, boxstyle='round,pad=0,rounding_size=6',
                                 facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Circle((50, 50), 13, facecolor=accent, edgecolor='none', zorder=3))

def sh_gradcap(ax, fill, accent):
    ax.add_patch(Rectangle((36, 30), 28, 15, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Polygon([(50, 78), (14, 55), (50, 32), (86, 55)], closed=True, facecolor=fill, edgecolor='none', zorder=2))
    ax.plot([70, 78], [58, 34], color=accent, linewidth=3.2, zorder=3, solid_capstyle='round')
    ax.add_patch(Circle((78, 32), 4, facecolor=accent, edgecolor='none', zorder=3))

def sh_scale(ax, fill, accent):
    ax.add_patch(Rectangle((47, 16), 6, 58, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Rectangle((18, 70), 64, 6, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Circle((50, 76), 5, facecolor=fill, edgecolor='none', zorder=2))
    ax.plot([22, 22], [70, 46], color=fill, linewidth=3, zorder=2)
    ax.plot([78, 78], [70, 46], color=fill, linewidth=3, zorder=2)
    ax.add_patch(Wedge((22, 44), 12, 180, 360, width=8, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Wedge((78, 44), 12, 180, 360, width=8, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Polygon([(42, 16), (58, 16), (50, 8)], closed=True, facecolor=fill, edgecolor='none', zorder=2))

def sh_bell(ax, fill, accent):
    ax.add_patch(Wedge((50, 48), 26, 0, 180, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Polygon([(24, 48), (76, 48), (82, 32), (18, 32)], closed=True, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Circle((50, 28), 5, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Circle((50, 78), 4, facecolor=fill, edgecolor='none', zorder=2))

def sh_plane(ax, fill, accent):
    ax.add_patch(Ellipse((50, 50), 66, 12, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Polygon([(50, 50), (28, 78), (42, 78)], closed=True, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Polygon([(50, 50), (28, 22), (42, 22)], closed=True, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Polygon([(20, 50), (8, 60), (8, 40)], closed=True, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Polygon([(78, 50), (92, 44), (92, 56)], closed=True, facecolor=fill, edgecolor='none', zorder=2))

def sh_ship(ax, fill, accent):
    ax.add_patch(Polygon([(15, 42), (85, 42), (72, 20), (28, 20)], closed=True, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Rectangle((47, 42), 6, 40, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Polygon([(53, 80), (53, 46), (78, 58)], closed=True, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Polygon([(47, 80), (47, 50), (28, 60)], closed=True, facecolor=accent, edgecolor='none', zorder=3))

def sh_train(ax, fill, accent):
    ax.add_patch(FancyBboxPatch((22, 24), 56, 46, boxstyle='round,pad=0,rounding_size=10',
                                 facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Rectangle((30, 52), 16, 12, facecolor=accent, edgecolor='none', zorder=3))
    ax.add_patch(Rectangle((54, 52), 16, 12, facecolor=accent, edgecolor='none', zorder=3))
    ax.add_patch(Circle((34, 18), 8, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Circle((66, 18), 8, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Circle((34, 18), 3, facecolor=accent, edgecolor='none', zorder=3))
    ax.add_patch(Circle((66, 18), 3, facecolor=accent, edgecolor='none', zorder=3))

def sh_car(ax, fill, accent):
    ax.add_patch(FancyBboxPatch((14, 34), 72, 22, boxstyle='round,pad=0,rounding_size=8',
                                 facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Polygon([(28, 56), (36, 74), (64, 74), (72, 56)], closed=True, facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(Polygon([(38, 72), (42, 58), (58, 58), (62, 72)], closed=True, facecolor=accent, edgecolor='none', zorder=3))
    ax.add_patch(Circle((30, 32), 10, facecolor=fill, edgecolor='none', zorder=4))
    ax.add_patch(Circle((70, 32), 10, facecolor=fill, edgecolor='none', zorder=4))
    ax.add_patch(Circle((30, 32), 4, facecolor=accent, edgecolor='none', zorder=5))
    ax.add_patch(Circle((70, 32), 4, facecolor=accent, edgecolor='none', zorder=5))

def sh_paw(ax, fill, accent):
    ax.add_patch(Ellipse((50, 34), 30, 22, facecolor=fill, edgecolor='none', zorder=2))
    for (dx, dy, w, h, ang) in [(-17, 16, 12, 16, 20), (-7, 25, 12, 17, 7),
                                 (7, 25, 12, 17, -7), (17, 16, 12, 16, -20)]:
        ax.add_patch(Ellipse((50+dx, 38+dy), w, h, angle=ang, facecolor=fill, edgecolor='none', zorder=2))

def sh_leaf_plain(ax, fill, accent):
    """same bold pointed-leaf polygon as sh_leaf_spot's body (no thin vein/stem
    lines -- those don't survive downscaling, and relied on a fill!=WHITE
    check that broke once badges switched to colored, not white, glyphs)"""
    base = [(50, 88), (74, 60), (70, 30), (50, 10), (30, 30), (26, 60)]
    pts = _rotate(base, -35)
    ax.add_patch(Polygon(pts, closed=True, facecolor=fill, edgecolor='none', zorder=2))

def sh_cross(ax, fill, accent):
    ax.add_patch(FancyBboxPatch((41, 20), 18, 60, boxstyle='round,pad=0,rounding_size=4',
                                 facecolor=fill, edgecolor='none', zorder=2))
    ax.add_patch(FancyBboxPatch((20, 41), 60, 18, boxstyle='round,pad=0,rounding_size=4',
                                 facecolor=fill, edgecolor='none', zorder=2))

# =========================================================================
# assignments
# =========================================================================
SUBCAT_SHAPE = {
    'Allergic and Irritation Outcomes': sh_eye,
    'Cardiovascular Health': sh_heart,
    'Infectious Disease and Bioaerosols': sh_biohazard,
    'Maternal and Developmental Health': sh_bottle,
    'Mortality and Injury': sh_skull,
    'Other Health': sh_cross,
    'Respiratory Health': sh_lungs,
    'Toxic and Environmental Exposures': sh_warning_triangle,
    'Companion Animal Health': sh_cat_face,
    'Livestock Health': sh_cow_head,
    'Wildlife Health': sh_bird,
    'Aquatic Ecosystems': sh_fish,
    'Marine Ecosystems': sh_wave,
    'Terrestrial Ecosystems': sh_tree,
    'Agricultural Worker Health': sh_tractor,
    'Crop Production': sh_wheat,
    'Food Safety': sh_apple,
    'Plant Disease': sh_leaf_spot,
    'Buildings and Infrastructure': sh_building,
    'Energy Systems': sh_bolt,
    'Tourism and Heritage Infrastructure': sh_columns,
    'Community and Well-Being': sh_users,
    'Economic Costs': sh_dollar,
    'Education': sh_gradcap,
    'Environmental Justice': sh_scale,
    'Public Services': sh_bell,
    'Aviation': sh_plane,
    'Marine Transportation': sh_ship,
    'Rail Transportation': sh_train,
    'Road Transportation': sh_car,
}

CATEGORY_SHAPE = {
    "Human Health": sh_cross,
    "Animal Health": sh_paw,
    "Ecosystem Health": sh_leaf_plain,
    "Agriculture and Food Systems": sh_wheat,
    "Infrastructure and Energy": sh_bolt,
    "Socioeconomic Impacts": sh_users,
    "Transportation and Safety": sh_car,
}

# =========================================================================
# render
# =========================================================================
def render(shape_fn, color, badge_path, flat_path):
    # badge: colored glyph (not white) on a light tint of that same color, with a
    # bold color ring -- color is now the primary at-a-glance cue via the glyph
    # itself and the ring, not just a saturated fill. accent=WHITE (same as the
    # flat variant) guarantees internal-detail contrast against the glyph no
    # matter how light or dark that particular subcategory's shade is.
    fig, ax = new_fig()
    ax.add_patch(Circle((50, 50), 48, facecolor=lighten(color), edgecolor=color, linewidth=7, zorder=1))
    shape_fn(ax, color, WHITE)
    fig.savefig(badge_path, dpi=100, transparent=True)
    plt.close(fig)

    # flat: colored glyph, transparent background, accent = white
    fig, ax = new_fig()
    shape_fn(ax, color, WHITE)
    fig.savefig(flat_path, dpi=100, transparent=True)
    plt.close(fig)

def hex_to_hls(h):
    h = h.lstrip('#')
    r, g, b = int(h[0:2], 16)/255, int(h[2:4], 16)/255, int(h[4:6], 16)/255
    return colorsys.rgb_to_hls(r, g, b)

def hls_to_hex(hue, light, sat):
    r, g, b = colorsys.hls_to_rgb(hue, light, sat)
    return '#%02x%02x%02x' % (round(r*255), round(g*255), round(b*255))

def shade_ramp(base_hex, n):
    """distinct lightness steps within one category's hue, so every subcategory
    badge is a different shade of its category color -- not just a different shape"""
    hue, light, sat = hex_to_hls(base_hex)
    if n <= 1:
        return [base_hex]
    lo, hi = 0.25, 0.65
    return [hls_to_hex(hue, hi - (hi-lo)*i/(n-1), min(sat*1.05, 1.0)) for i in range(n)]

def _compute_subcat_hex():
    subcat_hex = {}
    subs_by_cat = {}
    for r in ICON_ROWS:
        subs_by_cat.setdefault(r['category'], []).append(r['subcategory'])
    for cat, subs in subs_by_cat.items():
        ramp = shade_ramp(CATEGORY_HEX[cat], len(subs))
        for sub, shade in zip(subs, ramp):
            subcat_hex[sub] = shade
    return subcat_hex

# module-level so other scripts (e.g. an alternate-palette variant) can import it
# without triggering the file-writing pipeline below (guarded by __main__)
SUBCAT_HEX = _compute_subcat_hex()

if __name__ == '__main__':
    with open(os.path.join(ICONS_DIR, 'subcat_shades.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['category', 'subcategory', 'color_hex'])
        for r in ICON_ROWS:
            w.writerow([r['category'], r['subcategory'], SUBCAT_HEX[r['subcategory']]])
    print(f'Wrote {len(SUBCAT_HEX)} per-subcategory shades to subcat_shades.csv')

    n = 0
    for r in ICON_ROWS:
        sub = r['subcategory']
        shape_fn = SUBCAT_SHAPE[sub]
        color = SUBCAT_HEX[sub]
        render(shape_fn, color,
               os.path.join(BADGE_DIR, r['filename_slug'] + '.png'),
               os.path.join(FLAT_DIR, r['filename_slug'] + '.png'))
        n += 1
    print(f'{n} subcategory icons (badge + flat) written.')

    n = 0
    for cat, shape_fn in CATEGORY_SHAPE.items():
        color = CATEGORY_HEX[cat]
        slug = CATEGORY_SLUG[cat]
        render(shape_fn, color,
               os.path.join(CAT_BADGE_DIR, slug + '.png'),
               os.path.join(CAT_FLAT_DIR, slug + '.png'))
        n += 1
    print(f'{n} category icons (badge + flat) written.')
    print('Done.')
