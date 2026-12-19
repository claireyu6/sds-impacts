"""
Builds a cached grayscale vegetation-index (NDVI) equirectangular raster from
NASA's Global Vegetation composite, for use as an alternative map background
in place of the flat land/ocean polygon fill.

Source data: "Global Vegetation" (NDVI, MODIS/Terra, Nov 1 - Dec 1 2007
composite), by Reto Stockli and Jesse Allen, NASA Earth Observatory / MODIS
Land Science Team. https://science.nasa.gov/earth/earth-observatory/global-vegetation-8622/
Direct asset: https://assets.science.nasa.gov/dynamicimage/assets/science/esd/eo/images/imagerecords/8000/8622/globalndvi_tmo_200711_lrg.jpg

That source image is in a Mollweide (equal-area elliptical) projection, not
the simple linear lon/lat grid the rest of this project's maps use, so this
script reprojects it to equirectangular via the standard Mollweide inverse
transform, then recolors land by luminance onto a single-hue scale (LAND_MODE
below) and darkens it so bright icon badges stay readable on top. Land is
never left in its natural green -- that would visually compete with the
Ecosystem Health category's green icons -- and LAND_MODE='red' is shifted to
a brick/rust hue rather than Human Health's exact red, for the same reason.

Writes scripts/_cache/ndvi_equirect_gray.png (RGBA, lon -180..180 / lat -90..90).
"""
import os, math
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(HERE, '_cache')
SRC_PATH = os.path.join(CACHE_DIR, 'ndvi_global_hires.jpg')  # true 3600x1800 (the "dynamicimage" CDN path silently downscales to 1280x640)
OUT_PATH = os.path.join(CACHE_DIR, 'ndvi_equirect_gray.png')

OUT_W, OUT_H = 3600, 1800  # output equirectangular grid, lon -180..180, lat -90..90 -- matches source detail
LAND_MODE = 'gray'          # 'gray' or 'red' -- dark red/maroon (dense veg) to light pink (bare)

def find_ellipse_bbox(arr):
    """the Mollweide ellipse sits on a black canvas; find its bounding box by
    scanning for non-near-black pixels"""
    mask = arr.sum(axis=2) > 15  # not-black
    rows = np.where(mask.any(axis=1))[0]
    cols = np.where(mask.any(axis=0))[0]
    return cols.min(), cols.max(), rows.min(), rows.max()

