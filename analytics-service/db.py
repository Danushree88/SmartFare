# Manages storage for pricing logs - uses memory store for local testing
import os
from collections import defaultdict

USE_DB = os.getenv("USE_DB", "false").lower() == "true"

logStore = []


def _connParams():
    """Builds psycopg2 connection kwargs from environment."""
    return {
        "host": os.getenv("POSTGRES_HOST", "localhost"),
        "port": int(os.getenv("POSTGRES_PORT", "5432")),
        "dbname": os.getenv("POSTGRES_DB", "pricingdb"),
        "user": os.getenv("POSTGRES_USER", "pricinguser"),
        "password": os.getenv("POSTGRES_PASSWORD", "pricingpass"),
    }


def writeLog(logData: dict):
    """Appends a pricing decision to memory or PostgreSQL."""
    if not USE_DB:
        logStore.append(logData)
        return

    import psycopg2

    conn = psycopg2.connect(**_connParams())
    cursor = conn.cursor()
    cursor.execute(
        """INSERT INTO pricing_logs
           (zone, hour, price, demand_effect, availability_effect, surge_applied)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (
            logData["zone"],
            logData["hour"],
            logData["price"],
            logData["demandEffect"],
            logData["availabilityEffect"],
            logData["surgeApplied"],
        ),
    )
    conn.commit()
    cursor.close()
    conn.close()


def _insightsFromMemory() -> dict:
    """Aggregates avg price, peak hours, and counts from the in-memory log."""
    if not logStore:
        return {"avgPriceByZone": {}, "peakHours": [], "totalLogs": 0}
    zoneTotal = defaultdict(list)
    hourCount = defaultdict(int)
    for log in logStore:
        zoneTotal[log["zone"]].append(log["price"])
        hourCount[log["hour"]] += 1
    avgPriceByZone = {
        z: round(sum(prices) / len(prices), 2) for z, prices in zoneTotal.items()
    }
    peakHours = sorted(hourCount, key=hourCount.get, reverse=True)[:3]
    return {
        "avgPriceByZone": avgPriceByZone,
        "peakHours": peakHours,
        "totalLogs": len(logStore),
    }


def _insightsFromDb() -> dict:
    """Aggregates metrics from pricing_logs when USE_DB is enabled."""
    import psycopg2

    conn = psycopg2.connect(**_connParams())
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM pricing_logs")
    totalLogs = cur.fetchone()[0]
    cur.execute(
        """
        SELECT zone, COALESCE(price::float8, final_price::float8) AS px, hour
        FROM pricing_logs
        WHERE COALESCE(price, final_price) IS NOT NULL AND zone IS NOT NULL
        """
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()
    zoneTotal = defaultdict(list)
    hourCount = defaultdict(int)
    for zone, px, hour in rows:
        if px is not None:
            zoneTotal[str(zone)].append(float(px))
        if hour is not None:
            hourCount[int(hour)] += 1
    avgPriceByZone = {
        z: round(sum(prices) / len(prices), 2) for z, prices in zoneTotal.items()
    }
    peakHours = sorted(hourCount, key=hourCount.get, reverse=True)[:3]
    return {
        "avgPriceByZone": avgPriceByZone,
        "peakHours": peakHours,
        "totalLogs": totalLogs,
    }


def readInsights() -> dict:
    """Computes average price per zone and top peak hours from storage."""
    if USE_DB:
        try:
            return _insightsFromDb()
        except Exception:
            return {"avgPriceByZone": {}, "peakHours": [], "totalLogs": 0}
    return _insightsFromMemory()
