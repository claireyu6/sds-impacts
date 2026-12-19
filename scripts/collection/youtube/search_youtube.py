#!/usr/bin/env python3
"""
Search YouTube for sand and dust storm impacts across all categories,
targeting specific regions to capture localised impacts.
Extracts metadata, transcripts, locations, and impact keywords.
Rate‑limited and retry‑safe.
Saves results to a CSV with a 'Region' column.
"""

import os
import csv
import re
import time
import random
import requests
from datetime import datetime
from tqdm import tqdm
import yt_dlp
from youtube_transcript_api import YouTubeTranscriptApi, TranscriptsDisabled, NoTranscriptFound
import spacy

# --- Configuration ---
API_KEY = os.environ.get('YOUTUBE_API_KEY')  # set your API key or leave empty for yt-dlp
from pathlib import Path as _Path
ROOT = _Path(__file__).resolve().parents[3]  # summer_26/ (paths updated 2026-10-29 after folder reorganization)

OUTPUT_CSV = str(ROOT / "social_media/youtube_working/youtube_impacts_regional.csv")
MAX_RESULTS_PER_QUERY = 20                   # increased to capture more local videos
DELAY_MIN = 8
DELAY_MAX = 15
MAX_RETRIES = 3
RETRY_DELAY = 5

# --- SDS terms ---
SDS_TERMS = [
    "dust storm",
    "sand storm",
    "SDS",
    "haboob",           # common in Middle East
]

# --- Regions to target ---
REGIONS = [
    # North America
    "California", "Arizona", "Texas", "Mexico", "Canada",
    # Asia & Middle East
    "China", "Mongolia", "India", "Iran", "Iraq", "Saudi Arabia", "UAE", "Kuwait",
    # Oceania
    "Australia", "New Zealand",
    # Africa
    "Sahara", "North Africa", "South Africa", "Nigeria",
    # Europe
    "Spain", "Italy", "Greece", "Portugal",
    # South America
    "Brazil", "Argentina", "Chile", "Peru",
]

