"""
Shared 7-region definitions for the regional subcategory maps (both the flat
basemap version in build_regional_maps.py and the vegetation-background
version in build_regional_maps_vegetation.py), replacing the earlier 4-region
lon/lat-box membership with a country-level classification using Natural
Earth's own SUBREGION field (UN M49 geoscheme) -- this is what actually fixed
the Africa/Europe leakage bug, and generalizes cleanly to more regions
without the same class of bug recurring.

Two gaps, since the requested 7 regions don't partition the whole world:
  - Southern Asia (India, Pakistan, Bangladesh, etc.) has no region of its
    own in the request, so it's folded into Central Asia (geographically
    contiguous -- Afghanistan/Pakistan border Central Asia directly).
  - South-Eastern Asia (Indonesia, Thailand, Philippines, etc.) is folded
    into Oceania rather than East Asia, so "East Asia" stays tightly zoomed
    to China/Japan/Korea/Mongolia/Taiwan as requested, and the maritime
    Southeast Asia -> Melanesia/Australia chain is a natural single sweep.
  - Europe (Northern/Southern/Western/Eastern) isn't covered by any of the
    7 regions at all -- there's no natural home for it among these 7 without
    either ballooning Middle East's box or diluting a region's focus, so
    Spain/Italy/France/etc. records are simply not shown in this regional
    set (they remain in the world map and in the old 4-region Middle East
    box, which is unaffected by this file).
"""
import os
from map_icon_common import WORLD

COUNTRY_SUBREGION = {feat['properties'].get('ADMIN'): feat['properties'].get('SUBREGION')
                      for feat in WORLD['features']}

# name, stem, [SUBREGION values that belong to this region]
REGIONS = [
    ('North America', 'north_america', ['Northern America', 'Central America', 'Caribbean']),
    ('South America', 'south_america', ['South America']),
    ('Africa', 'africa', ['Northern Africa', 'Western Africa', 'Middle Africa',
                           'Eastern Africa', 'Southern Africa']),
    ('Middle East', 'middle_east', ['Western Asia']),
    ('Central Asia', 'central_asia', ['Central Asia', 'Southern Asia']),
    ('East Asia', 'east_asia', ['Eastern Asia']),
    ('Oceania', 'oceania', ['Australia and New Zealand', 'Melanesia', 'Micronesia',
                             'Polynesia', 'South-Eastern Asia']),
]

# Europe as an 8th region (2026-12-20, for the Fig. 6 v6 regional panels). Kept out of REGIONS so the seven
# regional maps (Figs. S1-S7) and everything that loops over REGIONS are unchanged. Russia's points sit at its
# centroid in Siberia, so EUROPE_FRAME (lon0, lon1, lat0, lat1) bounds the panel to the continent.
EUROPE = ('Europe', 'europe', ['Northern Europe', 'Southern Europe', 'Western Europe', 'Eastern Europe'])
EUROPE_FRAME = (-25.0, 45.0, 33.0, 72.0)

TARGET_ASPECT = 1.35  # shared width:height for the plotted map area, across all 7 regions
DATA_PAD_FRAC = 0.18  # a bit more breathing room than the old 4-region 0.15, per "don't look crowded"
MAP_WIDTH_IN = 13.0   # fixed map width; height follows from TARGET_ASPECT

def fit_to_aspect(lon0, lon1, lat0, lat1, target_aspect):
    """Grow (never shrink) whichever axis is needed so (lon1-lon0)/(lat1-lat0) == target_aspect."""
    lon_span, lat_span = lon1 - lon0, lat1 - lat0
    current = lon_span / lat_span
    if current < target_aspect:
        new_lon_span = lat_span * target_aspect
        cx = (lon0 + lon1) / 2
        lon0, lon1 = cx - new_lon_span/2, cx + new_lon_span/2
    else:
        new_lat_span = lon_span / target_aspect
        cy = (lat0 + lat1) / 2
        lat0, lat1 = cy - new_lat_span/2, cy + new_lat_span/2
    return lon0, lon1, lat0, lat1

def region_feats(feats, subregions):
    """points whose true_country resolves to one of this region's SUBREGION
    values. Points with no true_country (open ocean, no resolvable country)
    are dropped -- unlike the old exclude_continent logic, region membership
    here is purely positive/country-based, so an unclassifiable point can't
    be included by default."""
    return [f for f in feats if COUNTRY_SUBREGION.get(f.get('true_country')) in subregions]
