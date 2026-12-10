from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json

import joblib
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]

MODEL_PATH = ROOT / "models" / "phishing_detector_final.pkl"
FEATURES_PATH = ROOT / "models" / "feature_columns_final.pkl"
DATA_PATH = ROOT / "data" / "processed" / "phishing_url_features_v2.csv"

OUTPUT_PATH = ROOT / "evaluation" / "model_provenance_report.json"


def file_sha256(path):
    """Calculate a reproducible fingerprint for an existing file."""
    digest = hashlib.sha256()

    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def file_info(path):
    """Collect file metadata without changing the file."""
    return {
        "path": str(path.relative_to(ROOT)),
        "size_bytes": path.stat().st_size,
        "sha256": file_sha256(path),
        "last_modified_utc": datetime.fromtimestamp(
            path.stat().st_mtime,
            timezone.utc
        ).isoformat(),
    }


def main():
    model = joblib.load(MODEL_PATH)
    features = joblib.load(FEATURES_PATH)

    dataset = pd.read_csv(DATA_PATH)

    report = {
        "inspection_date_utc": datetime.now(timezone.utc).isoformat(),

        "deployed_model": {
            **file_info(MODEL_PATH),
            "model_type": type(model).__name__,
            "classes": model.classes_.tolist(),
            "n_features_in": int(model.n_features_in_),
            "feature_names_in": (
                model.feature_names_in_.tolist()
                if hasattr(model, "feature_names_in_")
                else None
            ),
            "training_dataset_provenance": "Not established",
            "original_train_test_split": "Not established",
            "original_training_seed": "Not established",
        },

        "feature_configuration": {
            **file_info(FEATURES_PATH),
            "feature_count": len(features),
            "feature_names": list(features),
        },

        "processed_dataset": {
            **file_info(DATA_PATH),
            "total_records": len(dataset),
            "columns": dataset.columns.tolist(),
            "label_distribution": {
                str(label): int(count)
                for label, count in dataset["label"]
                .value_counts()
                .sort_index()
                .items()
            },
            "confirmed_as_deployed_model_training_data": False,
        },

        "limitations": [
            "The original training procedure has not been recovered.",
            "The exact data used to fit the deployed model is not confirmed.",
            "The original training and test partitions are not confirmed.",
            "Reproduced evaluation results must not be attributed "
            "to the deployed saved model.",
        ],
    }

    OUTPUT_PATH.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8"
    )

    print("MODEL PROVENANCE INSPECTION")
    print("---------------------------")
    print("Model:", report["deployed_model"]["model_type"])
    print("Classes:", report["deployed_model"]["classes"])
    print("Features:", report["deployed_model"]["n_features_in"])
    print("Dataset rows:", report["processed_dataset"]["total_records"])
    print()
    print("Model SHA-256:", report["deployed_model"]["sha256"])
    print()
    print("Report saved to:", OUTPUT_PATH)


if __name__ == "__main__":
    main()