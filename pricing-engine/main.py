from fastapi import FastAPI, HTTPException
from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator
import pickle
import pandas as pd
import psycopg2
import requests
import os
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="Pricing Engine")

BASE_PRICE = float(os.getenv("BASE_PRICE", 120))
SURGE_CAP = float(os.getenv("SURGE_CAP_MULTIPLIER", 2.5))
DEMAND_SERVICE_URL = os.getenv("DEMAND_SERVICE_URL", "http://localhost:8002")
DRIVER_SERVICE_URL = os.getenv("DRIVER_SERVICE_URL", "http://localhost:8003")
COMPETITOR_SERVICE_URL = os.getenv("COMPETITOR_SERVICE_URL", "http://localhost:8005")

with open("model.pkl", "rb") as f:
    model = pickle.load(f)

with open("features.pkl", "rb") as f:
    FEATURES = pickle.load(f)

# Model expects zone 0-3 for A-D; UI "Urban/Suburban/Rural" maps to A/B/C (same as 0/1/2).
ZONE_MAP = {"A": 0, "B": 1, "C": 2, "D": 3}
VEHICLE_MAP = {"Economy": 0, "Premium": 1}
LOYALTY_MAP = {"Regular": 0, "Silver": 1, "Gold": 2}


class PriceRequest(BaseModel):
    """Request body for POST /price; supports int zone codes 0-3 (A-D) or letters A-D."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    zone: int | str
    hour: int = Field(ge=0, le=23)
    demandScore: float | None = Field(default=None, alias="demandScore")
    driverCount: int | None = Field(default=None, alias="driverCount")
    vehicleType: int | str = Field(default=0, alias="vehicleType")
    loyalty: int | str = Field(default=0)
    rideDuration: int = Field(default=30, alias="rideDuration")
    numPastRides: int = Field(default=0, alias="numPastRides")
    avgRating: float = Field(default=4.0, alias="avgRating")
    isRaining: int = Field(
        default=0,
        validation_alias=AliasChoices("isRaining", "is_raining"),
    )

    @field_validator("isRaining", mode="before")
    @classmethod
    def coerceRain(cls, v):
        """Normalizes bool or int to 0/1 for the model."""
        if v is True:
            return 1
        if v is False:
            return 0
        return v


class ExplanationModel(BaseModel):
    """Numeric feature contributions in Rs for clients and dashboard charts."""

    hourContribution: float
    demandContribution: float
    driverContribution: float
    vehicleContribution: float
    loyaltyDiscount: float
    rainContribution: float


class PriceResponse(BaseModel):
    """Full price breakdown including surge flag and explainable ML-style factors."""

    price: float
    basePrice: float
    demandEffect: float
    availabilityEffect: float
    surgeApplied: bool
    explanation: ExplanationModel


def getDb():
    """Returns a PostgreSQL connection using env configuration."""
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "postgres"),
        port=os.getenv("POSTGRES_PORT", 5432),
        dbname=os.getenv("POSTGRES_DB", "pricingdb"),
        user=os.getenv("POSTGRES_USER", "pricinguser"),
        password=os.getenv("POSTGRES_PASSWORD", "pricingpass"),
    )


def fetchDemand(zone: str) -> float:
    """Reads live demand score from demand-service."""
    try:
        r = requests.get(f"{DEMAND_SERVICE_URL}/demand/{zone}", timeout=2)
        return float(r.json().get("demand_score", 1.0))
    except Exception:
        return 1.0


def fetchDrivers(zone: str) -> int:
    """Reads driver count from driver-service."""
    try:
        r = requests.get(f"{DRIVER_SERVICE_URL}/drivers/{zone}", timeout=2)
        return int(r.json().get("driver_count", 20))
    except Exception:
        return 20


def fetchCompetitorPrice(zone: str) -> float | None:
    """Reads benchmark competitor price for optional undercut logic."""
    try:
        r = requests.get(f"{COMPETITOR_SERVICE_URL}/compete/{zone}", timeout=2)
        return r.json().get("competitor_price")
    except Exception:
        return None


def parseZone(zone: int | str) -> tuple[str, int]:
    """Maps zone letter or int code 0-3 to (letter, model zone int) for XGBoost."""
    if isinstance(zone, str):
        u = zone.upper()
        if u not in ZONE_MAP:
            raise HTTPException(status_code=400, detail=f"Invalid zone. Use: {list(ZONE_MAP.keys())}")
        return u, ZONE_MAP[u]
    if isinstance(zone, int) and 0 <= zone <= 3:
        return ("ABCD"[zone], zone)
    raise HTTPException(status_code=400, detail="zone must be 0-3 or A-D")


def parseVehicleCode(v: int | str) -> int:
    """Maps vehicle type to 0/1 for the trained feature vector."""
    if isinstance(v, int):
        if v not in (0, 1):
            raise HTTPException(status_code=400, detail="vehicleType must be 0 or 1")
        return v
    if v not in VEHICLE_MAP:
        raise HTTPException(status_code=400, detail="vehicleType must be Economy or Premium")
    return VEHICLE_MAP[v]


def parseLoyaltyCode(v: int | str) -> int:
    """Maps loyalty tier to 0/1/2 for the trained feature vector."""
    if isinstance(v, int):
        if v not in (0, 1, 2):
            raise HTTPException(status_code=400, detail="loyalty must be 0, 1, or 2")
        return v
    if v not in LOYALTY_MAP:
        raise HTTPException(status_code=400, detail="loyalty must be Regular, Silver, or Gold")
    return LOYALTY_MAP[v]


def buildExplanation(
    base: float,
    demandScore: float,
    driverCount: int,
    isRaining: int,
    hour: int,
    vehicleCode: int,
    loyaltyCode: int,
) -> ExplanationModel:
    """Computes Rs contributions for each pricing factor (aligned to UI charts)."""
    hourContribution = (
        round(base * 0.1, 2) if hour in range(8, 11) or hour in range(17, 20) else 0.0
    )
    demandContribution = round((demandScore - 1.0) * base * 0.3, 2)
    driverContribution = round(max(0, (20 - driverCount) / 20) * base * 0.15, 2)
    vehicleContribution = round(base * 0.1, 2) if vehicleCode == 1 else 0.0
    loyaltyDiscount = 0.0
    if loyaltyCode == 2:
        loyaltyDiscount = round(-base * 0.05, 2)
    elif loyaltyCode == 1:
        loyaltyDiscount = round(-base * 0.02, 2)
    rainContribution = round(isRaining * base * 0.15, 2)
    return ExplanationModel(
        hourContribution=hourContribution,
        demandContribution=demandContribution,
        driverContribution=driverContribution,
        vehicleContribution=vehicleContribution,
        loyaltyDiscount=loyaltyDiscount,
        rainContribution=rainContribution,
    )


def logPricingDecision(
    zoneStr: str,
    hour: int,
    isRaining: int,
    demandScore: float,
    driverCount: int,
    finalPrice: float,
    competitorPrice: float | None,
) -> None:
    """Persists pricing decision to PostgreSQL without affecting the request path."""
    try:
        conn = getDb()
        cur = conn.cursor()
        cur.execute(
            """INSERT INTO pricing_logs
               (zone, hour, is_raining, demand_score, driver_count, final_price, competitor_price)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (zoneStr, hour, isRaining, demandScore, driverCount, round(finalPrice, 2), competitorPrice),
        )
        conn.commit()
        cur.close()
        conn.close()
    except Exception:
        pass


