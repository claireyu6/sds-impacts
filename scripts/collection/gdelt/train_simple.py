#!/usr/bin/env python3
"""
Train a simple SDS classifier using Sentence Transformers + Logistic Regression.
Works well with small datasets (100+ samples) and is fast to train.
Saves the model to './sds_simple_model.pkl'.
"""

import os
import argparse
import pandas as pd
import numpy as np
import joblib
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, accuracy_score, f1_score, confusion_matrix
from sentence_transformers import SentenceTransformer

# ---- Configuration ----
from pathlib import Path as _Path
ROOT = _Path(__file__).resolve().parents[3]  # summer_26/ (paths updated 2026-10-29 after folder reorganization)
# NOTE (2026-10-29): sds_simple_model.pkl was saved ~30 s after training_data_combined_v8.csv;
# the final model was most likely trained on v8, not on the file named below.

DEFAULT_DATA = str(ROOT / "news_searches/gdelt_classifier/training_data_combined.csv")
MODEL_SAVE_PATH = str(ROOT / "news_searches/gdelt_classifier/sds_simple_model.pkl")
# Change the encoder line:
ENCODER_NAME = "all-mpnet-base-v2"   # better than all-MiniLM-L6-v2
TEST_SIZE = 0.2
RANDOM_SEED = 42

def load_data(file_path):
    """Load training data from CSV."""
    if not os.path.exists(file_path):
        print(f"❌ Error: File not found: {file_path}")
        return None
    df = pd.read_csv(file_path)
    print(f"✅ Loaded {len(df)} samples from {file_path}")
    print("\nLabel distribution:")
    print(df["label"].value_counts())
    return df

def main():
    parser = argparse.ArgumentParser(description="Train SDS classifier.")
    parser.add_argument(
        "--data",
        default=DEFAULT_DATA,
        help=f"Path to training CSV (default: {DEFAULT_DATA})"
    )
    parser.add_argument(
        "--test_size",
        type=float,
        default=TEST_SIZE,
        help="Proportion of data to use for validation (default: 0.2)"
    )
    parser.add_argument(
        "--encoder",
        default=ENCODER_NAME,
        help=f"Sentence transformer model name (default: {ENCODER_NAME})"
    )
    parser.add_argument(
        "--save",
        default=MODEL_SAVE_PATH,
        help=f"Path to save the trained model (default: {MODEL_SAVE_PATH})"
    )
    args = parser.parse_args()

    # ---- 1. Load data ----
    df = load_data(args.data)
    if df is None:
        return

    # Ensure we have the required columns
    if "text" not in df.columns or "label" not in df.columns:
        print("❌ Error: CSV must contain 'text' and 'label' columns.")
        return

    # Drop rows with empty text or label
    before = len(df)
    df = df.dropna(subset=["text", "label"])
    df = df[df["text"].str.strip() != ""]
    df = df[df["label"].str.strip() != ""]
    print(f"Dropped {before - len(df)} rows with empty text/label.")

    if len(df) == 0:
        print("No data left after cleaning. Exiting.")
        return

    # ---- 2. Split into train and validation ----
    train_df, val_df = train_test_split(
        df,
        test_size=args.test_size,
        random_state=RANDOM_SEED,
        stratify=df["label"]
    )
    print(f"\nTrain set: {len(train_df)} samples")
    print(f"Validation set: {len(val_df)} samples")

    # ---- 3. Encode texts ----
    print("\nEncoding texts with Sentence Transformer...")
    encoder = SentenceTransformer(args.encoder)
    train_embeddings = encoder.encode(
        train_df["text"].tolist(),
        show_progress_bar=True,
        batch_size=32
    )
    val_embeddings = encoder.encode(
        val_df["text"].tolist(),
        show_progress_bar=True,
        batch_size=32
    )
    print("✅ Encoding complete.")

    # ---- 4. Train classifier ----
    print("\nTraining Logistic Regression classifier...")
    clf = LogisticRegression(
        max_iter=1000,
        random_state=RANDOM_SEED,
        class_weight='balanced',  # helps with imbalanced classes
        C=1.0,
        solver='lbfgs'
    )
    clf.fit(train_embeddings, train_df["label"])
    print("✅ Training complete.")

    # ---- 5. Evaluate on validation set ----
    val_preds = clf.predict(val_embeddings)
    acc = accuracy_score(val_df["label"], val_preds)
    f1 = f1_score(val_df["label"], val_preds, average="weighted")
    print(f"\n📊 Validation Accuracy: {acc:.4f}")
    print(f"📊 Validation F1 (weighted): {f1:.4f}")

    print("\nDetailed Classification Report:")
    print(classification_report(val_df["label"], val_preds))

    print("\nConfusion Matrix:")
    print(confusion_matrix(val_df["label"], val_preds))

    # ---- 6. Save model ----
    model_data = {
        'classifier': clf,
        'encoder_name': args.encoder,
        'classes': clf.classes_.tolist()
    }
    joblib.dump(model_data, args.save)
    print(f"\n✅ Model saved to {args.save}")

    # ---- 7. Quick test on sample texts ----
    print("\n--- Quick Test on Example Texts ---")
    sample_texts = [
        "Dust storm causes 40% spike in asthma cases in Delhi",
        "Airport closed due to low visibility from dust",
        "Farmers report crop damage after sandstorm in Syria",
        "Sandstorm Gold Announces Completion of Luna Gold Combination"  # should NOT be infrastructure
    ]
    sample_embeddings = encoder.encode(sample_texts, show_progress_bar=False)
    sample_preds = clf.predict(sample_embeddings)
    for t, p in zip(sample_texts, sample_preds):
        print(f"Text: {t[:60]}... -> Predicted: {p}")

if __name__ == "__main__":
    main()
