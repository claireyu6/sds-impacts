"""
Table 1. Societal and environmental impacts of sand and dust storms, by country.

Classifies each meta-CSV record into one or more "specific impacts" (finer
grained than the existing category/subcategory fields) using a keyword
taxonomy refined from the actual title text in the database, then aggregates
to a country x specific-impact matrix with a confidence symbol per cell,
based on which source types report it:
  * = confirmed        -- literature (Scopus) AND a non-literature source both report it
  # = literature-only   -- peer-reviewed literature reports it, nothing else does
  $ = suspected         -- only non-literature sources (ReliefWeb/GDELT/YouTube/TikTok) report it
  blank = not reported

Output: summer_26/database/table1_impacts_by_country.xlsx
"""
import csv, collections, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
META_CSV = os.path.join(HERE, '..', 'database', 'sds_impacts_meta_deduped_v2.csv')
OUT_XLSX = os.path.join(HERE, '..', 'database', 'table1_impacts_by_country.xlsx')
CACHE_DIR = os.path.join(HERE, '_cache')

# non-country geographic labels present in the `country` field -- excluded
# from the per-country table (each row still counts toward totals elsewhere)
NON_COUNTRY = {'Africa', 'Aral Sea', 'Caribbean', 'Gulf Coast', 'Middle East',
               'North Africa', 'North Atlantic'}

