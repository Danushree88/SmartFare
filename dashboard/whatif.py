import streamlit as st
import plotly.express as px

from api_client import (
    fetchCompetitorPrice,
    fetchDemandScore,
    fetchDriverCount,
    fetchPrice,
    logPricingDecision,
)
from charts import buildDriverDemandChart, buildFeatureImpactData


def _mapVehicleCode(choice: str) -> int:
    """Maps vehicle label to model code Economy=0, Premium=1."""
    return 0 if choice == "Economy" else 1


def _mapLoyaltyCode(label: str) -> int:
    """Maps loyalty label to model code Regular=0, Silver=1, Gold=2."""
    return {"Regular": 0, "Silver": 1, "Gold": 2}[label]


def _zoneLetter(label: str) -> str:
    """Extracts zone letter A/B/C from the selectbox label."""
    return label[0]


def renderWhatIfPanel() -> None:
    """Shows inputs and runs the what-if price simulation against live services."""
    st.subheader("Price simulator")
    colL, colR = st.columns(2)
    with colL:
        zLabel = st.selectbox(
            "Zone",
            ["A (Urban)", "B (Suburban)", "C (Rural/Mixed)"],
        )
        vehicle = st.radio("Vehicle type", ["Economy", "Premium"], horizontal=True)
        hour = st.slider("Hour of day", 0, 23, 12)
        duration = st.slider("Ride duration (minutes)", 5, 60, 15)
    with colR:
        loyalty = st.selectbox("Loyalty tier", ["Regular", "Silver", "Gold"])
        rating = st.slider("Driver rating", 1.0, 5.0, 4.5, 0.1)
        pastRides = st.slider("Number of past rides", 0, 500, 10)
        rain = st.checkbox("Is raining")
        weekend = st.checkbox("Is weekend")

    if st.button("Calculate price"):
        zone = _zoneLetter(zLabel)
        vcode = _mapVehicleCode(vehicle)
        lcode = _mapLoyaltyCode(loyalty)
        pdata = fetchPrice(
            zone,
            hour,
            vcode,
            lcode,
            duration,
            pastRides,
            rating,
            weekend,
            rain,
        )
        dinfo = fetchDriverCount(zone)
        dm = fetchDemandScore(zone, hour)
        cinfo = fetchCompetitorPrice(zone)
        ourP = float(pdata.get("price", 0))
        compP = float(cinfo.get("competitorPrice", 0))
        c1, c2, c3 = st.columns(3)
        c1.metric("Our price", f"₹{ourP:.2f}")
        if compP and compP > ourP:
            saveAmt = compP - ourP
            c2.metric("Competitor price", f"₹{compP:.2f}")
            c3.metric("You save", f"₹{saveAmt:.2f}", delta=f"{saveAmt:.2f}")
        else:
            c2.metric("Competitor price", "—")
            c3.metric("You save", "—")
        with st.expander("Why this price"):
            df = buildFeatureImpactData(pdata.get("explanation") or {})
            if len(df) > 0:
                fig = px.bar(df, x="contribution", y="feature", orientation="h")
                st.plotly_chart(fig, use_container_width=True)
        with st.expander("Supply vs demand"):
            dc = int(dinfo.get("driverCount", 0))
            ds = float(dm.get("demandScore", 1.0))
            x1, x2 = st.columns(2)
            x1.metric("Drivers", dc)
            x2.metric("Demand score", f"{ds:.2f}")
            gd = buildDriverDemandChart(dc, ds)
            st.write(f"Status: **{gd['label']}** (ratio {gd['supplyDemandRatio']:.2f})")
            if gd["supplyDemandRatio"] < 1.0:
                st.warning("Low driver supply — surge pricing active")
            if gd["supplyDemandRatio"] >= 2.0:
                st.info("Good driver supply — competitive pricing")
        logPricingDecision(
            zone,
            hour,
            ourP,
            float(pdata.get("demandEffect", 0)),
            float(pdata.get("availabilityEffect", 0)),
            bool(pdata.get("surgeApplied", False)),
        )
