# healthcare-utilization-risk-pipeline

An end-to-end analytics pipeline for a healthcare utilization-management
problem: flag which patients are at elevated near-term cardiac risk so
care-management can prioritize outreach (check-ins, medication review)
instead of that risk only surfacing later as an avoidable emergency-
department visit. Built as a Data Analytics course PBL — raw data
ingestion through an interactive dashboard with predictive ML insights —
and scoped to be a real, finishable single-session build rather than a
maximal one.

## Data

UCI Cleveland Heart Disease dataset, 303 patients, 13 clinical features
(age, resting BP, cholesterol, max heart rate, chest-pain type, etc.) plus
a binary target (presence of heart disease). Pulled at run time from a
public GitHub mirror of the same widely-used Kaggle/UCI CSV and cached
locally in `data/raw_heart.csv`. Chosen because it is real clinical data
with no missing values (so the pipeline's feature-engineering work is
genuinely about encoding/scaling/dimensionality, not about repeating
Assignment 1's imputation work) and small enough to stay in scope.

## Pipeline

```
pipeline.py   raw CSV -> SQLite warehouse -> SQL GROUP BY risk summary
              -> one-hot encode nominal columns -> scale numeric columns
              -> stratified train/test split -> data/train.csv, test.csv

model.py      RandomForestClassifier -> ROC-AUC, PR-AUC, confusion matrix,
              feature importances, exploratory 2-D PCA -> data/metrics.json

dashboard.py  streamlit run dashboard.py — reads the CSV/JSON files above,
              does not retrain
```

Run in order:

```
python pipeline.py
python model.py
streamlit run dashboard.py
python tests_smoke.py
```

## Design decisions, stated rather than assumed

- **No SMOTE/undersampling.** Measured class split is 165 positive / 138
  negative (54.5% / 45.5%, ratio 1.20:1). `pipeline.class_balance_report`
  computes this and only flags resampling above a 2:1 ratio. Applying
  SMOTE to a near-balanced set adds synthetic noise without fixing a real
  problem, so it wasn't applied here — see `pipeline.py`'s docstring.
- **PCA is exploratory, not load-bearing.** 13 features is not
  high-dimensional enough that a Random Forest needs dimensionality
  reduction to train; the 2-component PCA in `model.py` exists only to
  give the dashboard a 2-D "risk landscape" scatter plot, and is labeled
  as such rather than implied to be doing more.
- **One-hot, not ordinal, encoding for nominal columns.** `cp`, `restecg`,
  `slope`, and `thal` are small integers in the source CSV but represent
  unordered categories (e.g. chest-pain type), not a scale — treating
  "type 2" as double "type 1" would be a real modeling error, so those
  four columns are one-hot encoded instead.
- **No MAE reported.** MAE is a regression metric; this is a binary
  classifier, so ROC-AUC and PR-AUC (both named in the course rubric) are
  reported instead, along with accuracy/precision/recall/confusion matrix.
- **Random Forest, not XGBoost.** The rubric names either. Random Forest
  is already in the project's one dependency (`scikit-learn`); adding
  `xgboost` for a 303-row dataset would be a dependency with no measured
  benefit over the simpler model.

## Measured results

See `RESULTS.md` for the full numbers (ROC-AUC 0.8801, PR-AUC 0.9051 on a
76-row held-out test set) and `tests_smoke.py` (7/7 passing) for what's
verified automatically.

## Known limitations

- 303 patients is a small dataset for a tree ensemble; the 76-row test
  set means single-patient misclassifications move accuracy by more than
  a point. Numbers should be read as a proof-of-pipeline result, not a
  clinical-grade model.
- This is a risk-stratification tool for prioritizing outreach, not a
  diagnostic device, and isn't validated for that use.
- The SQLite "warehouse" is a single-file local database, standing in for
  a real data warehouse (Snowflake/BigQuery/Postgres) at a scale this
  project doesn't need.
