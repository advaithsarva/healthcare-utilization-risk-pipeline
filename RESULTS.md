# Measured results

All numbers below are copied from an actual run on this machine
(`python pipeline.py && python model.py && python tests_smoke.py`),
2026-09-24. Reproduce with the same three commands.

## 1. Ingestion

- 303 patients loaded from the cached CSV into SQLite (`data/warehouse.db`,
  table `patients_raw`).
- 0 null values in the source data.

## 2. SQL risk-bucket summary (indexed GROUP BY)

Query executed in **1.36 ms** (measured with `time.perf_counter`) over an
indexed `age` column:

| age_decade | n_patients | pct_elevated_risk | avg_cholesterol | avg_resting_bp |
|---|---|---|---|---|
| 20 | 1 | 100.0 | 204.0 | 130.0 |
| 30 | 15 | 73.3 | 216.8 | 125.2 |
| 40 | 72 | 69.4 | 235.8 | 123.9 |
| 50 | 125 | 52.0 | 247.4 | 133.5 |
| 60 | 80 | 40.0 | 259.5 | 136.4 |
| 70 | 10 | 60.0 | 249.6 | 135.8 |

## 3. Class balance (feature-engineering decision gate)

```
{'positive': 165, 'negative': 138, 'ratio': 1.196, 'resampling_applied': False}
```

1.196:1, below the 2:1 threshold used to decide whether SMOTE/undersampling
would run — it did not.

## 4. Feature engineering

- 23 features after one-hot encoding 4 nominal columns (`cp`, `restecg`,
  `slope`, `thal`) and standard-scaling 6 numeric columns.
- Stratified 75/25 split: 227 train rows, 76 test rows.
- No nulls in either split (verified in `tests_smoke.py`).

## 5. Model: Random Forest (300 trees, max_depth 6, min_samples_leaf 3)

```json
{
  "n_train": 227,
  "n_test": 76,
  "roc_auc": 0.8801,
  "pr_auc": 0.9051,
  "accuracy": 0.75,
  "precision": 0.7292,
  "recall": 0.8537,
  "confusion_matrix": {"tn": 22, "fp": 13, "fn": 6, "tp": 35},
  "pca_explained_variance_ratio": [0.2542, 0.146]
}
```

Majority-class baseline accuracy on this test split would be 41/76 =
0.539 (predicting "elevated risk" for everyone); the model's 0.75 accuracy
and 0.88 ROC-AUC clear that baseline by a wide margin.

Top 5 features by Random Forest importance:

| feature | importance |
|---|---|
| thal_2 | 0.1477 |
| cp_0 | 0.1397 |
| oldpeak | 0.1034 |
| thal_3 | 0.0865 |
| thalach | 0.0783 |

`thal` (thalassemia test result) and `cp` (chest pain type) dominating is
consistent with established cardiac-risk literature; this is not a novel
clinical finding, just a sanity check that the model learned a sensible
signal rather than an artifact of the encoding.

## 6. Tests

```
$ python tests_smoke.py
PASS test_ingest_row_count
PASS test_sql_summary_covers_all_rows
PASS test_class_balance_report_matches_measured_counts
PASS test_feature_engineering_no_leakage_and_no_nulls
PASS test_model_beats_majority_baseline
PASS test_metrics_file_written
PASS test_pca_projection_has_two_components_only

7/7 tests passed
```

## 7. Dashboard

`streamlit run dashboard.py` verified to serve HTTP 200 on a local port
(headless smoke check) before being handed off as the interactive
deliverable; it renders KPI tiles, the SQL risk-bucket bar chart, ROC and
Precision-Recall curves, a feature-importance chart, the exploratory PCA
scatter, and a confusion-matrix table, all read from the CSV/JSON files
`pipeline.py`/`model.py` already wrote (no retraining inside the
dashboard process).

## 8. Limitations, stated plainly

- 303 patients / 76-test-row holdout is small; single-patient flips move
  accuracy by more than a point. Read these numbers as proof-of-pipeline,
  not a clinically validated model.
- The 1.196:1 class balance means this dataset didn't actually exercise
  the SMOTE/undersampling code path — that's an honest reflection of the
  data, not a gap in the pipeline, and `pipeline.class_balance_report`
  would trigger resampling automatically on a more imbalanced input.
- PCA's first two components explain only 25.4% + 14.6% = 40% of variance
  — the scatter plot is a rough visual aid, not a claim that risk
  collapses cleanly onto two axes.