# --- Impact table (all categories) ---
IMPACT_TABLE = [
    # Human Health
    ("Human Health", "Respiratory Health", "Asthma exacerbation", ["asthma", "asthma attack"]),
    ("Human Health", "Respiratory Health", "COPD exacerbation", ["copd", "chronic obstructive pulmonary disease"]),
    ("Human Health", "Respiratory Health", "Chronic bronchitis", ["bronchitis"]),
    ("Human Health", "Respiratory Health", "Acute bronchitis", ["acute bronchitis"]),
    ("Human Health", "Respiratory Health", "Dyspnoea (difficulty breathing)", ["dyspnea", "difficulty breathing", "shortness of breath"]),
    ("Human Health", "Respiratory Health", "Chronic cough and wheeze", ["cough", "wheeze"]),
    ("Human Health", "Respiratory Health", "Respiratory hospitalization", ["hospitalization", "emergency room", "respiratory admission"]),
    ("Human Health", "Respiratory Health", "Fever and respiratory stress", ["fever", "respiratory stress"]),
    ("Human Health", "Respiratory Health", "Inflammatory lung injury", ["lung inflammation"]),
    ("Human Health", "Respiratory Health", "Hypersensitivity pneumonitis", ["hypersensitivity pneumonitis"]),
    ("Human Health", "Respiratory Health", "Allergic bronchopulmonary aspergillosis", ["allergic bronchopulmonary", "aspergillosis"]),
    ("Human Health", "Respiratory Health", "Organic Dust Toxic Syndrome (ODTS)", ["organic dust toxic"]),
    ("Human Health", "Respiratory Health", "Silicate pneumonitis", ["silicate pneumonitis"]),
    ("Human Health", "Allergic and Irritation Outcomes", "Eye irritation", ["eye irritation", "itchy eyes"]),
    ("Human Health", "Allergic and Irritation Outcomes", "Nasal irritation", ["nasal irritation", "runny nose"]),
    ("Human Health", "Allergic and Irritation Outcomes", "Rhinitis", ["rhinitis"]),
    ("Human Health", "Allergic and Irritation Outcomes", "Allergies", ["allergies", "allergic"]),
    ("Human Health", "Cardiovascular Health", "Acute cardiovascular events", ["cardiovascular", "heart attack"]),
    ("Human Health", "Cardiovascular Health", "Cardiovascular hospitalization", ["cardiovascular hospitalization"]),
    ("Human Health", "Cardiovascular Health", "Cardiovascular mortality", ["cardiovascular death", "cardiovascular mortality"]),
    ("Human Health", "Cardiovascular Health", "Kawasaki disease", ["kawasaki disease"]),
    ("Human Health", "Infectious Disease and Bioaerosols", "Microorganisms/aerobiome", ["microorganisms", "aerobiome", "bioaerosol"]),
    ("Human Health", "Infectious Disease and Bioaerosols", "Valley fever (Coccidioidomycosis)", ["valley fever", "coccidioidomycosis"]),
    ("Human Health", "Infectious Disease and Bioaerosols", "Meningitis", ["meningitis"]),
    ("Human Health", "Infectious Disease and Bioaerosols", "Hantavirus pulmonary syndrome", ["hantavirus"]),
    ("Human Health", "Infectious Disease and Bioaerosols", "Rickettsial diseases", ["rickettsial"]),
    ("Human Health", "Infectious Disease and Bioaerosols", "Influenza transmission", ["influenza", "flu"]),
    ("Human Health", "Infectious Disease and Bioaerosols", "Enteric virus transmission", ["enteric virus"]),
    ("Human Health", "Infectious Disease and Bioaerosols", "COVID-19 associations", ["covid-19", "coronavirus"]),
    ("Human Health", "Infectious Disease and Bioaerosols", "Antibiotic resistance transport", ["antibiotic resistance"]),
    ("Human Health", "Maternal and Developmental Health", "Preterm birth", ["preterm birth", "premature birth"]),
    ("Human Health", "Maternal and Developmental Health", "Low birth weight", ["low birth weight"]),
    ("Human Health", "Maternal and Developmental Health", "Neonatal mortality", ["neonatal death", "neonatal mortality"]),
    ("Human Health", "Maternal and Developmental Health", "Neurological development impacts", ["neurological development"]),
    ("Human Health", "Toxic and Environmental Exposures", "Microplastic exposure", ["microplastic"]),
    ("Human Health", "Toxic and Environmental Exposures", "Radioactive contamination exposure", ["radioactive"]),
    ("Human Health", "Toxic and Environmental Exposures", "Cyanotoxin exposure", ["cyanotoxin"]),
    ("Human Health", "Mortality and Injury", "Premature mortality", ["premature mortality", "premature death"]),
    ("Human Health", "Mortality and Injury", "Traffic fatalities", ["traffic fatality", "car crash"]),
    # Animal Health
    ("Animal Health", "Livestock Health", "Livestock respiratory disease", ["livestock respiratory", "cattle respiratory"]),
    ("Animal Health", "Livestock Health", "Livestock mortality", ["livestock mortality", "animal death"]),
    ("Animal Health", "Livestock Health", "Foot-and-mouth disease transport", ["foot-and-mouth", "FMD"]),
    ("Animal Health", "Livestock Health", "Avian influenza transmission", ["avian influenza", "bird flu"]),
    ("Animal Health", "Companion Animal Health", "Valley fever in companion animals", ["valley fever dog", "valley fever cat"]),
    ("Animal Health", "Wildlife Health", "Valley fever in wildlife", ["valley fever wildlife"]),
    ("Animal Health", "Wildlife Health", "Marine mammal disease impacts", ["marine mammal disease", "seal disease"]),
    ("Animal Health", "Wildlife Health", "Large scale animal effect", ["mass animal death", "wildlife die-off"]),
    ("Animal Health", "Wildlife Health", "Bioaccumulation of air pollutants", ["bioaccumulation"]),
    ("Animal Health", "Wildlife Health", "Heavy metal contamination", ["heavy metal contamination"]),
    ("Animal Health", "Wildlife Health", "Microplastic exposure", ["microplastic", "plastic ingestion"]),
    ("Animal Health", "Wildlife Health", "Cyanotoxin exposure", ["cyanotoxin", "microcystin"]),
    # Ecosystem Health
    ("Ecosystem Health", "Aquatic Ecosystems", "Harmful algal blooms", ["harmful algal bloom", "red tide"]),
    ("Ecosystem Health", "Aquatic Ecosystems", "Lake eutrophication", ["eutrophication", "lake water quality"]),
    ("Ecosystem Health", "Aquatic Ecosystems", "Water quality degradation", ["water quality degradation"]),
    ("Ecosystem Health", "Aquatic Ecosystems", "Vibrio blooms", ["vibrio bloom"]),
    ("Ecosystem Health", "Marine Ecosystems", "Coral disease and degradation", ["coral disease", "coral bleaching"]),
    ("Ecosystem Health", "Marine Ecosystems", "Increased phytoplankton biomass", ["phytoplankton bloom"]),
    ("Ecosystem Health", "Marine Ecosystems", "Diazotroph growth", ["diazotroph"]),
    ("Ecosystem Health", "Marine Ecosystems", "Marine community composition change", ["marine community change"]),
    ("Ecosystem Health", "Marine Ecosystems", "Ocean fertilization", ["ocean fertilization"]),
    ("Ecosystem Health", "Marine Ecosystems", "Ocean carbon sequestration enhancement", ["carbon sequestration"]),
    ("Ecosystem Health", "Terrestrial Ecosystems", "Forest fertilization", ["forest fertilization"]),
    ("Ecosystem Health", "Terrestrial Ecosystems", "Soil fertilization", ["soil fertilization"]),
    ("Ecosystem Health", "Terrestrial Ecosystems", "Soil degradation", ["soil degradation"]),
    ("Ecosystem Health", "Terrestrial Ecosystems", "Habitat degradation", ["habitat degradation"]),
    ("Ecosystem Health", "Terrestrial Ecosystems", "Biodiversity impacts", ["biodiversity loss"]),
    ("Ecosystem Health", "Terrestrial Ecosystems", "Pollinator contamination", ["pollinator contamination"]),
    # Transportation and Safety
    ("Transportation and Safety", "Road Transportation", "Vehicle crashes", ["vehicle crash", "car accident"]),
    ("Transportation and Safety", "Road Transportation", "Chain-collision events", ["chain collision", "pileup"]),
    ("Transportation and Safety", "Road Transportation", "Road closures", ["road closure", "highway closure"]),
    ("Transportation and Safety", "Road Transportation", "Visibility hazards", ["low visibility", "reduced visibility"]),
    ("Transportation and Safety", "Road Transportation", "Driver disorientation", ["driver disorientation"]),
    ("Transportation and Safety", "Road Transportation", "Reduced pavement traction", ["pavement traction"]),
    ("Transportation and Safety", "Aviation", "Flight delays", ["flight delay"]),
    ("Transportation and Safety", "Aviation", "Flight cancellations", ["flight cancellation"]),
    ("Transportation and Safety", "Aviation", "Flight rerouting", ["flight rerouting"]),
    ("Transportation and Safety", "Aviation", "Brownout incidents", ["brownout", "helicopter brownout"]),
    ("Transportation and Safety", "Aviation", "Aircraft engine damage", ["aircraft engine damage"]),
    ("Transportation and Safety", "Aviation", "Pitot-static tube blockage", ["pitot tube blockage"]),
    ("Transportation and Safety", "Aviation", "Aircraft surface damage", ["aircraft surface damage"]),
    ("Transportation and Safety", "Marine Transportation", "Navigation disruption", ["navigation disruption"]),
    ("Transportation and Safety", "Marine Transportation", "Reduced marine visibility", ["marine visibility"]),
    ("Transportation and Safety", "Rail Transportation", "Train delays", ["train delay"]),
    ("Transportation and Safety", "Rail Transportation", "Rail rerouting", ["rail rerouting"]),
    ("Transportation and Safety", "Rail Transportation", "Derailments", ["derailment"]),
    # Agriculture and Food Systems
    ("Agriculture and Food Systems", "Crop Production", "Crop yield reduction", ["crop yield reduction", "crop loss"]),
    ("Agriculture and Food Systems", "Crop Production", "Crop burial", ["crop burial"]),
    ("Agriculture and Food Systems", "Crop Production", "Physical crop damage", ["crop damage"]),
    ("Agriculture and Food Systems", "Crop Production", "Soil erosion", ["soil erosion"]),
    ("Agriculture and Food Systems", "Crop Production", "Drought stress enhancement", ["drought stress"]),
    ("Agriculture and Food Systems", "Plant Disease", "Wheat rust", ["wheat rust"]),
    ("Agriculture and Food Systems", "Plant Disease", "Soybean rust", ["soybean rust"]),
    ("Agriculture and Food Systems", "Plant Disease", "Coffee leaf rust", ["coffee rust"]),
    ("Agriculture and Food Systems", "Plant Disease", "Tobacco blue mold", ["blue mold"]),
    ("Agriculture and Food Systems", "Plant Disease", "Potato blackleg disease", ["blackleg disease"]),
    ("Agriculture and Food Systems", "Plant Disease", "Bacterial crop infections", ["bacterial crop infection"]),
    ("Agriculture and Food Systems", "Food Safety", "Food contamination", ["food contamination"]),
    ("Agriculture and Food Systems", "Food Safety", "Salmonella contamination", ["salmonella"]),
    ("Agriculture and Food Systems", "Food Safety", "Foodborne pathogen dispersal", ["foodborne pathogen"]),
    ("Agriculture and Food Systems", "Agricultural Worker Health", "Dust-associated respiratory disease", ["farmer respiratory"]),
    ("Agriculture and Food Systems", "Agricultural Worker Health", "Pneumoconiosis", ["pneumoconiosis"]),
    ("Agriculture and Food Systems", "Agricultural Worker Health", "Endotoxin exposure", ["endotoxin"]),
    ("Agriculture and Food Systems", "Agricultural Worker Health", "Lung pathology", ["farmer lung"]),
    # Infrastructure and Energy
    ("Infrastructure and Energy", "Energy Systems", "Solar energy generation loss", ["solar energy loss", "solar panel soiling"]),
    ("Infrastructure and Energy", "Energy Systems", "Electricity outages", ["power outage", "electricity outage"]),
    ("Infrastructure and Energy", "Energy Systems", "Wind energy disruption", ["wind energy disruption"]),
    ("Infrastructure and Energy", "Buildings and Infrastructure", "Structural deterioration", ["structural deterioration"]),
    ("Infrastructure and Energy", "Buildings and Infrastructure", "Dust accumulation damage", ["dust accumulation"]),
    ("Infrastructure and Energy", "Water Infrastructure", "Irrigation canal burial", ["irrigation canal burial"]),
    ("Infrastructure and Energy", "Water Infrastructure", "Water infrastructure impairment", ["water infrastructure damage"]),
    ("Infrastructure and Energy", "Tourism and Heritage Infrastructure", "Cultural heritage deterioration", ["cultural heritage", "monument damage"]),
    ("Infrastructure and Energy", "Tourism and Heritage Infrastructure", "Tourism infrastructure damage", ["tourism damage"]),
    # Socioeconomic Impacts
    ("Socioeconomic Impacts", "Economic Costs", "Direct economic losses", ["direct economic loss"]),
    ("Socioeconomic Impacts", "Economic Costs", "Indirect economic losses", ["indirect economic loss"]),
    ("Socioeconomic Impacts", "Economic Costs", "Welfare losses from premature mortality", ["welfare loss"]),
    ("Socioeconomic Impacts", "Economic Costs", "Decreased property values", ["property value decrease"]),
    ("Socioeconomic Impacts", "Economic Costs", "Household cleaning costs", ["cleaning cost"]),
    ("Socioeconomic Impacts", "Economic Costs", "Commerce disruption", ["commerce disruption"]),
    ("Socioeconomic Impacts", "Economic Costs", "Manufacturing disruption", ["manufacturing disruption"]),
    ("Socioeconomic Impacts", "Labor and Productivity", "Labor productivity losses", ["labor productivity loss"]),
    ("Socioeconomic Impacts", "Labor and Productivity", "Outdoor work disruption", ["outdoor work disruption"]),
    ("Socioeconomic Impacts", "Public Services", "Emergency response burden", ["emergency response"]),
    ("Socioeconomic Impacts", "Public Services", "Public transportation disruption", ["public transport disruption"]),
    ("Socioeconomic Impacts", "Community and Well-Being", "Event cancellations", ["event cancellation"]),
    ("Socioeconomic Impacts", "Community and Well-Being", "Psychological distress", ["psychological distress", "mental health"]),
    ("Socioeconomic Impacts", "Community and Well-Being", "Positive aesthetic/scenic experiences", ["aesthetic experience"]),
    ("Socioeconomic Impacts", "Environmental Justice", "Disproportionate impacts on vulnerable populations", ["vulnerable population"]),
    ("Socioeconomic Impacts", "Environmental Justice", "Rural community impacts", ["rural community"]),
    ("Socioeconomic Impacts", "Environmental Justice", "Outdoor worker impacts", ["outdoor worker"]),
    ("Socioeconomic Impacts", "Environmental Justice", "Mining-community impacts", ["mining community"]),
]

