# POST /log writes a pricing event, GET /insights returns aggregated data
from fastapi import APIRouter, BackgroundTasks
from models import PricingLog, InsightResponse
from db import writeLog, readInsights

router = APIRouter()

@router.post("/log", status_code=202)
def logPricingDecision(log: PricingLog, background: BackgroundTasks):
    # Runs writeLog as a background task so it never slows the caller
    background.add_task(writeLog, log.dict())
    return {"status": "accepted"}

@router.get("/insights")
def getInsights():
    # Returns aggregated pricing stats from the log store
    return readInsights()

@router.get("/health")
def health():
    return {"status": "ok", "service": "analytics-service"}
