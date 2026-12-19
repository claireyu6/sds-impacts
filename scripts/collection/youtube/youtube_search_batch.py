#!/usr/bin/env python3
"""
YouTube search for sand and dust storm impacts – batch version.
Uses your browser cookies to avoid age‑restriction errors.
Skips videos that trigger format errors.
"""

import os
import sys
import csv
import re
import time
import random
import requests
import argparse
from tqdm import tqdm
import yt_dlp
from youtube_transcript_api import YouTubeTranscriptApi, TranscriptsDisabled, NoTranscriptFound
import spacy
import pandas as pd

# --- Configuration ---
API_KEY = os.environ.get('YOUTUBE_API_KEY')
MAX_RESULTS_PER_QUERY = 10
DELAY_MIN = 8
DELAY_MAX = 15
MAX_RETRIES = 3
RETRY_DELAY = 5

SDS_TERMS = ["dust storm", "sand storm"]

REGIONS = {
    "North America": ["United States", "Mexico"],
    "East Asia": ["China", "Mongolia"],
    "South Asia": ["India", "Pakistan"],
    "South America": ["Brazil", "Argentina"],
    "Australia": ["Australia", "New Zealand"],
    "Middle East": ["Middle East", "Iran"],
    "North Africa": ["North Africa", "Egypt"],
    "Europe": ["Europe", "Spain"],
}

# --- Load impact table ---
from pathlib import Path as _Path
ROOT = _Path(__file__).resolve().parents[3]  # summer_26/ (paths updated 2026-10-29 after folder reorganization)

IMPACT_CSV = str(ROOT / "keyword_tables/impact_table.csv")
df_impacts = pd.read_csv(IMPACT_CSV)
IMPACT_TABLE = []
for _, row in df_impacts.iterrows():
    impact = row['Specific_Impact']
    words = re.findall(r'[a-zA-Z]{3,}', impact.lower())
    keywords = words if words else [impact.lower()]
    IMPACT_TABLE.append((row['Category'], row['Subcategory'], impact, keywords))

# --- Load spaCy ---
try:
    nlp = spacy.load("en_core_web_sm")
except OSError:
    spacy.cli.download("en_core_web_sm")
    nlp = spacy.load("en_core_web_sm")

# --- Helper functions ---
def clean_text(text):
    if not text:
        return ""
    return re.sub(r'\s+', ' ', text).strip()

def extract_locations(text):
    if not text:
        return []
    doc = nlp(text)
    return [ent.text for ent in doc.ents if ent.label_ == "GPE"]

def extract_impacts(text, keywords):
    text_lower = text.lower()
    found_impacts = []
    matched_subcat = None
    matched_cat = None
    for cat, subcat, impact, kw_list in IMPACT_TABLE:
        for kw in kw_list:
            if kw in text_lower:
                found_impacts.append(impact)
                matched_subcat = subcat
                matched_cat = cat
                break
        if matched_subcat:
            break
    return matched_cat, matched_subcat, found_impacts

def get_transcript(video_id):
    try:
        tl = YouTubeTranscriptApi.list_transcripts(video_id)
        try:
            transcript = tl.find_transcript(['en'])
        except:
            transcript = tl.find_transcript(['en-US', 'en-GB'])
        return " ".join([item['text'] for item in transcript.fetch()])
    except:
        return ""

def search_with_retry(func, *args, **kwargs):
    for attempt in range(MAX_RETRIES):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            if attempt == MAX_RETRIES - 1:
                raise
            wait = RETRY_DELAY * (2 ** attempt) + random.uniform(0, 2)
            print(f"Retry {attempt+1}/{MAX_RETRIES}: {e}. Waiting {wait:.1f}s")
            time.sleep(wait)
    return None

def search_youtube_api(query, max_results=MAX_RESULTS_PER_QUERY):
    if not API_KEY:
        return None
    params = {
        'part': 'snippet',
        'q': query,
        'type': 'video',
        'maxResults': max_results,
        'key': API_KEY
    }
    try:
        resp = requests.get("https://www.googleapis.com/youtube/v3/search", params=params, timeout=30)
        if resp.status_code == 403:
            print("Quota exceeded. Waiting 60s.")
            time.sleep(60)
            return None
        resp.raise_for_status()
        results = []
        for item in resp.json().get('items', []):
            vid = item['id']['videoId']
            results.append({
                'id': vid,
                'title': item['snippet']['title'],
                'url': f"https://www.youtube.com/watch?v={vid}",
                'channel': item['snippet']['channelTitle'],
                'upload_date': item['snippet']['publishedAt'][:10],
                'description': item['snippet']['description'],
            })
        return results
    except Exception as e:
        print(f"YouTube API error: {e}")
        return None

def search_youtube_ytdlp(query, browser, max_results=MAX_RESULTS_PER_QUERY):
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'extract_flat': True,
        'cookiesfrombrowser': (browser,),
        'ignoreerrors': True,           # skip videos that fail
    }
    search_query = f"ytsearch{max_results}:{query}"
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        try:
            info = ydl.extract_info(search_query, download=False)
            entries = info.get('entries', [])
            results = []
            for entry in entries:
                if not entry:
                    continue
                vid = entry.get('id')
                if not vid:
                    continue
                # Check if entry has an error (ignore)
                if entry.get('_type') == 'url' and entry.get('ie_key') == 'Youtube' and entry.get('id') is None:
                    # This is a malformed entry; skip
                    continue
                results.append({
                    'id': vid,
                    'title': entry.get('title', ''),
                    'url': f"https://www.youtube.com/watch?v={vid}",
                    'channel': entry.get('uploader', ''),
                    'upload_date': entry.get('upload_date', ''),
                    'description': entry.get('description', ''),
                })
            return results
        except Exception as e:
            print(f"yt-dlp error for '{query}': {e}")
            return []

