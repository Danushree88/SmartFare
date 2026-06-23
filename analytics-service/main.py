# Starts the FastAPI app for the analytics service
import os

from fastapi import FastAPI
from routes import router

PRICING_ENGINE_URL = os.getenv("PRICING_ENGINE_URL", "http://localhost:8001")
DEMAND_SERVICE_URL = os.getenv("DEMAND_SERVICE_URL", "http://localhost:8002")
DRIVER_SERVICE_URL = os.getenv("DRIVER_SERVICE_URL", "http://localhost:8003")
ANALYTICS_SERVICE_URL = os.getenv("ANALYTICS_SERVICE_URL", "http://localhost:8004")
COMPETITOR_SERVICE_URL = os.getenv("COMPETITOR_SERVICE_URL", "http://localhost:8005")
RIDE_SERVICE_URL = os.getenv("RIDE_SERVICE_URL", "http://localhost:8006")

app = FastAPI(title="Analytics Service")
app.include_router(router)
