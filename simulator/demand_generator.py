# Calls the Demand Service to update demand scores for all zones
import requests
import os
from patterns import ZONES, getDemandScore, shouldRain

DEMAND_URL = os.getenv("DEMAND_SERVICE_URL", "http://localhost:8002")

def updateDemandScores(hour: int):
    # Posts a fresh demand score for each zone based on current hour
    for zone in ZONES:
        isRaining = shouldRain(hour)
        score = getDemandScore(hour, isRaining)
        payload = {"zone": zone, "demand_score": score}
        try:
            requests.post(f"{DEMAND_URL}/demand", json=payload, timeout=3)
        except Exception as e:
            print(f"Demand update failed for zone {zone}: {e}")
