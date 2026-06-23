# Fires fake ride requests at the Ride Service
import requests
import random
import os
from patterns import ZONES, shouldRain

RIDE_URL = os.getenv("RIDE_SERVICE_URL", "http://localhost:8006")

def generateRide(hour: int):
    # Creates one random ride request and sends it to the Ride Service
    zone = random.choice(ZONES)
    payload = {
        "zone": zone,
        "hour": hour,
        "isWeekend": False,
        "isRaining": shouldRain(hour),
        "riderId": f"sim-rider-{random.randint(1000, 9999)}"
    }
    try:
        response = requests.post(f"{RIDE_URL}/ride", json=payload, timeout=5)
        data = response.json()
        print(f"  Ride zone={zone} hour={hour} price={data.get('price')} surge={data.get('surgeApplied')}")
    except Exception as e:
        print(f"  Ride request failed: {e}")
