#!/usr/bin/env python3
"""
Classify YouTube videos using the Video_Title column.
If missing, extract from 'link' or 'url' using yt-dlp.
"""

import pandas as pd
import os
import yt_dlp
from tqdm import tqdm
from collections import defaultdict

# --- Configuration ---
from pathlib import Path as _Path
ROOT = _Path(__file__).resolve().parents[3]  # summer_26/ (paths updated 2026-10-29 after folder reorganization)
# NOTE (2026-10-29): youtube_combined_classified.csv and impact_table_final_v7.csv no longer exist;
# closest surviving files: raw/youtube_cleaning/youtube_combined_classified_conservative.csv, keyword_tables/impact_table_final_v8.csv.

INPUT_CSV = str(ROOT / "raw/youtube_cleaning/youtube_combined_classified.csv")
OUTPUT_CSV = str(ROOT / "social_media/youtube_working/youtube_classified_by_title.csv")
IMPACT_CSV = str(ROOT / "keyword_tables/impact_table_final_v7.csv")
CACHE_FILE = str(ROOT / "social_media/youtube_working/title_cache.csv")

# --- Load impact keywords ---
def load_impact_keywords(csv_path):
    if not os.path.exists(csv_path):
        print(f"Warning: {csv_path} not found.")
        return {}
    df = pd.read_csv(csv_path)
    required = ['Category', 'Subcategory', 'Keywords']
    for col in required:
        if col not in df.columns:
            raise ValueError(f"Missing column: {col} in {csv_path}")
    impact_map = defaultdict(lambda: defaultdict(list))
    for _, row in df.iterrows():
        cat = row['Category'].strip()
        sub = row['Subcategory'].strip()
        kw_string = row['Keywords']
        if pd.isna(kw_string):
            continue
        for kw in kw_string.split(','):
            kw = kw.strip().lower()
            if kw:
                impact_map[cat][sub].append(kw)
    return {cat: dict(subcats) for cat, subcats in impact_map.items()}

IMPACT_KEYWORDS = load_impact_keywords(IMPACT_CSV)
print(f"Loaded {len(IMPACT_KEYWORDS)} categories.")

# --- Load cache for URL extraction ---
cache = {}
if os.path.exists(CACHE_FILE):
    cache_df = pd.read_csv(CACHE_FILE)
    cache = dict(zip(cache_df['url'], cache_df['title']))
    print(f"Loaded {len(cache)} cached titles.")

# --- Function to extract title from URL ---
def get_title_from_url(url):
    if url in cache:
        return cache[url]
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'extract_flat': True,
        'skip_download': True,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            title = info.get('title', '')
            if title:
                cache[url] = title
                return title
            else:
                return None
    except Exception as e:
        print(f"Error extracting title from {url}: {e}")
        return None

# --- Classification function ---
def classify_text(text):
    if not text or pd.isna(text):
        return None, None, []
    text_lower = text.lower()
    matches = []
    for category, subcats in IMPACT_KEYWORDS.items():
        for subcategory, keywords in subcats.items():
            matched = [kw for kw in keywords if kw in text_lower]
            if matched:
                matches.append({
                    'category': category,
                    'subcategory': subcategory,
                    'matched_keywords': matched
                })
    if not matches:
        return None, None, []
    best = max(matches, key=lambda x: len(x['matched_keywords']))
    return best['category'], best['subcategory'], best['matched_keywords']

# --- Main ---
print(f"Loading {INPUT_CSV}...")
df = pd.read_csv(INPUT_CSV)
print(f"Loaded {len(df)} rows.")

# --- Identify title column ---
title_col = None
if 'Video_Title' in df.columns:
    title_col = 'Video_Title'
    print("Using 'Video_Title' column.")
elif 'title' in df.columns:
    title_col = 'title'
    print("Using 'title' column.")
else:
    print("No title column found. Trying to extract from link/url.")

# --- If no title column, extract from link or url ---
if title_col is None:
    url_col = None
    if 'link' in df.columns:
        url_col = 'link'
    elif 'url' in df.columns:
        url_col = 'url'
    else:
        print("No 'link' or 'url' column found. Exiting.")
        exit(1)

    print(f"Extracting titles from '{url_col}'...")
    # Create title column
    df['Video_Title'] = None
    tqdm.pandas(desc="Extracting titles")
    df['Video_Title'] = df[url_col].progress_apply(get_title_from_url)
    # Save cache
    cache_df = pd.DataFrame(list(cache.items()), columns=['url', 'title'])
    cache_df.to_csv(CACHE_FILE, index=False)
    title_col = 'Video_Title'

# --- Classify using the title column ---
print("Classifying using titles...")
results = df[title_col].apply(classify_text)
df['Category'] = results.apply(lambda x: x[0] if x[0] else None)
df['SubCategory'] = results.apply(lambda x: x[1] if x[1] else None)
df['Matched_Keywords'] = results.apply(lambda x: ', '.join(x[2]) if x[2] else '')
df['Subcategory_Score'] = results.apply(lambda x: len(x[2]) if x[2] else 0)

# --- Save ---
df.to_csv(OUTPUT_CSV, index=False)
print(f"✅ Saved {len(df)} rows to {OUTPUT_CSV}")

# --- Summary ---
classified = df.dropna(subset=['Category'])
print(f"Classified {len(classified)} rows (out of {len(df)}).")
if len(classified) > 0:
    print("\nCategory distribution:")
    print(classified['Category'].value_counts())
    print("\nSubcategory distribution (top 10):")
    print(classified['SubCategory'].value_counts().head(10))
    print("\nSubcategory_Score distribution:")
    print(classified['Subcategory_Score'].value_counts().sort_index())
else:
    print("No rows classified. Check that impact_table_with_keywords.csv exists and has keywords.")
