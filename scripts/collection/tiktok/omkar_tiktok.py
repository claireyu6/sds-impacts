#!/usr/bin/env python3
"""
TikTok scraper using omkar.cloud API – loop over 50 ISO2 country codes.
Total requests: 50 countries × 2 search terms = 100 (free tier limit).
"""

import requests
import pandas as pd
import time

import os as _os
from pathlib import Path as _P
def _secret(name):
    """Read a key from the environment, else from summer_26/.env (never committed)."""
    if _os.environ.get(name):
        return _os.environ[name]
    env = _P(__file__).resolve().parents[3] / '.env'
    if env.exists():
        for line in env.read_text().splitlines():
            k, _, v = line.partition('=')
            if k.strip() == name:
                return v.strip()
    raise SystemExit(f'Set {name} in the environment or in .env at the project root.')
API_KEY = _secret("OMKAR_API_KEY")
SEARCH_TERMS = ["dust storm", "sand storm"]
MAX_RESULTS_PER_QUERY = 50
from pathlib import Path as _Path
ROOT = _Path(__file__).resolve().parents[3]  # summer_26/ (paths updated 2026-10-29 after folder reorganization)

OUTPUT_CSV = str(ROOT / "raw/tiktok_searches/tiktok_sds_impacts.csv")

# --- 50 countries most relevant for SDS impacts ---
COUNTRIES = [
    # Middle East & Central Asia
    "SA", "IR", "IQ", "KW", "AE", "QA", "OM", "YE", "JO", "LB", "SY", "AF", "PK", "IN",
    # North Africa
    "EG", "DZ", "MA", "TN", "LY", "SD", "MR", "NE", "ML", "TD",
    # Sub-Saharan Africa
    "NG", "KE", "TZ", "UG", "ZA", "BW", "NA", "ZM", "ZW",
    # East Asia
    "CN", "MN", "JP", "KR", "TW",
    # Southeast Asia
    "TH", "VN", "ID", "PH", "MY",
    # North America
    "US", "CA", "MX",
    # South America
    "BR", "AR", "CL", "PE",
    # Oceania
    "AU", "NZ",
    # Europe
    "GB", "FR", "DE", "ES", "IT", "GR", "PT", "RU",
]
# Count: 50 exactly

BASE_URL = "https://tiktok-scraper.omkar.cloud/tiktok/videos/search"

def search_tiktok_videos(query, max_results=30, market="us"):
    params = {
        "search_query": query,
        "max_results": max_results,
        "market": market,
    }
    headers = {"API-Key": API_KEY}
    try:
        response = requests.get(BASE_URL, params=params, headers=headers, timeout=30)
        if response.status_code == 200:
            data = response.json()
            return data.get("videos", [])
        else:
            print(f"  Status: {response.status_code}")
            return []
    except Exception as e:
        print(f"  Error: {e}")
        return []

def main():
    all_results = []
    total_requests = len(COUNTRIES) * len(SEARCH_TERMS)
    print(f"Total requests: {total_requests} (free tier limit is 100)")

    for iso in COUNTRIES:
        print(f"\n--- Market: {iso} ---")
        for term in SEARCH_TERMS:
            print(f"  Searching: {term} ...")
            videos = search_tiktok_videos(term, MAX_RESULTS_PER_QUERY, iso)
            print(f"    Found {len(videos)} videos")
            for video in videos:
                author = video.get("author", {})
                stats = video.get("stats", {})
                all_results.append({
                    "video_id": video.get("video_id"),
                    "url": f"https://www.tiktok.com/@{author.get('handle', '')}/video/{video.get('video_id', '')}",
                    "caption": video.get("caption", ""),
                    "author_handle": author.get("handle", ""),
                    "query": term,
                    "market": iso,
                    "region": video.get("region", ""),
                    "views": stats.get("views", 0),
                    "likes": stats.get("likes", 0),
                    "comments": stats.get("comments", 0),
                })
            time.sleep(0.5)
        time.sleep(1)

    df = pd.DataFrame(all_results)
    df.to_csv(OUTPUT_CSV, index=False)
    print(f"\n✅ Saved {len(df)} videos to {OUTPUT_CSV}")

if __name__ == "__main__":
    main()
