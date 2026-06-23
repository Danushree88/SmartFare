# Dynamic Pricing System

An intelligent ride-pricing platform with ML-based surge pricing, real-time driver-rider matching, 
a genuinely agentic dispatch AI, and a React frontend with separate rider and driver portals.

## Architecture

| Service | Port | Description |
|---|---|---|
| pricing-engine | 8001 | XGBoost ML pricing with 10 features |
| demand-service | 8002 | Live demand scores via Redis + PostgreSQL |
| driver-service | 8003 | Driver availability counts in Redis |
| analytics-service | 8004 | Pricing logs and aggregated insights |
| competitor-service | 8005 | Mock competitor price benchmarks |
| ride-service | 8006 | Ride records (used by simulator) |
| auth-service | 8007 | JWT auth, user registration and login |
| matching-service | 8008 | Ride lifecycle: book → matched → accepted |
| notification-service | 8009 | WebSocket push notifications |
| agent-service | 8010 | Agentic dispatch using Claude API + tools |
| frontend | 3000 | React app (rider/driver/admin portals) |
| dashboard | 8501 | Streamlit admin analytics (existing) |
| api-gateway | 80 | Nginx routing |

## How to run locally (no Docker)

### Prerequisites
```
pip install fastapi uvicorn psycopg2-binary redis bcrypt pyjwt anthropic \
            requests python-dotenv pydantic pandas xgboost scikit-learn
node >= 18, npm >= 9
PostgreSQL running locally (or set USE_DB=false to skip DB for all services)
```

### Step 1 — Set your Anthropic API key
```bash
export ANTHROPIC_API_KEY=your-key-here
```
Get a free key at https://console.anthropic.com

### Step 2 — Run everything
```bash
bash run_local.sh
```

### Step 3 — Open the app
- Rider/Driver portal: http://localhost:3000
- Admin panel: http://localhost:3000/admin  
- Streamlit dashboard: cd dashboard && streamlit run app.py

## How to run with Docker
```bash
cp .env.example .env
# Fill in POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB, ANTHROPIC_API_KEY
docker compose up --build
```
- Frontend: http://localhost:3000
- Streamlit: http://localhost:8501

## The Anthropic API key

The agent-service calls the Claude API to dispatch drivers. Without an API key:
- All other services work normally
- Ride booking still works — it falls back to "no driver found" 
- The admin audit trail will show agent errors

Get a free key at https://console.anthropic.com (free tier is enough for demos)

## User flow

1. Register as a Rider or Driver at /login
2. Driver: pick a zone, go online — sees demand scores to choose the best zone
3. Rider: select zone, see ML price breakdown + competitor comparison, confirm booking
4. Agent: Claude calls get_available_drivers, get_demand_score, get_recent_complaints
          then picks the best driver and explains why
5. Driver: gets a push notification with the ride request + agent's reasoning
6. Driver accepts → Rider gets "Driver accepted" notification in real time
7. Admin: sees all rides, prices, and the agent's full reasoning for every dispatch

## ML model features
1. hour — time of day (0-23)
2. demand_score — live riders/drivers ratio
3. driver_count — available drivers in zone
4. zone — Urban=0, Suburban=1, Rural=2, Mixed=3
5. vehicle_type — Economy=0, Premium=1
6. loyalty — Regular=0, Silver=1, Gold=2
7. ride_duration — expected trip length in minutes
8. num_past_rides — customer ride history
9. avg_rating — driver average rating
10. is_raining — 0 or 1
