# Notification service - WebSocket push notifications for real-time driver/rider updates
import os
import logging
import asyncio
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Dict, List

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("notification-service")

app = FastAPI(title="Notification Service")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# Maps userId -> list of active WebSocket connections (user can have multiple tabs)
activeConnections: Dict[str, List[WebSocket]] = {}


class NotifyRequest(BaseModel):
    userId: str
    message: str
    eventType: str
    data: dict = {}


async def pushToUser(userId: str, payload: dict):
    # Sends a JSON message to all active WebSocket connections for this user
    connections = activeConnections.get(userId, [])
    deadConnections = []
    for ws in connections:
        try:
            await ws.send_json(payload)
        except Exception:
            deadConnections.append(ws)
    for ws in deadConnections:
        connections.remove(ws)


@app.websocket("/ws/{userId}")
async def websocketEndpoint(websocket: WebSocket, userId: str):
    # Accepts a WebSocket connection and registers it for this user
    await websocket.accept()
    if userId not in activeConnections:
        activeConnections[userId] = []
    activeConnections[userId].append(websocket)
    logger.info("WebSocket connected for user %s (total=%d)", userId, len(activeConnections[userId]))
    try:
        while True:
            # Keep alive - client can send pings
            await websocket.receive_text()
    except WebSocketDisconnect:
        activeConnections[userId].remove(websocket)
        logger.info("WebSocket disconnected for user %s", userId)


@app.post("/notify")
async def notify(req: NotifyRequest):
    # Pushes a notification to a user over WebSocket
    payload = {
        "eventType": req.eventType,
        "message": req.message,
        "data": req.data,
    }
    await pushToUser(req.userId, payload)
    logger.info("Notified user %s event=%s", req.userId, req.eventType)
    return {"status": "sent", "userId": req.userId}


@app.get("/connections")
def getConnections():
    # Returns count of active connections per user (admin debug endpoint)
    return {uid: len(conns) for uid, conns in activeConnections.items()}


@app.get("/health")
def health():
    return {"status": "ok", "service": "notification-service"}
