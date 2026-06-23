# Defines the POST /ride and GET /rides endpoints
import uuid
from datetime import datetime
from fastapi import APIRouter, HTTPException
from models import RideRequest, RideResponse
from pricing_client import fetchPrice
from db import saveRide, getAllRides

router = APIRouter()

@router.post("/ride", response_model=RideResponse)
def createRide(request: RideRequest):
    # Step 1: get price from pricing engine
    try:
        priceData = fetchPrice(
            request.zone, request.hour,
            request.isWeekend, request.isRaining
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Pricing engine error: {e}")

    # Step 2: build the ride record
    rideData = {
        "rideId": str(uuid.uuid4()),
        "zone": request.zone,
        "price": priceData["price"],
        "basePrice": priceData["basePrice"],
        "demandEffect": priceData["demandEffect"],
        "availabilityEffect": priceData["availabilityEffect"],
        "surgeApplied": priceData["surgeApplied"],
        "createdAt": datetime.utcnow().isoformat()
    }

    # Step 3: save to store (memory or DB)
    saveRide(rideData)
    return RideResponse(**rideData)

@router.get("/rides")
def listRides():
    # Returns all rides stored in memory (useful for testing)
    return getAllRides()

@router.get("/health")
def health():
    return {"status": "ok", "service": "ride-service"}
