"""
Copy the figures and tables chosen for the paper into manuscript/figures_final/, renamed to
their paper numbers (Dec 19 order; supplement numbered by first citation in manuscript_draft_v8.md), and write an index CSV.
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
    ('main', 'Figure 6', 'Fig6a_global_impact_map', [f'{M}/static_map_icons_by_subcategory_ndvi_v6_split_p1_print.png', f'{M}/static_map_icons_by_subcategory_ndvi_v6_split_p1.pdf'],
     'interim: v6 (Dec 20) page 1: world map (a) + key, 17 x 14.8 cm (build_fig6_all_regions.py --layout split); WMO dust layer and Robinson projection still to come'),
    ('main', 'Figure 6 (continued)', 'Fig6b-i_regional_panels', [f'{M}/static_map_icons_by_subcategory_ndvi_v6_split_p2_2col_print.png', f'{M}/static_map_icons_by_subcategory_ndvi_v6_split_p2_2col.pdf'],
     'interim: v6 (Dec 20) page 2: eight regional panels b-i (7 regional-map regions + Europe), 2 columns, 17 x 22.5 cm (--layout split2)'),
    ('main', 'Figure 1', 'Fig1_pipeline_screening_flow', [f'{V}/fig2_pipeline_prisma_v3_300dpi.png', f'{V}/fig2_pipeline_prisma_v3.pdf'], 'final: v3 drawn at 17 cm; (a) pipeline strip, (b) screening flow by source with Scopus search key'),
    ('main', 'Figure 2', 'Fig2_taxonomy_direction', [f'{V}/fig3_taxonomy_direction_v4_soft_300dpi.png', f'{V}/fig3_taxonomy_direction_v4_soft.pdf'], 'final (soft palette): (a) treemap, (b) direction-of-effect pies by category and subcategory'),
    ('main', 'Figure 3', 'Fig3_source_composition', [f'{V}/fig4_source_panels_soft_300dpi.png', f'{V}/fig4_source_panels_soft.pdf'], 'final (soft palette) (a, b); panel c in outline v4 not built'),
    ('main', 'Figure 4', 'Fig4_health_gap', [f'{V}/fig4_burden_records_combined_300dpi.png', f'{V}/fig4_burden_records_combined.pdf'], 'this study (2026-12-28): (a) burden vs records map, (b) scatter by income; 17 x 22.2 cm (build_fig4_combined.py); confirm the main estimate with Dr. Tong'),
    ('supplement', 'Table S6', 'TableS6_burden_sensitivity', [f'{SI}/TableS15_burden_sensitivity.csv'], 'new 2026-12-28'),
    ('main', 'Figure 5', 'Fig5_temporal', [f'{V}/fig6_temporal_17cm_soft_300dpi.png', f'{V}/fig6_temporal_17cm_soft.pdf'], 'final (soft palette, drawn at 17 cm by build_fig6_17cm.py) (a, b); event-matching panel needs daily WMO data'),
    ('main', 'Table 1', 'Table1_sources', [f'{TB}/Table1_sources_17cm_v2.png', f'{TB}/Table1_sources_17cm_v2.pdf', f'{TB}/Table1_sources.csv'], 'final: drawn at 17 cm, 7 pt (build_table1_sources.py --print17)'),
    ('supplement', 'Table S14', 'TableS14_regression', [f'{SI}/TableS13_regression.csv', f'{SI}/TableS13_priority_gaps.csv', f'{SI}/TableS13_cause_specific.csv'], 'new 2026-12-28: MERRA-2 exposure and dust deaths'),
    ('main', 'Table 2', 'Table2_country_by_category', [f'{V}/table_country_category_v3_17cm_300dpi.png', f'{V}/table_country_category_v3_17cm.pdf', f'{V}/table_country_category_v3.csv'], 'final: top 25 countries x 7 categories, drawn at 17 cm, 7 pt (--print17)'),
    ('supplement', 'Table S1', 'TableS1_taxonomy_direction_counts', [f'{SI}/TableS1_taxonomy_direction.csv'], 'final (direction column + counts; absorbs the old direction table)'),
    ('supplement', 'Table S2', 'TableS2_scopus_queries', ['scopus_lit_search/TableS2_scopus_queries.csv'], 'final'),
    ('supplement', 'Table S3', 'TableS3_keyword_tables', [f'{SI}/TableS3_keyword_table.csv'], 'final'),
    ('supplement', 'Table S4', 'TableS4_negative_keywords', [f'{SI}/TableS4_negative_keywords.csv', f'{SI}/TableS4_removal_counts.csv'], 'final'),
    ('supplement', 'Table S8', 'TableS8_entries_by_category_source', [f'{SI}/TableS5_entries_by_category_source.csv', f'{SI}/images/TableS8_entries_by_category_source_v8_17cm.png', f'{SI}/images/TableS8_entries_by_category_source_v8_17cm.pdf'], 'final (csv + 17 cm image)'),
    ('supplement', 'Table S9', 'TableS9_category_by_source_type', [f'{SI}/TableS6_category_by_source_type.csv', f'{SI}/images/TableS9_category_by_source_type_v8_17cm.png', f'{SI}/images/TableS9_category_by_source_type_v8_17cm.pdf'], 'final (csv + 17 cm image)'),
    ('supplement', 'Table S11', 'TableS11_country_by_subcategory', [f'{SI}/TableS8_country_by_subcategory_v3.xlsx', f'{SI}/TableS8_country_by_subcategory_v3.csv'], 'final (spreadsheet)'),
    ('supplement', 'Table S12', 'TableS12_country_by_direction', [f'{SI}/TableS_country_by_direction_v3.csv'], 'final (spreadsheet)'),
    ('supplement', 'Table S13', 'TableS13_country_by_specific_impact', ['database/table1_impacts_by_country.xlsx'], 'final (spreadsheet)'),
    ('supplement', 'Table S5', 'TableS5_validation', ['manuscript/validation/summary.csv', 'manuscript/validation/per_category.csv', 'manuscript/validation/TableS10_confusion_category.csv', 'manuscript/validation/confusion_subcategory.csv', f'{SI}/images/TableS5_validation_v8_17cm.png', f'{SI}/images/TableS5_validation_v8_17cm.pdf'], 'final, csv + 17 cm image (single coder; kappa pending a second coder)'),
    ('supplement', 'Table S10', 'TableS10_cells_by_subcategory', [f'{AN}/cells_by_subcategory.csv'], 'final'),
    ('supplement', 'Table S7', 'TableS7_entries_without_country', [f'{AN}/no_country_by_source.csv', f'{AN}/no_country_by_category.csv', f'{SI}/images/TableS7_entries_without_country_v8_17cm.png', f'{SI}/images/TableS7_entries_without_country_v8_17cm.pdf'], 'final (csv + 17 cm image)'),
    ('supplement', 'Table S15', 'TableS15_database_comparison', [f'{SI}/TableS14_database_comparison_draft.md'], 'final (checked 2026-12-29)'),
    ('supplement', 'Table S16', 'TableS16_repeated_news', [f'{AN}/repeated_news/summary.csv'], 'new 2026-12-29'),
] + [
    # Figures S1-S7 (regional maps) removed 2026-12-20 (Claire): Fig. 6b-i covers every region. Sources kept in mapping/.

    ('supplement', 'Figure S1', 'FigS1_subcategory_trends', [f'{V}/figSI_subcategory_trends_17cm_300dpi.png', f'{V}/figSI_subcategory_trends_17cm.pdf'], 'final (17 cm, text 7.5-9 pt)'),
    ('supplement', 'Figure S2', 'FigS2_country_trends', [f'{V}/figSI_country_trends_17cm_300dpi.png', f'{V}/figSI_country_trends_17cm.pdf'], 'final (17 cm, text 7.5-9 pt)'),
    ('supplement', 'Figure S5', 'FigS5_regional_differences', [f'{V}/figSI_regional_differences_17cm_300dpi.png', f'{V}/figSI_regional_differences_17cm.pdf'], 'final (17 cm, text 7.5-9 pt)'),
    ('supplement', 'Figure S6', 'FigS6_geographic_coverage_by_source', [f'{V}/figSI_geographic_coverage_by_source_17cm_300dpi.png', f'{V}/figSI_geographic_coverage_by_source_17cm.pdf'], 'final (17 cm, text 7.5-9 pt)'),
    ('supplement', 'Figure S7', 'FigS7_underrepresented_regions', [f'{V}/figSI_underrepresented_regions_17cm_300dpi.png', f'{V}/figSI_underrepresented_regions_17cm.pdf'], 'final (17 cm)'),
    ('supplement', 'Figure S8', 'FigS8_concentration_curves', [f'{V}/figS7_concentration_curves_300dpi.png', f'{V}/figS7_concentration_curves.pdf'], 'new 2026-12-28: MERRA-2 exposure'),
    ('supplement', 'Figure S3', 'FigS3_seasonal_heatmap', [f'{V}/seasonal_dust_heatmap_300dpi.png', f'{V}/seasonal_dust_heatmap.pdf'], 'new 2026-12-28'),
    ('supplement', 'Figure S4', 'FigS4_event_matching', [f'{V}/figS3_event_matching_300dpi.png', f'{V}/figS3_event_matching.pdf'], 'new 2026-12-28: daily MERRA-2 dust (build_figS3_event_matching.py)'),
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
