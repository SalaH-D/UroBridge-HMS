import json
from functools import lru_cache
from pathlib import Path

import joblib
import pandas as pd

ML_DIR = Path(__file__).resolve().parent / "ml"

# label, low limit, high limit, unit (approximate adult reference ranges)
REFERENCE = {
    "bp": ("Diastolic blood pressure", None, 90, "mm Hg"),
    "bgr": ("Random blood glucose", None, 140, "mg/dL"),
    "bu": ("Blood urea", 15, 40, "mg/dL"),
    "sc": ("Serum creatinine", 0.6, 1.2, "mg/dL"),
    "sod": ("Sodium", 135, 145, "mEq/L"),
    "pot": ("Potassium", 3.5, 5.0, "mEq/L"),
    "hemo": ("Haemoglobin", 12, 17, "g/dL"),
}


@lru_cache(maxsize=1)
def load_model():
    path = ML_DIR / "ckd_model.joblib"
    return joblib.load(path) if path.exists() else None


@lru_cache(maxsize=1)
def load_metrics():
    path = ML_DIR / "ckd_metrics.json"
    return json.loads(path.read_text()) if path.exists() else {}


def predict_ckd(values):
    bundle = load_model()
    if bundle is None:
        raise RuntimeError("The CKD model has not been trained yet.")

    features = bundle["features"]
    row = pd.DataFrame([[values.get(f) for f in features]], columns=features, dtype=float)
    probability = float(bundle["model"].predict_proba(row)[0][1]) * 100

    if probability >= 70:
        level = "High"
    elif probability >= 30:
        level = "Moderate"
    else:
        level = "Low"

    findings = []
    for key, (label, low, high, unit) in REFERENCE.items():
        value = values.get(key)
        if value is None:
            continue
        if low is not None and value < low:
            findings.append(f"{label} is low ({value} {unit})")
        elif high is not None and value > high:
            findings.append(f"{label} is high ({value} {unit})")
    if values.get("htn"):
        findings.append("Has high blood pressure")
    if values.get("dm"):
        findings.append("Has diabetes")

    return {"probability": round(probability, 1), "level": level, "findings": findings}