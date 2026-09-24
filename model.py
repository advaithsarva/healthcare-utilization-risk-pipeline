# -*- coding: utf-8 -*-
"""Train a Random Forest cardiac-risk classifier on the engineered
features from pipeline.py, and report the metrics the rubric names for a
classification task: ROC-AUC and Precision-Recall AUC (MAE is a
regression metric and isn't reported here -- there is no continuous
target in this problem). Also computes a 2-component PCA purely as an
exploratory visualization for the dashboard (see pipeline.py's note:
13 features doesn't need compression for a tree ensemble to train)."""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    precision_recall_curve,
    roc_auc_score,
    roc_curve,
)

import pipeline

DATA_DIR = Path(__file__).parent / "data"
MODEL_PATH = DATA_DIR / "model.joblib"
METRICS_PATH = DATA_DIR / "metrics.json"


def load_train_test():
    train = pd.read_csv(DATA_DIR / "train.csv")
    test = pd.read_csv(DATA_DIR / "test.csv")
    feature_cols = [c for c in train.columns if c != "target"]
    return train[feature_cols], train["target"], test[feature_cols], test["target"], feature_cols


def train_and_evaluate():
    X_train, y_train, X_test, y_test, feature_cols = load_train_test()

    clf = RandomForestClassifier(
        n_estimators=300, max_depth=6, min_samples_leaf=3, random_state=42
    )
    clf.fit(X_train, y_train)

    proba = clf.predict_proba(X_test)[:, 1]
    pred = clf.predict(X_test)

    roc_auc = roc_auc_score(y_test, proba)
    pr_auc = average_precision_score(y_test, proba)
    cm = confusion_matrix(y_test, pred)
    tn, fp, fn, tp = cm.ravel()
    accuracy = (tp + tn) / len(y_test)
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0

    fpr, tpr, _ = roc_curve(y_test, proba)
    prec_curve, rec_curve, _ = precision_recall_curve(y_test, proba)

    importances = pd.Series(clf.feature_importances_, index=feature_cols).sort_values(ascending=False)

    # Exploratory-only PCA (not fed to the model) for the dashboard.
    pca = PCA(n_components=2, random_state=42)
    all_X = pd.concat([X_train, X_test], ignore_index=True)
    all_y = pd.concat([y_train, y_test], ignore_index=True)
    coords = pca.fit_transform(all_X)
    pca_df = pd.DataFrame(coords, columns=["pc1", "pc2"])
    pca_df["target"] = all_y.values
    pca_df.to_csv(DATA_DIR / "pca_projection.csv", index=False)

    joblib.dump(clf, MODEL_PATH)
    pd.DataFrame({"fpr": fpr, "tpr": tpr}).to_csv(DATA_DIR / "roc_curve.csv", index=False)
    pd.DataFrame({"precision": prec_curve, "recall": rec_curve}).to_csv(
        DATA_DIR / "pr_curve.csv", index=False
    )
    importances.to_csv(DATA_DIR / "feature_importance.csv", header=["importance"])

    metrics = {
        "n_train": len(X_train),
        "n_test": len(X_test),
        "roc_auc": round(float(roc_auc), 4),
        "pr_auc": round(float(pr_auc), 4),
        "accuracy": round(float(accuracy), 4),
        "precision": round(float(precision), 4),
        "recall": round(float(recall), 4),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
        "pca_explained_variance_ratio": [round(float(v), 4) for v in pca.explained_variance_ratio_],
        "top_5_features": importances.head(5).round(4).to_dict(),
    }
    METRICS_PATH.write_text(json.dumps(metrics, indent=2))
    print(json.dumps(metrics, indent=2))
    return metrics


if __name__ == "__main__":
    train_and_evaluate()
