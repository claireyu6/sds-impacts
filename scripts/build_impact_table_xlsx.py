"""
Renders Table 1 (societal and environmental impacts of sand and dust storms
by country) as a formatted Excel workbook, from the data computed by
build_impact_table.py (summer_26/scripts/_cache/impact_table_data.json).

Output: summer_26/database/table1_impacts_by_country.xlsx
"""
import json, os, collections
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(HERE, '_cache')
OUT_XLSX = os.path.join(HERE, '..', 'database', 'table1_impacts_by_country.xlsx')

with open(os.path.join(CACHE_DIR, 'impact_table_data.json'), encoding='utf-8') as f:
    data = json.load(f)

countries = data['countries']
country_totals = data['country_totals']
impact_order = data['impact_order']  # list of [category, subcategory, label]
matrix = data['matrix']              # country -> label -> {'confirmed':bool,'suspected':bool}

CATEGORY_HEX = {
    "Human Health": "D62828", "Animal Health": "F77F00", "Ecosystem Health": "27A04F",
    "Transportation and Safety": "1B556D", "Agriculture and Food Systems": "f39a16",
    "Infrastructure and Energy": "6A4C93", "Socioeconomic Impacts": "B5179E",
}

FONT_NAME = 'Arial'
wb = Workbook()
ws = wb.active
ws.title = 'Table 1'

N_IMPACT_COLS = len(impact_order)
COUNTRY_COL = 1
TOTAL_COL = 2
FIRST_IMPACT_COL = 3
LAST_IMPACT_COL = FIRST_IMPACT_COL + N_IMPACT_COLS - 1

TITLE_ROW = 1
SUBTITLE_ROW = 2
CATEGORY_ROW = 4
SUBCAT_ROW = 5
IMPACT_ROW = 6
FIRST_DATA_ROW = 7

# ---- title ----
ws.cell(TITLE_ROW, 1, 'Table 1. Societal and Environmental Impacts of Sand and Dust Storms, by Country')
ws.cell(TITLE_ROW, 1).font = Font(name=FONT_NAME, size=13, bold=True)
ws.cell(SUBTITLE_ROW, 1, '* = Confirmed (literature + non-literature)      # = Literature-only      $ = Suspected (non-literature only)      (blank) = Not reported.  See "Methodology" sheet for definitions and full column list.')
ws.cell(SUBTITLE_ROW, 1).font = Font(name=FONT_NAME, size=10, italic=True, color='555555')

# ---- headers: Country / n / Category / Subcategory / Specific impact ----
thin = Side(style='thin', color='CCCCCC')
border = Border(left=thin, right=thin, top=thin, bottom=thin)

ws.cell(IMPACT_ROW, COUNTRY_COL, 'Country')
ws.cell(IMPACT_ROW, TOTAL_COL, 'n')
for r in (CATEGORY_ROW, SUBCAT_ROW, IMPACT_ROW):
    ws.cell(r, COUNTRY_COL).font = Font(name=FONT_NAME, bold=True, size=10)
    ws.cell(r, TOTAL_COL).font = Font(name=FONT_NAME, bold=True, size=10)
ws.merge_cells(start_row=CATEGORY_ROW, start_column=COUNTRY_COL, end_row=IMPACT_ROW, end_column=COUNTRY_COL)
ws.merge_cells(start_row=CATEGORY_ROW, start_column=TOTAL_COL, end_row=IMPACT_ROW, end_column=TOTAL_COL)
ws.cell(CATEGORY_ROW, COUNTRY_COL).alignment = Alignment(vertical='center')
ws.cell(CATEGORY_ROW, TOTAL_COL).alignment = Alignment(vertical='center')

