# Auth service - handles user registration, login, and JWT verification
import os
import logging
from datetime import datetime, timedelta
from fastapi import FastAPI, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import psycopg2
import bcrypt
import jwt

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("auth-service")

app = FastAPI(title="Auth Service")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

JWT_SECRET = os.getenv("JWT_SECRET", "pricing-system-secret-2024")
JWT_EXPIRY_HOURS = int(os.getenv("JWT_EXPIRY_HOURS", 24))
bearer = HTTPBearer()


class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str
    role: str  # "rider" or "driver"
    vehicleType: str = "Economy"  # for drivers: Economy or Premium
    loyaltyTier: str = "Regular"  # for riders: Regular, Silver, Gold


class LoginRequest(BaseModel):
    email: str
    password: str


class UserResponse(BaseModel):
    userId: str
    name: str
    email: str
    role: str
    vehicleType: str
    loyaltyTier: str
    token: str


def getDb():
    # Returns a PostgreSQL connection using env config
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "postgres"),
        port=os.getenv("POSTGRES_PORT", 5432),
        dbname=os.getenv("POSTGRES_DB", "pricingdb"),
        user=os.getenv("POSTGRES_USER", "pricinguser"),
        password=os.getenv("POSTGRES_PASSWORD", "pricingpass"),
    )


def createToken(userId: str, role: str, name: str) -> str:
    # Creates a signed JWT with role and expiry
    payload = {
        "userId": userId,
        "role": role,
        "name": name,
        "exp": datetime.utcnow() + timedelta(hours=JWT_EXPIRY_HOURS),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def verifyToken(credentials: HTTPAuthorizationCredentials = Depends(bearer)) -> dict:
    # Validates JWT and returns decoded payload
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=["HS256"])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")


@app.post("/register", response_model=UserResponse)
def register(req: RegisterRequest):
    # Registers a new user, hashes password, returns JWT
    if req.role not in ("rider", "driver"):
        raise HTTPException(status_code=400, detail="role must be rider or driver")
    conn = getDb()
    cur = conn.cursor()
    cur.execute("SELECT user_id FROM users WHERE email = %s", (req.email,))
    if cur.fetchone():
        raise HTTPException(status_code=409, detail="Email already registered")
    hashedPw = bcrypt.hashpw(req.password.encode(), bcrypt.gensalt()).decode()
    cur.execute(
        """INSERT INTO users (name, email, password_hash, role, vehicle_type, loyalty_tier)
           VALUES (%s, %s, %s, %s, %s, %s) RETURNING user_id""",
        (req.name, req.email, hashedPw, req.role, req.vehicleType, req.loyaltyTier),
    )
    userId = str(cur.fetchone()[0])
    conn.commit()
    cur.close()
    conn.close()
    token = createToken(userId, req.role, req.name)
    logger.info("Registered user %s role=%s", userId, req.role)
    return UserResponse(
        userId=userId, name=req.name, email=req.email, role=req.role,
        vehicleType=req.vehicleType, loyaltyTier=req.loyaltyTier, token=token,
    )


@app.post("/login", response_model=UserResponse)
def login(req: LoginRequest):
    # Authenticates user and returns JWT
    conn = getDb()
    cur = conn.cursor()
    cur.execute(
        "SELECT user_id, name, email, password_hash, role, vehicle_type, loyalty_tier FROM users WHERE email = %s",
        (req.email,),
    )
    row = cur.fetchone()
    cur.close()
    conn.close()
    if not row or not bcrypt.checkpw(req.password.encode(), row[3].encode()):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    userId, name, email, _, role, vehicleType, loyaltyTier = row
    token = createToken(str(userId), role, name)
    logger.info("Login user %s role=%s", userId, role)
    return UserResponse(
        userId=str(userId), name=name, email=email, role=role,
        vehicleType=vehicleType, loyaltyTier=loyaltyTier, token=token,
    )


@app.get("/me")
def getMe(user: dict = Depends(verifyToken)):
    # Returns current user info from token
    return user


@app.get("/health")
def health():
    return {"status": "ok", "service": "auth-service"}
