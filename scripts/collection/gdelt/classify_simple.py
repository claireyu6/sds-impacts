#!/usr/bin/env python3
"""
Classify GDELT articles using the trained SDS classifier.
Supports pre‑filtering by SDS keywords, excluding false‑positive keywords,
confidence thresholding, and label filtering.
"""

import os
import re
import argparse
import pandas as pd
import joblib
from sentence_transformers import SentenceTransformer

from pathlib import Path as _Path
ROOT = _Path(__file__).resolve().parents[3]  # summer_26/ (paths updated 2026-10-29 after folder reorganization)

MODEL_PATH = str(ROOT / "news_searches/gdelt_classifier/sds_simple_model.pkl")

# SDS keywords (keep)
SDS_KEYWORDS = [
    r'\bsand\b', r'\bdust\b', r'\bstorm\b', r'\bsds\b',
    r'aeolian', r'mineral dust', r'pm10', r'pm2.5',
    r'desert dust', r'airborne dust', r'sandstorm',
    r'duststorm', r'haboob', r'blowing sand', r'blowing dust'
]

# False‑positive keywords (exclude)
EXCLUDE_KEYWORDS = [
    r'Sandstorm Gold', r'Gold Corp', r'Luna Gold', r'mining company',
    r'acquisition', r'merger', r'stock price', r'share price',
    r'Gold Ltd', r'Gold Mines', r'Gold Resources', r'Gold Mining'
]

def has_sds_keyword(text):
    if pd.isna(text):
        return False
    text = str(text).lower()
    for kw in SDS_KEYWORDS:
        if re.search(kw, text):
            return True
    return False

def has_exclude_keyword(text):
    if pd.isna(text):
        return False
    text = str(text)
    for kw in EXCLUDE_KEYWORDS:
        if re.search(kw, text, re.IGNORECASE):
            return True
    return False

def load_model(model_path=MODEL_PATH):
    model_data = joblib.load(model_path)
    encoder = SentenceTransformer(model_data['encoder_name'])
    clf = model_data['classifier']
    return encoder, clf

def predict_with_confidence(texts, encoder, clf):
    texts_clean = [str(t)[:512] for t in texts]
    embeddings = encoder.encode(texts_clean, show_progress_bar=True)
    if hasattr(clf, "predict_proba"):
        probs = clf.predict_proba(embeddings)
        confidences = probs.max(axis=1)
        predictions = clf.classes_[probs.argmax(axis=1)]
    else:
        predictions = clf.predict(embeddings)
        if hasattr(clf, "decision_function"):
            scores = clf.decision_function(embeddings)
            exp_scores = np.exp(scores - scores.max(axis=1, keepdims=True))
            probs = exp_scores / exp_scores.sum(axis=1, keepdims=True)
            confidences = probs.max(axis=1)
        else:
            confidences = [0.5] * len(texts)
    return predictions, confidences

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", help="Path to input CSV")
    parser.add_argument("--input_dir", default="gdelt_searches", help="Directory")
    parser.add_argument("--csv", default=str(ROOT / "raw/gdelt_searches/gdelt_classified_final_sds_filtered.csv"), help="CSV filename")
    parser.add_argument("--text_column", default="text_preview", help="Text column")
    parser.add_argument("--min_confidence", type=float, default=0.5, help="Minimum confidence")
    parser.add_argument("--keep_labels", nargs="+", help="Labels to keep")
    parser.add_argument("--drop_other", action="store_true", default=True)
    parser.add_argument("--drop_no_text", action="store_true", default=True)
    parser.add_argument("--filter_sds", action="store_true", default=True, help="Apply SDS keyword filter")
    parser.add_argument("--filter_exclude", action="store_true", default=True, help="Apply exclude filter")
    parser.add_argument("--output", help="Output CSV")
    parser.add_argument("--model", default=MODEL_PATH)
    args = parser.parse_args()

    # Determine input
    if args.input:
        input_path = args.input
    else:
        input_path = os.path.join(args.input_dir, args.csv)

    if not os.path.exists(input_path):
        print(f"❌ File not found: {input_path}")
        return

    print("Loading model...")
    encoder, clf = load_model(args.model)

    df = pd.read_csv(input_path)
    print(f"Loaded {len(df)} rows.")

    if args.text_column not in df.columns:
        print(f"❌ Column '{args.text_column}' not found.")
        print(f"Available: {df.columns.tolist()}")
        return

    # ---- SDS keyword filter ----
    if args.filter_sds:
        before = len(df)
        df["has_sds"] = df[args.text_column].apply(has_sds_keyword)
        df = df[df["has_sds"]]
        print(f"Dropped {before - len(df)} rows without SDS keywords.")

    # ---- Exclude filter (remove false positives) ----
    if args.filter_exclude:
        before = len(df)
        df["has_exclude"] = df[args.text_column].apply(has_exclude_keyword)
        # Also check title if available
        if "title" in df.columns:
            df["has_exclude"] = df["has_exclude"] | df["title"].apply(has_exclude_keyword)
        df = df[~df["has_exclude"]]
        print(f"Dropped {before - len(df)} rows with exclude keywords.")

    if len(df) == 0:
        print("No rows left after filtering. Exiting.")
        return

    # ---- Clean text ----
    if args.drop_no_text:
        before = len(df)
        df = df[df[args.text_column].notna() & (df[args.text_column].str.strip() != "")]
        print(f"Dropped {before - len(df)} rows with empty text.")

    if len(df) == 0:
        print("No rows left. Exiting.")
        return

    # ---- Classify ----
    texts = df[args.text_column].astype(str).tolist()
    print(f"Classifying {len(texts)} texts...")
    predictions, confidences = predict_with_confidence(texts, encoder, clf)

    df["predicted_label"] = predictions
    df["confidence"] = confidences

    # ---- Confidence filter ----
    if args.min_confidence > 0:
        before = len(df)
        df = df[df["confidence"] >= args.min_confidence]
        print(f"Dropped {before - len(df)} rows with confidence < {args.min_confidence}.")

    # ---- Drop 'other' ----
    if args.drop_other and "other" in df["predicted_label"].unique():
        before = len(df)
        df = df[df["predicted_label"] != "other"]
        print(f"Dropped {before - len(df)} rows with label 'other'.")

    # ---- Keep specified labels ----
    if args.keep_labels:
        before = len(df)
        df = df[df["predicted_label"].isin(args.keep_labels)]
        print(f"Dropped {before - len(df)} rows not in {args.keep_labels}.")

    # ---- Save ----
    if args.output:
        output_file = args.output
    else:
        base, ext = os.path.splitext(input_path)
        suffix = f"_classified_conf{int(args.min_confidence*100)}"
        if args.filter_sds:
            suffix += "_sdsfiltered"
        if args.filter_exclude:
            suffix += "_excluded"
        output_file = f"{base}{suffix}.csv"

    df.to_csv(output_file, index=False)
    print(f"✅ Saved {len(df)} rows to: {output_file}")

    if len(df) > 0:
        print("\nPrediction distribution:")
        print(df["predicted_label"].value_counts())
        print("\nConfidence statistics:")
        print(df["confidence"].describe())

        print("\n" + "="*60)
        print("Sample predictions (first 5 rows):")
        print("="*60)
        for i in range(min(5, len(df))):
            text = df[args.text_column].iloc[i][:80]
            print(f"Text: {text}...")
            print(f"Predicted: {df['predicted_label'].iloc[i]} (conf: {df['confidence'].iloc[i]:.3f})")
            print("-"*40)

if __name__ == "__main__":
    main()
