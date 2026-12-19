"""
Copy the figures and tables chosen for the paper into manuscript/figures_final/, renamed to
their paper numbers (outline v3 / manuscript_draft_v3.md), and write an index CSV.
Re-run after rebuilding any figure; source files are copied, never moved.

  manuscript/figures_final/main/         Figs. 1-6, Tables 1-2
  manuscript/figures_final/supplement/   Tables S1-S13, Figs. S1-S12
  manuscript/figures_final/index.csv     paper item -> source file -> status
"""
import csv, os, re, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
OUT = os.path.join(ROOT, 'manuscript', 'figures_final')
V, M, SI, AN = 'visualizations', 'mapping', 'manuscript/SI', 'manuscript/analysis'
REG = 'static_map_icons_by_subcategory_{}_print.png'

# (section, paper item, output name, [source files], status)
REG3 = 'static_map_icons_by_subcategory_{}_v5_print.png'  # v5 (Dec 19): NDVI, key ~7 pt, counts ~6 pt; v3/v4 kept
TB = 'manuscript/tables'

# Dec 2026 set (FIGURE_TASKS_2026-12.md): white-fill icons, NDVI Fig. 1, Fig. 3 with direction bars,
# Table 1 and the country table in the main text, full tables as spreadsheets, old Table S7 folded into S1.
ITEMS = [
    ('main', 'Figure 1', 'Fig1_global_impact_map', [f'{M}/static_map_icons_by_subcategory_ndvi_v5_print.png', f'{M}/static_map_icons_by_subcategory_ndvi_v5.pdf'],
     'interim: v5 (Dec 19) white-fill icons on NDVI, zoomed panels b-d (US, Middle East, East Asia), key ~7 pt and counts ~5.5 pt at 17 cm, no S1-S7 outlines; WMO dust layer and Robinson projection still to come'),
    ('main', 'Figure 2', 'Fig2_pipeline_screening_flow', [f'{V}/fig2_pipeline_prisma_v3_300dpi.png', f'{V}/fig2_pipeline_prisma_v3.pdf'], 'final: v3 drawn at 17 cm; (a) pipeline strip, (b) screening flow by source with Scopus search key'),
    ('main', 'Figure 3', 'Fig3_taxonomy_direction', [f'{V}/fig3_taxonomy_direction_v4_soft_300dpi.png', f'{V}/fig3_taxonomy_direction_v4_soft.pdf'], 'final (soft palette): (a) treemap, (b) direction-of-effect pies by category and subcategory'),
    ('main', 'Figure 4', 'Fig4_source_composition', [f'{V}/fig4_source_panels_soft_300dpi.png', f'{V}/fig4_source_panels_soft.pdf'], 'final (soft palette) (a, b); panel c in outline v4 not built'),
    ('main', 'Figure 5', 'Fig5b_health_gap_INTERIM', [f'{V}/fig5b_health_gap_interim_17cm_300dpi.png', f'{V}/fig5b_health_gap_interim_17cm.pdf'], 'interim: panel b only, Yang et al. deaths as denominator; panels a and c need the WMO dust data'),
    ('main', 'Figure 6', 'Fig6_temporal', [f'{V}/fig6_temporal_17cm_soft_300dpi.png', f'{V}/fig6_temporal_17cm_soft.pdf'], 'final (soft palette, drawn at 17 cm by build_fig6_17cm.py) (a, b); event-matching panel needs daily WMO data'),
    ('main', 'Table 1', 'Table1_sources', [f'{TB}/Table1_sources_17cm.png', f'{TB}/Table1_sources_17cm.pdf', f'{TB}/Table1_sources.csv'], 'final: drawn at 17 cm, 7 pt (build_table1_sources.py --print17)'),
    ('main', 'Table 2', 'Table2_regression', [], 'not built: needs the WMO dust data and country covariates'),
    ('main', 'Table 3', 'Table3_country_by_category', [f'{V}/table_country_category_v3_17cm_300dpi.png', f'{V}/table_country_category_v3_17cm.pdf', f'{V}/table_country_category_v3.csv'], 'final: top 25 countries x 7 categories, drawn at 17 cm, 7 pt (--print17)'),
    ('supplement', 'Table S1', 'TableS1_taxonomy_direction_counts', [f'{SI}/TableS1_taxonomy_direction.csv'], 'final (direction column + counts; absorbs the old direction table)'),
    ('supplement', 'Table S2', 'TableS2_scopus_queries', ['scopus_lit_search/TableS2_scopus_queries.csv'], 'final'),
    ('supplement', 'Table S3', 'TableS3_keyword_tables', [f'{SI}/TableS3_keyword_table.csv'], 'final'),
    ('supplement', 'Table S4', 'TableS4_negative_keywords', [f'{SI}/TableS4_negative_keywords.csv', f'{SI}/TableS4_removal_counts.csv'], 'final'),
    ('supplement', 'Table S5', 'TableS5_entries_by_category_source', [f'{SI}/TableS5_entries_by_category_source.csv', f'{SI}/images/TableS5_entries_by_category_source_17cm.png', f'{SI}/images/TableS5_entries_by_category_source_17cm.pdf'], 'final (csv + 17 cm image)'),
    ('supplement', 'Table S6', 'TableS6_category_by_source_type', [f'{SI}/TableS6_category_by_source_type.csv', f'{SI}/images/TableS6_category_by_source_type_17cm.png', f'{SI}/images/TableS6_category_by_source_type_17cm.pdf'], 'final (csv + 17 cm image)'),
    ('supplement', 'Table S7', 'TableS7_country_by_subcategory', [f'{SI}/TableS8_country_by_subcategory_v3.xlsx', f'{SI}/TableS8_country_by_subcategory_v3.csv'], 'final (spreadsheet)'),
    ('supplement', 'Table S8', 'TableS8_country_by_direction', [f'{SI}/TableS_country_by_direction_v3.csv'], 'final (spreadsheet)'),
    ('supplement', 'Table S9', 'TableS9_country_by_specific_impact', ['database/table1_impacts_by_country.xlsx'], 'final (spreadsheet)'),
    ('supplement', 'Table S10', 'TableS10_validation', ['manuscript/validation/summary.csv', 'manuscript/validation/per_category.csv', 'manuscript/validation/TableS10_confusion_category.csv', 'manuscript/validation/confusion_subcategory.csv', f'{SI}/images/TableS10_validation_17cm.png', f'{SI}/images/TableS10_validation_17cm.pdf'], 'final, csv + 17 cm image (single coder; kappa pending a second coder)'),
    ('supplement', 'Table S11', 'TableS11_cells_by_subcategory', [f'{AN}/cells_by_subcategory.csv'], 'final'),
    ('supplement', 'Table S12', 'TableS12_entries_without_country', [f'{AN}/no_country_by_source.csv', f'{AN}/no_country_by_category.csv', f'{SI}/images/TableS12_entries_without_country_17cm.png', f'{SI}/images/TableS12_entries_without_country_17cm.pdf'], 'final (csv + 17 cm image)'),
    ('supplement', 'Table S13', 'TableS13_database_comparison', [f'{SI}/TableS14_database_comparison_draft.md'], 'draft: points marked CHECK need confirming'),
] + [
    ('supplement', f'Figure S{i}', f'FigS{i}_regional_map_{stem}', [f'{M}/' + REG3.format(stem)], 'final (white-fill icons on the NDVI background, v5: key ~7 pt, counts ~6 pt at 17 cm)')
    for i, stem in enumerate(['north_america', 'south_america', 'africa', 'middle_east', 'central_asia', 'east_asia', 'oceania'], 1)
] + [
    ('supplement', 'Figure S8', 'FigS8_subcategory_trends', [f'{V}/fig3_subcategory_trends_soft_300dpi.png'], 'final (soft palette)'),
    ('supplement', 'Figure S9', 'FigS9_country_trends', [f'{V}/fig2_country_trends_300dpi.png'], 'final'),
    ('supplement', 'Figure S10', 'FigS10_regional_differences', [f'{V}/fig8_regional_differences_soft_300dpi.png'], 'final (soft palette)'),
    ('supplement', 'Figure S11', 'FigS11_geographic_coverage_by_source', [f'{V}/fig6_geographic_coverage_by_source_soft_300dpi.png'], 'final (soft palette)'),
    ('supplement', 'Figure S12', 'FigS12_underrepresented_regions', [f'{V}/fig9_underrepresented_regions_300dpi.png'], 'final'),
]

