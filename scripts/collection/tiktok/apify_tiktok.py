#!/usr/bin/env python3
"""
TikTok scraper using Apify API (correct actor ID).
"""

import asyncio
import pandas as pd
from apify_client import ApifyClient

# --- Your Apify credentials ---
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
APIFY_API_KEY = _secret("APIFY_API_KEY")
ACTOR_ID = "scraper-engine/tiktok-scraper"  # Correct actor ID

# --- Search terms ---
SEARCH_TERMS = ["dust storm", "sand storm", "blowing dust", "haboob"]
MAX_VIDEOS_PER_TERM = 50
from pathlib import Path as _Path
ROOT = _Path(__file__).resolve().parents[3]  # summer_26/ (paths updated 2026-10-29 after folder reorganization)

OUTPUT_CSV = str(ROOT / "raw/tiktok_searches/tiktok_sds_impacts.csv")

# ----------------------------------------------------------------------
def run_apify_actor(search_term):
    """
    Run the Apify TikTok scraper actor.
    """
    # Initialize the ApifyClient with your API token
    client = ApifyClient(APIFY_API_KEY)

    # Prepare the actor input
    run_input = {
        "searchTerms": [search_term],
        "maxResults": MAX_VIDEOS_PER_TERM,
        "shouldDownloadCovers": False,
        "shouldDownloadSlideshowImages": False,
    }

    # Run the actor and wait for it to finish
    print(f"  Running actor for '{search_term}'...")
    run = client.actor(ACTOR_ID).call(run_input=run_input)

    # Fetch the results from the actor's dataset
    dataset_items = list(client.dataset(run["defaultDatasetId"]).iterate_items())
    return dataset_items

# ----------------------------------------------------------------------
def main():
    all_results = []
    for term in SEARCH_TERMS:
        print(f"Searching: {term} ...")
        items = run_apify_actor(term)
        print(f"  Found {len(items)} videos")
        for item in items:
            all_results.append({
                'video_id': item.get('id'),
                'url': item.get('url'),
                'description': item.get('description', ''),
                'author': item.get('author', {}).get('name', ''),
                'query': term,
                'date': item.get('createTime', ''),
                'views': item.get('playCount', 0),
                'likes': item.get('diggCount', 0),
                'comments': item.get('commentCount', 0),
            })

    df = pd.DataFrame(all_results)
    df.to_csv(OUTPUT_CSV, index=False)
    print(f"✅ Saved {len(df)} videos to {OUTPUT_CSV}")

if __name__ == "__main__":
    main()
