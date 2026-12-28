"""Shared constants, dataset loading and validation."""
import hashlib
import json
from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT / "Crop_recommendation.csv"  # original repository file, kept in place
ARTIFACTS = ROOT / "ml" / "artifacts"
REPORTS = ROOT / "ml" / "reports"
PROCESSED = ROOT / "data" / "processed"

FEATURES = ["N", "P", "K", "temperature", "humidity", "ph", "rainfall"]
LABEL = "label"
SEED = 42
TEST_SIZE = 0.20
CV_FOLDS = 5


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_dataset(path: Path = DATASET) -> pd.DataFrame:
    """Load the crop CSV and fail loudly on schema problems. Never drops or edits a row."""
    df = pd.read_csv(path)
    expected = [*FEATURES, LABEL]
    if list(df.columns) != expected:
        raise ValueError(f"Unexpected columns {list(df.columns)}; expected {expected}")
    if df.isna().any().any():
        raise ValueError(f"Missing values: {df.isna().sum().to_dict()}")
    if not all(pd.api.types.is_numeric_dtype(df[c]) for c in FEATURES):
        raise ValueError("Non-numeric feature values")
    if not (df["ph"].between(0, 14).all() and df["humidity"].between(0, 100).all()):
        raise ValueError("pH or humidity outside its physical range")
    if (df[["N", "P", "K", "rainfall"]] < 0).any().any():
        raise ValueError("Negative N, P, K or rainfall")
    return df


def split(df: pd.DataFrame):
    """The one train/test split used everywhere. Returns X_train, X_test, y_train, y_test."""
    return train_test_split(
        df[FEATURES], df[LABEL], test_size=TEST_SIZE, stratify=df[LABEL], random_state=SEED
    )


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))
