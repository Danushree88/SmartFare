# Manages database connection and ride table queries
import os

USE_DB = os.getenv("USE_DB", "false").lower() == "true"
rideStore = []


def _connParams():
    """Builds psycopg2 connection kwargs from environment."""
    return {
        "host": os.getenv("POSTGRES_HOST", "localhost"),
        "port": int(os.getenv("POSTGRES_PORT", "5432")),
        "dbname": os.getenv("POSTGRES_DB", "pricingdb"),
        "user": os.getenv("POSTGRES_USER", "pricinguser"),
        "password": os.getenv("POSTGRES_PASSWORD", "pricingpass"),
    }


def saveRide(rideData: dict):
    """Saves ride to memory store or PostgreSQL based on environment."""
    if not USE_DB:
        rideStore.append(rideData)
        return

    import psycopg2

    conn = psycopg2.connect(**_connParams())
    cursor = conn.cursor()
    cursor.execute(
        """INSERT INTO rides
           (ride_id, zone, price, base_price, surge_applied, created_at)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (
            rideData["rideId"],
            rideData["zone"],
            rideData["price"],
            rideData["basePrice"],
            rideData["surgeApplied"],
            rideData["createdAt"],
        ),
    )
    conn.commit()
    cursor.close()
    conn.close()


def getAllRides() -> list:
    """Returns all saved rides from memory or PostgreSQL."""
    if not USE_DB:
        return list(rideStore)

    import psycopg2

    try:
        conn = psycopg2.connect(**_connParams())
        cur = conn.cursor()
        cur.execute(
            """
            SELECT ride_id, zone, price, base_price, surge_applied, created_at
            FROM rides ORDER BY created_at DESC
            """
        )
        rows = cur.fetchall()
        cur.close()
        conn.close()
    except Exception:
        return []

    out = []
    for rid, zone, price, base_price, surge, created_at in rows:
        ts = created_at.isoformat() if hasattr(created_at, "isoformat") else str(created_at)
        out.append(
            {
                "rideId": rid,
                "zone": zone,
                "price": float(price),
                "basePrice": float(base_price),
                "surgeApplied": bool(surge),
                "createdAt": ts,
            }
        )
    return out
