"""
Optional soft category palette for the charts (Claire, 2026-12-19: "prettier ... more pastel"; then "coral instead of pink").

Opt in with SDS_PALETTE=soft; output names then get the suffix '_soft' so the approved figures are never overwritten.
Without the variable every script keeps its original (map-icon) colours and file names.

The soft palette was checked with the dataviz validator (validate_palette.js, light mode, white surface):
in chart order (Human Health, Ecosystem, Transportation, Agriculture, Infrastructure, Socioeconomic, Animal)
it PASSES adjacent-pair colour-blind separation (worst dE 11.5) and the normal-vision floor (worst dE 16.7);
the original icon palette fails the colour-blind check (Socioeconomic vs Infrastructure, dE 3.5 protan).
Coral needs the deeper forest green beside it (with sage, coral/green collapse for protan readers, dE 1-2) and
Animal Health moved from apricot to tan (apricot vs coral dE 6.4). Non-adjacent pairs Animal Health vs Ecosystem
(protan 3.0) and Human Health vs Agriculture (normal 14.3) are close, so the charts keep direct labels / legends. Light shades are under 3:1 on white: bars and tiles keep labels or edges.
These colours no longer match the map icons (mapping/icons/), which keep the palette Dr. Tong approved.

  SDS_PALETTE=soft /opt/miniconda3/bin/python3 scripts/build_taxonomy_treemap.py --print17
"""
import os

SOFT = {
    "Human Health": "#F6976F",                  # orange coral
    "Ecosystem Health": "#3F8A5C",              # forest green
    "Transportation and Safety": "#2C4A6E",     # navy
    "Agriculture and Food Systems": "#F2D06B",  # butter yellow
    "Infrastructure and Energy": "#93D3D8",     # aqua
    "Socioeconomic Impacts": "#9F7BC4",         # lavender
    "Animal Health": "#A8744A",                 # tan
}


def palette(default):
    """Return (category colours, file-name suffix) for the palette chosen by SDS_PALETTE."""
    if os.environ.get('SDS_PALETTE', '').lower() == 'soft':
        return dict(SOFT), '_soft'
    return default, ''


def line_color(hex_color, pal=''):
    """For thin lines and dots in the soft palette: darken light shades (butter, aqua, coral) so they hold up on white.
    Area fills and bars keep the soft colour. Identity: darker shade of the same hue."""
    if pal != '_soft':
        return hex_color
    r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    if lum < 0.5:
        return hex_color
    k = 0.62  # keep 62% of each channel
    return '#%02X%02X%02X' % tuple(round(c * k * 255) for c in (r, g, b))


# Source types (Fig. 6, Fig. S11 and other source-coloured charts). Validated, all pairs: colour-blind dE >= 8.1,
# normal vision >= 15.1 (Claire 2026-12-19: "re-render the temporal composition with the new palette").
SOFT_SOURCE = {'literature': '#3F5F8F',    # blue
               'reports': '#E8AC5C',       # honey
               'news': '#7BBF9E',          # mint
               'social media': '#B07CB0'}  # mauve


def source_palette(default):
    """Same keys as the script's own dict (any capitalisation); soft colours when SDS_PALETTE=soft."""
    if os.environ.get('SDS_PALETTE', '').lower() == 'soft':
        return {k: SOFT_SOURCE[k.lower()] for k in default}
    return default
