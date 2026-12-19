"""
Shared plumbing for build_icon_maps.py and build_icon_maps_flat.py: loading
the meta CSV + world basemap, aggregating records into (unit, location)
points, and laying those points out on the map without overlap AND (for
points whose true coordinate is on land) without drifting out into the
ocean.

Placement algorithm:
  1. same-unit merge: points of the same subcategory/category within
     SAME_UNIT_MERGE_DEG of each other are combined into one weighted-
     centroid point.
  2. hotspot grouping: the merged points are grouped by mutual proximity
     (union-find) so that a crowded location's points get laid out as one
     cluster around a shared centroid instead of independently.
  3. greedy placement: within each hotspot group (largest point first),
     each point searches an expanding ring of candidate offsets (spaced in
     real print inches, converted to lon/lat via the axes' actual deg-per-
     inch scale) and takes the first candidate that is (a) far enough from
     every already-placed icon on the whole map, and (b) on land, if the
     point's true coordinate was itself on land. Marine-only points (true
     coordinate over open ocean -- e.g. some Marine Ecosystems records with
     no country) are exempt from the land constraint.
"""
import csv, json, math, os, urllib.request, collections
from PIL import Image
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(HERE, '_cache')
ICONS_DIR = os.path.join(HERE, '..', 'mapping', 'icons')
OUTDIR = os.path.join(HERE, '..', 'mapping')
META_CSV = os.path.join(HERE, '..', 'database', 'sds_impacts_meta_deduped_v2.csv')

WORLD_GEOJSON_PATH = os.path.join(CACHE_DIR, 'world.geojson')
WORLD_GEOJSON_URL = 'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_110m_admin_0_countries.geojson'
if not os.path.exists(WORLD_GEOJSON_PATH):
    urllib.request.urlretrieve(WORLD_GEOJSON_URL, WORLD_GEOJSON_PATH)
with open(WORLD_GEOJSON_PATH) as f:
    WORLD = json.load(f)

# ---------- icon taxonomy metadata (shared regardless of badge/flat icon set) ----------
with open(os.path.join(ICONS_DIR, 'icon_mapping.csv'), newline='', encoding='utf-8') as f:
    ICON_ROWS = list(csv.DictReader(f))
SUBCATS_BY_CAT = collections.defaultdict(list)
for r in ICON_ROWS:
    SUBCATS_BY_CAT[r['category']].append(r['subcategory'])
CATEGORY_HEX = {r['category']: r['color_hex'] for r in ICON_ROWS}

_SUBCAT_SHADES_PATH = os.path.join(ICONS_DIR, 'subcat_shades.csv')
if os.path.exists(_SUBCAT_SHADES_PATH):
    with open(_SUBCAT_SHADES_PATH, newline='', encoding='utf-8') as f:
        SUBCAT_HEX = {r['subcategory']: r['color_hex'] for r in csv.DictReader(f)}
else:
    SUBCAT_HEX = {r['subcategory']: r['color_hex'] for r in ICON_ROWS}  # fallback: flat per-category color
CATEGORY_ORDER = [
    "Human Health", "Animal Health", "Ecosystem Health", "Agriculture and Food Systems",
    "Infrastructure and Energy", "Socioeconomic Impacts", "Transportation and Safety",
]
CATEGORY_SLUG = {
    "Human Health": "human_health", "Animal Health": "animal_health",
    "Ecosystem Health": "ecosystem_health", "Agriculture and Food Systems": "agriculture_and_food_systems",
    "Infrastructure and Energy": "infrastructure_and_energy", "Socioeconomic Impacts": "socioeconomic_impacts",
    "Transportation and Safety": "transportation_and_safety",
}

_icon_cache = {}
def load_icon(path, max_px=140):
    if path in _icon_cache:
        return _icon_cache[path]
    if not path or not os.path.exists(path):
        _icon_cache[path] = None
        return None
    img = Image.open(path).convert('RGBA')
    if img.width > max_px:
        img = img.resize((max_px, max_px), Image.LANCZOS)
    arr = np.asarray(img)
    _icon_cache[path] = arr
    return arr

# ---------- land polygons (outer rings only) with bbox pre-filter for fast point-in-polygon ----------
_LAND_RINGS = []
for _feat in WORLD['features']:
    _geom = _feat['geometry']
    _country_name = _feat['properties'].get('ADMIN') or _feat['properties'].get('NAME')
    _polys = _geom['coordinates'] if _geom['type'] == 'MultiPolygon' else [_geom['coordinates']]
    for _poly in _polys:
        _ring = _poly[0]
        _xs = [p[0] for p in _ring]; _ys = [p[1] for p in _ring]
        _LAND_RINGS.append(((min(_xs), min(_ys), max(_xs), max(_ys)), _ring, _country_name))

