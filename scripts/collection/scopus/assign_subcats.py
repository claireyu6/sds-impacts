#!/usr/bin/env python3
"""
Assign Category and SubCategory to georeferenced_impacts_extended.csv
using flexible but strict matching (whole‑word for single‑word phrases,
all significant words for multi‑word phrases).
"""

import pandas as pd
import re

# --- Configuration ---
from pathlib import Path as _Path
ROOT = _Path(__file__).resolve().parents[3]  # summer_26/ (paths updated 2026-10-29 after folder reorganization)

INPUT_CSV = str(ROOT / "scopus_lit_search/georeferenced_impacts_extended.csv")
OUTPUT_CSV = str(ROOT / "scopus_lit_search/georeferenced_impacts_classified.csv")

# --- Complete mapping (Category, Subcategory, Phrase) ---
MAPPING = [
    # Human Health
    ("Human Health", "Respiratory Health", "Asthma exacerbation"),
    ("Human Health", "Respiratory Health", "COPD exacerbation"),
    ("Human Health", "Respiratory Health", "Chronic bronchitis"),
    ("Human Health", "Respiratory Health", "Acute bronchitis"),
    ("Human Health", "Respiratory Health", "Dyspnoea (difficulty breathing)"),
    ("Human Health", "Respiratory Health", "Chronic cough and wheeze"),
    ("Human Health", "Respiratory Health", "Respiratory hospitalization"),
    ("Human Health", "Respiratory Health", "Fever and respiratory stress"),
    ("Human Health", "Respiratory Health", "Inflammatory lung injury"),
    ("Human Health", "Respiratory Health", "Hypersensitivity pneumonitis"),
    ("Human Health", "Respiratory Health", "Allergic bronchopulmonary aspergillosis"),
    ("Human Health", "Respiratory Health", "Organic Dust Toxic Syndrome (ODTS)"),
    ("Human Health", "Respiratory Health", "Silicate pneumonitis"),
    ("Human Health", "Allergic and Irritation Outcomes", "Eye irritation"),
    ("Human Health", "Allergic and Irritation Outcomes", "Nasal irritation"),
    ("Human Health", "Allergic and Irritation Outcomes", "Rhinitis"),
    ("Human Health", "Allergic and Irritation Outcomes", "Allergies"),
    ("Human Health", "Cardiovascular Health", "Acute cardiovascular events"),
    ("Human Health", "Cardiovascular Health", "Cardiovascular hospitalization"),
    ("Human Health", "Cardiovascular Health", "Cardiovascular mortality"),
    ("Human Health", "Cardiovascular Health", "Kawasaki disease"),
    ("Human Health", "Infectious Disease and Bioaerosols", "Microorganisms/aerobiome"),
    ("Human Health", "Infectious Disease and Bioaerosols", "Valley fever (Coccidioidomycosis)"),
    ("Human Health", "Infectious Disease and Bioaerosols", "Meningitis"),
    ("Human Health", "Infectious Disease and Bioaerosols", "Hantavirus pulmonary syndrome"),
    ("Human Health", "Infectious Disease and Bioaerosols", "Rickettsial diseases"),
    ("Human Health", "Infectious Disease and Bioaerosols", "Influenza transmission"),
    ("Human Health", "Infectious Disease and Bioaerosols", "Enteric virus transmission"),
    ("Human Health", "Infectious Disease and Bioaerosols", "COVID-19 associations"),
    ("Human Health", "Infectious Disease and Bioaerosols", "Antibiotic resistance transport"),
    ("Human Health", "Maternal and Developmental Health", "Preterm birth"),
    ("Human Health", "Maternal and Developmental Health", "Low birth weight"),
    ("Human Health", "Maternal and Developmental Health", "Neonatal mortality"),
    ("Human Health", "Maternal and Developmental Health", "Neurological development impacts"),
    ("Human Health", "Toxic and Environmental Exposures", "Microplastic exposure"),
    ("Human Health", "Toxic and Environmental Exposures", "Radioactive contamination exposure"),
    ("Human Health", "Toxic and Environmental Exposures", "Cyanotoxin exposure"),
    ("Human Health", "Mortality and Injury", "Premature mortality"),
    ("Human Health", "Mortality and Injury", "Traffic fatalities"),
    ("Human Health", "Child Health", "Indoor school air quality impacts"),
    # Animal Health
    ("Animal Health", "Livestock Health", "Livestock respiratory disease"),
    ("Animal Health", "Livestock Health", "Livestock mortality"),
    ("Animal Health", "Livestock Health", "Foot-and-mouth disease transport"),
    ("Animal Health", "Livestock Health", "Avian influenza transmission"),
    ("Animal Health", "Companion Animal Health", "Valley fever in companion animals"),
    ("Animal Health", "Wildlife Health", "Valley fever in wildlife"),
    ("Animal Health", "Wildlife Health", "Marine mammal disease impacts"),
    ("Animal Health", "Wildlife Health", "Large scale animal effect"),
    ("Animal Health", "Wildlife Health", "Bioaccumulation of air pollutants"),
    ("Animal Health", "Wildlife Health", "Heavy metal contamination"),
    ("Animal Health", "Wildlife Health", "Microplastic exposure"),
    ("Animal Health", "Wildlife Health", "Cyanotoxin exposure"),
    # Ecosystem Health
    ("Ecosystem Health", "Aquatic Ecosystems", "Harmful algal blooms"),
    ("Ecosystem Health", "Aquatic Ecosystems", "Lake eutrophication"),
    ("Ecosystem Health", "Aquatic Ecosystems", "Water quality degradation"),
    ("Ecosystem Health", "Aquatic Ecosystems", "Vibrio blooms"),
    ("Ecosystem Health", "Marine Ecosystems", "Coral disease and degradation"),
    ("Ecosystem Health", "Marine Ecosystems", "Increased phytoplankton biomass"),
    ("Ecosystem Health", "Marine Ecosystems", "Diazotroph growth"),
    ("Ecosystem Health", "Marine Ecosystems", "Marine community composition change"),
    ("Ecosystem Health", "Marine Ecosystems", "Ocean fertilization"),
    ("Ecosystem Health", "Marine Ecosystems", "Ocean carbon sequestration enhancement"),
    ("Ecosystem Health", "Terrestrial Ecosystems", "Forest fertilization"),
    ("Ecosystem Health", "Terrestrial Ecosystems", "Soil fertilization"),
    ("Ecosystem Health", "Terrestrial Ecosystems", "Soil degradation"),
    ("Ecosystem Health", "Terrestrial Ecosystems", "Habitat degradation"),
    ("Ecosystem Health", "Terrestrial Ecosystems", "Biodiversity impacts"),
    ("Ecosystem Health", "Terrestrial Ecosystems", "Pollinator contamination"),
    ("Ecosystem Health", "Contaminant Deposition", "Heavy metal deposition"),
    ("Ecosystem Health", "Contaminant Deposition", "Organic pollutant deposition"),
    ("Ecosystem Health", "Contaminant Deposition", "Microplastic deposition"),
    ("Ecosystem Health", "Contaminant Deposition", "Radioisotope deposition"),
    ("Ecosystem Health", "Contaminant Deposition", "Pathogenic microorganism transport"),
    ("Ecosystem Health", "Cryosphere Impacts", "Snow darkening"),
    ("Ecosystem Health", "Cryosphere Impacts", "Accelerated snow melt"),
    ("Ecosystem Health", "Cryosphere Impacts", "Accelerated ice melt"),
    ("Ecosystem Health", "Weather and Climate", "Accelerated storms"),
    ("Ecosystem Health", "Weather and Climate", "Increased precipitation"),
    ("Ecosystem Health", "Weather and Climate", "Intense drought"),
    # Transportation and Safety
    ("Transportation and Safety", "Road Transportation", "Vehicle crashes"),
    ("Transportation and Safety", "Road Transportation", "Chain-collision events"),
    ("Transportation and Safety", "Road Transportation", "Road closures"),
    ("Transportation and Safety", "Road Transportation", "Visibility hazards"),
    ("Transportation and Safety", "Road Transportation", "Driver disorientation"),
    ("Transportation and Safety", "Road Transportation", "Reduced pavement traction"),
    ("Transportation and Safety", "Aviation", "Flight delays"),
    ("Transportation and Safety", "Aviation", "Flight cancellations"),
    ("Transportation and Safety", "Aviation", "Flight rerouting"),
    ("Transportation and Safety", "Aviation", "Brownout incidents"),
    ("Transportation and Safety", "Aviation", "Aircraft engine damage"),
    ("Transportation and Safety", "Aviation", "Pitot-static tube blockage"),
    ("Transportation and Safety", "Aviation", "Aircraft surface damage"),
    ("Transportation and Safety", "Marine Transportation", "Navigation disruption"),
    ("Transportation and Safety", "Marine Transportation", "Reduced marine visibility"),
    ("Transportation and Safety", "Rail Transportation", "Train delays"),
    ("Transportation and Safety", "Rail Transportation", "Rail rerouting"),
    ("Transportation and Safety", "Rail Transportation", "Derailments"),
    # Agriculture and Food Systems
    ("Agriculture and Food Systems", "Crop Production", "Crop yield reduction"),
    ("Agriculture and Food Systems", "Crop Production", "Crop burial"),
    ("Agriculture and Food Systems", "Crop Production", "Physical crop damage"),
    ("Agriculture and Food Systems", "Crop Production", "Soil erosion"),
    ("Agriculture and Food Systems", "Crop Production", "Drought stress enhancement"),
    ("Agriculture and Food Systems", "Plant Disease", "Wheat rust"),
    ("Agriculture and Food Systems", "Plant Disease", "Soybean rust"),
    ("Agriculture and Food Systems", "Plant Disease", "Coffee leaf rust"),
    ("Agriculture and Food Systems", "Plant Disease", "Tobacco blue mold"),
    ("Agriculture and Food Systems", "Plant Disease", "Potato blackleg disease"),
    ("Agriculture and Food Systems", "Plant Disease", "Bacterial crop infections"),
    ("Agriculture and Food Systems", "Food Safety", "Food contamination"),
    ("Agriculture and Food Systems", "Food Safety", "Salmonella contamination"),
    ("Agriculture and Food Systems", "Food Safety", "Foodborne pathogen dispersal"),
    ("Agriculture and Food Systems", "Livestock Production", "Livestock disease"),
    ("Agriculture and Food Systems", "Livestock Production", "Livestock mortality"),
    ("Agriculture and Food Systems", "Agricultural Worker Health", "Dust-associated respiratory disease"),
    ("Agriculture and Food Systems", "Agricultural Worker Health", "Pneumoconiosis"),
    ("Agriculture and Food Systems", "Agricultural Worker Health", "Endotoxin exposure"),
    ("Agriculture and Food Systems", "Agricultural Worker Health", "Lung pathology"),
    ("Agriculture and Food Systems", "Pollinators and Beekeeping", "Honey contamination"),
    ("Agriculture and Food Systems", "Pollinators and Beekeeping", "Heavy metal accumulation in bees"),
    # Infrastructure and Energy
    ("Infrastructure and Energy", "Energy Systems", "Solar energy generation loss"),
    ("Infrastructure and Energy", "Energy Systems", "Electricity outages"),
    ("Infrastructure and Energy", "Energy Systems", "Wind energy disruption"),
    ("Infrastructure and Energy", "Buildings and Infrastructure", "Structural deterioration"),
    ("Infrastructure and Energy", "Buildings and Infrastructure", "Dust accumulation damage"),
    ("Infrastructure and Energy", "Water Infrastructure", "Irrigation canal burial"),
    ("Infrastructure and Energy", "Water Infrastructure", "Water infrastructure impairment"),
    ("Infrastructure and Energy", "Tourism and Heritage Infrastructure", "Cultural heritage deterioration"),
    ("Infrastructure and Energy", "Tourism and Heritage Infrastructure", "Tourism infrastructure damage"),
    # Socioeconomic Impacts
    ("Socioeconomic Impacts", "Economic Costs", "Direct economic losses"),
    ("Socioeconomic Impacts", "Economic Costs", "Indirect economic losses"),
    ("Socioeconomic Impacts", "Economic Costs", "Welfare losses from premature mortality"),
    ("Socioeconomic Impacts", "Economic Costs", "Decreased property values"),
    ("Socioeconomic Impacts", "Economic Costs", "Household cleaning costs"),
    ("Socioeconomic Impacts", "Economic Costs", "Commerce disruption"),
    ("Socioeconomic Impacts", "Economic Costs", "Manufacturing disruption"),
    ("Socioeconomic Impacts", "Labor and Productivity", "Labor productivity losses"),
    ("Socioeconomic Impacts", "Labor and Productivity", "Outdoor work disruption"),
    ("Socioeconomic Impacts", "Public Services", "Emergency response burden"),
    ("Socioeconomic Impacts", "Public Services", "Public transportation disruption"),
    ("Socioeconomic Impacts", "Community and Well-Being", "Event cancellations"),
    ("Socioeconomic Impacts", "Community and Well-Being", "Psychological distress"),
    ("Socioeconomic Impacts", "Community and Well-Being", "Positive aesthetic/scenic experiences"),
    ("Socioeconomic Impacts", "Environmental Justice", "Disproportionate impacts on vulnerable populations"),
    ("Socioeconomic Impacts", "Environmental Justice", "Rural community impacts"),
    ("Socioeconomic Impacts", "Environmental Justice", "Outdoor worker impacts"),
    ("Socioeconomic Impacts", "Environmental Justice", "Mining-community impacts"),
]