# group impact_order by category then subcategory to know merge spans
col = FIRST_IMPACT_COL
cat_spans = []   # (cat, start_col, end_col)
sub_spans = []   # (sub, start_col, end_col)
cur_cat, cat_start = None, None
cur_sub, sub_start = None, None
for cat, sub, label in impact_order:
    if cat != cur_cat:
        if cur_cat is not None:
            cat_spans.append((cur_cat, cat_start, col - 1))
        cur_cat, cat_start = cat, col
    if sub != cur_sub:
        if cur_sub is not None:
            sub_spans.append((cur_sub, sub_start, col - 1))
        cur_sub, sub_start = sub, col
    ws.cell(IMPACT_ROW, col, label)
    ws.cell(IMPACT_ROW, col).font = Font(name=FONT_NAME, size=8)
    ws.cell(IMPACT_ROW, col).alignment = Alignment(text_rotation=90, vertical='bottom', horizontal='center')
    col += 1
cat_spans.append((cur_cat, cat_start, col - 1))
sub_spans.append((cur_sub, sub_start, col - 1))

for cat, c0, c1 in cat_spans:
    if c1 > c0:
        ws.merge_cells(start_row=CATEGORY_ROW, start_column=c0, end_row=CATEGORY_ROW, end_column=c1)
    cell = ws.cell(CATEGORY_ROW, c0, cat)
    cell.font = Font(name=FONT_NAME, bold=True, size=9, color='FFFFFF')
    cell.alignment = Alignment(horizontal='center', vertical='center', text_rotation=0)
    fill_hex = CATEGORY_HEX.get(cat, '888888')
    cell.fill = PatternFill('solid', fgColor=fill_hex)
    for c in range(c0, c1 + 1):
        ws.cell(CATEGORY_ROW, c).fill = PatternFill('solid', fgColor=fill_hex)

for sub, c0, c1 in sub_spans:
    if c1 > c0:
        ws.merge_cells(start_row=SUBCAT_ROW, start_column=c0, end_row=SUBCAT_ROW, end_column=c1)
    cell = ws.cell(SUBCAT_ROW, c0, sub)
    cell.font = Font(name=FONT_NAME, bold=True, size=8.5)
    cell.alignment = Alignment(horizontal='center', vertical='center', text_rotation=0, wrap_text=True)

ws.row_dimensions[CATEGORY_ROW].height = 26
ws.row_dimensions[SUBCAT_ROW].height = 34
ws.row_dimensions[IMPACT_ROW].height = 140

# ---- data rows ----
confirmed_fill = PatternFill('solid', fgColor='C6EFCE')
lit_only_fill = PatternFill('solid', fgColor='D9E1F2')
suspected_fill = PatternFill('solid', fgColor='FFEB9C')
confirmed_font = Font(name=FONT_NAME, size=10, bold=True, color='2E7D32')
lit_only_font = Font(name=FONT_NAME, size=10, color='2E4E8A')
suspected_font = Font(name=FONT_NAME, size=10, color='8A6D00')

row = FIRST_DATA_ROW
for country in countries:
    ws.cell(row, COUNTRY_COL, country).font = Font(name=FONT_NAME, size=10)
    ws.cell(row, TOTAL_COL, country_totals[country]).font = Font(name=FONT_NAME, size=10)
    ws.cell(row, TOTAL_COL).alignment = Alignment(horizontal='center')
    cmatrix = matrix.get(country, {})
    col = FIRST_IMPACT_COL
    for cat, sub, label in impact_order:
        cell_data = cmatrix.get(label)
        c = ws.cell(row, col)
        c.alignment = Alignment(horizontal='center')
        c.border = border
        if cell_data:
            lit = cell_data.get('literature')
            non_lit = cell_data.get('non_literature')
            if lit and non_lit:
                c.value = '*'
                c.font = confirmed_font
                c.fill = confirmed_fill
            elif lit:
                c.value = '#'
                c.font = lit_only_font
                c.fill = lit_only_fill
            elif non_lit:
                c.value = '$'
                c.font = suspected_font
                c.fill = suspected_fill
        col += 1
    row += 1

LAST_DATA_ROW = row - 1