def _point_in_ring(x, y, ring):
    inside = False
    n = len(ring)
    j = n - 1
    for i in range(n):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if (yi > y) != (yj > y):
            x_int = (xj - xi) * (y - yi) / (yj - yi + 1e-15) + xi
            if x < x_int:
                inside = not inside
        j = i
    return inside

def is_on_land(lon, lat):
    return country_at(lon, lat) is not None

def country_at(lon, lat):
    """Returns the ADMIN country name whose polygon contains (lon, lat), or None over open ocean."""
    for (minx, miny, maxx, maxy), ring, name in _LAND_RINGS:
        if minx <= lon <= maxx and miny <= lat <= maxy and _point_in_ring(lon, lat, ring):
            return name
    return None

def nearest_country(lon, lat, max_dist_deg=1.5):
    """Fallback for when country_at() misses -- a point can sit just outside a country's
    ring at 110m-resolution simplification (coastlines, small Gulf states like Qatar) even
    though it's clearly "that country" to a human. Finds the closest ring by bounding-box
    distance (cheap, good enough at this scale) within max_dist_deg, or None if nothing is
    close. Only meant for classification (e.g. continent bucketing); country_at() remains
    the source of truth for exact containment."""
    best_name, best_dist = None, max_dist_deg
    for (minx, miny, maxx, maxy), ring, name in _LAND_RINGS:
        dx = max(minx - lon, 0, lon - maxx)
        dy = max(miny - lat, 0, lat - maxy)
        dist = math.hypot(dx, dy)
        if dist < best_dist:
            best_dist = dist
            best_name = name
    return best_name


# ---------- meta data ----------
with open(META_CSV, newline='', encoding='utf-8') as f:
    _ROWS = list(csv.DictReader(f))
GEO_ROWS = [r for r in _ROWS if r['latitude'] and r['longitude']]

def aggregate(level):
    """level='subcategory' -> key (category, subcategory, lat, lon); level='category' -> (category, lat, lon)"""
    pts = {}
    for r in GEO_ROWS:
        lat, lon = round(float(r['latitude']), 2), round(float(r['longitude']), 2)
        if level == 'subcategory':
            if not r['subcategory']:
                continue
            key = (r['category'], r['subcategory'], lat, lon)
            unit = (r['category'], r['subcategory'])
        else:
            if not r['category']:
                continue
            key = (r['category'], lat, lon)
            unit = (r['category'],)
        if key not in pts:
            pts[key] = {'lat': lat, 'lon': lon, 'count': 0, 'unit': unit,
                        'category': r['category'],
                        'subcategory': r['subcategory'] if level == 'subcategory' else None,
                        'countries': set()}
        pts[key]['count'] += 1
        if r['country']:
            pts[key]['countries'].add(r['country'])
    return list(pts.values())

def merge_same_unit(feats, radius_deg):
    clusters = []
    for f in feats:
        placed = None
        for c in clusters:
            if c['unit'] != f['unit']:
                continue
            clat, clon = c['slat']/c['w'], c['slon']/c['w']
            if math.hypot(clat - f['lat'], clon - f['lon']) <= radius_deg:
                placed = c
                break
        if placed is None:
            clusters.append({'slat': f['lat']*f['count'], 'slon': f['lon']*f['count'], 'w': f['count'],
                              'count': f['count'], 'unit': f['unit'], 'category': f['category'],
                              'subcategory': f['subcategory'], 'countries': set(f['countries'])})
        else:
            placed['slat'] += f['lat']*f['count']; placed['slon'] += f['lon']*f['count']
            placed['w'] += f['count']; placed['count'] += f['count']
            placed['countries'] |= f['countries']
    out = []
    for c in clusters:
        lat, lon = c['slat']/c['w'], c['slon']/c['w']
        true_country = country_at(lon, lat)
        if true_country is None and c['countries']:
            # the underlying records DO list a country, so this point is known to be on
            # land -- country_at() just missed it at this exact spot (110m-resolution
            # coastline gap, or a small country like Qatar). Without this, such a point
            # fell back to "any land" placement with no country constraint at all, which
            # let it drift across open water onto a completely different country during
            # crowded-area placement (e.g. an Egypt point ending up on the Arabian
            # peninsula). Snap to the nearest real country instead.
            true_country = nearest_country(lon, lat)
        # three placement tiers: exact-country match (normal case), any-land (coastal
        # points where the record has a country but 110m-resolution geometry doesn't
        # resolve one at this exact point), or fully unconstrained (open-ocean records
        # with no country, e.g. some Marine Ecosystems entries)
        if true_country is not None:
            mode = 'country'
        elif c['countries']:
            mode = 'land'
        else:
            mode = 'free'
        out.append({'lat': lat, 'lon': lon, 'count': c['count'],
                     'unit': c['unit'], 'category': c['category'], 'subcategory': c['subcategory'],
                     'countries': c['countries'], 'true_country': true_country,
                     'placement_mode': mode, 'on_land': mode != 'free'})
    return out

