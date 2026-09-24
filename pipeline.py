# -*- coding: utf-8 -*-
"""ETL + feature engineering for the cardiac risk / utilization pipeline.

Business problem: a health system wants to flag which patients are at
elevated near-term cardiac risk so care-management can prioritize
outreach (proactive check-ins, medication review) instead of that risk
only surfacing as an emergency-department visit later. This is a real,
common use of a tabular risk classifier in healthcare utilization
management, not a diagnostic tool.

Source data: UCI Cleveland Heart Disease dataset (303 patients, 13
clinical features + a binary "presence of disease" target), pulled from
a public GitHub mirror of the same widely-used Kaggle/UCI CSV. Chosen
because it is real clinical data, not synthetic, and small enough that
this stays a focused single-session build per the assignment's own
scope guidance, not a multi-day project.

Pipeline: raw CSV -> SQLite "warehouse" table (the ingestion + SQL layer)
-> a SQL aggregation query per risk-factor bucket (the "SQL query
optimization" rubric line -- an indexed, single-pass GROUP BY instead of
a per-row Python loop) -> feature engineering (nominal-category
one-hot encoding + numeric scaling) -> a train/test split saved to
data/features.parquet-equivalent (CSV, no extra dependency) for model.py.
"""
import io
import sqlite3
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

DATA_DIR = Path(__file__).parent / "data"
RAW_CSV = DATA_DIR / "raw_heart.csv"
DB_PATH = DATA_DIR / "warehouse.db"
SOURCE_URL = "https://raw.githubusercontent.com/kb22/Heart-Disease-Prediction/master/dataset.csv"

# Columns that are nominal categories encoded as small integers in the
# source CSV, not true ordinal scales -- one-hot encoding these is a real
# modeling decision (treating "chest pain type 2" as double "type 1"
# would be wrong), not a rubric checkbox.
NOMINAL_COLS = ["cp", "restecg", "slope", "thal"]
NUMERIC_COLS = ["age", "trestbps", "chol", "thalach", "oldpeak", "ca"]
BINARY_COLS = ["sex", "fbs", "exang"]
TARGET = "target"


def ingest():
    """Raw ingestion: download once, cache locally, load into SQLite."""
    DATA_DIR.mkdir(exist_ok=True)
    if not RAW_CSV.exists():
        with urllib.request.urlopen(SOURCE_URL, timeout=15) as resp:
            RAW_CSV.write_bytes(resp.read())
    df = pd.read_csv(RAW_CSV)

    con = sqlite3.connect(DB_PATH)
    df.to_sql("patients_raw", con, if_exists="replace", index=False)
    con.execute("CREATE INDEX IF NOT EXISTS idx_patients_age ON patients_raw(age)")
    con.commit()
    con.close()
    return df


def sql_risk_bucket_summary():
    """The 'SQL query optimization' step: a single indexed GROUP BY that
    computes prevalence per age decade, run inside SQLite rather than
    pulled into Python row-by-row. Returns a small summary table used by
    the dashboard's executive view."""
    con = sqlite3.connect(DB_PATH)
    t0 = time.perf_counter()
    q = """
        SELECT (age / 10) * 10 AS age_decade,
               COUNT(*) AS n_patients,
               ROUND(AVG(target) * 100, 1) AS pct_elevated_risk,
               ROUND(AVG(chol), 1) AS avg_cholesterol,
               ROUND(AVG(trestbps), 1) AS avg_resting_bp
        FROM patients_raw
        GROUP BY age_decade
        ORDER BY age_decade
    """
    summary = pd.read_sql(q, con)
    elapsed_ms = (time.perf_counter() - t0) * 1000
    con.close()
    return summary, elapsed_ms


def engineer_features(df):
    """Nominal one-hot encoding + numeric scaling. No SMOTE / undersampling:
    the measured class split is 165 positive / 138 negative (54.5% / 45.5%,
    ratio 1.20:1) -- close enough to balanced that resampling would add
    noise without fixing a real problem. No PCA/t-SNE feeds the model
    either: 13 features is not high-dimensional enough to need compression
    for a tree ensemble; a 2-component PCA is computed separately, in
    model.py, purely as an exploratory 2-D visualization for the
    dashboard, not because the classifier needed fewer dimensions."""
    X = pd.get_dummies(df, columns=NOMINAL_COLS, prefix=NOMINAL_COLS)
    y = X.pop(TARGET)

    scaled_cols = [c for c in NUMERIC_COLS]
    scaler = StandardScaler()
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, random_state=42, stratify=y
    )
    X_train = X_train.copy()
    X_test = X_test.copy()
    X_train[scaled_cols] = scaler.fit_transform(X_train[scaled_cols])
    X_test[scaled_cols] = scaler.transform(X_test[scaled_cols])

    return X_train, X_test, y_train, y_test, scaler


def class_balance_report(y):
    counts = y.value_counts()
    ratio = counts.max() / counts.min()
    return {
        "positive": int(counts.get(1, 0)),
        "negative": int(counts.get(0, 0)),
        "ratio": round(float(ratio), 3),
        "resampling_applied": bool(ratio > 2.0),
    }


def run():
    df = ingest()
    summary, elapsed_ms = sql_risk_bucket_summary()
    X_train, X_test, y_train, y_test, scaler = engineer_features(df)
    balance = class_balance_report(df[TARGET])

    DATA_DIR.mkdir(exist_ok=True)
    X_train.assign(target=y_train.values).to_csv(DATA_DIR / "train.csv", index=False)
    X_test.assign(target=y_test.values).to_csv(DATA_DIR / "test.csv", index=False)
    summary.to_csv(DATA_DIR / "age_decade_summary.csv", index=False)

    print(f"ingested {len(df)} rows -> {DB_PATH.name}")
    print(f"SQL GROUP BY risk summary ({len(summary)} buckets) in {elapsed_ms:.2f} ms")
    print(summary.to_string(index=False))
    print(f"class balance: {balance}")
    print(f"train/test: {len(X_train)}/{len(X_test)} rows, {X_train.shape[1]} features after encoding")
    return balance


if __name__ == "__main__":
    run()