# ---- column widths ----
ws.column_dimensions[get_column_letter(COUNTRY_COL)].width = 22
ws.column_dimensions[get_column_letter(TOTAL_COL)].width = 6
for c in range(FIRST_IMPACT_COL, LAST_IMPACT_COL + 1):
    ws.column_dimensions[get_column_letter(c)].width = 3.2

ws.freeze_panes = ws.cell(FIRST_DATA_ROW, FIRST_IMPACT_COL)

# ---- Methodology sheet ----
ws2 = wb.create_sheet('Methodology')
lines = [
    ('Table 1 — Methodology', 13, True),
    ('', 10, False),
    ('Source', 11, True),
    ('summer_26/database/sds_impacts_meta_deduped_v2.csv — the merged SDS impacts database '
     '(peer-reviewed literature via Scopus, situation reports via ReliefWeb, news via GDELT, '
     'and social media via YouTube/TikTok).', 10, False),
    ('', 10, False),
    ('Rows', 11, True),
    ('Each row is a country with at least one documented record. Non-country geographic '
     'labels present in the source data (Africa, Aral Sea, Caribbean, Gulf Coast, Middle East, '
     'North Africa, North Atlantic) are excluded from the per-country table.', 10, False),
    ('', 10, False),
    ('Columns', 11, True),
    ('Specific impacts are grouped under their broader category and subcategory (colored header '
     'band = category; merged header below = subcategory). Each record\'s title was matched '
     'against a keyword taxonomy built from the actual title text in the database (not a generic '
     'template) to assign one or more specific impacts within its own subcategory. Records whose '
     'title did not clearly match a named specific impact were assigned to an "Other/unspecified '
     '(<subcategory>)" column — this affects about 18% of records, concentrated in wire-service '
     'headline stubs, short social-media captions, and generic air-quality/health-risk studies '
     'that do not name a specific outcome in the title.', 10, False),
    ('', 10, False),
    ('Confidence symbols', 11, True),
    ('Confidence is based on which source types report a given country x impact combination, not '
     'on how the record is worded. Records are split into two groups: Literature (Scopus) and '
     'non-literature (ReliefWeb situation reports, GDELT news, YouTube/TikTok social media).', 10, False),
    ('* = Confirmed. Both literature and at least one non-literature source independently report '
     'the same country x impact combination.', 10, False),
    ('# = Literature-only. Peer-reviewed literature reports it, but no situation report, news '
     'story, or social-media post independently corroborates it for that country.', 10, False),
    ('$ = Suspected. Only non-literature sources (situation reports, news, or social media) report '
     'it; it does not appear in the peer-reviewed literature for that country.', 10, False),
    ('(blank) = Not reported for that country in this database.', 10, False),
    ('', 10, False),
    ('Known limitations', 11, True),
    ('This is a title-only text classification (no abstracts or full text were available for '
     'the great majority of records); nuanced or implicit impacts not named in the title will be '
     'under-counted. The confirmed/suspected distinction is a linguistic heuristic, not a formal '
     'evidence-grading (e.g., GRADE) assessment. "Other/unspecified" columns absorb records that '
     'are on-topic for their subcategory but do not name a specific outcome.', 10, False),
]
r = 1
for text, size, bold in lines:
    cell = ws2.cell(r, 1, text)
    cell.font = Font(name=FONT_NAME, size=size, bold=bold)
    cell.alignment = Alignment(wrap_text=True, vertical='top')
    r += 1
ws2.column_dimensions['A'].width = 120
for rr in range(1, r):
    ws2.row_dimensions[rr].height = 15 if len(str(ws2.cell(rr,1).value or '')) < 90 else 45

wb.save(OUT_XLSX)
print(f'Wrote {OUT_XLSX}')
print(f'Rows: {LAST_DATA_ROW - FIRST_DATA_ROW + 1} countries, {N_IMPACT_COLS} impact columns')