def group_hotspots(feats, radius_deg):
    n = len(feats)
    parent = list(range(n))
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    for i in range(n):
        for j in range(i+1, n):
            if math.hypot(feats[i]['lat']-feats[j]['lat'], feats[i]['lon']-feats[j]['lon']) <= radius_deg:
                union(i, j)
    groups = collections.defaultdict(list)
    for i in range(n):
        groups[find(i)].append(feats[i])
    return list(groups.values())

# ---------- greedy, land-aware, non-overlapping placement ----------
GOLDEN_DEG = 137.508

def place_points(feats, xdeg_per_in, ydeg_per_in, icon_size_in, group_radius_deg, pad_factor=1.25):
    """All icons render at the same size (icon_size_in) -- overlap is resolved purely by
    repositioning (search_from below), never by shrinking. Within a country-constrained
    point's own borders this can still fail to find a fully clear spot for a country that's
    physically smaller than a single icon at this map scale (e.g. Kuwait, Taiwan) -- in that
    case the search returns the least-bad position it found rather than leaving the country."""
    groups = group_hotspots(feats, group_radius_deg)
    cell = icon_size_in * pad_factor
    grid = collections.defaultdict(list)  # (cell_x, cell_y) -> list of (xin, yin, radius_in)

    def to_inches(lon, lat):
        return lon / xdeg_per_in, lat / ydeg_per_in

    def footprint_radius(required_country):
        return (icon_size_in / 2) * pad_factor

    def register(lon, lat, radius_in):
        xin, yin = to_inches(lon, lat)
        grid[(round(xin/cell), round(yin/cell))].append((xin, yin, radius_in))

    def min_dist_ok(lon, lat, radius_in, overlap_factor=1.0):
        xin, yin = to_inches(lon, lat)
        cx, cy = round(xin/cell), round(yin/cell)
        for gx in (cx-1, cx, cx+1):
            for gy in (cy-1, cy, cy+1):
                for (pxin, pyin, prad) in grid.get((gx, gy), ()):
                    if math.hypot(xin-pxin, yin-pyin) < (radius_in + prad) * overlap_factor:
                        return False
        return True

    def satisfies_constraint(lon, lat, mode, required_country):
        if mode == 'country':
            return country_at(lon, lat) == required_country
        if mode == 'land':
            return is_on_land(lon, lat)
        return True

    def search_from(base_lon, base_lat, mode, required_country, radius_in, overlap_factor):
        # fine-grained expanding search: small step so tight spots inside a small country's
        # borders can still be found by repositioning, rather than relying on shrinking icons
        step_in = radius_in * 0.85
        for k in range(0, 90):
            r_in = 0 if k == 0 else step_in * 0.6 * math.sqrt(k)
            n_angles = 1 if k == 0 else min(24, max(8, k))
            for a in range(n_angles):
                theta = math.radians((a * 360.0/n_angles) + k*GOLDEN_DEG)
                dx_in, dy_in = r_in*math.cos(theta), r_in*math.sin(theta)
                lon = base_lon + dx_in*xdeg_per_in
                lat = base_lat + dy_in*ydeg_per_in
                if not satisfies_constraint(lon, lat, mode, required_country):
                    continue
                if overlap_factor > 0 and not min_dist_ok(lon, lat, radius_in, overlap_factor):
                    continue
                return lon, lat
        return None

    def find_position(base_lon, base_lat, true_lon, true_lat, mode, required_country, radius_in):
        # phase 1: search around the hotspot's shared centroid (keeps the cluster visually
        # tight) for a spot that is both constraint-satisfying and non-overlapping
        got = search_from(base_lon, base_lat, mode, required_country, radius_in, overlap_factor=1.0)
        if got is not None:
            return got
        # phase 2: the centroid search failed (e.g. a small country's territory got used up
        # by other points in the group) -- retry anchored at this point's OWN true location,
        # which is guaranteed to already satisfy the country/land constraint
        if (base_lon, base_lat) != (true_lon, true_lat):
            got = search_from(true_lon, true_lat, mode, required_country, radius_in, overlap_factor=1.0)
            if got is not None:
                return got
        # phase 3: still anchored at the true location, but progressively allow icons to sit
        # closer together (never shrinking them) before fully giving up on spacing --
        # "move icons around to avoid overlap" as far as the country's territory allows
        for overlap_factor in (0.85, 0.7, 0.55, 0.4):
            got = search_from(true_lon, true_lat, mode, required_country, radius_in, overlap_factor)
            if got is not None:
                return got
        # phase 4: constraint kept, spacing fully relaxed
        got = search_from(true_lon, true_lat, mode, required_country, radius_in, overlap_factor=0)
        if got is not None:
            return got
        return true_lon, true_lat  # last resort: true location always satisfies its own constraint

    out = []
    for grp in sorted(groups, key=len, reverse=True):
        grp_sorted = sorted(grp, key=lambda f: -f['count'])
        if len(grp) > 1:
            tw = sum(f['count'] for f in grp)
            clat = sum(f['lat']*f['count'] for f in grp) / tw
            clon = sum(f['lon']*f['count'] for f in grp) / tw
        for f in grp_sorted:
            base_lon, base_lat = (clon, clat) if len(grp) > 1 else (f['lon'], f['lat'])
            mode = f.get('placement_mode', 'free')
            required_country = f.get('true_country')
            radius_in = footprint_radius(required_country if mode == 'country' else None)
            lon, lat = find_position(base_lon, base_lat, f['lon'], f['lat'], mode, required_country, radius_in)
            f2 = dict(f); f2['jlon'] = lon; f2['jlat'] = lat
            register(lon, lat, radius_in)
            out.append(f2)
    return out

