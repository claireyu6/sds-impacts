#!/usr/bin/env python3
"""
Fill / correct geographic fields in Human_Health.csv using spaCy + geonamescache.
- Always scans Title + Abstract (after removing copyright/licensee text).
- Updates if the extracted location is more specific than the existing one.
- Skips global terms (global, worldwide, etc.).
- Saves progress every 10 rows.
"""

import pandas as pd
import spacy
from geonamescache import GeonamesCache
import re
import os

# --- Configuration ---
from pathlib import Path as _Path
ROOT = _Path(__file__).resolve().parents[3]  # summer_26/ (paths updated 2026-10-29 after folder reorganization)

INPUT_CSV = str(ROOT / "scopus_lit_search/split_by_category/Human_Health.csv")
OUTPUT_CSV = str(ROOT / "scopus_lit_search/split_by_category/human_health_manual/Human_Health_geofilled.csv")

# --- Load spaCy model ---
try:
    nlp = spacy.load("en_core_web_sm")
except OSError:
    print("Downloading spaCy model...")
    spacy.cli.download("en_core_web_sm")
    nlp = spacy.load("en_core_web_sm")

# --- Load gazetteer ---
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

# --- Global terms to skip ---
GLOBAL_TERMS = ['global', 'worldwide', 'across the world', 'around the world', 'internationally']

# --- Helper functions ---
def clean_abstract(abstract):
    if not abstract or pd.isna(abstract):
        return abstract
    markers = ['licensee', 'copyright', '©', 'licensed under', 'this work is licensed']
    lower = abstract.lower()
    cut_idx = len(abstract)
    for marker in markers:
        pos = lower.find(marker)
        if pos != -1 and pos < cut_idx:
            cut_idx = pos
    if cut_idx < len(abstract):
        abstract = abstract[:cut_idx].strip()
    return abstract

def extract_locations(text):
    if not text or pd.isna(text):
        return []
    doc = nlp(text)
    return [ent.text for ent in doc.ents if ent.label_ in ("GPE", "LOC")]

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

def get_location_from_text(text):
    entities = extract_locations(text)
    if not entities:
        return None, None, None, None, None, 'None'
    for ent in entities:
        result = resolve_location(ent)
        if result:
            country, state, city, lat, lon = result
            if city:
                return country, state, city, lat, lon, 'City'
            elif country:
                return country, state, None, lat, lon, 'Country'
    return None, None, None, None, None, 'None'

def is_empty(val):
    return pd.isna(val) or val == '' or val == 'NaN'

def is_more_specific(current, new):
    """
    Determine if 'new' is more specific than 'current'.
    Resolution hierarchy: City > State > Country > None.
    """
    hierarchy = {'City': 3, 'State/Province': 2, 'Country': 1, 'None': 0}
    cur_res = current.get('Geographic_Resolution', 'None')
    if cur_res not in hierarchy:
        cur_res = 'None'
    new_res = new.get('Geographic_Resolution', 'None')
    if new_res not in hierarchy:
        new_res = 'None'
    return hierarchy.get(new_res, 0) > hierarchy.get(cur_res, 0)

# --- Main processing ---
def main():
    # Load input CSV
    df = pd.read_csv(INPUT_CSV, dtype=str, keep_default_na=False, engine='python')
    print(f"Loaded {len(df)} records from {INPUT_CSV}.")

    # If output exists, load it
    if os.path.exists(OUTPUT_CSV):
        df_out = pd.read_csv(OUTPUT_CSV, dtype=str, keep_default_na=False, engine='python')
        print(f"Loaded existing output ({len(df_out)} records). Will update when more specific.")
    else:
        df_out = df.copy()
        print("Creating new output file.")

    # Ensure required columns
    for col in ['Country', 'State_Province', 'City', 'Latitude', 'Longitude', 'Geographic_Resolution']:
        if col not in df_out.columns:
            df_out[col] = pd.NA

    total = len(df_out)
    updated = 0

    for idx in range(total):
        row = df_out.iloc[idx]

        # Clean abstract and combine with title
        abstract_raw = row.get('Abstract', '')
        abstract_clean = clean_abstract(abstract_raw)
        title = row.get('Title', '')
        text = f"{title} {abstract_clean}"

        # Skip global scope
        text_lower = text.lower()
        if any(term in text_lower for term in GLOBAL_TERMS):
            if is_empty(row['Geographic_Resolution']):
                df_out.at[idx, 'Geographic_Resolution'] = 'Global'
            if (idx + 1) % 10 == 0 or idx == total - 1:
                df_out.to_csv(OUTPUT_CSV, index=False)
                print(f"Progress saved: {idx+1}/{total}")
            continue

        # Extract location
        country, state, city, lat, lon, resolution = get_location_from_text(text)

        # Build current and new location dicts for comparison
        current_loc = {
            'Country': row['Country'],
            'State_Province': row['State_Province'],
            'City': row['City'],
            'Latitude': row['Latitude'],
            'Longitude': row['Longitude'],
            'Geographic_Resolution': row['Geographic_Resolution']
        }
        new_loc = {
            'Country': country,
            'State_Province': state,
            'City': city,
            'Latitude': str(lat) if lat is not None else None,
            'Longitude': str(lon) if lon is not None else None,
            'Geographic_Resolution': resolution
        }

        # If new location is more specific, update
        if is_more_specific(current_loc, new_loc):
            if not is_empty(new_loc['Country']) and country:
                df_out.at[idx, 'Country'] = country
            if not is_empty(new_loc['State_Province']) and state:
                df_out.at[idx, 'State_Province'] = state
            if not is_empty(new_loc['City']) and city:
                df_out.at[idx, 'City'] = city
            if new_loc['Latitude'] and lat is not None:
                df_out.at[idx, 'Latitude'] = new_loc['Latitude']
            if new_loc['Longitude'] and lon is not None:
                df_out.at[idx, 'Longitude'] = new_loc['Longitude']
            if new_loc['Geographic_Resolution']:
                df_out.at[idx, 'Geographic_Resolution'] = new_loc['Geographic_Resolution']
            updated += 1
        elif is_empty(current_loc['Geographic_Resolution']) and resolution != 'None':
            # If current has no resolution but we found something, fill it
            df_out.at[idx, 'Geographic_Resolution'] = resolution
            if country and is_empty(current_loc['Country']):
                df_out.at[idx, 'Country'] = country
            if city and is_empty(current_loc['City']):
                df_out.at[idx, 'City'] = city
                df_out.at[idx, 'Latitude'] = str(lat) if lat else None
                df_out.at[idx, 'Longitude'] = str(lon) if lon else None
            updated += 1

        # Save progress every 10 rows
        if (idx + 1) % 10 == 0 or idx == total - 1:
            df_out.to_csv(OUTPUT_CSV, index=False)
            print(f"Progress saved: {idx+1}/{total}")

    print("\n✅ Geolocation update complete.")
    print(f"Updated rows: {updated}")
    print(f"Output saved to {OUTPUT_CSV}")

if __name__ == "__main__":
    main()
