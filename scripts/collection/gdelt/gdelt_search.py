#!/usr/bin/env python3
"""
GDELT Doc API search – split by month to maximise articles.
"""

import pandas as pd
from gdeltdoc import GdeltDoc, Filters
from datetime import datetime, timedelta
import time

START_DATE = "2015-01-01"
END_DATE = "2026-12-31"
SDS_TERMS = ["dust storm", "sand storm", "sandstorm", "haboob"]
MAX_PER_QUERY = 250
from pathlib import Path as _Path
ROOT = _Path(__file__).resolve().parents[3]  # summer_26/ (paths updated 2026-10-29 after folder reorganization)

OUTPUT_CSV = str(ROOT / "news_searches/gdelt_working/gdelt_monthly.csv")

def get_month_ranges(start_date, end_date):
    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")
    ranges = []
    current = start
    while current <= end:
        # Last day of the month
        if current.month == 12:
            next_month = current.replace(year=current.year+1, month=1, day=1)
        else:
            next_month = current.replace(month=current.month+1, day=1)
        month_end = next_month - timedelta(days=1)
        if month_end > end:
            month_end = end
        ranges.append((current.strftime("%Y-%m-%d"), month_end.strftime("%Y-%m-%d")))
        current = next_month
    return ranges

def search_month(sds, start, end, max_results=250):
    try:
        filters = Filters(
            keyword=sds,
            start_date=start,
            end_date=end,
            num_records=max_results
        )
        gd = GdeltDoc()
        return gd.article_search(filters)
    except:
        return pd.DataFrame()

def main():
    month_ranges = get_month_ranges(START_DATE, END_DATE)
    print(f"Total month chunks: {len(month_ranges)}")

    all_dfs = []
    for start, end in month_ranges:
        for sds in SDS_TERMS:
            print(f"  {start} to {end} with '{sds}'...", end='')
            df = search_month(sds, start, end, MAX_PER_QUERY)
            if not df.empty:
                df['sds_term'] = sds
                all_dfs.append(df)
                print(f" {len(df)} articles")
            else:
                print(" 0 articles")
            time.sleep(0.5)
        time.sleep(1)

    if all_dfs:
        final = pd.concat(all_dfs, ignore_index=True)
        if 'url' in final.columns:
            final = final.drop_duplicates(subset=['url'], keep='first')
        final.to_csv(OUTPUT_CSV, index=False)
        print(f"\n✅ Saved {len(final)} articles to {OUTPUT_CSV}")
    else:
        print("❌ No articles found.")

if __name__ == "__main__":
    main()
