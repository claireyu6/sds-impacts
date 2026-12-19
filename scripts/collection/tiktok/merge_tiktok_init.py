#!/usr/bin/env python3
"""
Classify TikTok videos with translation to English before classification.
Keeps original language and adds translated text column.
Uses deep-translator (no httpx dependency issues).
"""

import pandas as pd
import os
import re
from datetime import datetime
from collections import defaultdict
import warnings
warnings.filterwarnings("ignore")

# --- Translation and language detection ---
from deep_translator import GoogleTranslator
from langdetect import detect, DetectorFactory
DetectorFactory.seed = 0

# --- Geocoding and NLP ---
import spacy
from geonamescache import GeonamesCache

# --- Load spaCy ---
try:
    nlp = spacy.load("en_core_web_sm")
except OSError:
    print("Downloading spaCy model...")
    spacy.cli.download("en_core_web_sm")
    nlp = spacy.load("en_core_web_sm")

# --- Load geonamescache ---
gc = GeonamesCache()
countries = gc.get_countries()
cities = gc.get_cities()

country_name_to_code = {v['name'].lower(): k for k, v in countries.items()}
country_name_to_code['usa'] = 'US'
country_name_to_code['united states'] = 'US'
country_name_to_code['uk'] = 'GB'
country_name_to_code['united kingdom'] = 'GB'
country_name_to_code['uae'] = 'AE'
country_name_to_code['drc'] = 'CD'

city_name_to_candidates = {}
for city_id, city in cities.items():
    name_lower = city['name'].lower()
    city_name_to_candidates.setdefault(name_lower, []).append(city)

alternate_map = {
    'peking': 'beijing',
    'mumbai': 'bombay',
    'kolkata': 'calcutta',
    'chennai': 'madras',
    'ho chi minh': 'saigon',
}
for alt, canonical in alternate_map.items():
    if canonical in city_name_to_candidates:
        city_name_to_candidates[alt] = city_name_to_candidates[canonical]

# ----------------------------------------------------------------------
# Load impact keywords
# ----------------------------------------------------------------------
from pathlib import Path as _Path
ROOT = _Path(__file__).resolve().parents[3]  # summer_26/ (paths updated 2026-10-29 after folder reorganization)
# NOTE (2026-10-29): tiktok_merged_prepared.csv no longer exists; closest: raw/tiktok_searches/tiktok_merged_classified.csv.

IMPACT_CSV = str(ROOT / "keyword_tables/impact_table_with_keywords.csv")

def load_impact_keywords(csv_path):
    if not os.path.exists(csv_path):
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

# ----------------------------------------------------------------------
# Geocoding functions (no fallback)
# ----------------------------------------------------------------------
def extract_locations(text):
    if not text or pd.isna(text):
        return []
    doc = nlp(text)
    return [ent.text for ent in doc.ents if ent.label_ == "GPE"]

def resolve_location(entity):
    entity_lower = entity.lower().strip()
    if len(entity_lower) < 2:
        return None

    if entity_lower in city_name_to_candidates:
        candidates = city_name_to_candidates[entity_lower]
        city = max(candidates, key=lambda c: c.get('population', 0))
        lat = city.get('latitude')
        lon = city.get('longitude')
        country_code = city.get('countrycode')
        country_name = countries.get(country_code, {}).get('name')
        return country_name, None, city['name'], lat, lon

    if entity_lower in country_name_to_code:
        country_code = country_name_to_code[entity_lower]
        country = countries[country_code]
        lat = country.get('latitude')
        lon = country.get('longitude')
        return country['name'], None, None, lat, lon

    return None

def geofill_from_text(text):
    entities = extract_locations(text)
    for ent in entities:
        result = resolve_location(ent)
        if result:
            country, state, city, lat, lon = result
            if city:
                return country, state, city, lat, lon, 'City'
            elif country:
                return country, state, None, lat, lon, 'Country'
    return None, None, None, None, None, 'None'

# ----------------------------------------------------------------------
# Translation function (using deep-translator)
# ----------------------------------------------------------------------
def translate_to_english(text):
    """Detect language and translate to English if not already English."""
    if not text or pd.isna(text):
        return text
    try:
        # Detect language
        lang = detect(text)
        if lang == 'en':
            return text
        # Translate using deep-translator
        translated = GoogleTranslator(source='auto', target='en').translate(text)
        return translated
    except Exception as e:
        # If translation fails, return original text
        print(f"Translation error: {e}")
        return text

# ----------------------------------------------------------------------
# Classification function
# ----------------------------------------------------------------------
def classify_text(text):
    if not text:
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

# ----------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------
INPUT_CSV = str(ROOT / "social_media/tiktok_working/tiktok_merged_prepared.csv")
OUTPUT_CSV = str(ROOT / "social_media/tiktok_working/tiktok_classified_translated.csv")

print(f"Loading {INPUT_CSV}...")
df = pd.read_csv(INPUT_CSV)
print(f"Loaded {len(df)} rows.")

