import pandas as pd


def buildAvgPriceChart(avgPriceByZone: dict) -> pd.DataFrame:
    """Builds bar chart data for average price per zone."""
    if not avgPriceByZone:
        return pd.DataFrame(columns=["zone", "avgPrice"])
    rows = [{"zone": z, "avgPrice": v} for z, v in avgPriceByZone.items()]
    return pd.DataFrame(rows)


def buildRideHistoryChart(rides: list) -> pd.DataFrame:
    """Builds line chart data: time vs price with zone for color grouping."""
    if not rides:
        return pd.DataFrame(columns=["createdAt", "price", "zone"])
    rows = []
    for r in rides:
        rows.append(
            {
                "createdAt": r.get("createdAt", ""),
                "price": float(r.get("price", 0)),
                "zone": r.get("zone", "?"),
            }
        )
    return pd.DataFrame(rows)


def buildDriverDemandChart(driverCount: int, demandScore: float) -> dict:
    """Returns supply/demand ratio and a human-readable balance label."""
    ratio = driverCount / max(demandScore, 0.1)
    if ratio < 1.0:
        label = "Shortage"
    elif ratio >= 2.0:
        label = "Surplus"
    else:
        label = "Balanced"
    return {"supplyDemandRatio": ratio, "label": label}


def buildFeatureImpactData(explanation: dict) -> pd.DataFrame:
    """Turns explanation contributions into a horizontal bar chart dataframe."""
    if not explanation:
        return pd.DataFrame(columns=["feature", "contribution"])
    pairs = [
        ("Hour", explanation.get("hourContribution", 0)),
        ("Demand", explanation.get("demandContribution", 0)),
        ("Drivers", explanation.get("driverContribution", 0)),
        ("Vehicle", explanation.get("vehicleContribution", 0)),
        ("Loyalty", explanation.get("loyaltyDiscount", 0)),
        ("Rain", explanation.get("rainContribution", 0)),
    ]
    return pd.DataFrame([{"feature": a, "contribution": float(b)} for a, b in pairs])
