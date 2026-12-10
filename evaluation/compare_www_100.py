from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
import sys

import joblib
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from feature_extraction import extract_url_features

INPUT = ROOT / "evaluation" / "approved_urls_100.csv"
OUTPUT = ROOT / "evaluation" / "www_comparison_100.csv"

model = joblib.load(ROOT / "models" / "phishing_detector_final.pkl")
features = joblib.load(ROOT / "models" / "feature_columns_final.pkl")


def add_www(url):
    parsed = urlsplit(url)

    if parsed.hostname and not parsed.hostname.startswith("www."):
        hostname = "www." + parsed.netloc
    else:
        hostname = parsed.netloc

    return urlunsplit((
        parsed.scheme,
        hostname,
        parsed.path,
        parsed.query,
        parsed.fragment
    ))


data = pd.read_csv(INPUT)

original_urls = data["url"].astype(str).tolist()
www_urls = [add_www(url) for url in original_urls]


def predict(urls):
    X = pd.DataFrame(
        [extract_url_features(url) for url in urls],
        columns=features
    )

    return model.predict(X)


original_predictions = predict(original_urls)
www_predictions = predict(www_urls)

results = pd.DataFrame({
    "original_url": original_urls,
    "www_url": www_urls,
    "original_prediction": original_predictions,
    "www_prediction": www_predictions,
})

results["prediction_changed"] = (
    results["original_prediction"] != results["www_prediction"]
)

results.to_csv(OUTPUT, index=False)

print("URL REPRESENTATION COMPARISON")
print("-----------------------------")
print("Total URLs:", len(results))
print("Original predicted legitimate:",
      sum(original_predictions == 1))
print("WWW predicted legitimate:",
      sum(www_predictions == 1))
print("Predictions changed:",
      results["prediction_changed"].sum())
print()
print("Results saved to:", OUTPUT)