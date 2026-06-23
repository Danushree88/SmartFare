# Matching service - manages ride lifecycle and driver-rider assignment
import os
import logging
import uuid
from datetime import datetime
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import psycopg2
import requests

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("matching-service")

app = FastAPI(title="Matching Service")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

NOTIFICATION_URL = os.getenv("NOTIFICATION_SERVICE_URL", "http://localhost:8009")
AGENT_URL = os.getenv("AGENT_SERVICE_URL", "http://localhost:8010")


def getDb():
    # Returns a PostgreSQL connection
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "postgres"),
        port=os.getenv("POSTGRES_PORT", 5432),
        dbname=os.getenv("POSTGRES_DB", "pricingdb"),
        user=os.getenv("POSTGRES_USER", "pricinguser"),
        password=os.getenv("POSTGRES_PASSWORD", "pricingpass"),
    )


class BookRideRequest(BaseModel):
    riderId: str
    riderName: str
    zone: str
    price: float
    vehicleType: str
    loyaltyTier: str
    rideDuration: int


class DriverGoOnlineRequest(BaseModel):
    driverId: str
    driverName: str
    zone: str
    vehicleType: str
    avgRating: float = 4.5


class RideActionRequest(BaseModel):
    driverId: str
    action: str  # "accept" or "decline"


def notifyUser(userId: str, message: str, eventType: str, data: dict):
    # Sends a push notification via notification service (fire and forget)
    try:
        requests.post(f"{NOTIFICATION_URL}/notify", json={
            "userId": userId, "message": message,
            "eventType": eventType, "data": data
        }, timeout=2)
    except Exception as e:
        logger.warning("Notification failed for %s: %s", userId, e)


def getRiderActiveRide(conn, riderId: str):
    # Returns active ride id for a rider if one exists (matched or accepted)
    cur = conn.cursor()
    cur.execute(
        "SELECT ride_id FROM matched_rides WHERE rider_id=%s AND status IN ('matched','accepted')",
        (riderId,)
    )
    row = cur.fetchone()
    cur.close()
    return row[0] if row else None


def getDriverActiveRide(conn, driverId: str):
    # Returns active ride id for a driver if one exists (matched or accepted)
    cur = conn.cursor()
    cur.execute(
        "SELECT ride_id FROM matched_rides WHERE driver_id=%s AND status IN ('matched','accepted')",
        (driverId,)
    )
    row = cur.fetchone()
    cur.close()
    return row[0] if row else None


def getAllAvailableDrivers(conn) -> list:
    # Returns ALL available drivers across all zones - used to build candidate list for agent
    cur = conn.cursor()
    cur.execute(
        """SELECT driver_id, driver_name, zone, vehicle_type, avg_rating, went_online_at
           FROM online_drivers WHERE status='available'
           ORDER BY avg_rating DESC, went_online_at ASC"""
    )
    rows = cur.fetchall()
    cur.close()
    drivers = []
    for r in rows:
        waitMins = 0
        if r[5]:
            delta = datetime.utcnow() - r[5].replace(tzinfo=None)
            waitMins = int(delta.total_seconds() / 60)
        drivers.append({
            "driverId": r[0], "driverName": r[1], "zone": r[2],
            "vehicleType": r[3], "avgRating": float(r[4]), "waitMinutes": waitMins
        })
    return drivers


def getRealUserDriverIds(conn) -> set:
    # Returns set of driver IDs that are real registered users (not seeded simulators)
    cur = conn.cursor()
    cur.execute("SELECT user_id::text FROM users WHERE role='driver'")
    rows = cur.fetchall()
    cur.close()
    return {r[0] for r in rows}


def getFallbackDriver(conn) -> dict:
    # Hard fallback: picks highest-rated available driver directly if agent fails
    cur = conn.cursor()
    cur.execute(
        """SELECT driver_id, driver_name FROM online_drivers
           WHERE status='available'
           ORDER BY avg_rating DESC LIMIT 1"""
    )
    row = cur.fetchone()
    cur.close()
    return {"driverId": row[0], "driverName": row[1]} if row else {}


