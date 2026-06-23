// Driver page - zone selection (left) | active rides (right) | previous rides below
import React, { useState, useEffect, useRef, useCallback } from "react";
import { useAuth } from "../context/AuthContext";
import { driverGoOnline, driverGoOffline, getDriverRides, getDriverStatus,
         respondToRide, fetchDemandScore, fetchDriverCount,
         createNotificationSocket } from "../api/client";

const ZONES = ["A", "B", "C", "D"];
const ZONE_LABELS = { A: "Urban", B: "Suburban", C: "Mixed", D: "Rural" };

export default function DriverPage() {
  const { user, logout } = useAuth();
  const [isOnline, setIsOnline] = useState(false);
  const [selectedZone, setSelectedZone] = useState("A");
  const [rides, setRides] = useState([]);
  const [zoneStats, setZoneStats] = useState({});
  const [notifications, setNotifications] = useState([]);
  const [loading, setLoading] = useState(false);
  const [statusLoaded, setStatusLoaded] = useState(false);
  const pollRef = useRef(null);
  const wsRef = useRef(null);

  const addNotification = useCallback((msg, type = "info") => {
    // Adds a timed notification to the display stack
    const id = Date.now();
    setNotifications(prev => [{ id, msg, type }, ...prev.slice(0, 4)]);
    setTimeout(() => setNotifications(prev => prev.filter(n => n.id !== id)), 10000);
  }, []);

  async function loadRides() {
    // Fetches all rides for this driver regardless of online status
    try {
      const data = await getDriverRides(user.userId);
      setRides(data);
    } catch { /* ignore */ }
  }

  useEffect(() => {
    // On mount: restore online status from DB and load rides immediately
    async function initDriverState() {
      try {
        const status = await getDriverStatus(user.userId);
        setIsOnline(status.isOnline);
        if (status.zone) setSelectedZone(status.zone);
      } catch { /* not yet online - fine */ }
      loadRides();
      setStatusLoaded(true);
    }
    initDriverState();
  }, [user.userId]);

  useEffect(() => {
    // Start polling only when online
    if (isOnline) {
      pollRef.current = setInterval(loadRides, 5000);
    } else {
      clearInterval(pollRef.current);
    }
    return () => clearInterval(pollRef.current);
  }, [isOnline]);

  useEffect(() => {
    // Load zone demand stats for all zones
    async function loadZoneStats() {
      const stats = {};
      for (const z of ZONES) {
        try {
          const [dem, drv] = await Promise.all([fetchDemandScore(z), fetchDriverCount(z)]);
          stats[z] = { demandScore: dem.demand_score, driverCount: drv.driver_count };
        } catch { stats[z] = { demandScore: 1.0, driverCount: 0 }; }
      }
      setZoneStats(stats);
    }
    loadZoneStats();
  }, []);

  useEffect(() => {
    // Connect WebSocket for real-time ride notifications and completion events
    const ws = createNotificationSocket(user.userId);
    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      if (data.eventType === "new_ride") {
        addNotification(data.message, "ride");
        loadRides();
      }
      if (data.eventType === "completed") {
        addNotification("Ride completed. You are now available.", "success");
        loadRides();
      }
    };
    wsRef.current = ws;
    return () => ws.close();
  }, [user.userId, addNotification]);

  async function handleGoOnline() {
    // Registers driver as available in the selected zone
    setLoading(true);
    try {
      await driverGoOnline(user.userId, user.name, selectedZone, user.vehicleType, 4.5);
      setIsOnline(true);
      addNotification(`You are now online in Zone ${selectedZone}`, "success");
      loadRides();
    } catch (err) {
      addNotification("Could not go online. Try again.", "error");
    }
    setLoading(false);
  }

  async function handleGoOffline() {
    // Takes driver offline - backend will reject if active ride exists
    try {
      await driverGoOffline(user.userId);
      setIsOnline(false);
      addNotification("You are now offline", "info");
      loadRides();
    } catch (err) {
      addNotification(err.response?.data?.detail || "Cannot go offline right now.", "error");
    }
  }

  async function handleRespond(rideId, action) {
    // Driver accepts or declines a specific ride request
    try {
      await respondToRide(rideId, user.userId, action);
      addNotification(
        action === "accept" ? "Ride accepted!" : "Ride declined",
        action === "accept" ? "success" : "info"
      );
      loadRides();
    } catch (err) {
      addNotification(err.response?.data?.detail || "Action failed.", "error");
    }
  }

  const pendingRides = rides.filter(r => r.status === "matched");
  const activeRide = rides.find(r => r.status === "accepted");
  const previousRides = rides.filter(r => r.status === "completed" || r.status === "declined");

  // Compute time elapsed since ride was accepted
  function elapsedTime(acceptedAt) {
    if (!acceptedAt) return null;
    const elapsed = Math.floor((Date.now() - new Date(acceptedAt).getTime()) / 1000);
    const mins = Math.floor(elapsed / 60);
    const secs = elapsed % 60;
    return `${mins}m ${secs}s elapsed`;
  }

  function surgeColor(zone) {
    const score = zoneStats[zone]?.demandScore || 1;
    if (score >= 1.5) return "#dc2626";
    if (score >= 1.2) return "#d97706";
    return "#16a34a";
  }

  if (!statusLoaded) {
    return <div style={{ color: "#94a3b8", padding: 40, textAlign: "center" }}>Loading...</div>;
  }

  return (
    <div style={s.page}>
      <header style={s.header}>
        <div>
          <h1 style={s.headerTitle}>{user.name}</h1>
          <span style={s.badge}>{user.vehicleType} Driver</span>
        </div>
        <div style={s.headerRight}>
          <div style={s.onlineDot(isOnline)} />
          <span style={{ color: isOnline ? "#4ade80" : "#94a3b8", fontSize: 13 }}>
            {isOnline ? `Online — Zone ${selectedZone}` : "Offline"}
          </span>
          <button onClick={logout} style={s.logoutBtn}>Sign Out</button>
        </div>
      </header>

      <div style={s.notifStack}>
        {notifications.map(n => (
          <div key={n.id} style={{ ...s.notif,
            background: n.type === "success" ? "#052e16"
              : n.type === "ride" ? "#1e1b4b" : "#1e293b" }}>
            {n.type === "ride" && <span style={s.ridePing}>NEW RIDE</span>}
            {n.msg}
          </div>
        ))}
      </div>

      {/* TOP ROW: Zone Selection (left) | Active / Incoming Rides (right) */}
      <div style={s.topGrid}>

        {/* Left — zone picker */}
        <div style={s.card}>
          <h2 style={s.cardTitle}>Zone Selection</h2>
          <p style={s.hint}>Pick the zone with highest demand to earn more</p>
          <div style={s.zoneGrid}>
            {ZONES.map(z => {
              const stats = zoneStats[z] || {};
              return (
                <button key={z}
                  style={selectedZone === z ? s.zoneActive : s.zoneBtn}
                  onClick={() => !isOnline && setSelectedZone(z)}>
                  <span style={s.zoneLetter}>{z}</span>
                  <span style={s.zoneLabel}>{ZONE_LABELS[z]}</span>
                  <div style={{ display: "flex", alignItems: "center", gap: 6, marginTop: 4 }}>
                    <span style={{ ...s.demandDot, background: surgeColor(z) }} />
                    <span style={s.zoneStat}>Demand: {(stats.demandScore || 1).toFixed(1)}</span>
                  </div>
                  <span style={s.zoneStat}>Drivers: {stats.driverCount || 0}</span>
                </button>
              );
            })}
          </div>
          {!isOnline ? (
            <button onClick={handleGoOnline} style={s.onlineBtn} disabled={loading}>
              {loading ? "Going online..." : `Go Online in Zone ${selectedZone}`}
            </button>
          ) : (
            <div>
              <button
                onClick={handleGoOffline}
                style={{ ...s.offlineBtn, opacity: activeRide ? 0.5 : 1 }}
                disabled={!!activeRide}
                title={activeRide ? "Complete your current ride before going offline" : ""}>
                Go Offline
              </button>
              {activeRide && (
                <p style={s.offlineHint}>Complete your current ride before going offline</p>
              )}
            </div>
          )}
        </div>

        {/* Right — active ride + incoming requests */}
        <div style={s.card}>
          <h2 style={s.cardTitle}>
            {activeRide ? "Active Ride" : `Incoming Requests (${pendingRides.length})`}
          </h2>

          {!isOnline && !activeRide && (
            <p style={s.emptyHint}>Go online to receive ride requests</p>
          )}

          {/* Currently accepted ride - shown even if driver is offline */}
          {activeRide && (
            <div style={s.activeRideCard}>
              <div style={s.rideHeader}>
                <span style={s.riderName}>{activeRide.riderName}</span>
                <span style={s.ridePrice}>Rs {Number(activeRide.price).toFixed(0)}</span>
              </div>
              <div style={s.rideDetails}>
                <span style={s.rideTag}>Zone {activeRide.zone}</span>
                <span style={s.rideTag}>{activeRide.rideDuration} mins</span>
                <span style={s.rideTag}>{activeRide.vehicleType}</span>
                <span style={{ ...s.rideTag, background: "#166534", color: "#4ade80" }}>
                  In Progress
                </span>
              </div>
              {activeRide.acceptedAt && (
                <p style={s.elapsedText}>{elapsedTime(activeRide.acceptedAt)}</p>
              )}
              <p style={s.waitingForRider}>
                Waiting for rider to complete the ride...
              </p>
            </div>
          )}

          {pendingRides.length === 0 && isOnline && !activeRide && (
            <p style={s.emptyHint}>Waiting for ride requests...</p>
          )}

          {pendingRides.map(ride => (
            <div key={ride.rideId} style={s.rideCard}>
              <div style={s.rideHeader}>
                <span style={s.riderName}>{ride.riderName}</span>
                <span style={s.ridePrice}>Rs {Number(ride.price).toFixed(0)}</span>
              </div>
              <div style={s.rideDetails}>
                <span style={s.rideTag}>Zone {ride.zone}</span>
                <span style={s.rideTag}>{ride.rideDuration} mins</span>
                <span style={s.rideTag}>{ride.vehicleType}</span>
              </div>
              {ride.agentReasoning && (
                <details style={s.reasonBox}>
                  <summary style={s.reasonSummary}>Why you were chosen</summary>
                  <p style={s.reasonText}>{ride.agentReasoning}</p>
                </details>
              )}
              <div style={s.actionRow}>
                <button onClick={() => handleRespond(ride.rideId, "accept")}
                  style={{ ...s.actionBtn, background: "#16a34a" }}
                  disabled={!!activeRide}>
                  Accept
                </button>
                <button onClick={() => handleRespond(ride.rideId, "decline")}
                  style={{ ...s.actionBtn, background: "#dc2626" }}>
                  Decline
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* BOTTOM — Previous Rides always visible */}
      <div style={{ ...s.card, marginTop: 20 }}>
        <h2 style={s.cardTitle}>Previous Rides</h2>
        {previousRides.length === 0 ? (
          <p style={s.emptyHint}>No previous rides yet.</p>
        ) : (
          <div style={s.historyGrid}>
            {previousRides.map(ride => (
              <div key={ride.rideId} style={s.historyCard}>
                <div style={s.historyTop}>
                  <span style={s.historyRider}>{ride.riderName}</span>
                  <span style={chipStyle(ride.status)}>{ride.status.toUpperCase()}</span>
                </div>
                <div style={s.historyRow}>
                  <span style={s.historyLabel}>Zone</span>
                  <span style={s.historyVal}>{ride.zone}</span>
                </div>
                <div style={s.historyRow}>
                  <span style={s.historyLabel}>Earnings</span>
                  <span style={{ ...s.historyVal, color: "#818cf8", fontWeight: 700 }}>
                    Rs {Number(ride.price).toFixed(0)}
                  </span>
                </div>
                <div style={s.historyRow}>
                  <span style={s.historyLabel}>Duration</span>
                  <span style={s.historyVal}>{ride.rideDuration} mins</span>
                </div>
                <div style={s.historyRow}>
                  <span style={s.historyLabel}>Vehicle</span>
                  <span style={s.historyVal}>{ride.vehicleType}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function chipStyle(status) {
  const cfg = {
    completed: { bg: "#052e16", color: "#4ade80" },
    declined:  { bg: "#1c1917", color: "#94a3b8" },
    accepted:  { bg: "#1e1b4b", color: "#818cf8" },
    matched:   { bg: "#1e1b4b", color: "#818cf8" },
  };
  const c = cfg[status] || cfg.matched;
  return { background: c.bg, color: c.color, padding: "2px 10px",
    borderRadius: 20, fontSize: 11, fontWeight: 700 };
}

const s = {
  page: { minHeight: "100vh", background: "#0f172a", padding: 20 },
  header: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 24 },
  headerTitle: { color: "#f1f5f9", fontSize: 20, fontWeight: 700, margin: 0 },
  badge: { background: "#14532d20", color: "#4ade80", padding: "3px 10px",
    borderRadius: 20, fontSize: 12, border: "1px solid #14532d40" },
  headerRight: { display: "flex", alignItems: "center", gap: 12 },
  onlineDot: (on) => ({ width: 10, height: 10, borderRadius: "50%",
    background: on ? "#4ade80" : "#475569", flexShrink: 0 }),
  logoutBtn: { padding: "8px 16px", borderRadius: 8, border: "1px solid #334155",
    background: "transparent", color: "#94a3b8", cursor: "pointer" },
  notifStack: { position: "fixed", top: 20, right: 20, zIndex: 100,
    display: "flex", flexDirection: "column", gap: 8 },
  notif: { padding: "12px 18px", borderRadius: 10, color: "#e2e8f0",
    fontSize: 14, maxWidth: 320, border: "1px solid #334155" },
  ridePing: { display: "block", color: "#818cf8", fontWeight: 700, fontSize: 11, marginBottom: 4 },
  topGrid: { display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20 },
  card: { background: "#1e293b", borderRadius: 16, padding: 24 },
  cardTitle: { color: "#f1f5f9", fontSize: 18, fontWeight: 600, marginBottom: 8 },
  hint: { color: "#64748b", fontSize: 13, marginBottom: 16 },
  emptyHint: { color: "#475569", fontSize: 14, textAlign: "center", padding: "30px 0" },
  offlineHint: { color: "#f87171", fontSize: 12, textAlign: "center", marginTop: 8 },
  zoneGrid: { display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10, marginBottom: 20 },
  zoneBtn: { padding: 14, borderRadius: 10, border: "1px solid #334155", background: "#0f172a",
    cursor: "pointer", textAlign: "left", display: "flex", flexDirection: "column", gap: 2 },
  zoneActive: { padding: 14, borderRadius: 10, border: "1px solid #6366f1", background: "#6366f115",
    cursor: "pointer", textAlign: "left", display: "flex", flexDirection: "column", gap: 2 },
  zoneLetter: { color: "#f1f5f9", fontSize: 20, fontWeight: 800 },
  zoneLabel: { color: "#94a3b8", fontSize: 11 },
  demandDot: { width: 8, height: 8, borderRadius: "50%", flexShrink: 0 },
  zoneStat: { color: "#64748b", fontSize: 11 },
  onlineBtn: { width: "100%", padding: 14, borderRadius: 10, border: "none",
    background: "#16a34a", color: "#fff", fontSize: 15, fontWeight: 700, cursor: "pointer" },
  offlineBtn: { width: "100%", padding: 14, borderRadius: 10, border: "none",
    background: "#dc2626", color: "#fff", fontSize: 15, fontWeight: 700, cursor: "pointer" },
  activeRideCard: { background: "#052e16", borderRadius: 12, padding: 16,
    marginBottom: 14, border: "1px solid #166534" },
  rideCard: { background: "#0f172a", borderRadius: 12, padding: 16,
    marginBottom: 12, border: "1px solid #334155" },
  rideHeader: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 },
  riderName: { color: "#f1f5f9", fontWeight: 600, fontSize: 15 },
  ridePrice: { color: "#818cf8", fontWeight: 800, fontSize: 18 },
  rideDetails: { display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 12 },
  rideTag: { background: "#1e293b", color: "#94a3b8", padding: "3px 10px", borderRadius: 6, fontSize: 12 },
  elapsedText: { color: "#4ade80", fontSize: 12, marginBottom: 6 },
  waitingForRider: { color: "#64748b", fontSize: 13, textAlign: "center", marginTop: 4 },
  reasonBox: { background: "#1e293b", borderRadius: 8, padding: 10, marginBottom: 10 },
  reasonSummary: { color: "#818cf8", cursor: "pointer", fontSize: 12 },
  reasonText: { color: "#94a3b8", fontSize: 12, marginTop: 6, lineHeight: 1.5 },
  actionRow: { display: "flex", gap: 10 },
  actionBtn: { flex: 1, padding: "10px 0", borderRadius: 8, border: "none",
    color: "#fff", fontWeight: 700, cursor: "pointer" },
  historyGrid: { display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(220px, 1fr))", gap: 14 },
  historyCard: { background: "#0f172a", borderRadius: 12, padding: 16, border: "1px solid #334155" },
  historyTop: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 },
  historyRider: { color: "#f1f5f9", fontWeight: 600, fontSize: 14 },
  historyRow: { display: "flex", justifyContent: "space-between", padding: "5px 0", borderBottom: "1px solid #1e293b" },
  historyLabel: { color: "#64748b", fontSize: 12 },
  historyVal: { color: "#cbd5e1", fontSize: 12, fontWeight: 500 },
};
