#!/bin/bash
# Starts all services locally without Docker
# Usage: bash run_local.sh
# Set ANTHROPIC_API_KEY in your environment before running

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
echo "Starting all services from: $ROOT_DIR"
echo ""

# Kill anything already on these ports
for port in 8001 8002 8003 8004 8005 8006 8007 8008 8009 8010 3000; do
  lsof -ti:$port | xargs kill -9 2>/dev/null
done

mkdir -p "$ROOT_DIR/logs"

# Export service URLs (localhost for local dev)
export PRICING_ENGINE_URL=http://localhost:8001
export DEMAND_SERVICE_URL=http://localhost:8002
export DRIVER_SERVICE_URL=http://localhost:8003
export ANALYTICS_SERVICE_URL=http://localhost:8004
export COMPETITOR_SERVICE_URL=http://localhost:8005
export RIDE_SERVICE_URL=http://localhost:8006
export AUTH_SERVICE_URL=http://localhost:8007
export MATCHING_SERVICE_URL=http://localhost:8008
export NOTIFICATION_SERVICE_URL=http://localhost:8009
export AGENT_SERVICE_URL=http://localhost:8010
export USE_DB=false
export JWT_SECRET=pricing-system-secret-2024

# Start all backend services in subshells
(cd "$ROOT_DIR/pricing-engine"     && uvicorn main:app --port 8001) > "$ROOT_DIR/logs/pricing.log"      2>&1 &
(cd "$ROOT_DIR/demand-service"     && uvicorn main:app --port 8002) > "$ROOT_DIR/logs/demand.log"       2>&1 &
(cd "$ROOT_DIR/driver-service"     && uvicorn main:app --port 8003) > "$ROOT_DIR/logs/driver.log"       2>&1 &
(cd "$ROOT_DIR/analytics-service"  && uvicorn main:app --port 8004) > "$ROOT_DIR/logs/analytics.log"    2>&1 &
(cd "$ROOT_DIR/competitor-service" && uvicorn main:app --port 8005) > "$ROOT_DIR/logs/competitor.log"   2>&1 &
(cd "$ROOT_DIR/ride-service"       && uvicorn main:app --port 8006) > "$ROOT_DIR/logs/ride.log"         2>&1 &
(cd "$ROOT_DIR/auth-service"       && uvicorn main:app --port 8007) > "$ROOT_DIR/logs/auth.log"         2>&1 &
(cd "$ROOT_DIR/notification-service" && uvicorn main:app --port 8009) > "$ROOT_DIR/logs/notification.log" 2>&1 &
(cd "$ROOT_DIR/agent-service"      && uvicorn main:app --port 8010) > "$ROOT_DIR/logs/agent.log"        2>&1 &

echo "Waiting 8 seconds for backend services to start..."
sleep 8

# Health check each service
declare -A SERVICES=(
  [8001]="pricing-engine"
  [8002]="demand-service"
  [8003]="driver-service"
  [8004]="analytics-service"
  [8005]="competitor-service"
  [8006]="ride-service"
  [8007]="auth-service"
  [8009]="notification-service"
  [8010]="agent-service"
)

echo "Service status:"
ALL_OK=true
for port in 8001 8002 8003 8004 8005 8006 8007 8009 8010; do
  name="${SERVICES[$port]}"
  status=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:$port/health 2>/dev/null)
  if [ "$status" = "200" ]; then
    echo "  [OK]   $name (port $port)"
  else
    echo "  [FAIL] $name (port $port)"
    tail -3 "$ROOT_DIR/logs/${name##*-}.log" 2>/dev/null | sed 's/^/         /'
    ALL_OK=false
  fi
done
echo ""

# Start matching service after agent is confirmed up
(cd "$ROOT_DIR/matching-service" && uvicorn main:app --port 8008) > "$ROOT_DIR/logs/matching.log" 2>&1 &
sleep 3
status=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8008/health 2>/dev/null)
[ "$status" = "200" ] && echo "  [OK]   matching-service (port 8008)" || echo "  [FAIL] matching-service (port 8008)"

# Start simulator in background
(cd "$ROOT_DIR/simulator" && python main.py) > "$ROOT_DIR/logs/simulator.log" 2>&1 &
echo "  [OK]   simulator started"
echo ""

if [ "$ALL_OK" = false ]; then
  echo "WARNING: Some services failed. Check logs/ for details."
  echo "You can still run the frontend — failed services show warnings in the UI."
  echo ""
fi

echo "Starting React frontend at http://localhost:3000"
echo "  Rider portal:  http://localhost:3000/login"
echo "  Driver portal: http://localhost:3000/login"
echo "  Admin panel:   http://localhost:3000/admin"
echo "  Streamlit:     http://localhost:8501 (run separately: cd dashboard && streamlit run app.py)"
echo ""
echo "Press Ctrl+C to stop everything"
echo ""

cd "$ROOT_DIR/frontend" && npm start
