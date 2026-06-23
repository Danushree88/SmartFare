# Calls the Driver Service to update driver availability for all zones
import requests
import os
from patterns import ZONES, getDriverCount

DRIVER_URL = os.getenv("DRIVER_SERVICE_URL", "http://localhost:8003")

def updateDriverCounts(hour: int):
    # Posts a fresh driver count for each zone based on current hour
    for zone in ZONES:
        count = getDriverCount(hour)
        payload = {"zone": zone, "driver_count": count}
        try:
            requests.post(f"{DRIVER_URL}/drivers", json=payload, timeout=3)
        except Exception as e:
            print(f"Driver update failed for zone {zone}: {e}")