# =========================================================================
# Specific-impact taxonomy: (category, subcategory) -> [(label, [keywords])]
# Keywords are lowercase substrings matched against the row's title. A row
# can match more than one specific impact. Refined from the full set of
# ~1650 unique titles in the database (see _cache/titles_by_subcat.txt).
# =========================================================================
TAXONOMY = {
    ("Human Health", "Respiratory Health"): [
        ("Asthma exacerbation", ["asthma"]),
        ("COPD exacerbation", ["copd", "chronic obstructive"]),
        ("Chronic bronchitis", ["chronic bronchitis"]),
        ("Acute bronchitis", ["acute bronchitis", "bronchitis"]),
        ("Dyspnoea (difficulty breathing)", ["dyspnoea", "dyspnea", "breathlessness", "difficulty breathing"]),
        ("Chronic cough and wheeze", ["wheeze", "cough"]),
        ("Respiratory hospitalization", ["hospital", "emergency room", "emergency department",
            "clinic visit", "icu", "intensive care", "rush", "dozens hospitalised"]),
        ("Fever and respiratory stress", ["fever"]),
        ("Inflammatory lung injury", ["lung inflammation", "lung injury", "pulmonary inflammation",
            "airway inflammation", "alveolar", "lung cell", "bronchial epithelial", "epithelial cell"]),
        ("Hypersensitivity pneumonitis", ["hypersensitivity pneumonitis"]),
        ("Allergic bronchopulmonary aspergillosis", ["aspergillosis"]),
        ("Organic Dust Toxic Syndrome (ODTS)", ["organic dust toxic syndrome", "odts"]),
        ("Silicate pneumonitis / silicosis", ["silicosis", "silicate pneumonitis", "pneumoconiosis", "silica"]),
        ("Reduced lung function", ["lung function", "pulmonary function", "spirometry", "exhaled nitric oxide"]),
        ("Respiratory mortality", ["respiratory mortality", "respiratory death"]),
        ("General respiratory illness / air pollution health effects", ["respiratory", "pulmonary", "pm10",
            "pm2.5", "air quality", "air pollution", "particulate matter", "sinusitis", "lung",
            "health effect", "health risk", "health impact"]),
    ],
    ("Human Health", "Allergic and Irritation Outcomes"): [
        ("Eye irritation", ["eye irritation", "keratoconjunctivitis", "dry eye", "conjunctivitis"]),
        ("Nasal irritation", ["nasal irritation", "nasal"]),
        ("Rhinitis", ["rhinitis", "rhino-conjunctivitis", "rhinoconjunctivitis"]),
        ("Allergies", ["allerg", "pollen", "aeroallergen", "fungal spore", "bio-aerosol", "bioaerosol"]),
    ],
    ("Human Health", "Cardiovascular Health"): [
        ("Acute cardiovascular events", ["myocardial infarction", "acute coronary", "stroke",
            "cardiac arrest", "heart attack", "heart failure", "coronary syndrome"]),
        ("Cardiovascular hospitalization", ["hospital", "emergency room", "emergency department",
            "emergency admission", "emergency dispatch", "clinic visit", "dispatch"]),
        ("Cardiovascular mortality", ["mortality", "cause-specific"]),
        ("Kawasaki disease", ["kawasaki"]),
        ("Cardiovascular biomarkers (mechanistic)", ["biomarker", "blood lipid", "blood pressure",
            "coagulation", "hypertensive"]),
        ("General cardiovascular health effects", ["cardiovascular", "cardiopulmonary", "cardiometabolic",
            "heart", "ischemic", "circulatory", "pm10", "pm2.5", "particulate matter", "air pollution"]),
    ],
    ("Human Health", "Infectious Disease and Bioaerosols"): [
        ("Valley fever (coccidioidomycosis)", ["coccidioidomycosis", "valley fever", "coccidioid"]),
        ("Meningitis", ["meningit"]),
        ("Hantavirus pulmonary syndrome", ["hantavirus"]),
        ("Rickettsial diseases", ["rickett"]),
        ("Influenza transmission", ["influenza", "h5n1", "avian flu"]),
        ("Enteric virus transmission", ["enteric virus"]),
        ("COVID-19 associations", ["covid", "coronavirus", "sars-cov-2"]),
        ("Antibiotic resistance transport", ["antibiotic resistance", "resistance gene"]),
        ("Tuberculosis", ["tuberculosis", "mycobacteri"]),
        ("Microorganism/aerobiome transport (general)", ["bacteria", "bacterial", "fungi", "fungal",
            "microb", "aerobiome", "bioaerosol", "spore", "pathogen", "archaea", "mycobiome", "protozoa",
            "infectious disease", "amoebae", "virus", "viral", "biofilm"]),
    ],
    ("Human Health", "Toxic and Environmental Exposures"): [
        ("Microplastic exposure", ["microplastic", "microfiber"]),
        ("Radioactive contamination exposure", ["radioactiv", "radionuclide", "cesium", "plutonium",
            "thorium", "137cs", "radiolog", "norm"]),
        ("Cyanotoxin exposure", ["cyanotoxin"]),
        ("Heavy metal exposure", ["heavy metal", "toxic element", "trace element", "potentially toxic",
            "mercury", "metal contamination", "metal pollution"]),
        ("Genotoxicity / DNA damage (mechanistic)", ["genotox", "dna damage", "micronucle",
            "chromosome aberration", "dna methylation"]),
        ("Oxidative stress biomarkers (mechanistic)", ["oxidative stress", "oxidative potential",
            "free radical", "reactive oxygen species"]),
        ("PAH / organic pollutant exposure", ["polycyclic aromatic", " pah", "organochlorine",
            "polychlorinated", "pfas", "perfluoro", "pesticide"]),
        ("General particulate-matter toxicity / health risk (unspecified)", ["toxic", "toxicity", "pm10",
            "pm2.5", "particulate matter", "chemical composition", "health risk", "health impact",
            "health effect", "air pollution", "air quality", "hazardous element", "exposure"]),
    ],
    ("Human Health", "Mortality and Injury"): [
        ("Traffic fatalities", ["crash", "pileup", "pile-up", "collision", "vehicle accident",
            "car accident", "vehicle crash"]),
        ("Structural collapse fatalities/injuries", ["billboard collapse", "building collapse",
            "wall collapse", "wrecks home", "roof collapse"]),
        ("Premature / all-cause mortality", ["mortality", "died", "dead ", "death", "fatalit",
            "killed", "killing", "kills", "succumb", "years of life lost", "ex-gratia", "victims"]),
        ("General mortality/injury health burden (unspecified)", ["health effect", "health impact",
            "health risk", "burden", "epidemiologic", "pm10", "pm2.5", "particulate", "air quality",
            "situation report", "dust storm (", "flash of"]),
    ],
    ("Human Health", "Other Health"): [
        ("Other health impacts (not elsewhere classified)", []),
    ],
    ("Human Health", "Maternal and Developmental Health"): [
        ("Preterm birth", ["preterm", "premature birth", "premature delivery", "preterm delivery"]),
        ("Low birth weight", ["birth weight", "small for gestational"]),
        ("Neonatal mortality", ["neonatal mortality"]),
        ("Miscarriage / pregnancy complications", ["spontaneous abortion", "miscarriage", "toxemia of pregnancy"]),
        ("Neurological/cognitive development impacts", ["cognitive", "neurodevelopment", "functional disability",
            "longevity", "type 1 diabetes in offspring"]),
    ],
    ("Animal Health", "Livestock Health"): [
        ("Livestock respiratory disease", ["respiratory organs", "dust pneumonia", "pneumonia"]),
        ("Q fever (Coxiella burnetii) in livestock", ["q fever", "coxiella"]),
        ("Foot-and-mouth disease transport", ["foot-and-mouth", "foot and mouth"]),
        ("Avian influenza transmission (poultry)", ["avian influenza", "h5n1"]),
        ("Livestock production/welfare impacts", ["laying hen", "egg", "temperature fluctuation",
            "livestock", "abortion", "seroprevalence"]),
        ("Livestock mortality", ["mortality", "death"]),
    ],
    ("Animal Health", "Companion Animal Health"): [
        ("Valley fever in companion animals", ["coccidioidomycosis", "valley fever"]),
        ("Zoonotic parasitic infections", ["helminth", "zoonotic", "parasit"]),
    ],
    ("Animal Health", "Wildlife Health"): [
        ("Valley fever in wildlife", ["coccidioidomycosis", "valley fever"]),
        ("Marine mammal disease impacts", ["domoic acid", "cetacean", "stranding"]),
        ("Avian influenza in wild birds", ["avian influenza", "h5n1"]),
        ("Bioaccumulation of air pollutants", ["bioaccumulation"]),
        ("Heavy metal contamination", ["heavy metal"]),
        ("Microplastic exposure", ["microplastic"]),
        ("Cyanotoxin exposure", ["cyanotoxin"]),
        ("Wildlife mortality/breeding impacts", ["mortality", "breeding", "skin disease", "eye"]),
    ],
    ("Ecosystem Health", "Aquatic Ecosystems"): [
        ("Harmful algal blooms", ["algal bloom", "harmful algal"]),
        ("Lake eutrophication", ["eutrophication"]),
        ("Water quality degradation", ["water quality"]),
        ("Vibrio blooms", ["vibrio"]),
        ("Aquatic organism toxicity (genotoxic/oxidative)", ["genotoxic", "oxidative stress"]),
        ("Wetland degradation", ["wetland"]),
        ("General aquatic-ecosystem effects (unspecified)", ["lake", "aquatic", "freshwater", "microinvertebrate",
            "limnetic"]),
    ],
    ("Ecosystem Health", "Marine Ecosystems"): [
        ("Coral disease and degradation", ["coral"]),
        ("Increased phytoplankton biomass / blooms", ["phytoplankton", "chlorophyll", "bloom", "diatom",
            "cyanobacteri", "trichodesmium", "diazotroph"]),
        ("Ocean fertilization / iron supply", ["fertiliz", "iron", "nutrient"]),
        ("Marine community composition change", ["community structure", "community composition",
            "microbial community", "bacterioplankton"]),
        ("Ocean carbon sequestration enhancement", ["carbon sequestration", "carbon pump", "carbon biomass"]),
        ("General marine-ecosystem effects (unspecified)", ["marine", "ocean", "sea ", "seawater",
            "aeolian", "biogeochemistry", "aerosol", "airborne micro"]),
    ],
    ("Ecosystem Health", "Terrestrial Ecosystems"): [
        ("Forest fertilization", ["forest"]),
        ("Soil fertilization", ["soil nutrient", "foliar uptake", "phosphorus"]),
        ("Soil degradation", ["soil degradation", "soil erosion", "desertification"]),
        ("Habitat degradation", ["habitat degradation"]),
        ("Biodiversity impacts", ["biodiversity"]),
        ("Pollinator contamination", ["pollinator", "bee"]),
        ("Radionuclide deposition to soil", ["radionuclide", "cesium", "137cs", "plutonium", "thorium",
            "radioactiv"]),
        ("General terrestrial-ecosystem effects (unspecified)", ["ecosystem", "arid", "dryland", "vegetation",
            "lichen", "plant", "dust deposition", "nutrient", "chemical composition"]),
    ],
    ("Transportation and Safety", "Road Transportation"): [
        ("Vehicle crashes", ["crash", "pileup", "pile-up", "collision", "vehicle accident", "accident"]),
        ("Chain-collision events", ["chain-reaction", "chain reaction", "multi-vehicle", "multi - vehicle",
            "20-vehicle", "20 - vehicle", "29-vehicle", "29 - vehicle", "-car crash", "- car crash"]),
        ("Road closures", ["road closure", "highway closed", "closed", "shut down", "shuts down"]),
        ("Visibility hazards", ["visibility", "whiteout", "blinding"]),
        ("Driver disorientation", ["stranded", "wrong way", "disorientation"]),
        ("Reduced pavement traction", ["traction", "sand-covered road"]),
        ("General driving hazard / advisory content (unspecified)", ["driv", "traffic", "highway",
            "road", "motorist", "havoc", "freeway", "trees uprooted"]),
    ],
    ("Transportation and Safety", "Aviation"): [
        ("Flight delays", ["flight delay", "delayed flight"]),
        ("Flight cancellations", ["flight cancel", "cancelled as sandstorm", "flights cancel", "grounds flight"]),
        ("Flight rerouting", ["diverted", "reroute", "aborts landing", "emergency landing"]),
        ("Brownout incidents", ["brownout"]),
        ("Aircraft engine damage", ["engine ingestion", "engine dust", "engine damage", "turbine blade"]),
        ("Pitot-static tube blockage", ["pitot"]),
        ("Aircraft surface damage", ["aircraft surface", "airframe"]),
        ("Airport closures", ["airport closure", "authorities close airports", "airport closed"]),
        ("General aviation hazard (unspecified)", ["aviation", "aircraft", "aeolian dust as a transport",
            "flight", "airport", "helicopter", "pilot", "plane"]),
    ],
    ("Transportation and Safety", "Marine Transportation"): [
        ("Navigation disruption", ["navigation", "port closure"]),
        ("Reduced marine visibility", ["visibility"]),
    ],
    ("Transportation and Safety", "Rail Transportation"): [
        ("Train delays", ["delay", "snag", "services affected"]),
        ("Rail rerouting", ["reroute"]),
        ("Derailments", ["derail"]),
        ("Track/ballast damage", ["ballast", "track", "railway hazard"]),
    ],
    ("Agriculture and Food Systems", "Crop Production"): [
        ("Crop yield reduction", ["yield", "crop loss"]),
        ("Crop burial", ["burial", "buried", "buries"]),
        ("Physical crop damage", ["crop damage", "damages mango", "damaged mango"]),
        ("Soil erosion", ["soil erosion", "wind erosion", "farmland erosion"]),
        ("Drought stress enhancement", ["drought"]),
        ("Soil/foliar nutrient enhancement (positive)", ["foliar uptake", "phosphorus", "nutrient"]),
        ("General agricultural impacts (unspecified)", ["agricultur", "farmland", "farm", "crop",
            "tillage", "food security", "land-use", "cultivat"]),
    ],
    ("Agriculture and Food Systems", "Plant Disease"): [
        ("Wheat rust", ["wheat rust"]),
        ("Soybean rust", ["soybean rust"]),
        ("Coffee leaf rust", ["coffee leaf rust"]),
        ("Tobacco blue mold", ["blue mold"]),
        ("Potato blackleg disease", ["blackleg"]),
        ("Alternaria blight", ["alternaria"]),
        ("Bacterial/fungal crop infections (general)", ["pathogenicity", "fungal", "bacterial infection"]),
    ],
    ("Agriculture and Food Systems", "Food Safety"): [
        ("Food contamination", ["contamination", "trace element"]),
        ("Salmonella contamination", ["salmonella"]),
        ("Foodborne pathogen dispersal", ["foodborne", "pathogen"]),
        ("Heavy metal contamination in food", ["heavy metal"]),
    ],
    ("Agriculture and Food Systems", "Agricultural Worker Health"): [
        ("Economic stability and access to healthcare", ["healthcare", "vulnerability", "resilience"]),
        ("Dust-associated respiratory disease", ["respiratory"]),
        ("Toxins exposure", ["toxin", "toxic"]),
        ("Farm income/livelihood impacts", ["income", "livelihood", "farming practice"]),
    ],
    ("Infrastructure and Energy", "Energy Systems"): [
        ("Solar/PV soiling and performance loss", ["solar", "photovoltaic", "pv ", " pv", "soiling"]),
        ("Electricity outages", ["power outage", "without power", "lose power", "power supply",
            "knock out power", "knocking out power", "power restored", "power poles"]),
        ("Wind energy disruption", ["wind turbine", "wind energy"]),
    ],
    ("Infrastructure and Energy", "Buildings and Infrastructure"): [
        ("Structural deterioration", ["deterioration", "thermal performance", "aging"]),
        ("Dust accumulation damage", ["dust accumulation", "hvac", "filter"]),
        ("Structural damage from storm-force winds/sand burial", ["buries", "swallow", "collapse", "destroyed",
            "damage to building", "buried", "damage", "damaged", "wrecks"]),
        ("General building/infrastructure impact (unspecified)", ["building", "infrastructure", "trees uprooted"]),
    ],
    ("Infrastructure and Energy", "Tourism and Heritage Infrastructure"): [
        ("Cultural heritage deterioration", ["heritage", "taj mahal", "dome"]),
        ("Tourism infrastructure damage", ["tourism"]),
    ],
    ("Socioeconomic Impacts", "Economic Costs"): [
        ("Direct economic losses", ["economic loss", "economic impact", "gdp loss", "economic cost"]),
        ("Indirect economic losses", ["indirect"]),
        ("Welfare losses from premature mortality", ["welfare loss"]),
        ("Decreased property values", ["property value"]),
        ("Household cleaning costs", ["cleaning cost"]),
        ("Commerce disruption", ["commerce", "book fair", "suspended"]),
        ("Manufacturing disruption", ["manufactur"]),
        ("Oil and gas sector economic impact", ["oil sector", "oil and gas", "oil industry"]),
        ("General economic impact (unspecified)", ["economic", "socioeconomic", "gdp", "sand and dust storm",
            "sand & dust storm", "fact sheet"]),
    ],
    ("Socioeconomic Impacts", "Public Services"): [
        ("Emergency response burden", ["emergency", "alert"]),
        ("Public transportation disruption", ["public transport"]),
        ("Humanitarian/disaster relief response", ["dref", "world vision", "ircs", "relief", "evacuate"]),
        ("Health system preparedness", ["preparedness", "health system", "stakeholders", "policymaking"]),
    ],
    ("Socioeconomic Impacts", "Community and Well-Being"): [
        ("Event cancellations", ["cancel", "suspended", "ruin"]),
        ("Psychological distress", ["psycholog", "mental health", "distress"]),
        ("Positive aesthetic/scenic experiences", ["sunset", "beautiful"]),
        ("Displacement/evacuation impacts", ["refugee", "camp", "displaced", "evacuate"]),
        ("General community disruption (unspecified)", ["community", "resident", "daily life", "public",
            "green space", "gathering", "geopolitical", "migration"]),
    ],
    ("Socioeconomic Impacts", "Environmental Justice"): [
        ("Disproportionate impacts on vulnerable populations", ["vulnerab", "injustice"]),
        ("Rural community impacts", ["rural"]),
        ("Outdoor worker impacts", ["outdoor worker"]),
        ("Mining-community impacts", ["mining"]),
    ],
    ("Socioeconomic Impacts", "Education"): [
        ("School closures", ["school"]),
    ],
}

