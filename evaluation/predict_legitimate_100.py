import sys
import csv
import joblib
import pandas as pd

from pathlib import Path

# Project paths
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from feature_extraction import extract_url_features

MODEL_PATH = ROOT / "models" / "phishing_detector_final.pkl"
FEATURE_PATH = ROOT / "models" / "feature_columns_final.pkl"

INPUT_PATH = ROOT / "evaluation" / "approved_urls_100.csv"
OUTPUT_PATH = ROOT / "evaluation" / "predictions_100.csv"

# Load existing deployed model
model = joblib.load(MODEL_PATH)
feature_columns = joblib.load(FEATURE_PATH)

# Read approved legitimate URLs
df = pd.read_csv(INPUT_PATH)

if "url" not in df.columns:
    raise ValueError("Input CSV must contain a 'url' column")

if "validation_status" in df.columns:
    df = df[df["validation_status"] == "approved"].copy()

if df.empty:
    raise ValueError("No approved URLs found.")

predictions = []
errors = []

for url in df["url"]:

    try:
        features = extract_url_features(url)

        features_df = pd.DataFrame(
            [features],
            columns=feature_columns
        )

        prediction = int(model.predict(features_df)[0])
        #
        probabilities = model.predict_proba(features_df)[0]

        phishing_index = list(model.classes_).index(0)
        legitimate_index = list(model.classes_).index(1)

        phishing_probability = probabilities[phishing_index]
        legitimate_probability = probabilities[legitimate_index]

        print(
            f"URL: {url} | "
            f"Prediction: {prediction} | "
            f"Phishing probability: {phishing_probability:.4f} | "
            f"Legitimate probability: {legitimate_probability:.4f}"
        )

        predictions.append(prediction)
        errors.append("")

        print(f"{url} -> {prediction}")

    except Exception as e:

        predictions.append(None)
        errors.append(str(e))

        print(f"ERROR: {url} -> {e}")

df["predicted_label"] = predictions
df["prediction_error"] = errors

# Save real predictions
df.to_csv(OUTPUT_PATH, index=False, quoting=csv.QUOTE_MINIMAL)

print("\nEvaluation predictions saved to:")
print(OUTPUT_PATH)

print("\nPrediction summary:")
print(df["predicted_label"].value_counts(dropna=False))
