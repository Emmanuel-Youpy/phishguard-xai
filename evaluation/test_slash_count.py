from pathlib import Path
import sys

import joblib
import pandas as pd

# Locate project files
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from feature_extraction import extract_url_features

# Load the deployed PhishGuard XAI model
model = joblib.load(ROOT / "models" / "phishing_detector_final.pkl")
feature_columns = joblib.load(
    ROOT / "models" / "feature_columns_final.pkl"
)

# URL to investigate
url = "https://www.microsoft.com/"

# Extract the original features
features = extract_url_features(url)
original = pd.DataFrame([features], columns=feature_columns)

print("Original slash count:", original["slash_count"].iloc[0])
print()

results = []

# Change only the slash_count feature
for slash_count in [2, 3, 4, 5]:

    modified = original.copy()
    modified.loc[0, "slash_count"] = slash_count

    prediction = model.predict(modified)[0]
    probabilities = model.predict_proba(modified)[0]

    legitimate_index = list(model.classes_).index(1)

    results.append({
        "slash_count": slash_count,
        "prediction": int(prediction),
        "legitimate_probability": round(
            float(probabilities[legitimate_index]), 6
        )
    })

print("SLASH COUNT SENSITIVITY TEST")
print("----------------------------")
print(pd.DataFrame(results).to_string(index=False))