# --- Load spaCy ---
try:
    nlp = spacy.load("en_core_web_sm")
except OSError:
    print("Downloading spaCy model...")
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

def extract_impacts(text, query_keywords):
    text_lower = text.lower()
    found_impacts = []
    matched_subcat = None
    matched_cat = None
    for cat, subcat, impact, keywords in IMPACT_TABLE:
        for kw in keywords:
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
        transcript_list = YouTubeTranscriptApi.list_transcripts(video_id)
        try:
            transcript = transcript_list.find_transcript(['en'])
        except:
            transcript = transcript_list.find_transcript(['en-US', 'en-GB'])
        full_text = " ".join([item['text'] for item in transcript.fetch()])
        return full_text
    except (TranscriptsDisabled, NoTranscriptFound, Exception):
        return ""

def search_with_retry(func, *args, **kwargs):
    for attempt in range(MAX_RETRIES):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            if attempt == MAX_RETRIES - 1:
                raise
            wait = RETRY_DELAY * (2 ** attempt) + random.uniform(0, 2)
            print(f"Retry {attempt+1}/{MAX_RETRIES} after error: {e}. Waiting {wait:.1f}s")
            time.sleep(wait)
    return None

def search_youtube_api(query, max_results=MAX_RESULTS_PER_QUERY):
    if not API_KEY:
        return None
    search_url = "https://www.googleapis.com/youtube/v3/search"
    params = {
        'part': 'snippet',
        'q': query,
        'type': 'video',
        'maxResults': max_results,
        'key': API_KEY
    }
    try:
        resp = requests.get(search_url, params=params, timeout=30)
        if resp.status_code == 403:
            print(f"Quota exceeded for query '{query}'. Waiting longer.")
            time.sleep(60)
            return None
        resp.raise_for_status()
        data = resp.json()
        results = []
        for item in data.get('items', []):
            video_id = item['id']['videoId']
            results.append({
                'id': video_id,
                'title': item['snippet']['title'],
                'url': f"https://www.youtube.com/watch?v={video_id}",
                'channel': item['snippet']['channelTitle'],
                'upload_date': item['snippet']['publishedAt'][:10],
                'description': item['snippet']['description'],
            })
        return results
    except Exception as e:
        print(f"YouTube API search error: {e}")
        return None

