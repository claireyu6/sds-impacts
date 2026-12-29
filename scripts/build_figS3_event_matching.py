"""
Fig. S3: (a) share of record clusters ('events' in the CSVs) with a high-dust day 0-3 days earlier, observed vs expected; (b) share on a high-dust day
from 14 days before to 14 days after the first record. Run event_matching_camro.py first. 2026-12-28.
Outputs: visualizations/figS3_event_matching{_300dpi.png,.pdf,_web.png}, 17 cm wide
"""
import os
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
plt.rcParams.update({'font.family': 'Times New Roman', 'pdf.fonttype': 42, 'font.size': 8.5})
INK, BLUE, GREY = '#222222', '#075C9A', '#8A8A8A'
d = pd.read_csv(R + '/manuscript/analysis/event_matching_camro.csv'); d = d[(d.unit == 'events') & (d.percentile == 95) & (d.window_days == 3)]
SETS = [('all', 'All clusters'), ('news', 'News'), ('social media', 'Social media'), ('ReliefWeb reports', 'Reports'),
        ('United States only', 'United States'), ('without United States', 'Other countries'), ('mean dust >= 5 ug/m3', 'Countries with mean\ndust ≥ 5 µg/m³')]
fig, (a, b) = plt.subplots(1, 2, figsize=(6.7, 3.3), gridspec_kw={'width_ratios': [1.05, 1]})
for y, (s, lab) in enumerate(SETS):
    q = d[d.set == s].set_index('null'); o, yr, mo = 100 * q.observed['month'], 100 * q.expected['year'], 100 * q.expected['month']
    a.plot([yr, o], [y, y], color='#CFCFCF', lw=1.2, zorder=1)
    a.plot(yr, y, '|', color=GREY, ms=10, mew=1.8, label='Expected, any day of the year' if y == 0 else None)
    a.plot(mo, y, 'D', mfc='white', mec=INK, ms=5, mew=1, label='Expected, same month' if y == 0 else None)
    a.plot(o, y, 'o', color=BLUE, ms=7, label='Observed' if y == 0 else None); a.text(o + 1.7, y, f'{o:.0f}%', va='center', color=INK)
a.set_yticks(range(len(SETS)), [f'{l} ({d[d.set == s].n.iloc[0]})' for s, l in SETS]); a.invert_yaxis(); a.set_xlim(0, 54)
a.set_xlabel('Clusters with a high-dust day 0–3 days earlier (%)'); a.tick_params(axis='y', length=0)
h, l = a.get_legend_handles_labels(); a.legend(h[::-1], l[::-1], loc='upper center', bbox_to_anchor=(.3, -.17), frameon=False, ncol=1, fontsize=8, labelspacing=.25)
p = pd.read_csv(R + '/manuscript/analysis/event_profile_camro.csv'); p = p[p.set == 'all']
b.axvspan(-3.5, .5, color='#E6EEF5', zorder=0); b.axhline(5, color=GREY, lw=1, ls='--'); b.text(14, 5.4, 'All days: 5%', ha='right', va='bottom', fontsize=8, color=INK)
b.plot(p.day, 100 * p.share_event_day, '-o', color=BLUE, lw=1.6, ms=3.6); b.set_ylim(0, max(100 * p.share_event_day) * 1.18); b.set_xticks(range(-14, 15, 7))
b.text(-1.5, b.get_ylim()[1] * .985, '0–3 days\nbefore', ha='center', va='top', fontsize=8, color=INK)
b.set_xlabel('Days from first entry in cluster'); b.set_ylabel('Clusters on a high-dust day (%)')
for x, s in ((a, '(a)'), (b, '(b)')):
    x.spines[['top', 'right']].set_visible(False)
fig.subplots_adjust(left=.2, right=.985, top=.93, bottom=.3, wspace=.24)
fig.text(.008, .955, '(a)', fontweight='bold', fontsize=11); fig.text(.545, .955, '(b)', fontweight='bold', fontsize=11)
for e, kw in (('_300dpi.png', {'dpi': 300}), ('.pdf', {}), ('_web.png', {'dpi': 110})): fig.savefig(R + '/visualizations/figS3_event_matching' + e, facecolor='white', **kw)