CATEGORY_ORDER = [
    "Human Health", "Animal Health", "Ecosystem Health", "Transportation and Safety",
    "Agriculture and Food Systems", "Infrastructure and Energy", "Socioeconomic Impacts",
]

# Confidence is source-composition based, not language-based:
#   Literature (Scopus) is treated as the peer-reviewed baseline.
#   * = confirmed  -- literature AND at least one non-literature source both report it
#   # = literature-only -- peer-reviewed, but no independent real-world corroboration
#   $ = suspected  -- only news/reports/social media report it; literature does not
SOURCE_GROUP = {
    'Scopus': 'Literature', 'ReliefWeb': 'Non-literature', 'GDELT': 'Non-literature',
    'YouTube': 'Non-literature', 'TikTok': 'Non-literature',
}

def classify_impacts(category, subcategory, title):
    key = (category, subcategory)
    impacts = TAXONOMY.get(key)
    if not impacts:
        return [f'Other/unspecified ({subcategory})']
    t = title.lower()
    matched = []
    for label, keywords in impacts:
        if not keywords:
            continue
        if any(kw in t for kw in keywords):
            matched.append(label)
    if not matched:
        # subcategory has an explicit catch-all defined with empty keyword list
        for label, keywords in impacts:
            if not keywords:
                return [label]
        return [f'Other/unspecified ({subcategory})']
    return matched