def draw_basemap(ax, xlim=(-170, 180), ylim=(-72, 82),
                  land_color='#e8e6e0', land_edge='#b8b5ac', ocean_color='#d7ebf5'):
    from matplotlib.patches import Polygon as MplPolygon
    from matplotlib.collections import PatchCollection
    patches = []
    for feat in WORLD['features']:
        geom = feat['geometry']
        coords = geom['coordinates']
        polys = coords if geom['type'] == 'MultiPolygon' else [coords]
        for poly in polys:
            ring = poly[0]
            patches.append(MplPolygon(ring, closed=True))
    pc = PatchCollection(patches, facecolor=land_color, edgecolor=land_edge, linewidth=0.4, zorder=1)
    ax.add_collection(pc)
    ax.set_facecolor(ocean_color)
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_xticks([]); ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)

def draw_country_borders(ax, xlim=(-170, 180), ylim=(-72, 82), color='#ffffff', linewidth=0.3, alpha=0.45):
    """unfilled country outlines only, for overlaying on a raster (e.g. satellite/
    vegetation-index) background image instead of the flat polygon-fill basemap"""
    from matplotlib.patches import Polygon as MplPolygon
    from matplotlib.collections import PatchCollection
    patches = []
    for feat in WORLD['features']:
        geom = feat['geometry']
        coords = geom['coordinates']
        polys = coords if geom['type'] == 'MultiPolygon' else [coords]
        for poly in polys:
            ring = poly[0]
            patches.append(MplPolygon(ring, closed=True))
    pc = PatchCollection(patches, facecolor='none', edgecolor=color, linewidth=linewidth, alpha=alpha, zorder=2)
    ax.add_collection(pc)
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_xticks([]); ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)

def draw_count_labels(ax, points, icon_size_in, ydeg_per_in, color_fn, fontsize=5.0):
    """Small source-count number placed just above each icon, color-matched to
    that icon's own badge shade (color_fn(point) -> hex), instead of a leader-
    line callout to the map margin. A thin white outline keeps it legible
    where it lands over a neighboring icon in a dense cluster."""
    import matplotlib.patheffects as pe
    y_offset = (icon_size_in / 2 + 0.014) * ydeg_per_in
    for f in points:
        txt = ax.text(f['jlon'], f['jlat'] + y_offset, str(f['count']),
                       ha='center', va='bottom', fontsize=fontsize, fontweight='bold',
                       color=color_fn(f), zorder=6)
        txt.set_path_effects([pe.withStroke(linewidth=1.6, foreground='white')])
