import os

import requests

PRICING_ENGINE_URL = os.getenv("PRICING_ENGINE_URL", "http://localhost:8001")
DEMAND_SERVICE_URL = os.getenv("DEMAND_SERVICE_URL", "http://localhost:8002")
DRIVER_SERVICE_URL = os.getenv("DRIVER_SERVICE_URL", "http://localhost:8003")
ANALYTICS_SERVICE_URL = os.getenv("ANALYTICS_SERVICE_URL", "http://localhost:8004")
COMPETITOR_SERVICE_URL = os.getenv("COMPETITOR_SERVICE_URL", "http://localhost:8005")
RIDE_SERVICE_URL = os.getenv("RIDE_SERVICE_URL", "http://localhost:8006")
AGENT_SERVICE_URL = os.getenv("AGENT_SERVICE_URL", "http://localhost:8010")

_ZONE_INT = {"A": 0, "B": 1, "C": 2, "D": 3}


def fetchPrice(
    zone: str,
    hour: int,
    vehicleType: int,
    loyalty: int,
    rideDuration: int,
    numPastRides: int,
    avgRating: float,
    isWeekend: bool,
    isRaining: bool,
) -> dict:
    """POSTs a full feature vector to pricing-engine /price and returns the JSON body."""
    try:
        z = zone.upper()
        if z not in _ZONE_INT:
            return _priceFallback()
        ds = fetchDemandScore(z, hour).get("demandScore", 1.0)
        dc = fetchDriverCount(z).get("driverCount", 20)
        payload = {
            "zone": _ZONE_INT[z],
            "hour": hour,
            "demandScore": float(ds),
            "driverCount": int(dc),
            "vehicleType": vehicleType,
            "loyalty": loyalty,
            "rideDuration": rideDuration,
            "numPastRides": numPastRides,
            "avgRating": avgRating,
            "isRaining": 1 if isRaining else 0,
        }
        r = requests.post(f"{PRICING_ENGINE_URL}/price", json=payload, timeout=8)
        r.raise_for_status()
        return r.json()
    except Exception:
        return _priceFallback()


def _priceFallback() -> dict:
    """Safe default when pricing-engine is unreachable or input is invalid."""
    return {
        "price": 0.0,
        "basePrice": 0.0,
        "demandEffect": 0.0,
        "availabilityEffect": 0.0,
        "surgeApplied": False,
        "explanation": {},
    }


def fetchDriverCount(zone: str) -> dict:
    """GETs driver count for a zone from driver-service."""
    try:
        r = requests.get(f"{DRIVER_SERVICE_URL}/drivers/{zone}", timeout=3)
        r.raise_for_status()
        j = r.json()
        return {"zone": zone, "driverCount": int(j.get("driver_count", 0))}
    except Exception:
        return {"zone": zone, "driverCount": 0}


def fetchDemandScore(zone: str, hour: int) -> dict:
    """GETs demand score for a zone from demand-service (hour is echoed for UI)."""
    try:
        r = requests.get(f"{DEMAND_SERVICE_URL}/demand/{zone}", timeout=3)
        r.raise_for_status()
        j = r.json()
        return {
            "zone": zone,
            "hour": hour,
            "demandScore": float(j.get("demand_score", 1.0)),
        }
    except Exception:
        return {"zone": zone, "hour": hour, "demandScore": 1.0}


def fetchInsights() -> dict:
    """GETs aggregated analytics from analytics-service."""
    try:
        r = requests.get(f"{ANALYTICS_SERVICE_URL}/insights", timeout=3)
        r.raise_for_status()
        return r.json()
    except Exception:
        return {"avgPriceByZone": {}, "peakHours": [], "totalLogs": 0}


def fetchRecentRides() -> list:
    """GETs recent rides from ride-service."""
    try:
        r = requests.get(f"{RIDE_SERVICE_URL}/rides", timeout=3)
        r.raise_for_status()
        data = r.json()
        return data if isinstance(data, list) else []
    except Exception:
        return []


def fetchCompetitorPrice(zone: str) -> dict:
    """GETs competitor benchmark price for a zone."""
    try:
        r = requests.get(f"{COMPETITOR_SERVICE_URL}/compete/{zone}", timeout=3)
        r.raise_for_status()
        j = r.json()
        return {"zone": zone, "competitorPrice": float(j.get("competitor_price", 0.0))}
    except Exception:
        return {"zone": zone, "competitorPrice": 0.0}


def logPricingDecision(
    zone: str,
    hour: int,
    price: float,
    demandEffect: float,
    availabilityEffect: float,
    surgeApplied: bool,
) -> None:
    """Fire-and-forget POST to analytics /log for a simulated pricing decision."""
    try:
        requests.post(
            f"{ANALYTICS_SERVICE_URL}/log",
            json={
                "zone": zone,
                "hour": hour,
                "price": price,
                "demandEffect": demandEffect,
                "availabilityEffect": availabilityEffect,
                "surgeApplied": surgeApplied,
            },
            timeout=2,
        )
    except Exception:
        pass

def fetchAgentLogs() -> list:
    """GETs recent agent dispatch logs."""
    try:
        r = requests.get(f"{AGENT_SERVICE_URL}/dispatch/logs", timeout=3)
        r.raise_for_status()
        data = r.json()
        return data if isinstance(data, list) else []
    except Exception:
        return []
