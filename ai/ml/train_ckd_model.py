"""
Train the CKD (Chronic Kidney Disease) risk model for UroBridge.

Dataset: UCI Machine Learning Repository - "Chronic Kidney Disease" (id 336),
400 patients, label: ckd / notckd. Downloaded with the `ucimlrepo` package.

Run once from the project folder:
    python ai/ml/train_ckd_model.py
It saves ckd_model.joblib and ckd_metrics.json next to this file.
"""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score,
                             precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from ucimlrepo import fetch_ucirepo

# Features that UTFB's own lab and OPD can provide
FEATURES = ["age", "bp", "bgr", "bu", "sc", "sod", "pot", "hemo", "htn", "dm"]
FEATURE_NAMES = {
    "age": "Age", "bp": "Blood pressure", "bgr": "Random blood glucose", "bu": "Blood urea",
    "sc": "Serum creatinine", "sod": "Sodium", "pot": "Potassium", "hemo": "Haemoglobin",
    "htn": "Hypertension", "dm": "Diabetes",
}
OUT = Path(__file__).resolve().parent
SEED = 42


def load_data():
    print("Downloading the UCI Chronic Kidney Disease dataset...")
    dataset = fetch_ucirepo(id=336)
    X = dataset.data.features
    y = dataset.data.targets

    missing = set(FEATURES) - set(X.columns)
    if missing:
        raise SystemExit(f"Columns not found: {missing}. Available: {list(X.columns)}")

    df = X[FEATURES].copy()
    for col in ["htn", "dm"]:
        df[col] = df[col].astype(str).str.strip().str.lower().map({"yes": 1, "no": 0})
    for col in FEATURES:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    target = (y.iloc[:, 0].astype(str).str.strip().str.lower() == "ckd").astype(int)
    return df, target


def build(clf):
    return Pipeline([
        ("impute", SimpleImputer(strategy="median")),   # fills missing lab values
        ("scale", StandardScaler()),
        ("clf", clf),
    ])


def main():
    X, y = load_data()
    print(f"Patients: {len(X)}  |  CKD: {int(y.sum())}  |  Not CKD: {int((1 - y).sum())}")
    print(f"Missing values per feature:\n{X.isna().sum().to_string()}\n")

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=SEED
    )

    candidates = {
        "Logistic Regression": LogisticRegression(max_iter=1000, class_weight="balanced"),
        "Random Forest": RandomForestClassifier(n_estimators=300, class_weight="balanced", random_state=SEED),
    }
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    cv_scores = {}
    for name, clf in candidates.items():
        scores = cross_val_score(build(clf), X_train, y_train, cv=cv, scoring="roc_auc")
        cv_scores[name] = round(float(scores.mean()), 4)
        print(f"{name:20s} 5-fold CV ROC-AUC: {scores.mean():.4f} (+/- {scores.std():.4f})")

    best_name = max(cv_scores, key=cv_scores.get)
    print(f"\nChosen model: {best_name}")

    model = build(candidates[best_name]).fit(X_train, y_train)
    proba = model.predict_proba(X_test)[:, 1]
    pred = (proba >= 0.5).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_test, pred).ravel()
    test_metrics = {
        "accuracy": round(accuracy_score(y_test, pred), 4),
        "precision": round(precision_score(y_test, pred), 4),
        "recall": round(recall_score(y_test, pred), 4),
        "f1": round(f1_score(y_test, pred), 4),
        "roc_auc": round(roc_auc_score(y_test, proba), 4),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }
    print("\nHeld-out test set (20%):")
    for key, value in test_metrics.items():
        print(f"  {key:16s}: {value}")

    clf = model.named_steps["clf"]
    weights = clf.feature_importances_ if hasattr(clf, "feature_importances_") else np.abs(clf.coef_[0])
    importance = sorted(
        ({"feature": FEATURE_NAMES[f], "weight": round(float(w), 4)} for f, w in zip(FEATURES, weights)),
        key=lambda d: d["weight"], reverse=True,
    )
    print("\nMost important features:")
    for item in importance[:5]:
        print(f"  {item['feature']:22s} {item['weight']}")

    # Final model for the app: trained on all 400 patients
    final_model = build(candidates[best_name]).fit(X, y)
    joblib.dump({"model": final_model, "features": FEATURES, "model_name": best_name}, OUT / "ckd_model.joblib")

    metrics = {
        "dataset": "UCI Chronic Kidney Disease (id 336)",
        "patients": int(len(X)),
        "ckd_cases": int(y.sum()),
        "features": [FEATURE_NAMES[f] for f in FEATURES],
        "cv_roc_auc": cv_scores,
        "model_name": best_name,
        "test": test_metrics,
        "feature_importance": importance,
    }
    (OUT / "ckd_metrics.json").write_text(json.dumps(metrics, indent=2))
    print(f"\nSaved model and metrics to {OUT}")


if __name__ == "__main__":
    main()