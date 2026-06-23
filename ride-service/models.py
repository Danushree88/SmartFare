# Pydantic models define what data the API accepts and returns
from pydantic import BaseModel

class RideRequest(BaseModel):
    zone: str
    hour: int
    isWeekend: bool
    isRaining: bool
    riderId: str

class RideResponse(BaseModel):
    rideId: str
    zone: str
    price: float
    basePrice: float
    demandEffect: float
    availabilityEffect: float
    surgeApplied: bool
    createdAt: str