def search_with_fallback(query, sds_term, impact_kw, browser):
    queries_to_try = [
        query,
        f'"{impact_kw}" "{sds_term}"',
        f'{impact_kw} {sds_term}',
    ]
    seen = set()
    for q in queries_to_try:
        if q in seen:
            continue
        seen.add(q)
        if API_KEY:
            results = search_with_retry(search_youtube_api, q)
            if results:
                return results
        results = search_with_retry(search_youtube_ytdlp, q, browser)
        if results:
            return results
    return []

# --- Build all queries (without executing) ---
def build_all_queries():
    queries = []
    for sds in SDS_TERMS:
        for cat, subcat, impact, keywords in IMPACT_TABLE:
            if keywords:
                first_kw = keywords[0]
                for region_name, syns in REGIONS.items():
                    for syn in syns:
                        queries.append({
                            'sds_term': sds,
                            'region': region_name,
                            'region_syn': syn,
                            'category': cat,
                            'subcategory': subcat,
                            'impact': impact,
                            'keywords': keywords,
                            'query': f'"{first_kw}" "{sds}" "{syn}"'
                        })
    # Deduplicate
    unique = list({q['query']: q for q in queries}.values())
    return unique

# --- Main ---
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--batch', type=int, required=True, help='Batch number (1-indexed)')
    parser.add_argument('--total-batches', type=int, default=10, help='Total number of batches')
    parser.add_argument('--browser', type=str, default='chrome', help='Browser: chrome, firefox, edge, etc.')
    args = parser.parse_args()

    if args.batch < 1 or args.batch > args.total_batches:
        print(f"Batch must be between 1 and {args.total_batches}")
        sys.exit(1)

    all_queries = build_all_queries()
    total = len(all_queries)
    batch_size = (total + args.total_batches - 1) // args.total_batches
    start = (args.batch - 1) * batch_size
    end = min(start + batch_size, total)
    batch_queries = all_queries[start:end]

    if not batch_queries:
        print(f"No queries in batch {args.batch} (range {start}-{end})")
        sys.exit(0)

    print(f"Total queries: {total}")
    print(f"Running batch {args.batch}/{args.total_batches} (queries {start+1}-{end})")
    print(f"Using browser: {args.browser}")

    output_csv = str(ROOT / "raw/youtube_batches" / f"youtube_impacts_batch_{args.batch}.csv")
    fieldnames = ['SDS_Term', 'Region', 'Region_Synonym', 'Category', 'Subcategory', 'Specific_Impact',
                  'Video_Title', 'Channel', 'Upload_Date', 'URL', 'Description', 'Transcript',
                  'Locations', 'Matched_Keywords', 'Evidence_Sentence']

    with open(output_csv, 'w', newline='', encoding='utf-8') as f:
        csv.DictWriter(f, fieldnames=fieldnames).writeheader()

    total_videos = 0

    for q in tqdm(batch_queries, desc=f"Batch {args.batch}"):
        results = search_with_fallback(q['query'], q['sds_term'], q['keywords'][0], args.browser)
        if not results:
            time.sleep(random.uniform(DELAY_MIN, DELAY_MAX))
            continue

        for video in results:
            vid = video['id']
            # Use the description we already have; no need to fetch metadata again
            transcript = get_transcript(vid)
            full_text = f"{video.get('title', '')} {video.get('description', '')} {transcript}"
            full_text = clean_text(full_text)

            locations = extract_locations(full_text)
            matched_cat, matched_subcat, matched_impacts = extract_impacts(full_text, q['keywords'])

            evidence = ""
            if locations and matched_impacts:
                sentences = re.split(r'[.!?]\s+', full_text)
                for sent in sentences:
                    if any(loc.lower() in sent.lower() for loc in locations) and any(kw in sent.lower() for kw in q['keywords']):
                        evidence = sent.strip()
                        break

            with open(output_csv, 'a', newline='', encoding='utf-8') as f:
                csv.DictWriter(f, fieldnames=fieldnames).writerow({
                    'SDS_Term': q['sds_term'],
                    'Region': q['region'],
                    'Region_Synonym': q['region_syn'],
                    'Category': matched_cat or '',
                    'Subcategory': matched_subcat or '',
                    'Specific_Impact': ', '.join(matched_impacts) if matched_impacts else '',
                    'Video_Title': video.get('title', ''),
                    'Channel': video.get('channel', ''),
                    'Upload_Date': video.get('upload_date', ''),
                    'URL': f"https://www.youtube.com/watch?v={vid}",
                    'Description': video.get('description', ''),
                    'Transcript': transcript,
                    'Locations': ', '.join(locations),
                    'Matched_Keywords': ', '.join(q['keywords']),
                    'Evidence_Sentence': evidence
                })
            total_videos += 1
            time.sleep(random.uniform(1, 3))
        time.sleep(random.uniform(DELAY_MIN, DELAY_MAX))

    print(f"✅ Batch {args.batch} done. Found {total_videos} videos. Saved to {output_csv}")

if __name__ == "__main__":
    main()
