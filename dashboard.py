# -*- coding: utf-8 -*-
"""Interactive Streamlit dashboard over the pipeline's saved outputs.
Run: streamlit run dashboard.py
Reads only the CSV/JSON files pipeline.py and model.py already wrote --
no retraining happens inside the dashboard process itself.
Styled with the ZERO UI design system (zero_theme.py + .streamlit/config.toml)."""
import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import zero_theme

DATA_DIR = Path(__file__).parent / "data"

st.set_page_config(page_title="Cardiac Risk Utilization Dashboard", layout="wide")
zero_theme.register_plotly_template()
st.markdown(zero_theme.CSS, unsafe_allow_html=True)

with st.sidebar:
    st.markdown(zero_theme.sidebar_brand(), unsafe_allow_html=True)

st.markdown(
    zero_theme.page_head("Cardiac Risk / Utilization", "Dashboard"),
    unsafe_allow_html=True,
)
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

st.markdown(
    zero_theme.section_head("01", "Risk prevalence by age decade", "SQL GROUP BY"),
    unsafe_allow_html=True,
)
fig_prev = go.Figure(
    go.Bar(
        x=summary["age_decade"],
        y=summary["pct_elevated_risk"],
        marker_color=zero_theme.ACCENT,
        hovertemplate="%{x}<br>%{y:.1%}<extra></extra>",
    )
)
fig_prev.update_layout(yaxis_tickformat=".0%")
st.plotly_chart(fig_prev, use_container_width=True)
st.dataframe(summary, use_container_width=True)

col_a, col_b = st.columns(2)
with col_a:
    st.markdown(zero_theme.section_head("02", "ROC curve"), unsafe_allow_html=True)
    fig_roc = go.Figure(
        go.Scatter(
            x=roc["fpr"], y=roc["tpr"], mode="lines",
            line=dict(color=zero_theme.ACCENT, width=2),
            hovertemplate="FPR %{x:.3f}<br>TPR %{y:.3f}<extra></extra>",
        )
    )
    fig_roc.update_layout(xaxis_title="False positive rate", yaxis_title="True positive rate")
    st.plotly_chart(fig_roc, use_container_width=True)
with col_b:
    st.markdown(zero_theme.section_head("03", "Precision-Recall curve"), unsafe_allow_html=True)
    fig_pr = go.Figure(
        go.Scatter(
            x=pr["recall"], y=pr["precision"], mode="lines",
            line=dict(color=zero_theme.MOSS, width=2),
            hovertemplate="Recall %{x:.3f}<br>Precision %{y:.3f}<extra></extra>",
        )
    )
    fig_pr.update_layout(xaxis_title="Recall", yaxis_title="Precision")
    st.plotly_chart(fig_pr, use_container_width=True)

st.markdown(
    zero_theme.section_head("04", "Top predictive features", "Random Forest importances"),
    unsafe_allow_html=True,
)
imp = importance.head(10)
fig_imp = go.Figure(
    go.Bar(
        x=imp.iloc[:, 0],
        y=list(imp.index),
        orientation="h",
        marker_color=zero_theme.VIOLET,
        hovertemplate="%{y}<br>%{x:.4f}<extra></extra>",
    )
)
fig_imp.update_layout(yaxis_autorange="reversed")
st.plotly_chart(fig_imp, use_container_width=True)

st.markdown(
    zero_theme.section_head("05", "Exploratory PCA projection", "2 components · not model input"),
    unsafe_allow_html=True,
)
st.caption(
    f"Explained variance: PC1 {metrics['pca_explained_variance_ratio'][0]:.1%}, "
    f"PC2 {metrics['pca_explained_variance_ratio'][1]:.1%} — a visualization aid, "
    "not a claim that 2 dimensions capture most of the signal."
)
fig_pca = go.Figure(
    go.Scatter(
        x=pca["pc1"], y=pca["pc2"], mode="markers",
        marker=dict(
            size=7,
            color=[zero_theme.TARGET_COLORS.get(int(t), zero_theme.MUTE) for t in pca["target"]],
        ),
        hovertemplate="PC1 %{x:.2f}<br>PC2 %{y:.2f}<extra></extra>",
    )
)
st.plotly_chart(fig_pca, use_container_width=True)

with st.expander("Confusion matrix (test set, threshold 0.5)"):
    cm = metrics["confusion_matrix"]
    st.table(pd.DataFrame(
        [[cm["tn"], cm["fp"]], [cm["fn"], cm["tp"]]],
        index=["Actual: low risk", "Actual: elevated risk"],
        columns=["Predicted: low risk", "Predicted: elevated risk"],
    ))