# --- Build combined text for translation and classification ---
text_cols = ['caption', 'author_handle', 'hashtags']
text_cols = [c for c in text_cols if c in df.columns]

def combine_text(row):
    parts = []
    for col in text_cols:
        val = row.get(col, '')
        if pd.notna(val):
            parts.append(str(val))
    return ' '.join(parts)

df['_combined_text'] = df.apply(combine_text, axis=1)

# --- Translate text to English ---
print("Translating text to English (this may take a moment)...")
df['original_text'] = df['_combined_text']
df['text_en'] = df['_combined_text'].apply(translate_to_english)

# --- Classification using translated text ---
print("Classifying videos...")
results = df['text_en'].apply(classify_text)
df['Category'] = results.apply(lambda x: x[0] if x[0] else None)
df['SubCategory'] = results.apply(lambda x: x[1] if x[1] else None)
df['Matched_Keywords'] = results.apply(lambda x: ', '.join(x[2]) if x[2] else '')
df['Subcategory_Score'] = results.apply(lambda x: len(x[2]) if x[2] else 0)

# --- Geofill using translated text ---
print("Geofilling from translated text...")
geofill_results = df['text_en'].apply(geofill_from_text)
df['Country'] = geofill_results.apply(lambda x: x[0] if x else None)
df['State_Province'] = geofill_results.apply(lambda x: x[1] if x else None)
df['City'] = geofill_results.apply(lambda x: x[2] if x else None)
df['Latitude'] = geofill_results.apply(lambda x: x[3] if x else None)
df['Longitude'] = geofill_results.apply(lambda x: x[4] if x else None)
df['Geographic_Resolution'] = geofill_results.apply(lambda x: x[5] if x else 'None')

# --- Add other standard fields ---
df['Source'] = 'TikTok'

if 'created_at' in df.columns:
    def extract_year(ts):
        if pd.isna(ts):
            return None
        try:
            if isinstance(ts, (int, float)):
                return datetime.fromtimestamp(ts).year
            else:
                return pd.to_datetime(ts).year
        except:
            return None
    df['Year'] = df['created_at'].apply(extract_year)
else:
    df['Year'] = None

def get_title(row):
    text = row.get('caption', '')
    if pd.notna(text):
        text = str(text)
        return text[:100] + ('...' if len(text) > 100 else '')
    return None
df['Title'] = df.apply(get_title, axis=1)

df['Abstract'] = df['caption']  # keep original caption as abstract
df['Abstract_en'] = df['text_en']  # translated abstract

df['Document_Type'] = 'TikTok Video'
df['Impact_Direction'] = 'Unknown'
df['Region'] = df['market'] if 'market' in df.columns else None
df['Relevance'] = 'Keep'

def confidence_label(score):
    if score >= 3:
        return 'High'
    elif score >= 1:
        return 'Medium'
    else:
        return 'Low'
df['Subcategory_Confidence'] = df['Subcategory_Score'].apply(confidence_label)

# --- Keep TikTok-specific columns ---
if 'author_handle' in df.columns:
    df['video_author'] = df['author_handle']
else:
    df['video_author'] = None

if 'url' in df.columns:
    df['Link'] = df['url']
else:
    df['Link'] = None

# --- Drop temporary columns ---
df.drop(columns=['_combined_text'], inplace=True)

# --- Reorder columns ---
tiktok_cols = ['video_id', 'video_author', 'hashtags', 'url', 'caption', 'created_at', 'market', 'views', 'likes', 'comments', 'shares']
analytical_cols = ['Category', 'SubCategory', 'Relevance', 'Subcategory_Confidence',
                   'Region', 'Country', 'State_Province', 'City', 'Latitude', 'Longitude',
                   'Title', 'Link', 'Year', 'Source', 'Abstract', 'Abstract_en',
                   'Document_Type', 'Subcategory_Score', 'Matched_Keywords',
                   'Specific_Impact', 'Impact_Direction', 'Geographic_Resolution']

# Also keep original and translated text columns
extra_cols = ['original_text', 'text_en']

final_cols = [col for col in tiktok_cols if col in df.columns] + [col for col in analytical_cols if col in df.columns] + extra_cols
# Remove duplicates
final_cols = list(dict.fromkeys(final_cols))
# Keep only existing columns
final_cols = [col for col in final_cols if col in df.columns]
df = df[final_cols]

# --- Save ---
df.to_csv(OUTPUT_CSV, index=False)
print(f"\n✅ Saved {len(df)} classified and translated rows to {OUTPUT_CSV}")

# --- Summary ---
classified = df.dropna(subset=['Category'])
print(f"Classified {len(classified)} videos out of {len(df)}.")
if len(classified) > 0:
    print("\nCategory distribution:")
    print(classified['Category'].value_counts())
    print("\nTop 10 Subcategories:")
    print(classified['SubCategory'].value_counts().head(10))
