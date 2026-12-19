"""
Aggregates sds_impacts_meta_deduped_v2.csv into per-coordinate point features for the
static maps (build_static_maps.py). Run this before build_static_maps.py
whenever the meta CSV changes.
"""
import csv, collections, json, colorsys, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', 'database', 'sds_impacts_meta_deduped_v2.csv')
CACHE_DIR = os.path.join(HERE, '_cache')
os.makedirs(CACHE_DIR, exist_ok=True)

with open(SRC, newline='', encoding='utf-8') as f:
    rows = list(csv.DictReader(f))

geo = [r for r in rows if r['latitude'] and r['longitude']]
print(f"Total rows: {len(rows)}, with coordinates: {len(geo)} ({len(geo)/len(rows):.1%})")

CATEGORY_ORDER = [
    "Human Health", "Ecosystem Health", "Transportation and Safety",
    "Agriculture and Food Systems", "Infrastructure and Energy",
    "Socioeconomic Impacts", "Animal Health",
]
CATEGORY_HEX = {
    "Human Health": "#d62828",
    "Ecosystem Health": "#27a04f",
    "Transportation and Safety": "#1b556d",
    "Agriculture and Food Systems": "#f39a16",
    "Infrastructure and Energy": "#6a4c93",
    "Socioeconomic Impacts": "#b5179e",
    "Animal Health": "#f77f00",
}

def hex_to_hsl(h):
    h = h.lstrip('#')
    r,g,b = int(h[0:2],16)/255, int(h[2:4],16)/255, int(h[4:6],16)/255
    return colorsys.rgb_to_hls(r,g,b)

def hsl_to_hex(hue, light, sat):
    r,g,b = colorsys.hls_to_rgb(hue, light, sat)
    return '#%02x%02x%02x' % (round(r*255), round(g*255), round(b*255))

def shade_ramp(base_hex, n):
    hue, light, sat = hex_to_hsl(base_hex)
    if n <= 1:
        return [base_hex]
    lo, hi = 0.32, 0.70
    return [hsl_to_hex(hue, hi - (hi-lo)*i/(n-1), min(sat*1.05, 1.0)) for i in range(n)]

subcats_by_cat = collections.defaultdict(set)
for r in geo:
    if r['category'] and r['subcategory']:
        subcats_by_cat[r['category']].add(r['subcategory'])

SUBCATEGORY_HEX = {}
for cat, subs in subcats_by_cat.items():
    base = CATEGORY_HEX.get(cat, "#898781")
    ordered_subs = sorted(subs)
    ramp = shade_ramp(base, len(ordered_subs))
    for sub, color in zip(ordered_subs, ramp):
        SUBCATEGORY_HEX[(cat, sub)] = color

points = collections.defaultdict(lambda: {
    'count': 0, 'cat_counts': collections.Counter(), 'subcat_counts': collections.Counter(),
    'countries': set(), 'sources': collections.Counter(), 'titles': [],
})
for r in geo:
    key = (round(float(r['latitude']), 4), round(float(r['longitude']), 4))
    p = points[key]
    p['count'] += 1
    if r['category']:
        p['cat_counts'][r['category']] += 1
    if r['category'] and r['subcategory']:
        p['subcat_counts'][(r['category'], r['subcategory'])] += 1
    if r['country']:
        p['countries'].add(r['country'])
    p['sources'][r['source']] += 1
    if len(p['titles']) < 5:
        p['titles'].append(r['title'][:90])

print(f"Unique coordinates: {len(points)}")
max_count = max(p['count'] for p in points.values())
print(f"Max records at a single point: {max_count}")

def radius_for(count):
    r = 4 + 7 * math.sqrt(count)
    return round(min(r, 42), 1)

features = []
for (lat, lon), p in points.items():
    dom_cat, dom_cat_n = p['cat_counts'].most_common(1)[0] if p['cat_counts'] else (None, 0)
    dom_subcat_pair, dom_subcat_n = p['subcat_counts'].most_common(1)[0] if p['subcat_counts'] else ((None,None), 0)
    dom_cat2, dom_sub = dom_subcat_pair
    cat_breakdown = ", ".join(f"{c} ({n})" for c, n in p['cat_counts'].most_common())
    subcat_breakdown = ", ".join(f"{s} ({n})" for (c, s), n in p['subcat_counts'].most_common())
    src_breakdown = ", ".join(f"{s} ({n})" for s, n in p['sources'].most_common())
    features.append({
        'lat': lat, 'lon': lon, 'count': p['count'], 'radius': radius_for(p['count']),
        'country': sorted(p['countries'])[0] if p['countries'] else '',
        'dominant_category': dom_cat, 'category_color': CATEGORY_HEX.get(dom_cat, '#898781'),
        'dominant_subcategory': dom_sub,
        'subcategory_color': SUBCATEGORY_HEX.get((dom_cat2, dom_sub), '#898781'),
        'category_breakdown': cat_breakdown,
        'subcategory_breakdown': subcat_breakdown,
        'source_breakdown': src_breakdown,
        'sample_titles': p['titles'],
    })

OUT = os.path.join(CACHE_DIR, 'map_points.json')
with open(OUT, 'w', encoding='utf-8') as f:
    json.dump({
        'features': features,
        'category_colors': CATEGORY_HEX,
        'category_order': CATEGORY_ORDER,
        'subcategory_colors': {f"{c}||{s}": v for (c,s), v in SUBCATEGORY_HEX.items()},
    }, f)
print(f"Wrote {OUT}")
