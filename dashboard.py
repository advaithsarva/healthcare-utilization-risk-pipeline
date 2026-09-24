# -*- coding: utf-8 -*-
"""Interactive Streamlit dashboard over the pipeline's saved outputs.
Run: streamlit run dashboard.py
Reads only the CSV/JSON files pipeline.py and model.py already wrote --
no retraining happens inside the dashboard process itself."""
import json
from pathlib import Path

import pandas as pd
import streamlit as st

DATA_DIR = Path(__file__).parent / "data"

st.set_page_config(page_title="Cardiac Risk Utilization Dashboard", layout="wide")
st.title("Cardiac Risk / Care-Management Utilization Dashboard")
st.caption(
    "Flags which patients are at elevated near-term cardiac risk so "
    "care-management can prioritize outreach, instead of that risk only "
    "surfacing later as an ED visit. Source: UCI Cleveland Heart Disease "
    "dataset, 303 patients."
)

metrics_path = DATA_DIR / "metrics.json"
if not metrics_path.exists():
    st.error("No metrics.json found. Run `python pipeline.py && python model.py` first.")
    st.stop()

metrics = json.loads(metrics_path.read_text())
summary = pd.read_csv(DATA_DIR / "age_decade_summary.csv")
importance = pd.read_csv(DATA_DIR / "feature_importance.csv", index_col=0)
roc = pd.read_csv(DATA_DIR / "roc_curve.csv")
pr = pd.read_csv(DATA_DIR / "pr_curve.csv")
pca = pd.read_csv(DATA_DIR / "pca_projection.csv")

c1, c2, c3, c4 = st.columns(4)
c1.metric("Patients scored (test set)", metrics["n_test"])
c2.metric("ROC-AUC", metrics["roc_auc"])
c3.metric("PR-AUC", metrics["pr_auc"])
c4.metric("Recall (elevated-risk caught)", metrics["recall"])

st.subheader("Executive view — risk prevalence by age decade (SQL GROUP BY)")
st.bar_chart(summary.set_index("age_decade")["pct_elevated_risk"])
st.dataframe(summary, use_container_width=True)

col_a, col_b = st.columns(2)
with col_a:
    st.subheader("ROC curve")
    st.line_chart(roc.set_index("fpr")["tpr"])
with col_b:
    st.subheader("Precision-Recall curve")
    st.line_chart(pr.set_index("recall")["precision"])

st.subheader("Top predictive features (Random Forest importances)")
st.bar_chart(importance.head(10))

st.subheader("Exploratory PCA projection (2 components, not model input)")
st.caption(
    f"Explained variance: PC1 {metrics['pca_explained_variance_ratio'][0]:.1%}, "
    f"PC2 {metrics['pca_explained_variance_ratio'][1]:.1%} — a visualization aid, "
    "not a claim that 2 dimensions capture most of the signal."
)
st.scatter_chart(pca, x="pc1", y="pc2", color="target")

with st.expander("Confusion matrix (test set, threshold 0.5)"):
    cm = metrics["confusion_matrix"]
    st.table(pd.DataFrame(
        [[cm["tn"], cm["fp"]], [cm["fn"], cm["tp"]]],
        index=["Actual: low risk", "Actual: elevated risk"],
        columns=["Predicted: low risk", "Predicted: elevated risk"],
    ))