def callAgent(rideId: str, zone: str, price: float, loyaltyTier: str,
              candidates: list, realUserIds: set) -> dict:
    # Calls the agent service with full candidate list so it can reason properly
    try:
        resp = requests.post(f"{AGENT_URL}/dispatch", json={
            "rideId": rideId,
            "zone": zone,
            "price": price,
            "loyaltyTier": loyaltyTier,
            "candidates": candidates,
            "realUserIds": list(realUserIds),
        }, timeout=15)
        return resp.json()
    except Exception as e:
        logger.error("Agent dispatch failed: %s", e)
        return {"driverId": None, "reasoning": f"Agent unavailable: {e}"}


def lookupDriverName(conn, driverId: str) -> str:
    # Looks up driver name from online_drivers by ID
    cur = conn.cursor()
    cur.execute("SELECT driver_name FROM online_drivers WHERE driver_id=%s", (driverId,))
    row = cur.fetchone()
    cur.close()
    return row[0] if row else driverId


@app.post("/driver/online")
def driverGoOnline(req: DriverGoOnlineRequest):
    # Marks a driver as available in the online_drivers table
    conn = getDb()
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO online_drivers (driver_id, driver_name, zone, vehicle_type, avg_rating, went_online_at)
           VALUES (%s, %s, %s, %s, %s, %s)
           ON CONFLICT (driver_id) DO UPDATE SET
             driver_name=EXCLUDED.driver_name, zone=EXCLUDED.zone,
             vehicle_type=EXCLUDED.vehicle_type,
             status='available', went_online_at=EXCLUDED.went_online_at""",
        (req.driverId, req.driverName, req.zone, req.vehicleType, req.avgRating, datetime.utcnow()),
    )
    conn.commit()
    cur.close()
    conn.close()
    logger.info("Driver %s (%s) online in zone %s", req.driverId, req.driverName, req.zone)
    return {"status": "online", "driverId": req.driverId, "zone": req.zone}


@app.post("/driver/offline")
def driverGoOffline(body: dict):
    # Marks driver as offline - blocked if they have an active ride
    driverId = body.get("driverId")
    conn = getDb()

    activeRide = getDriverActiveRide(conn, driverId)
    if activeRide:
        conn.close()
        raise HTTPException(
            status_code=400,
            detail="Cannot go offline while on an active ride. Complete your current ride first."
        )

    cur = conn.cursor()
    cur.execute("UPDATE online_drivers SET status='offline' WHERE driver_id=%s", (driverId,))
    conn.commit()
    cur.close()
    conn.close()
    return {"status": "offline", "driverId": driverId}


@app.get("/driver/{driverId}/status")
def getDriverStatus(driverId: str):
    # Returns current online/offline status and active ride for a driver
    conn = getDb()
    cur = conn.cursor()
    cur.execute(
        "SELECT status, zone FROM online_drivers WHERE driver_id=%s",
        (driverId,)
    )
    row = cur.fetchone()
    activeRide = getDriverActiveRide(conn, driverId)
    cur.close()
    conn.close()
    return {
        "isOnline": row[0] == "available" or row[0] == "on_ride" if row else False,
        "status": row[0] if row else "offline",
        "zone": row[1] if row else None,
        "activeRideId": activeRide,
    }


@app.get("/driver/{driverId}/rides")
def getDriverRides(driverId: str):
    # Returns all rides for a driver - pending, active, and past
    conn = getDb()
    cur = conn.cursor()
    cur.execute(
        """SELECT ride_id, rider_id, rider_name, zone, price, vehicle_type,
                  ride_duration, status, created_at, agent_reasoning, accepted_at
           FROM matched_rides WHERE driver_id=%s
           ORDER BY created_at DESC LIMIT 50""",
        (driverId,)
    )
    rows = cur.fetchall()
    cols = ["rideId", "riderId", "riderName", "zone", "price", "vehicleType",
            "rideDuration", "status", "createdAt", "agentReasoning", "acceptedAt"]
    cur.close()
    conn.close()
    return [dict(zip(cols, r)) for r in rows]


@app.get("/rider/{riderId}/rides")
def getRiderRides(riderId: str):
    # Returns all rides for a rider with driver names - active and past
    conn = getDb()
    cur = conn.cursor()
    cur.execute(
        """SELECT mr.ride_id,
                  mr.driver_id,
                  COALESCE(mr.driver_name, od.driver_name, mr.driver_id) AS driver_name,
                  mr.zone, mr.price, mr.vehicle_type,
                  mr.ride_duration, mr.status, mr.created_at, mr.accepted_at
           FROM matched_rides mr
           LEFT JOIN online_drivers od ON od.driver_id = mr.driver_id
           WHERE mr.rider_id=%s
           ORDER BY mr.created_at DESC LIMIT 50""",
        (riderId,)
    )
    rows = cur.fetchall()
    cols = ["rideId", "driverId", "driverName", "zone", "price", "vehicleType",
            "rideDuration", "status", "createdAt", "acceptedAt"]
    cur.close()
    conn.close()
    return [dict(zip(cols, r)) for r in rows]


@app.post("/ride/{rideId}/respond")
def respondToRide(rideId: str, req: RideActionRequest):
    # Driver accepts or declines a ride; sets accepted_at on acceptance
    conn = getDb()
    cur = conn.cursor()
    cur.execute(
        "SELECT rider_id, status FROM matched_rides WHERE ride_id=%s AND driver_id=%s",
        (rideId, req.driverId)
    )
    row = cur.fetchone()
    if not row:
        cur.close()
        conn.close()
        raise HTTPException(status_code=404, detail="Ride not found for this driver")

    riderId, currentStatus = row
    if currentStatus != "matched":
        cur.close()
        conn.close()
        raise HTTPException(status_code=400, detail=f"Ride is already {currentStatus}")

    if req.action == "accept":
        existingRide = getDriverActiveRide(conn, req.driverId)
        if existingRide and existingRide != rideId:
            cur.close()
            conn.close()
            raise HTTPException(status_code=400, detail="Driver already has an active ride")

    newStatus = "accepted" if req.action == "accept" else "declined"

    if newStatus == "accepted":
        # Record accepted_at timestamp for duration tracking
        cur.execute(
            "UPDATE matched_rides SET status=%s, accepted_at=%s WHERE ride_id=%s",
            (newStatus, datetime.utcnow(), rideId)
        )
        cur.execute("UPDATE online_drivers SET status='on_ride' WHERE driver_id=%s", (req.driverId,))
    else:
        cur.execute("UPDATE matched_rides SET status=%s WHERE ride_id=%s", (newStatus, rideId))

    conn.commit()
    cur.close()
    conn.close()

    msg = "Your driver is on the way!" if newStatus == "accepted" else "Driver declined. Finding another..."
    notifyUser(riderId, msg, newStatus, {"rideId": rideId, "driverId": req.driverId})
    logger.info("Ride %s %s by driver %s", rideId, newStatus, req.driverId)
    return {"status": newStatus, "rideId": rideId}


@app.post("/ride/{rideId}/complete")
def completeRide(rideId: str, body: dict):
    # Force-completes a ride - triggered by rider as demo shortcut
    conn = getDb()
    cur = conn.cursor()
    cur.execute(
        "SELECT rider_id, status, driver_id FROM matched_rides WHERE ride_id=%s",
        (rideId,)
    )
    row = cur.fetchone()
    if not row:
        cur.close()
        conn.close()
        raise HTTPException(status_code=404, detail="Ride not found")

    riderId, currentStatus, existingDriver = row
    if currentStatus != "accepted":
        cur.close()
        conn.close()
        raise HTTPException(status_code=400, detail=f"Ride is not active, status={currentStatus}")

    cur.execute("UPDATE matched_rides SET status='completed' WHERE ride_id=%s", (rideId,))
    if existingDriver:
        cur.execute("UPDATE online_drivers SET status='available' WHERE driver_id=%s", (existingDriver,))

    conn.commit()
    cur.close()
    conn.close()

    # Notify both rider and driver so both dashboards update instantly
    notifyUser(riderId, "Your ride is complete! Thank you for riding.", "completed",
               {"rideId": rideId})
    if existingDriver:
        notifyUser(existingDriver, "Ride completed. You are now available for new rides.",
                   "completed", {"rideId": rideId})

    logger.info("Ride %s force-completed, driver %s freed", rideId, existingDriver)
    return {"status": "completed", "rideId": rideId}


@app.post("/book")
def bookRide(req: BookRideRequest):
    # Books a ride - passes all candidates to agent, falls back to highest-rated if needed
    conn = getDb()

    existingRide = getRiderActiveRide(conn, req.riderId)
    if existingRide:
        conn.close()
        raise HTTPException(status_code=400, detail="You already have an active ride in progress")

    rideId = str(uuid.uuid4())

    # Collect ALL available drivers and which ones are real registered users
    candidates = getAllAvailableDrivers(conn)
    realUserIds = getRealUserDriverIds(conn)

    driverId = None
    driverName = None
    reasoning = "No drivers available"

    if candidates:
        # Always go through agent so reasoning is meaningful
        agentResult = callAgent(rideId, req.zone, req.price, req.loyaltyTier,
                                candidates, realUserIds)
        driverId = agentResult.get("driverId")
        reasoning = agentResult.get("reasoning", "")

        # Hard fallback: if agent returns none but drivers exist, pick highest-rated
        if not driverId:
            logger.warning("Agent returned no driver despite %d candidates, using fallback", len(candidates))
            fallback = getFallbackDriver(conn)
            driverId = fallback.get("driverId")
            driverName = fallback.get("driverName")
            reasoning = (reasoning or "") + "\n[Fallback] Assigned highest-rated available driver."

        if driverId and not driverName:
            driverName = lookupDriverName(conn, driverId)
    else:
        logger.warning("No available drivers at all for ride=%s", rideId)

    rideStatus = "matched" if driverId else "unmatched"

    cur = conn.cursor()
    cur.execute(
        """INSERT INTO matched_rides
           (ride_id, rider_id, rider_name, driver_id, driver_name, zone, price,
            vehicle_type, ride_duration, status, agent_reasoning, created_at)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (rideId, req.riderId, req.riderName, driverId, driverName, req.zone,
         req.price, req.vehicleType, req.rideDuration,
         rideStatus, reasoning, datetime.utcnow()),
    )
    conn.commit()
    cur.close()
    conn.close()

    if driverId:
        notifyUser(driverId, f"New ride request from {req.riderName}!", "new_ride", {
            "rideId": rideId, "riderId": req.riderId, "riderName": req.riderName,
            "zone": req.zone, "price": req.price
        })

    return {
        "rideId": rideId,
        "status": rideStatus,
        "driverId": driverId,
        "driverName": driverName,
        "agentReasoning": reasoning,
    }