def main():
    with open(META_CSV, newline='', encoding='utf-8') as f:
        rows = list(csv.DictReader(f))

    # country -> impact_label -> {'literature': bool, 'non_literature': bool}
    matrix = collections.defaultdict(lambda: collections.defaultdict(lambda: {'literature': False, 'non_literature': False}))
    country_totals = collections.Counter()
    impact_order = []  # (category, subcategory, label) in first-seen taxonomy order
    seen_impacts = set()
    unmatched_log = []

    for r in rows:
        country = r['country']
        if not country or country in NON_COUNTRY:
            continue
        cat, sub, title = r['category'], r['subcategory'], r['title']
        if not cat or not sub:
            continue
        labels = classify_impacts(cat, sub, title)
        src_group = SOURCE_GROUP.get(r['source'], 'Non-literature')
        country_totals[country] += 1
        for label in labels:
            key3 = (cat, sub, label)
            if key3 not in seen_impacts:
                seen_impacts.add(key3)
                impact_order.append(key3)
            cell = matrix[country][label]
            if src_group == 'Literature':
                cell['literature'] = True
            else:
                cell['non_literature'] = True
            if label.startswith('Other/unspecified'):
                unmatched_log.append((cat, sub, title))

    # order impacts: category order, then subcategory alpha, then taxonomy-declared order
    def impact_sort_key(item):
        cat, sub, label = item
        cat_idx = CATEGORY_ORDER.index(cat) if cat in CATEGORY_ORDER else 99
        return (cat_idx, sub, label.startswith('Other/unspecified'), label)
    impact_order.sort(key=impact_sort_key)

    countries = sorted(c for c in country_totals)

    print(f'Countries: {len(countries)}')
    print(f'Specific impacts (columns): {len(impact_order)}')
    print(f'Rows falling to Other/unspecified: {len(unmatched_log)} / {sum(country_totals.values())}')

    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(os.path.join(CACHE_DIR, 'unmatched_titles.txt'), 'w', encoding='utf-8') as f:
        for cat, sub, title in unmatched_log:
            f.write(f'{cat} | {sub} | {title}\n')

    # ---- write CSV (intermediate / portable) ----
    import json
    payload = {
        'countries': countries,
        'country_totals': country_totals,
        'impact_order': impact_order,
        'matrix': {c: dict(matrix[c]) for c in countries},
    }
    with open(os.path.join(CACHE_DIR, 'impact_table_data.json'), 'w', encoding='utf-8') as f:
        json.dump(payload, f)
    print('Wrote _cache/impact_table_data.json')

if __name__ == '__main__':
    main()
