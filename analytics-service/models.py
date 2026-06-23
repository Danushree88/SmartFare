# Data shapes for logging and insight responses
from pydantic import BaseModel

class PricingLog(BaseModel):
    zone: str
    hour: int
    price: float
    demandEffect: float
    availabilityEffect: float
    surgeApplied: bool

class InsightResponse(BaseModel):
    avgPriceByZone: dict
    peakHours: list
    totalLogs: int
