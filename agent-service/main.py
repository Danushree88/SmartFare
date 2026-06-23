# Agent service - dispatch using Groq with full candidate list and rich reasoning
import os
import logging
import json
import requests
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
from openai import OpenAI
import psycopg2

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("agent-service")

app = FastAPI(title="Agent Service")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

client = OpenAI(
    api_key=GROQ_API_KEY,
    base_url="https://api.groq.com/openai/v1"
)


def getDb():
    # Returns a PostgreSQL connection
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "postgres"),
        port=os.getenv("POSTGRES_PORT", 5432),
        dbname=os.getenv("POSTGRES_DB", "pricingdb"),
        user=os.getenv("POSTGRES_USER", "pricinguser"),
        password=os.getenv("POSTGRES_PASSWORD", "pricingpass"),
    )


def getRecentComplaints(driverId: str) -> int:
    # Returns count of complaints for a driver in the last 7 days
    try:
        conn = getDb()
        cur = conn.cursor()
        cur.execute(
            """SELECT COUNT(*) FROM driver_complaints
               WHERE driver_id=%s AND created_at > NOW() - INTERVAL '7 days'""",
            (driverId,)
        )
        count = cur.fetchone()[0]
        cur.close()
        conn.close()
        return count
    except Exception:
        return 0


def buildCandidateSummary(candidates: list, realUserIds: set) -> str:
    # Builds a formatted string of all candidates with their stats for the agent prompt
    if not candidates:
        return "No drivers available."

    lines = []
    for d in candidates:
        complaints = getRecentComplaints(d["driverId"])
        isReal = d["driverId"] in realUserIds
        tag = "[REAL USER - prefer if suitable]" if isReal else "[seeded driver]"
        lines.append(
            f"- Driver ID: {d['driverId']} | Name: {d['driverName']} | "
            f"Zone: {d['zone']} | Vehicle: {d['vehicleType']} | "
            f"Rating: {d['avgRating']} | Wait: {d['waitMinutes']} mins | "
            f"Recent complaints: {complaints} | {tag}"
        )
    return "\n".join(lines)


def saveDispatchLog(rideId: str, driverId: str, reasoning: str):
    # Persists the agent decision and reasoning for admin audit trail
    try:
        conn = getDb()
        cur = conn.cursor()
        cur.execute(
            """INSERT INTO agent_dispatch_logs (ride_id, chosen_driver_id, reasoning, tool_calls_made)
               VALUES (%s, %s, %s, %s)""",
            (rideId, driverId, reasoning, json.dumps([]))
        )
        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        logger.error("Failed to save dispatch log: %s", e)


class DispatchRequest(BaseModel):
    rideId: str
    zone: str
    price: float
    loyaltyTier: str
    candidates: list = []
    realUserIds: list = []


@app.post("/dispatch")
def dispatch(req: DispatchRequest):
    # Runs agent dispatch - candidates are passed in, agent picks best and explains why
    logger.info("Agent dispatching ride=%s zone=%s loyalty=%s candidates=%d",
                req.rideId, req.zone, req.loyaltyTier, len(req.candidates))

    realUserSet = set(req.realUserIds)
    candidateSummary = buildCandidateSummary(req.candidates, realUserSet)

    systemPrompt = """You are a smart ride dispatch agent for a ride-booking platform.
You will be given a list of available drivers with their details.
Your job is to pick the BEST driver for the rider and explain your reasoning clearly.

Evaluation criteria (in order of importance):
1. Recent complaints - drivers with complaints should be avoided
2. Rating - higher is better; Gold loyalty riders deserve drivers with rating >= 4.7
3. Wait time - drivers who have been waiting longer are preferred (fairness)
4. Zone proximity - prefer drivers in the same zone as the ride, but any zone is acceptable
5. Real users - if a real user driver is available and suitable, prefer them

Your response MUST follow this exact format:
- Start with your reasoning paragraph explaining why you chose this driver
- Mention the driver's name, rating, wait time, complaint count, and how it matches the rider's loyalty tier
- End with exactly: CHOSEN_DRIVER: <driverId>
- If truly no suitable driver exists: CHOSEN_DRIVER: none

Example format:
Based on the available drivers, I have chosen [Name] (Driver ID: [id]) as the best match for this ride request. [Name] has an average rating of [X], has been waiting [Y] minutes, and has [Z] recent complaints. Given the rider's [loyalty] tier, [Name]'s [rating/record/wait time] makes them the ideal choice. CHOSEN_DRIVER: [id]"""

    userMessage = f"""Find the best driver for this ride:
- Ride ID: {req.rideId}
- Requested Zone: {req.zone}
- Price: Rs {req.price}
- Rider Loyalty Tier: {req.loyaltyTier}

Available drivers:
{candidateSummary}

Pick the best driver and explain your reasoning. End with CHOSEN_DRIVER: <id>"""

    chosenDriverId = None
    finalReasoning = "Agent did not return a decision"

    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": systemPrompt},
                {"role": "user", "content": userMessage},
            ],
            max_tokens=512,
            temperature=0.3,
        )
        finalReasoning = response.choices[0].message.content or ""

        # Parse CHOSEN_DRIVER from the response
        for line in finalReasoning.split("\n"):
            if "CHOSEN_DRIVER:" in line:
                parts = line.split("CHOSEN_DRIVER:")[-1].strip().split()
                if parts and parts[0].lower() != "none":
                    chosenDriverId = parts[0]
                break

    except Exception as e:
        logger.error("Groq call failed: %s", e)
        finalReasoning = f"Agent error: {e}"

    saveDispatchLog(req.rideId, chosenDriverId or "none", finalReasoning)
    logger.info("Agent chose driver=%s for ride=%s", chosenDriverId, req.rideId)

    return {
        "rideId": req.rideId,
        "driverId": chosenDriverId,
        "reasoning": finalReasoning,
    }


@app.get("/dispatch/logs")
def getDispatchLogs():
    # Returns recent agent dispatch logs for admin audit trail
    try:
        conn = getDb()
        cur = conn.cursor()
        cur.execute(
            """SELECT ride_id, chosen_driver_id, reasoning, tool_calls_made, created_at
               FROM agent_dispatch_logs ORDER BY created_at DESC LIMIT 20"""
        )
        rows = cur.fetchall()
        cols = ["rideId", "chosenDriverId", "reasoning", "toolCallsMade", "createdAt"]
        cur.close()
        conn.close()
        result = []
        for r in rows:
            row = dict(zip(cols, r))
            row["toolCallsMade"] = json.loads(row["toolCallsMade"]) if row["toolCallsMade"] else []
            row["createdAt"] = str(row["createdAt"])
            result.append(row)
        return result
    except Exception as e:
        logger.error("Failed to fetch dispatch logs: %s", e)
        return []


@app.get("/health")
def health():
    return {"status": "ok", "service": "agent-service"}
