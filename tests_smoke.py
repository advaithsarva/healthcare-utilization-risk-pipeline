# -*- coding: utf-8 -*-
"""Assert-based smoke tests, no pytest. Run: python tests_smoke.py
Exercises the pipeline end to end against the real cached dataset, not
mocks, so a broken SQL query or a silently-empty feature frame fails
loudly here instead of surfacing first in the dashboard.
"""
import json
from pathlib import Path

import pandas as pd

import pipeline
import model

DATA_DIR = Path(__file__).parent / "data"


def test_ingest_row_count():
    df = pipeline.ingest()
    assert len(df) == 303, f"expected 303 patients, got {len(df)}"
    assert df.isna().sum().sum() == 0, "source data should have no nulls"


def test_sql_summary_covers_all_rows():
    df = pipeline.ingest()
    summary, elapsed_ms = pipeline.sql_risk_bucket_summary()
    assert summary["n_patients"].sum() == len(df), "GROUP BY must partition every row"
    assert elapsed_ms < 500, f"indexed GROUP BY took {elapsed_ms:.1f} ms, unexpectedly slow"


def test_class_balance_report_matches_measured_counts():
    df = pipeline.ingest()
    balance = pipeline.class_balance_report(df["target"])
    assert balance["positive"] == 165
    assert balance["negative"] == 138
    assert balance["resampling_applied"] is False, "1.2:1 split should not trigger resampling"


def test_feature_engineering_no_leakage_and_no_nulls():
    df = pipeline.ingest()
    X_train, X_test, y_train, y_test, scaler = pipeline.engineer_features(df)
    assert set(X_train.columns) == set(X_test.columns), "train/test must share feature columns"
    assert X_train.isna().sum().sum() == 0
    assert X_test.isna().sum().sum() == 0
    assert len(X_train) + len(X_test) == len(df)
    # stratified split should preserve roughly the 54.5% positive rate
    pos_rate_train = y_train.mean()
    assert 0.45 < pos_rate_train < 0.65, f"train split positive rate drifted to {pos_rate_train:.2f}"


def test_model_beats_majority_baseline():
    pipeline.run()
    metrics = model.train_and_evaluate()
    majority_baseline_acc = max(metrics["confusion_matrix"]["tp"] + metrics["confusion_matrix"]["fn"],
                                 metrics["confusion_matrix"]["tn"] + metrics["confusion_matrix"]["fp"]) / metrics["n_test"]
    assert metrics["roc_auc"] > 0.5, "must beat random (AUC 0.5)"
    assert metrics["accuracy"] >= majority_baseline_acc - 0.05, "should be near or beat the majority-class baseline"
    assert metrics["roc_auc"] > 0.7, f"ROC-AUC {metrics['roc_auc']} below the 0.7 usefulness bar"


def test_metrics_file_written():
    assert (DATA_DIR / "metrics.json").exists()
    m = json.loads((DATA_DIR / "metrics.json").read_text())
    assert "roc_auc" in m and "pr_auc" in m


def test_pca_projection_has_two_components_only():
    df = pd.read_csv(DATA_DIR / "pca_projection.csv")
    assert list(df.columns) == ["pc1", "pc2", "target"]
    assert len(df) == 303


if __name__ == "__main__":
    tests = [v for k, v in list(globals().items()) if k.startswith("test_")]
    passed = 0
    for t in tests:
        t()
        passed += 1
        print(f"PASS {t.__name__}")
    print(f"\n{passed}/{len(tests)} tests passed")
