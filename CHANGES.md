# Changes & Fixes Applied

## 1. LocalStack Integration

### New files
- `localstack-setup.sh` — provisions all AWS resources (SQS, SNS, DynamoDB, S3, Lambda stubs)
- `localstack.env` — environment variable reference for LocalStack URLs and ARNs

### Updated files
- `docker-compose.yml` — adds `localstack` service using your instance ID `ls-Jeti3213-noTU-CIJu-VIJa-vihoWiDI86f7`, and `localstack-init` container that auto-runs the setup script on first boot

### Resources provisioned
| Type | Name | Purpose |
|------|------|---------|
| SQS | ride-booking-events | Ride booking events queue |
| SQS | driver-notification-events | Driver push event queue |
| SQS | ride-events-dlq | Dead-letter queue for failures |
| SNS | ride-status-updates | Broadcasts accepted/completed/declined |
| SNS | driver-availability-updates | Broadcasts driver online/offline |
| DynamoDB | ride-events | Audit trail of all ride state changes |
| DynamoDB | driver-sessions | Driver online/offline session log |
| DynamoDB | pricing-logs | Pricing decision history |
| S3 | ride-booking-logs | Agent reasoning and dispatch logs |
| S3 | pricing-model-artifacts | ML model storage |
| Lambda | process-ride-events | Stub for event processing |

---

## 2. Bug Fix: Past Rides Not Showing

### Root cause
- `matched_rides` table had no `driver_name` column — names were never persisted at booking time
- No endpoint existed for fetching a rider's ride history
- `getRideStatus` only returned `driverId`, not `driverName`
- DriverPage and RiderPage had no UI for viewing history

### Fixes
**`init.sql`**
- Added `driver_name VARCHAR(100)` column to `matched_rides` table so name is stored at booking time

**`matching-service/main.py`**
- `bookRide` now stores `driver_name` in `matched_rides`
- New `GET /rider/{riderId}/rides` endpoint returns full ride history with driver names resolved via LEFT JOIN
- `GET /ride/{rideId}` now returns `driverName` (COALESCE from stored name or online_drivers lookup)
- `GET /driver/{driverId}/rides` now returns last 50 rides (was 20), covering completed rides too
- `GET /admin/rides` now returns `driverName` instead of raw `driverId`

**`frontend/src/api/client.js`**
- Added `getRiderRideHistory(riderId)` — calls `GET /rider/{riderId}/rides`
- Added `completeRide(rideId, driverId)` — calls `POST /ride/{rideId}/complete`

**`frontend/src/pages/RiderPage.jsx`**
- Added "My Rides" tab showing Active Rides and Past Rides sections
- Driver names shown instead of IDs
- On page load, `loadRideHistory()` restores any in-progress ride from DB

**`frontend/src/pages/DriverPage.jsx`**
- Added "History" tab showing all past rides with rider names
- Active ride card now has a "Mark as Complete" button

---

## 3. Bug Fix: Ride Completion / Status Lifecycle

### Root cause
- No `/ride/{rideId}/complete` endpoint existed
- Rides stuck in `accepted` status forever; drivers never freed back to `available`
- Completed rides never appeared in history

### Fix — `matching-service/main.py`
- New `POST /ride/{rideId}/complete` endpoint:
  - Validates ride is in `accepted` status
  - Sets status to `completed`
  - Sets driver back to `available` in `online_drivers`
  - Sends WebSocket notification to rider

---

## 4. Bug Fix: Random Driver Assignment / Names Shown as IDs

### Root cause
- Agent service picked drivers using Groq LLM which was non-deterministic
- No priority logic for real users who open the app as a driver
- `driverName` was never stored — dashboard showed raw numeric IDs

### Fix — `matching-service/main.py`
- New `findRealUserDriver()` function:
  - Joins `online_drivers` with `users` table
  - Finds real registered users acting as drivers in the matching zone
  - Returns the longest-waiting real driver first (FIFO order)
- `bookRide` now runs **priority 1**: real user driver → **priority 2**: agent (simulated drivers)
- `lookupDriverName()` helper resolves name from `online_drivers` as fallback

---

## 5. Constraint Enforcement

### Root cause
- No checks prevented a rider from booking multiple simultaneous rides
- No checks prevented a driver from accepting multiple rides

### Fix — `matching-service/main.py`
- `getRiderActiveRide()` — checks for any `matched` or `accepted` ride for this rider
- `getDriverActiveRide()` — checks for any `matched` or `accepted` ride for this driver
- `bookRide` raises HTTP 400 if rider already has an active ride
- `respondToRide` raises HTTP 400 if driver tries to accept while already on a ride
- `DriverPage.jsx` — Accept button is `disabled` while driver has an active ride

---

## How to Run

```bash
# Start everything including LocalStack
docker-compose up --build

# LocalStack will auto-provision on first start via localstack-init container
# Verify LocalStack resources:
aws --endpoint-url=http://localhost:4566 sqs list-queues
aws --endpoint-url=http://localhost:4566 dynamodb list-tables

# Seed test data (after all services are up)
python seed.py

# Access the app
open http://localhost:3000
```

## Testing the Matching Priority

1. Open two browser tabs to http://localhost:3000
2. In Tab 1: register/login as a **driver**, go online in Zone A
3. In Tab 2: register/login as a **rider**, book a ride in Zone A
4. Tab 1 should immediately receive the request (real user priority)
5. Accept the ride in Tab 1 — rider sees "Your driver is on the way!"
6. Click "Mark as Complete" — both dashboards update, ride moves to history
