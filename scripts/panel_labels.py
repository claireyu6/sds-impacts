"""
One style for panel labels in every figure (Claire, 2026-12-29): "(a)" in Times New Roman bold, 10 pt at 17 cm width,
as in the captions. A panel name, where a figure needs one, follows in regular 9 pt. scale = drawn width / 17 cm.
"""
PT, NAME_PT, FONT = 10, 9, 'Times New Roman'


def label_axes(ax, letter, name='', dx=0, dy=6, scale=1):
    """Label above an axes; dx, dy in points at print size from its top left corner."""
    kw = dict(xy=(0, 1), xycoords='axes fraction', textcoords='offset points', ha='left', va='baseline', family=FONT, annotation_clip=False)
    ax.annotate(f'({letter})', xytext=(dx * scale, dy * scale), fontsize=PT * scale, fontweight='bold', **kw)
    if name:
        ax.annotate(name, xytext=((dx + 16) * scale, dy * scale), fontsize=NAME_PT * scale, **kw)


def label_figure(fig, x, y, letter):
    """Label with its top left corner at x, y (figure fractions)."""
    fig.text(x, y, f'({letter})', fontsize=PT, fontweight='bold', family=FONT, ha='left', va='top')


def label_image(draw, x, y, letter, dpi):
    """Label on a PIL image that prints at the given dpi."""
    from PIL import ImageFont
    draw.text((x, y), f'({letter})', fill='black',
              font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf', round(PT * dpi / 72)))