@app.get("/ride/{rideId}")
def getRideStatus(rideId: str):
    # Returns current ride status with driver name and accepted_at for countdown
    conn = getDb()
    cur = conn.cursor()
    cur.execute(
        """SELECT mr.ride_id, mr.rider_id, mr.driver_id,
                  COALESCE(mr.driver_name, od.driver_name, mr.driver_id) AS driver_name,
                  mr.zone, mr.price, mr.status, mr.agent_reasoning, mr.created_at, mr.accepted_at
           FROM matched_rides mr
           LEFT JOIN online_drivers od ON od.driver_id = mr.driver_id
           WHERE mr.ride_id=%s""",
        (rideId,)
    )
    row = cur.fetchone()
    cur.close()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Ride not found")
    cols = ["rideId", "riderId", "driverId", "driverName", "zone",
            "price", "status", "agentReasoning", "createdAt", "acceptedAt"]
    return dict(zip(cols, row))


@app.get("/admin/rides")
def getAllRidesAdmin():
    # Returns all rides for admin dashboard with driver names resolved
    conn = getDb()
    cur = conn.cursor()
    cur.execute(
        """SELECT mr.ride_id, mr.rider_name,
                  COALESCE(mr.driver_name, od.driver_name, mr.driver_id) AS driver_name,
                  mr.zone, mr.price, mr.status, mr.agent_reasoning, mr.created_at
           FROM matched_rides mr
           LEFT JOIN online_drivers od ON od.driver_id = mr.driver_id
           ORDER BY mr.created_at DESC LIMIT 50"""
    )
    rows = cur.fetchall()
    cols = ["rideId", "riderName", "driverName", "zone", "price",
            "status", "agentReasoning", "createdAt"]
    cur.close()
    conn.close()
    return [dict(zip(cols, r)) for r in rows]


@app.get("/health")
def health():
    return {"status": "ok", "service": "matching-service"}