if os.path.isdir(OUT):
    shutil.rmtree(OUT)  # only ever holds copies made by this script
index = []
for section, item, name, sources, status in ITEMS:
    os.makedirs(os.path.join(OUT, section), exist_ok=True)
    copied = []
    for src in sources:
        path = os.path.join(ROOT, src)
        if not os.path.exists(path):
            raise SystemExit(f'missing source for {item}: {src}')
        ext = os.path.splitext(src)[1]
        part = re.sub(r'^Table\w*?S\d+_', '', os.path.splitext(os.path.basename(src))[0])  # TableS4_removal_counts -> removal_counts
        stem = name if len([s for s in sources if s.endswith(ext)]) == 1 else f'{name.split("_")[0]}_{part}'
        dest = os.path.join(OUT, section, stem + ext)
        shutil.copy2(path, dest)
        copied.append(os.path.relpath(dest, OUT))
    index.append({'section': section, 'item': item, 'files': '; '.join(copied),
                  'source': '; '.join(sources), 'status': status})
with open(os.path.join(OUT, 'index.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(index[0]))
    w.writeheader()
    w.writerows(index)
done = sum(1 for i in index if i['status'].startswith('final'))
print(f'{len(index)} items: {done} final, {len(index) - done} interim or not built -> manuscript/figures_final/')
