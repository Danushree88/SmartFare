# Runs the simulation loop - updates state and fires ride requests every 3 seconds
import os
import time
from datetime import datetime
from demand_generator import updateDemandScores
from driver_generator import updateDriverCounts
from ride_generator import generateRide

PRICING_ENGINE_URL = os.getenv("PRICING_ENGINE_URL", "http://localhost:8001")
DEMAND_SERVICE_URL = os.getenv("DEMAND_SERVICE_URL", "http://localhost:8002")
DRIVER_SERVICE_URL = os.getenv("DRIVER_SERVICE_URL", "http://localhost:8003")
ANALYTICS_SERVICE_URL = os.getenv("ANALYTICS_SERVICE_URL", "http://localhost:8004")
COMPETITOR_SERVICE_URL = os.getenv("COMPETITOR_SERVICE_URL", "http://localhost:8005")
RIDE_SERVICE_URL = os.getenv("RIDE_SERVICE_URL", "http://localhost:8006")

def runSimulation():
    print("Simulator started. Press Ctrl+C to stop.")
    while True:
        currentHour = datetime.utcnow().hour
        print(f"\n--- Tick at hour {currentHour} ---")

        # Update system state before firing ride request
        updateDemandScores(currentHour)
        updateDriverCounts(currentHour)
        generateRide(currentHour)

        time.sleep(3)

if __name__ == "__main__":
    runSimulation()
