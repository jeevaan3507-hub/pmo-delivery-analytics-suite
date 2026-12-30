"""Streamlit PMO Delivery, EVM & Slippage Risk Dashboard."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from src.analytics import (
    build_portfolio_status_memo,
    get_project_evm,
    get_risk_summary,
    get_sprint_velocity,
    train_slippage_model,
)
from src.seed_pmo import DEFAULT_DB_PATH, seed_pmo_db

st.set_page_config(page_title="PMO Delivery Analytics Suite", page_icon="📈", layout="wide")
if not DEFAULT_DB_PATH.exists():
    seed_pmo_db(DEFAULT_DB_PATH)

st.title("📈 PMO Delivery, EVM & Slippage Risk Dashboard")
st.caption("Synthetic enterprise portfolio tracking Earned Value Management (CPI/SPI), sprint velocity, RAID risk heat, and ML task-slippage probability.")

evm_df = pd.DataFrame(get_project_evm(DEFAULT_DB_PATH))
vel_df = pd.DataFrame(get_sprint_velocity(DEFAULT_DB_PATH))
risk_df = pd.DataFrame(get_risk_summary(DEFAULT_DB_PATH))
model = train_slippage_model(DEFAULT_DB_PATH)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Active Projects", len(evm_df))
c2.metric("Red Projects", int((evm_df["rag_status"] == "Red").sum()))
c3.metric("Portfolio Avg CPI", f"{evm_df['cpi'].mean():.2f}")
c4.metric("Slippage Model Test Acc", f"{model.test_accuracy_pct:.1f}%")

st.subheader("Executive Portfolio Status Memo")
st.markdown(build_portfolio_status_memo(DEFAULT_DB_PATH))

col_a, col_b = st.columns(2)
with col_a:
    st.subheader("EVM Health Matrix (CPI vs. SPI)")
    fig_evm = px.scatter(
        evm_df,
        x="spi",
        y="cpi",
        size="bac",
        color="rag_status",
        hover_name="project_name",
        color_discrete_map={"Green": "#2ca02c", "Amber": "#ffbf00", "Red": "#d62728"},
    )
    fig_evm.add_hline(y=1.0, line_dash="dash", line_color="gray")
    fig_evm.add_vline(x=1.0, line_dash="dash", line_color="gray")
    st.plotly_chart(fig_evm, use_container_width=True)

with col_b:
    st.subheader("Budget Variance (VAC = BAC - EAC)")
    fig_vac = px.bar(
        evm_df.sort_values("vac"),
        x="project_name",
        y="vac",
        color="rag_status",
        color_discrete_map={"Green": "#2ca02c", "Amber": "#ffbf00", "Red": "#d62728"},
    )
    st.plotly_chart(fig_vac, use_container_width=True)

st.subheader("Sprint Velocity Trend")
selected_proj = st.selectbox("Select project", evm_df["project_name"].tolist())
proj_vel = vel_df[vel_df["project_name"] == selected_proj]
fig_vel = px.line(proj_vel, x="sprint_num", y=["committed_points", "completed_points", "rolling_3_sprint_velocity"], markers=True)
st.plotly_chart(fig_vel, use_container_width=True)

col_c, col_d = st.columns(2)
with col_c:
    st.subheader("Slippage Risk Drivers (Standardized LogReg Weights)")
    w_df = pd.DataFrame([{"feature": k, "weight": v} for k, v in model.weights.items()]).sort_values("weight")
    st.plotly_chart(px.bar(w_df, x="weight", y="feature", orientation="h"), use_container_width=True)

with col_d:
    st.subheader("Open Risk Summary")
    st.dataframe(risk_df, use_container_width=True)

st.subheader("Full EVM Table")
st.dataframe(evm_df, use_container_width=True)