def predictPrice(
    req: PriceRequest,
    zoneCode: int,
    vcode: int,
    lcode: int,
    ds: float,
    dc: int,
    competitorPrice: float | None,
) -> float:
    """Runs XGBoost on the feature row in training column order."""
    row = {
        "hour": req.hour,
        "demand_score": ds,
        "driver_count": dc,
        "zone": zoneCode,
        "vehicle_type": vcode,
        "loyalty": lcode,
        "ride_duration": req.rideDuration,
        "num_past_rides": req.numPastRides,
        "avg_rating": req.avgRating,
        "is_raining": req.isRaining,
    }
    x = pd.DataFrame([row])[FEATURES]
    predicted = float(model.predict(x)[0])
    cap = BASE_PRICE * SURGE_CAP
    predicted = min(predicted, cap)
    predicted = max(predicted, BASE_PRICE)
    if competitorPrice and competitorPrice < predicted:
        if predicted > competitorPrice * 1.15:
            predicted = competitorPrice * 1.15
        predicted = max(predicted, BASE_PRICE)
    return round(predicted, 2)


@app.post("/price", response_model=PriceResponse)
def getPrice(req: PriceRequest):
    """Computes dynamic price using XGBoost and structured explanations."""
    zoneStr, zoneCode = parseZone(req.zone)
    if req.isRaining not in (0, 1):
        raise HTTPException(status_code=400, detail="isRaining must be 0 or 1")
    vcode = parseVehicleCode(req.vehicleType)
    lcode = parseLoyaltyCode(req.loyalty)
    ds = req.demandScore if req.demandScore is not None else fetchDemand(zoneStr)
    dc = req.driverCount if req.driverCount is not None else fetchDrivers(zoneStr)
    compPrice = fetchCompetitorPrice(zoneStr)
    price = predictPrice(req, zoneCode, vcode, lcode, ds, dc, compPrice)
    expl = buildExplanation(BASE_PRICE, ds, dc, req.isRaining, req.hour, vcode, lcode)
    surge = price > 1.5 * BASE_PRICE
    logPricingDecision(zoneStr, req.hour, req.isRaining, ds, dc, price, compPrice)
    return PriceResponse(
        price=price,
        basePrice=BASE_PRICE,
        demandEffect=expl.demandContribution,
        availabilityEffect=expl.driverContribution,
        surgeApplied=surge,
        explanation=expl,
    )


@app.get("/health")
def health():
    """Liveness probe for orchestration."""
    return {"status": "ok", "service": "pricing-engine"}
