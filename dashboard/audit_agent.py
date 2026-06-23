import os
from openai import OpenAI

def run_surge_audit(zone: str, demand_score: float, driver_count: int, recent_rides: list, avg_price: float) -> str:
    """Uses Groq LLaMA to audit why a zone is surging based on metrics and returns markdown."""
    groq_api_key = os.getenv("GROQ_API_KEY")
    if not groq_api_key:
        return "⚠️ Error: GROQ_API_KEY is missing from environment. Audit agent cannot run."

    # Filter rides for the zone to show recent context
    zone_rides = [r for r in recent_rides if r.get("zone") == zone][:5]
    ride_history = ", ".join([f"Rs {r.get('price', 0)} (Surge: {r.get('surgeApplied')})" for r in zone_rides])

    prompt = f"""
You are the automated Surge Audit Agent for a dynamic pricing ride-sharing platform.
Your job is to investigate why a zone has been surging. Long-term surges mean demand dramatically outpaces driver supply.

Here is the live data for Zone {zone}:
- Current Demand Score: {demand_score:.2f} (Base is 1.0, >1.2 is high demand, >1.5 is critical)
- Available Drivers in Zone: {driver_count}
- Latest Average Ride Price: Rs {avg_price:.2f}
- Recent Ride History (last 5 rides): {ride_history if ride_history else "No recent rides"}

Instructions:
1. Act as an expert data analyst and auditor.
2. Formulate a 1-paragraph summary investigating why this surge is happening based on the driver count vs demand score. 
3. State whether the surge prices are mathematically justified to incentivize drivers to enter this zone.
4. Output your response formatted cleanly in Markdown. Do not include large code blocks.
"""

    client = OpenAI(
        api_key=groq_api_key,
        base_url="https://api.groq.com/openai/v1"
    )

    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": "You are the automated Surge Audit Agent."},
                {"role": "user", "content": prompt}
            ],
            max_tokens=256,
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"⚠️ **Audit Failed:** Unable to connect to Groq API. Error: {str(e)}"
