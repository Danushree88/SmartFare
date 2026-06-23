# Handles HTTP communication with the Pricing Engine service
import os
import requests

PRICING_ENGINE_URL = os.getenv("PRICING_ENGINE_URL", "http://localhost:8001")


def fetchPrice(zone: str, hour: int, isWeekend: bool, isRaining: bool) -> dict:
    """Calls the pricing engine and returns the price breakdown for a new ride."""
    payload = {
        "zone": zone,
        "hour": hour,
        "isRaining": 1 if isRaining else 0,
        "vehicleType": 0,
        "loyalty": 0,
        "rideDuration": 30,
        "numPastRides": 0,
        "avgRating": 4.0,
    }
    response = requests.post(f"{PRICING_ENGINE_URL}/price", json=payload, timeout=5)
    response.raise_for_status()
    data = response.json()
    return {
        "price": data["price"],
        "basePrice": data["basePrice"],
        "demandEffect": data["demandEffect"],
        "availabilityEffect": data["availabilityEffect"],
        "surgeApplied": data["surgeApplied"],
    }