# --- Build phrase list (skip catch‑all categories) ---
phrases = []
for cat, sub, phrase in MAPPING:
    if sub in ["Other Health", "Multi Health"]:
        continue
    phrase_lower = phrase.lower()
    # Extract significant words (length >= 3, alphanumeric + hyphen/apostrophe)
    words = set(re.findall(r"[a-z0-9\-']+", phrase_lower))
    significant = {w for w in words if len(w) >= 3}
    phrases.append((cat, sub, phrase_lower, significant))

# Sort: more specific phrases first (more significant words)
phrases.sort(key=lambda x: len(x[3]), reverse=True)

# --- Matching function ---
def matches_phrase(text_lower, phrase_lower, significant_words):
    """
    For multi-word phrases: check if all significant words appear.
    For single-word phrases: require whole-word match (word boundaries).
    """
    if len(significant_words) > 1:
        text_words = set(re.findall(r"[a-z0-9\-']+", text_lower))
        return significant_words.issubset(text_words)
    else:
        # Single word – whole-word match only
        return re.search(r'\b' + re.escape(phrase_lower) + r'\b', text_lower) is not None

def classify_record(text):
    if not text or pd.isna(text):
        return None, None
    text_lower = text.lower()
    for cat, sub, phrase_lower, words in phrases:
        if matches_phrase(text_lower, phrase_lower, words):
            return cat, sub
    return None, None

# --- Main ---
def main():
    print("Loading data...")
    df = pd.read_csv(INPUT_CSV, dtype=str, keep_default_na=False, engine='python')
    print(f"Loaded {len(df)} records.")

    df['_text'] = df['Title'].fillna('') + ' ' + df['Abstract'].fillna('')

    print("Classifying records...")
    results = df['_text'].apply(classify_record)
    df['Category'] = results.apply(lambda x: x[0] if x else None)
    df['SubCategory'] = results.apply(lambda x: x[1] if x else None)

    df.drop(columns=['_text'], inplace=True)

    # Distribution
    print("\nSubCategory distribution:")
    counts = df['SubCategory'].value_counts()
    print(counts)
    print(f"\nTotal classified: {counts.sum()}")
    print(f"Unclassified: {df['SubCategory'].isna().sum()}")

    # Show a few unclassified titles for diagnostics
    unclassified = df[df['SubCategory'].isna()]
    if len(unclassified) > 0:
        print("\nSample of unclassified records (showing Title):")
        print(unclassified['Title'].head(5))

    df.to_csv(OUTPUT_CSV, index=False)
    print(f"\n✅ Saved to {OUTPUT_CSV}")

if __name__ == "__main__":
    main()