def main():
    src = Image.open(SRC_PATH).convert('RGB')
    src_arr = np.array(src)
    sh, sw = src_arr.shape[:2]
    x0, x1, y0, y1 = find_ellipse_bbox(src_arr)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    a = (x1 - x0) / 2   # semi-major (horizontal) radius in source pixels
    b = (y1 - y0) / 2   # semi-minor (vertical) radius in source pixels
    print(f'source {sw}x{sh}, ellipse bbox x[{x0},{x1}] y[{y0},{y1}], center=({cx:.1f},{cy:.1f}) a={a:.1f} b={b:.1f}')

    # build output lon/lat grid, map each to Mollweide source pixel via the
    # forward Mollweide transform (standard closed-form; theta solved via a
    # few Newton iterations of 2*theta + sin(2*theta) = pi*sin(lat))
    lons = np.linspace(-180, 180, OUT_W)
    lats = np.linspace(90, -90, OUT_H)  # top row = north pole
    lats = np.clip(lats, -89.9, 89.9)   # exact poles are a removable singularity in the Newton solve
    lon_grid, lat_grid = np.meshgrid(np.radians(lons), np.radians(lats))

    theta = lat_grid.copy()
    for _ in range(8):
        theta -= (2*theta + np.sin(2*theta) - np.pi*np.sin(lat_grid)) / (2 + 2*np.cos(2*theta))

    # standard forward Mollweide (unit sphere): x in [-2sqrt2, 2sqrt2], y in [-sqrt2, sqrt2]
    MOLL_A, MOLL_B = 2*np.sqrt(2), np.sqrt(2)
    mx = (2*np.sqrt(2)/np.pi) * lon_grid * np.cos(theta)
    my = np.sqrt(2) * np.sin(theta)

    src_x = cx + mx * (a / MOLL_A)
    src_y = cy - my * (b / MOLL_B)   # image y grows downward, north = +lat = smaller y

    valid = np.nan_to_num((mx/MOLL_A)**2 + (my/MOLL_B)**2, nan=99) <= 1.0  # inside the ellipse
    src_x = np.clip(np.nan_to_num(src_x), 0, sw-1).astype(int)
    src_y = np.clip(np.nan_to_num(src_y), 0, sh-1).astype(int)

    out_rgb = src_arr[src_y, src_x]
    out_rgb = np.where(valid[..., None], out_rgb, 0)

    # the source's ocean fill is a single flat color -- (69,74,138) -- so it's
    # cheap to detect exactly and recolor, rather than let it wash out to a
    # gray indistinguishable from dark forest once desaturated below
    ocean_ref = np.array([69, 74, 138])
    is_ocean = np.linalg.norm(out_rgb.astype(np.int16) - ocean_ref, axis=-1) < 12
    OCEAN_RGB = np.array([16, 42, 66], dtype=np.uint8)  # dark navy

    # luminance of the source pixel, used as the land colorization input
    # regardless of LAND_MODE (0 = dense vegetation, 1 = bare/desert/ice)
    gray = (0.299*out_rgb[..., 0] + 0.587*out_rgb[..., 1] + 0.114*out_rgb[..., 2]).astype(np.float32)
    gray = gray / 255.0
    gray = gray ** 1.15          # gentle contrast push
    gray = gray * 0.55 + 0.10    # compress into a mid-dark band, dense enough for icon contrast

    def hue_scale(hue_deg, sat_lo, sat_hi, l_lo, l_hi):
        """dark, saturated -> light, desaturated (true white) gradient at a
        fixed hue. Vectorized HLS->RGB since only L and S vary per pixel --
        hue is a scalar, so the RGB channel assignment (which depends on
        which 60-degree segment the hue falls in) is resolved once up front,
        not per pixel."""
        hue = (hue_deg % 360) / 360
        L = l_lo + (l_hi - l_lo) * gray
        S = sat_lo + (sat_hi - sat_lo) * gray
        C = (1 - np.abs(2*L - 1)) * S
        h6 = hue * 6
        X = C * (1 - abs((h6 % 2) - 1))
        m = L - C/2
        zero = np.zeros_like(C)
        segment = int(h6) % 6
        r_p, g_p, b_p = [(C, X, zero), (X, C, zero), (zero, C, X),
                          (zero, X, C), (X, zero, C), (C, zero, X)][segment]
        return (np.dstack([r_p + m, g_p + m, b_p + m]) * 255).clip(0, 255).astype(np.uint8)

    if LAND_MODE == 'gray':
        out_land_rgb = hue_scale(0, 0, 0, 0.10, 0.86)
    elif LAND_MODE == 'red':
        # dark maroon (dense vegetation) -> light blush-white (bare ground);
        # hue 8 deg is a brick/rust red, offset from Human Health's pure-red
        # ~0 deg so the two don't read as the same color at a glance
        out_land_rgb = hue_scale(8, 0.55, 0.10, 0.14, 0.90)
    elif LAND_MODE == 'green':
        # dark forest green (dense vegetation) -> white (bare ground); hue
        # 100 deg is an olive/yellow-green, offset from Ecosystem Health's
        # own teal-green ~140 deg so the map background and that category's
        # icons don't read as the same color
        out_land_rgb = hue_scale(100, 0.55, 0.08, 0.13, 0.92)
    elif LAND_MODE == 'native':
        # NASA's own NDVI colorization, unmodified (green = vegetated, tan =
        # bare) -- for the "what does real NDVI actually look like" comparison
        # output; not used for the icon-map backgrounds elsewhere in this
        # project, which all deliberately avoid green for the reasons above
        out_land_rgb = out_rgb
    else:
        raise ValueError(f'unknown LAND_MODE {LAND_MODE!r}')

    final_rgb = np.where(is_ocean[..., None], OCEAN_RGB, out_land_rgb).astype(np.uint8)
    alpha = np.full(final_rgb.shape[:2], 255, dtype=np.uint8)
    rgba = np.dstack([final_rgb, alpha])
    Image.fromarray(rgba, 'RGBA').save(OUT_PATH)
    print(f'Saved {OUT_PATH} ({OUT_W}x{OUT_H})')

if __name__ == '__main__':
    main()
