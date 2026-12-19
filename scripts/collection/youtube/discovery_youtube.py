#!/usr/bin/env python3
"""
YouTube search with discovery mode.
Excludes any text mentioning Martian dust.
"""

import os
import csv
import re
import time
import random
import requests
from tqdm import tqdm
import yt_dlp
from youtube_transcript_api import YouTubeTranscriptApi, TranscriptsDisabled, NoTranscriptFound
import nltk
from rake_nltk import Rake
import spacy
from collections import Counter

# Ensure NLTK resources
try:
    nltk.data.find('corpora/stopwords')
except LookupError:
    nltk.download('stopwords')
try:
    nltk.data.find('tokenizers/punkt_tab')
except LookupError:
    nltk.download('punkt_tab')
try:
    nltk.data.find('tokenizers/punkt')
except LookupError:
    nltk.download('punkt')

# --- Configuration ---
from pathlib import Path as _Path
ROOT = _Path(__file__).resolve().parents[3]  # summer_26/ (paths updated 2026-10-29 after folder reorganization)

OUTPUT_CSV = str(ROOT / "social_media/youtube_working/youtube_impacts_discovery.csv")
CANDIDATE_CSV = str(ROOT / "social_media/youtube_working/candidate_impacts_youtube.csv")
MODE = "discovery"

MAX_RESULTS_PER_QUERY = 50
DELAY_MIN = 8
DELAY_MAX = 15
MAX_RETRIES = 3
RETRY_DELAY = 5

BROAD_QUERIES = [
    "dust storm impacts",
    "sand storm effects",
    "dust storm health",
    "dust storm economy",
    "dust storm agriculture",
    "dust storm transportation",
    "dust storm environment",
]

# --- Martian dust exclusion keywords ---
MARTIAN_KEYWORDS = ["mars", "martian", "red planet", "interplanetary", "cosmic dust", "space dust"]

def is_martian(text):
    if not text:
        return False
    text_lower = text.lower()
    for kw in MARTIAN_KEYWORDS:
        if kw in text_lower:
            return True
    return False

# --- Known impacts (exclude from discovery) ---
KNOWN_IMPACTS = {
    # ... (same as before, but we'll keep the full list) ...
}

# Helper functions (clean_text, get_transcript, search_youtube_ytdlp, search_with_retry) remain the same.

def build_queries():
    queries = []
    if MODE == "discovery":
        for q in BROAD_QUERIES:
            queries.append({
                'sds_term': 'broad',
                'region': 'Global',
                'region_syn': 'Global',
                'category': 'Unknown',
                'subcategory': 'Unknown',
                'impact': 'Discovery',
                'keywords': [],
                'query': q
            })
    else:
        # targeted mode
        pass
    return queries

def extract_candidates(texts, top_n=50):
    # Filter out Martian texts
    earth_texts = [t for t in texts if not is_martian(t)]
    if not earth_texts:
        return []
    try:
        all_text = " ".join(earth_texts)
        rake = Rake()
        rake.extract_keywords_from_text(all_text)
        phrases = rake.get_ranked_phrases()[:top_n]
    except Exception as e:
        print(f"RAKE extraction failed: {e}. Falling back to frequency-based.")
        words = re.findall(r'\b[a-zA-Z]{3,}\b', all_text.lower())
        stopwords = set(nltk.corpus.stopwords.words('english'))
        freq = Counter(w for w in words if w not in stopwords)
        phrases = [w for w, _ in freq.most_common(top_n)]
    # Filter known impacts and Martian
    filtered = [
        p for p in phrases
        if p.lower() not in KNOWN_IMPACTS
        and not any(kw in p.lower() for kw in MARTIAN_KEYWORDS)
        and "source count" not in p.lower()
        and "unspecified" not in p.lower()
    ]
    return filtered[:top_n]

def main():
    queries = build_queries()
    unique_queries = list({q['query']: q for q in queries}.values())
    print(f"Total unique queries: {len(unique_queries)}")

    fieldnames = ['SDS_Term', 'Region', 'Region_Synonym', 'Category', 'Subcategory', 'Specific_Impact',
                  'Video_Title', 'Channel', 'Upload_Date', 'URL', 'Description', 'Transcript',
                  'Locations', 'Text', 'Matched_Keywords', 'Evidence_Sentence']
    with open(OUTPUT_CSV, 'w', newline='', encoding='utf-8') as f:
        csv.DictWriter(f, fieldnames=fieldnames).writeheader()

    collected_texts = []
    total_videos = 0

    for q in tqdm(unique_queries, desc="Searching"):
        results = search_with_retry(search_youtube_ytdlp, q['query'])
        if not results:
            time.sleep(random.uniform(DELAY_MIN, DELAY_MAX))
            continue

        for video in results:
            vid = video['id']
            transcript = get_transcript(vid)
            full_text = f"{video.get('title', '')} {video.get('description', '')} {transcript}"
            full_text = clean_text(full_text)
            # Skip Martian content
            if is_martian(full_text):
                continue
            collected_texts.append(full_text)

            with open(OUTPUT_CSV, 'a', newline='', encoding='utf-8') as f:
                csv.DictWriter(f, fieldnames=fieldnames).writerow({
                    'SDS_Term': q['sds_term'],
                    'Region': q['region'],
                    'Region_Synonym': q['region_syn'],
                    'Category': '',
                    'Subcategory': '',
                    'Specific_Impact': '',
                    'Video_Title': video.get('title', ''),
                    'Channel': video.get('channel', ''),
                    'Upload_Date': video.get('upload_date', ''),
                    'URL': f"https://www.youtube.com/watch?v={vid}",
                    'Description': video.get('description', ''),
                    'Transcript': transcript,
                    'Locations': '',
                    'Text': full_text,
                    'Matched_Keywords': '',
                    'Evidence_Sentence': ''
                })
            total_videos += 1
            time.sleep(random.uniform(1, 3))
        time.sleep(random.uniform(DELAY_MIN, DELAY_MAX))

    print(f"✅ Done. Processed {total_videos} videos. Saved to {OUTPUT_CSV}")

    if MODE == "discovery" and collected_texts:
        print("Extracting candidate impact phrases (excluding Martian dust and known impacts)...")
        candidates = extract_candidates(collected_texts)
        with open(CANDIDATE_CSV, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['Candidate_Impact', 'Frequency_Rank'])
            for i, phrase in enumerate(candidates):
                writer.writerow([phrase, i+1])
        print(f"Candidate impacts saved to {CANDIDATE_CSV}. Review and add to IMPACT_TABLE.")

if __name__ == "__main__":
    main()
