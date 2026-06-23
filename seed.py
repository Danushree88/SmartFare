import urllib.request
import urllib.error
import json
import random

BASE_URL = "http://localhost:3000/api"

first_names = ["Arjun", "Ravi", "Priya", "Ananya", "Rahul", "Karan", "Sneha", "Vikram", "Neha", "Aditya", "Rohan", "Maya", "Kavya", "Siddharth", "Aisha"]
last_names = ["Patel", "Kumar", "Singh", "Sharma", "Verma", "Gupta", "Reddy", "Rao", "Nair", "Menon", "Das", "Jain", "Bose", "Iyer"]

def get_random_name():
    return f"{random.choice(first_names)} {random.choice(last_names)}"

def make_req(endpoint, data, token=None):
    url = f"{BASE_URL}{endpoint}"
    req = urllib.request.Request(url, method="POST")
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    
    jsondata = json.dumps(data).encode("utf-8")
    try:
        with urllib.request.urlopen(req, data=jsondata) as response:
            return json.loads(response.read().decode())
    except urllib.error.HTTPError as e:
        # Ignore 409 Conflict if email already exists
        if e.code != 409:
            print(f"Error {e.code} for {url}: {e.read().decode()}")
        return None

zones = ["A", "B", "C", "D"]

print("Seeding riders...")
num_riders = 0
for i in range(20):
    zone = zones[i % 4]
    r = make_req("/auth/register", {
        "name": get_random_name(),
        "email": f"customer{i}@example.com",
        "password": "password123",
        "role": "rider",
        "vehicleType": random.choice(["Economy", "Premium"]),
        "loyaltyTier": random.choice(["Regular", "Silver", "Gold"])
    })
    if r: num_riders += 1

print(f"Seeded {num_riders} riders.")

print("Seeding drivers and placing them online...")
num_drivers = 0
for i in range(20):
    zone = zones[i % 4]
    vtype = random.choice(["Economy", "Premium"])
    d_name = get_random_name()
    d = make_req("/auth/register", {
        "name": d_name,
        "email": f"driver{i}@example.com",
        "password": "password123",
        "role": "driver",
        "vehicleType": vtype,
        "loyaltyTier": "Regular"
    })
    if d:
        num_drivers += 1
        token = d.get("token")
        userId = d.get("userId")
        
        make_req("/matching/driver/online", {
            "driverId": userId,
            "driverName": d_name,
            "zone": zone,
            "vehicleType": vtype,
            "avgRating": round(random.uniform(4.0, 5.0), 1)
        }, token)

print(f"Seeded {num_drivers} drivers placed across zones A, B, C, D.")
