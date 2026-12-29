"""
Figure 4 = (a) burden vs records map above (b) documents vs deaths scatter, 17 cm wide, vector PDF. 2026-12-28.
Run first: build_burden_records_map.py ; build_fig5b_interim.py --camro --print17 --panel
Outputs: visualizations/fig4_burden_records_combined{_300dpi.png,.pdf,_web.png}
"""
import io, os, subprocess
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pypdf import PdfReader, PdfWriter, Transformation, PageObject

V = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'visualizations')
a, b = (PdfReader(os.path.join(V, f)).pages[0] for f in ('burden_records_map.pdf', 'fig5b_health_gap_camro_17cm_panel.pdf'))
W, ha, hb = float(a.mediabox.width), float(a.mediabox.height), float(b.mediabox.height)
TOP, CUT = 4, 12                     # points: space above the map; blank margin trimmed between panels
H = TOP + ha - CUT + hb
page = PageObject.create_blank_page(width=W, height=H)
page.merge_transformed_page(b, Transformation().translate(0, 0))
page.merge_transformed_page(a, Transformation().translate(0, hb - CUT))
plt.rcParams.update({'font.family': 'Times New Roman', 'pdf.fonttype': 42})
f = plt.figure(figsize=(W / 72, H / 72)); f.patch.set_alpha(0)
for s, y in (('(a)', H - 6), ('(b)', hb - 1)):
    f.text(4 / W, y / H, s, fontsize=11, fontweight='bold', va='top')
buf = io.BytesIO(); f.savefig(buf, format='pdf', transparent=True); buf.seek(0)
page.merge_page(PdfReader(buf).pages[0])
w = PdfWriter(); w.add_page(page); out = os.path.join(V, 'fig4_burden_records_combined')
w.write(out + '.pdf')
for tag, dpi in (('_300dpi', 300), ('_web', 110)):
    subprocess.run(['pdftoppm', '-r', str(dpi), '-png', '-singlefile', out + '.pdf', out + tag], check=True)
print(f'{W / 72 * 2.54:.1f} x {H / 72 * 2.54:.1f} cm')
