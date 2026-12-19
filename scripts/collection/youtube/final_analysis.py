#!/usr/bin/env python3
"""
Final analysis + SDS filter for YouTube dust‑storm classification.

- Loads classified CSV
- Filters by Subcategory_Score >= 2
- Optionally removes Marine Ecosystems videos that do NOT mention dust/Sahara
- Saves clean dataset(s)
- Prints summary stats and spot‑checks
"""

import pandas as pd
import sys

# ------------------------------------------------------------------
# CONFIGURATION
from pathlib import Path as _Path
ROOT = _Path(__file__).resolve().parents[3]  # summer_26/ (paths updated 2026-10-29 after folder reorganization)

INPUT_CSV = str(ROOT / "social_media/youtube_working/youtube_classified_by_title.csv")   # latest classified file
OUTPUT_CSV = str(ROOT / "social_media/youtube_working/final_clean_dataset.csv")
OUTPUT_SDS = str(ROOT / "social_media/youtube_working/final_sds_filtered.csv")           # SDS‑only Marine rows
SCORE_THRESHOLD = 2
TOP_N_SUBS = 5
SAMPLES_PER_SUB = 5
HIGH_SCORE_DISPLAY = 10

# SDS‑related keywords for Marine Ecosystems
SDS_TERMS = ["dust", "sahara", "sand", "aerosol", "fertilization", "iron", "transport", "desert"]
# ------------------------------------------------------------------

def main():
    # 1. Load data
    try:
        df = pd.read_csv(INPUT_CSV)
    except FileNotFoundError:
        print(f"❌ Error: '{INPUT_CSV}' not found.")
        sys.exit(1)

    print(f"📂 Loaded {len(df)} rows from '{INPUT_CSV}'.")

    # 2. Filter by score
    df_clean = df[df['Subcategory_Score'] >= SCORE_THRESHOLD].copy()
    print(f"✅ Kept {len(df_clean)} rows with score >= {SCORE_THRESHOLD}.")

    # 3. Save the basic clean dataset
    df_clean.to_csv(OUTPUT_CSV, index=False)
    print(f"💾 Saved basic clean dataset to '{OUTPUT_CSV}'.")

    # 4. OPTIONAL SDS filter for Marine Ecosystems
    #    This removes Marine rows that don't mention dust/Sahara.
    def is_sds_relevant(row):
        if row['SubCategory'] != "Marine Ecosystems":
            return True   # keep all other subcategories
        title = str(row['Video_Title']).lower()
        return any(term in title for term in SDS_TERMS)

    df_sds_filtered = df_clean[df_clean.apply(is_sds_relevant, axis=1)].copy()
    print(f"🧹 After SDS filter: {len(df_sds_filtered)} rows (removed {len(df_clean) - len(df_sds_filtered)} non‑SDS Marine videos).")
    df_sds_filtered.to_csv(OUTPUT_SDS, index=False)
    print(f"💾 Saved SDS‑filtered dataset to '{OUTPUT_SDS}'.")

    # 5. Summary statistics (using the basic dataset – you can change to df_sds_filtered if preferred)
    print("\n" + "="*60)
    print("📊 SUMMARY STATISTICS (basic clean dataset)")
    print("="*60)

    print("\n--- Category distribution ---")
    print(df_clean['Category'].value_counts())

    print("\n--- Subcategory distribution (top 10) ---")
    print(df_clean['SubCategory'].value_counts().head(10))

    print("\n--- Subcategory_Score distribution ---")
    print(df_clean['Subcategory_Score'].value_counts().sort_index())

    # 6. Spot‑check: random samples from top subcategories
    print("\n" + "="*60)
    print("🔍 SPOT‑CHECKS (basic clean dataset)")
    print("="*60)

    top_subs = df_clean['SubCategory'].value_counts().head(TOP_N_SUBS).index.tolist()
    print(f"\n📌 Random samples from the top {TOP_N_SUBS} subcategories:\n")
    for sub in top_subs:
        sub_df = df_clean[df_clean['SubCategory'] == sub]
        sample_size = min(SAMPLES_PER_SUB, len(sub_df))
        samples = sub_df['Video_Title'].sample(sample_size, random_state=42).tolist()
        print(f"--- {sub} (total: {len(sub_df)}) ---")
        for title in samples:
            print(f"  • {title}")
        print()

    # 7. Highest‑scoring videos
    print("\n🌟 Top 10 highest‑scoring videos (Score ≥ 15):")
    high_score = df_clean[df_clean['Subcategory_Score'] >= 15].sort_values(
        'Subcategory_Score', ascending=False
    )
    print(f"Found {len(high_score)} videos with score >= 15.")
    if not high_score.empty:
        for idx, row in high_score.head(HIGH_SCORE_DISPLAY).iterrows():
            print(f"\nScore: {row['Subcategory_Score']} | Category: {row['Category']} | Sub: {row['SubCategory']}")
            print(f"  Title: {row['Video_Title']}")
    else:
        print("  (none)")

    # 8. Special: check the Score=44 video
    score_44 = df_clean[df_clean['Subcategory_Score'] == 44]
    if not score_44.empty:
        print("\n🎯 The Score=44 video(s):")
        for idx, row in score_44.iterrows():
            print(f"  Title: {row['Video_Title']}")
            print(f"  Category: {row['Category']} | SubCategory: {row['SubCategory']}")
    else:
        print("\nℹ️ No video with Score=44 found.")

    # 9. Marine Ecosystems breakdown (SDS vs non‑SDS)
    marine = df_clean[df_clean['SubCategory'] == "Marine Ecosystems"]
    if not marine.empty:
        marine_sds = marine[marine['Video_Title'].str.lower().str.contains('|'.join(SDS_TERMS), na=False)]
        marine_non = marine[~marine.index.isin(marine_sds.index)]
        print(f"\n🌊 Marine Ecosystems breakdown:")
        print(f"  • Total Marine rows: {len(marine)}")
        print(f"  • SDS‑related: {len(marine_sds)}")
        print(f"  • Non‑SDS (removed by filter): {len(marine_non)}")

    print("\n✅ Done! You now have two outputs:")
    print(f"   - {OUTPUT_CSV}  (all high‑confidence rows)")
    print(f"   - {OUTPUT_SDS} (only SDS‑relevant Marine rows included)")

if __name__ == "__main__":
    main()
