#!/usr/bin/env python3
"""
Filter a CSV or Excel file to keep only rows with year >= 2015.
Usage:
  python filter_by_year.py --input data.csv --year-column Year --output filtered.csv
  python filter_by_year.py --input data.xlsx --year-column "Year" --output filtered.xlsx
"""

import pandas as pd
import argparse
import os
import re
from datetime import datetime

def detect_year(val):
    """
    Attempt to extract a 4‑digit year from various formats.
    Returns the year as int if found, else None.
    """
    if pd.isna(val):
        return None
    # If it's already a number (int or float), try to convert to int
    if isinstance(val, (int, float)):
        try:
            y = int(val)
            if 1900 <= y <= 2100:
                return y
        except:
            pass
    # If it's a string, try to parse as date, or extract 4-digit year
    if isinstance(val, str):
        val = val.strip()
        # Try common date formats
        for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d-%m-%Y", "%d/%m/%Y", "%Y", "%y"):
            try:
                dt = datetime.strptime(val, fmt)
                return dt.year
            except ValueError:
                continue
        # Try to find a 4-digit number between 1900 and 2100
        match = re.search(r'\b(19|20)\d{2}\b', val)
        if match:
            y = int(match.group(0))
            if 1900 <= y <= 2100:
                return y
    # If it's a datetime object
    if isinstance(val, pd.Timestamp):
        return val.year
    return None

def main():
    parser = argparse.ArgumentParser(description="Filter rows by year >= 2015")
    parser.add_argument('--input', required=True, help='Input file path (CSV or Excel)')
    parser.add_argument('--year-column', required=True, help='Name of the column containing year')
    parser.add_argument('--output', help='Output file path (default: input name + "_filtered")')
    parser.add_argument('--sheet', default=0, help='Sheet name or index for Excel (default: first sheet)')
    args = parser.parse_args()

    input_path = args.input
    year_col = args.year_column
    sheet = args.sheet

    # Determine output path
    if args.output:
        output_path = args.output
    else:
        base, ext = os.path.splitext(input_path)
        output_path = f"{base}_filtered{ext}"

    # Read file
    ext = os.path.splitext(input_path)[1].lower()
    if ext in ('.csv', '.tsv'):
        delimiter = ',' if ext == '.csv' else '\t'
        df = pd.read_csv(input_path, delimiter=delimiter, encoding='utf-8', engine='python')
    elif ext in ('.xlsx', '.xls'):
        df = pd.read_excel(input_path, sheet_name=sheet, engine='openpyxl' if ext == '.xlsx' else 'xlrd')
    else:
        print(f"Unsupported file extension: {ext}")
        return

    # Check if year column exists
    if year_col not in df.columns:
        print(f"Error: column '{year_col}' not found. Available columns: {list(df.columns)}")
        return

    # Extract years
    df['_year'] = df[year_col].apply(detect_year)
    initial = len(df)
    df_filtered = df[df['_year'] >= 2015].copy()
    df_filtered.drop(columns=['_year'], inplace=True)
    filtered = len(df_filtered)

    print(f"Original rows: {initial}")
    print(f"Rows kept (≥2015): {filtered}")
    print(f"Rows removed: {initial - filtered}")

    # Save
    if ext in ('.csv', '.tsv'):
        df_filtered.to_csv(output_path, index=False)
    else:
        df_filtered.to_excel(output_path, index=False, engine='openpyxl')

    print(f"Filtered file saved to: {output_path}")

if __name__ == "__main__":
    main()
