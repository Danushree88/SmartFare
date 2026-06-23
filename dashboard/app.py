import time
from datetime import datetime
import pandas as pd
import plotly.express as px
import streamlit as st

from api_client import fetchDemandScore, fetchDriverCount, fetchInsights, fetchRecentRides, fetchAgentLogs
from audit_agent import run_surge_audit

st.set_page_config(
    page_title="Dynamic Pricing Dashboard",
    layout="wide",
    page_icon="🚗",
)

if "lastRefresh" not in st.session_state:
    st.session_state.lastRefresh = time.time()
if "surge_audits" not in st.session_state:
    st.session_state.surge_audits = {}

if time.time() - st.session_state.lastRefresh > 5:
    st.session_state.lastRefresh = time.time()
    st.rerun()

st.title("Dynamic Pricing Dashboard")
st.caption("Live ML-powered pricing: natively track analytics and view Agent Driver-Matching reasoning logs.")

tab1, tab2 = st.tabs(["Live Overview & Analytics", "Agent Driver-Matching Reasoning"])

with tab1:
    st.subheader("Live Market Overview")
    hour = datetime.now().hour
    
    try:
        ins = fetchInsights()
    except Exception:
        ins = {}
        
    zones = ["A", "B", "C", "D"]
    rides = fetchRecentRides()
    
    r1, r2 = st.columns([2, 1])
    with r1:
        st.markdown("**Live Ride Analytics Overview**")
        if rides:
            df_rides = pd.DataFrame(rides)
            cols_to_show = [c for c in ["rideId", "zone", "price", "createdAt", "surgeApplied"] if c in df_rides.columns]
            st.dataframe(df_rides[cols_to_show].head(15), hide_index=True, use_container_width=True)
            
            chart_df = df_rides.copy()
            if "createdAt" in chart_df:
                fig = px.line(chart_df, x="createdAt", y="price", color="zone", markers=True, title="Recent Prices by Zone")
                st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No rides logged yet.")

    with r2:
        st.markdown("**Automated Surge Audit Agent**")
        st.caption("The AI continuously monitors zones for surges and automatically investigates root causes.")
        
        surge_found = False
        for z in zones:
            dm = fetchDemandScore(z, hour).get("demandScore", 1.0)
            dc = fetchDriverCount(z).get("driverCount", 0)
            avg = ins.get("avgPriceByZone", {}).get(z, 0.0) if ins else 0.0
            
            if dm > 1.2:
                surge_found = True
                audit_key = f"audit_{z}"
                if audit_key not in st.session_state:
                    with st.spinner(f"Agent investigating surge in Zone {z}..."):
                        findings = run_surge_audit(z, dm, dc, rides, avg)
                        st.session_state[audit_key] = findings
                
                st.warning(f"🚨 **Surge Detected in Zone {z}**\n\n{st.session_state[audit_key]}")
            else:
                if f"audit_{z}" in st.session_state:
                    del st.session_state[f"audit_{z}"]
                    
        if not surge_found:
            st.success("No active surges detected across all zones. Demand is stable.")

with tab2:
    st.subheader("Agent Dispatch Audit Trail")
    st.markdown("Transparency logs: See exactly *why* the Agent selected a specific driver for each rider.")
    
    logs = fetchAgentLogs()
    if logs:
        for log in logs:
            with st.expander(f"Ride {log.get('rideId')} -> Driver {log.get('chosenDriverId')} (Date: {log.get('createdAt')})"):
                st.markdown(f"**Agent Reasoning:**\n\n{log.get('reasoning')}")
                if log.get('toolCallsMade'):
                    st.markdown("**Tools Evaluated:**")
                    st.json(log.get('toolCallsMade'))
    else:
        st.info("No agent logs available yet. Make sure rides are being actively booked.")