def search_youtube_ytdlp(query, max_results=MAX_RESULTS_PER_QUERY):
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'extract_flat': True,
        'playlistend': max_results,
        'default_search': 'ytsearch{0}'.format(max_results),
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        try:
            info = ydl.extract_info(query, download=False)
            if 'entries' in info:
                entries = info['entries']
            else:
                entries = [info]
            results = []
            for entry in entries:
                if not entry:
                    continue
                video_id = entry.get('id')
                if not video_id:
                    continue
                results.append({
                    'id': video_id,
                    'title': entry.get('title', ''),
                    'url': f"https://www.youtube.com/watch?v={video_id}",
                    'channel': entry.get('uploader', ''),
                    'upload_date': entry.get('upload_date', ''),
                    'description': entry.get('description', ''),
                })
            return results
        except Exception as e:
            print(f"yt-dlp search error: {e}")
            return []

def get_video_metadata(video_id):
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'extract_flat': False,
        'skip_download': True,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        try:
            info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False)
            return {
                'title': info.get('title', ''),
                'channel': info.get('uploader', ''),
                'upload_date': info.get('upload_date', ''),
                'description': info.get('description', ''),
                'url': f"https://www.youtube.com/watch?v={video_id}",
            }
        except Exception:
            return None

# --- Main ---
def main():
    # Build queries: for each impact, SDS term, and region
    queries = []
    for sds in SDS_TERMS:
        for cat, subcat, impact, keywords in IMPACT_TABLE:
            if keywords:
                for region in REGIONS:
                    query = f'"{keywords[0]}" "{sds}" "{region}"'
                    queries.append({
                        'sds_term': sds,
                        'category': cat,
                        'subcategory': subcat,
                        'impact': impact,
                        'keywords': keywords,
                        'region': region,
                        'query': query
                    })

    # Deduplicate (unique query strings)
    unique_queries = list({q['query']: q for q in queries}.values())
    print(f"Total unique queries: {len(unique_queries)}")

    # CSV header
    fieldnames = ['SDS_Term', 'Region', 'Category', 'Subcategory', 'Specific_Impact',
                  'Video_Title', 'Channel', 'Upload_Date', 'URL',
                  'Description', 'Transcript', 'Locations',
                  'Matched_Keywords', 'Evidence_Sentence']
    with open(OUTPUT_CSV, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

    total_videos = 0

    for q in tqdm(unique_queries, desc="Searching YouTube"):
        # Try API first, fallback to yt-dlp
        if API_KEY:
            results = search_with_retry(search_youtube_api, q['query'])
        else:
            results = search_with_retry(search_youtube_ytdlp, q['query'])

        if not results:
            if API_KEY:
                results = search_with_retry(search_youtube_ytdlp, q['query'])
            if not results:
                time.sleep(random.uniform(DELAY_MIN, DELAY_MAX))
                continue

        for video in results:
            video_id = video['id']
            # Get full metadata if description missing
            if not video.get('description'):
                meta = get_video_metadata(video_id)
                if meta:
                    video.update(meta)

            # Get transcript
            transcript = get_transcript(video_id)

            # Combine text for analysis
            full_text = f"{video.get('title', '')} {video.get('description', '')} {transcript}"
            full_text = clean_text(full_text)

            # Extract locations
            locations = extract_locations(full_text)

            # Extract impact info
            matched_cat, matched_subcat, matched_impacts = extract_impacts(full_text, q['keywords'])

            # Evidence sentence
            evidence = ""
            if locations and matched_impacts:
                sentences = re.split(r'[.!?]\s+', full_text)
                for sent in sentences:
                    if any(loc.lower() in sent.lower() for loc in locations) and any(kw in sent.lower() for kw in q['keywords']):
                        evidence = sent.strip()
                        break

            # Write row
            with open(OUTPUT_CSV, 'a', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writerow({
                    'SDS_Term': q['sds_term'],
                    'Region': q['region'],
                    'Category': matched_cat or '',
                    'Subcategory': matched_subcat or '',
                    'Specific_Impact': ', '.join(matched_impacts) if matched_impacts else '',
                    'Video_Title': video.get('title', ''),
                    'Channel': video.get('channel', ''),
                    'Upload_Date': video.get('upload_date', ''),
                    'URL': f"https://www.youtube.com/watch?v={video_id}",
                    'Description': video.get('description', ''),
                    'Transcript': transcript,
                    'Locations': ', '.join(locations),
                    'Matched_Keywords': ', '.join(q['keywords']),
                    'Evidence_Sentence': evidence
                })

            total_videos += 1
            time.sleep(random.uniform(1, 3))

        time.sleep(random.uniform(DELAY_MIN, DELAY_MAX))

    print(f"\n✅ Done. Processed {total_videos} videos. Results saved to {OUTPUT_CSV}")

if __name__ == "__main__":
    main()
