"""
Fig. 4 (paper outline v3) as two panels:
  a  category composition by source type   (fig4_category_by_source, build_source_comparison_figures.py)
  b  subcategory × source-type heatmap     (fig5_subcategory_source_coverage, same script)

Run build_source_comparison_figures.py first. Outputs: visualizations/fig4_source_panels
{_300dpi.png, _web.png, .pdf}
"""
import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
PAL = '_soft' if os.environ.get('SDS_PALETTE', '').lower() == 'soft' else ''  # see chart_palette.py
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.path.join(HERE, '..', 'visualizations')
a = Image.open(os.path.join(OUTDIR, f'fig4_category_by_source{PAL}_300dpi.png')).convert('RGB')
b = Image.open(os.path.join(OUTDIR, f'fig5_subcategory_source_coverage{PAL}_300dpi.png')).convert('RGB')
b = b.resize((a.width, round(b.height * a.width / b.width)), Image.LANCZOS)  # common width, a above b

gap = 80
out = Image.new('RGB', (a.width, a.height + gap + b.height), 'white')
out.paste(a, (0, 0))
out.paste(b, (0, a.height + gap))
draw = ImageDraw.Draw(out)
try:
    font = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Bold.ttf', 70)
except OSError:
    font = ImageFont.load_default()
draw.text((10, 5), 'a', fill='black', font=font)
draw.text((10, a.height + gap + 5), 'b', fill='black', font=font)

stem = os.path.join(OUTDIR, 'fig4_source_panels' + PAL)
out.save(stem + '_300dpi.png', dpi=(300, 300))
fig_pdf = plt.figure(figsize=(out.width / 300, out.height / 300), dpi=300)
fig_pdf.figimage(np.asarray(out), resize=False)
fig_pdf.savefig(stem + '.pdf', dpi=300)  # PIL's PDF writer needs a JPEG encoder this environment lacks
plt.close(fig_pdf)
out.resize((out.width * 110 // 300, out.height * 110 // 300), Image.LANCZOS).save(stem + '_web.png')
print(f'Saved fig4_source_panels ({out.width} x {out.height} px at 300 dpi)')
