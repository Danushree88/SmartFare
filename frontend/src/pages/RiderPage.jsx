// Rider page - book ride (left) | price breakdown (right) | ride history below
import React, { useState, useEffect, useRef, useCallback } from "react";
import { useAuth } from "../context/AuthContext";
import { fetchPrice, bookRide, getRideStatus, fetchDemandScore,
         fetchCompetitorPrice, createNotificationSocket,
         getRiderRideHistory, completeRide } from "../api/client";

const ZONES = ["A", "B", "C", "D"];
const ZONE_LABELS = { A: "Zone A (Urban)", B: "Zone B (Suburban)", C: "Zone C (Mixed)", D: "Zone D (Rural)" };

export default function RiderPage() {
  const { user, logout } = useAuth();
  const [zone, setZone] = useState("A");
  const [vehicleType, setVehicleType] = useState(user.vehicleType || "Economy");
  const [rideDuration, setRideDuration] = useState(20);
  const [isRaining, setIsRaining] = useState(false);
  const [priceData, setPriceData] = useState(null);
  const [competitorData, setCompetitorData] = useState(null);
  const [currentRide, setCurrentRide] = useState(null);
  const [rideHistory, setRideHistory] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [loading, setLoading] = useState(false);
  const [completing, setCompleting] = useState(false);
  const wsRef = useRef(null);
  const pollRef = useRef(null);

  const addNotification = useCallback((msg, type = "info") => {
    const id = Date.now();
    setNotifications(prev => [{ id, msg, type }, ...prev.slice(0, 4)]);
    setTimeout(() => setNotifications(prev => prev.filter(n => n.id !== id)), 8000);
  }, []);

  async function loadRideHistory() {
    // Fetches all rides for this rider and restores any active ride
    try {
      const history = await getRiderRideHistory(user.userId);
      setRideHistory(history);
      // Restore in-progress ride if page was refreshed mid-ride
      const activeRide = history.find(r => r.status === "matched" || r.status === "accepted");
      if (activeRide && !currentRide) {
        setCurrentRide(activeRide);
        if (activeRide.status === "matched") startPolling(activeRide.rideId);
      }
    } catch { /* ignore */ }
  }

  async function loadZoneData(selectedZone) {
    // Loads price and competitor data for selected zone
    const hour = new Date().getHours();
    try {
      const [comp, price] = await Promise.all([
        fetchCompetitorPrice(selectedZone),
        fetchPrice(selectedZone, hour, vehicleType, user.loyaltyTier,
          rideDuration, 10, 4.5, false, isRaining),
      ]);
      setCompetitorData(comp);
      setPriceData(price);
    } catch {
      addNotification("Could not load zone data", "error");
    }
  }

  useEffect(() => { loadZoneData(zone); }, [zone, isRaining, rideDuration, vehicleType]);
  useEffect(() => { loadRideHistory(); }, []);

  useEffect(() => {
    // WebSocket for real-time driver acceptance and ride completion events
    const ws = createNotificationSocket(user.userId);
    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      addNotification(data.message, data.eventType === "accepted" ? "success" : "info");
      if (data.eventType === "accepted") {
        setCurrentRide(prev => prev ? { ...prev, status: "accepted" } : prev);
      }
      if (data.eventType === "completed") {
        setCurrentRide(null);
        clearInterval(pollRef.current);
        loadRideHistory();
      }
    };
    wsRef.current = ws;
    return () => ws.close();
  }, [user.userId, addNotification]);

  async function handleBook() {
    // Submits the booking request
    if (!priceData) return;
    setLoading(true);
    try {
      const ride = await bookRide(user.userId, user.name, zone,
        priceData.price, vehicleType, user.loyaltyTier, rideDuration);
      setCurrentRide(ride);
      addNotification("Ride booked! Finding your driver...", "info");
      startPolling(ride.rideId);
    } catch (err) {
      addNotification(err.response?.data?.detail || "Booking failed. Please try again.", "error");
    }
    setLoading(false);
  }

  function startPolling(rideId) {
    // Polls ride status every 3s until driver accepts or terminal state
    clearInterval(pollRef.current);
    pollRef.current = setInterval(async () => {
      try {
        const status = await getRideStatus(rideId);
        setCurrentRide(status);
        if (["accepted", "declined", "completed"].includes(status.status)) {
          clearInterval(pollRef.current);
          if (status.status === "completed") {
            setCurrentRide(null);
            loadRideHistory();
          }
        }
      } catch { /* ignore */ }
    }, 3000);
  }

  async function handleForceComplete() {
    // Demo shortcut: immediately completes the accepted ride
    if (!currentRide) return;
    setCompleting(true);
    try {
      await completeRide(currentRide.rideId, currentRide.driverId);
      clearInterval(pollRef.current);
      setCurrentRide(null);
      addNotification("Ride completed!", "success");
      loadRideHistory();
    } catch (err) {
      addNotification(err.response?.data?.detail || "Could not complete ride.", "error");
    }
    setCompleting(false);
  }

  function cancelRide() {
    clearInterval(pollRef.current);
    setCurrentRide(null);
  }

  const surgeRatio = priceData ? priceData.price / priceData.basePrice : 1;
  const activeRides = rideHistory.filter(r => r.status === "matched" || r.status === "accepted");
  const pastRides = rideHistory.filter(r => r.status === "completed" || r.status === "declined");

  return (
    <div style={s.page}>
      <header style={s.header}>
        <div>
          <h1 style={s.headerTitle}>Welcome, {user.name}</h1>
          <span style={s.badge}>{user.loyaltyTier} Rider</span>
        </div>
        <div style={s.headerRight}>
          <button onClick={() => { setCurrentRide(null); clearInterval(pollRef.current); }}
            style={s.homeBtn}>
            Home
          </button>
          <button onClick={logout} style={s.logoutBtn}>Sign Out</button>
        </div>
      </header>

      <div style={s.notifStack}>
        {notifications.map(n => (
          <div key={n.id} style={{ ...s.notif,
            background: n.type === "success" ? "#052e16"
              : n.type === "error" ? "#450a0a" : "#1e1b4b" }}>
            {n.msg}
          </div>
        ))}
      </div>

      {/* TOP ROW: Book a Ride (left) | Price Breakdown (right) */}
      <div style={s.topGrid}>

        {/* Left — booking form or ride tracking */}
        <div style={s.card}>
          {currentRide ? (
            <>
              <h2 style={s.cardTitle}>Ride Status</h2>
              <div style={statusBadgeStyle(currentRide.status)}>
                {currentRide.status.toUpperCase()}
              </div>
              <div style={s.infoBlock}>
                <div style={s.infoRow}>
                  <span style={s.infoLabel}>Zone</span>
                  <span style={s.infoVal}>{currentRide.zone}</span>
                </div>
                <div style={s.infoRow}>
                  <span style={s.infoLabel}>Price</span>
                  <span style={{ ...s.infoVal, color: "#818cf8", fontWeight: 700 }}>
                    Rs {Number(currentRide.price).toFixed(0)}
                  </span>
                </div>
                <div style={s.infoRow}>
                  <span style={s.infoLabel}>Driver</span>
                  <span style={s.infoVal}>
                    {currentRide.driverName || currentRide.driverId || "Finding..."}
                  </span>
                </div>
              </div>
              {currentRide.status === "matched" && (
                <p style={s.waitText}>Waiting for driver to accept...</p>
              )}
              {currentRide.status === "accepted" && (
                <>
                  <p style={{ ...s.waitText, color: "#4ade80" }}>Your driver is on the way!</p>
                  <button onClick={handleForceComplete} style={s.forceCompleteBtn}
                    disabled={completing}>
                    {completing ? "Completing..." : "Force Complete Ride"}
                  </button>
                </>
              )}
              {currentRide.agentReasoning && (
                <details style={s.reasonBox}>
                  <summary style={s.reasonSummary}>Why this driver was chosen</summary>
                  <p style={s.reasonText}>{currentRide.agentReasoning}</p>
                </details>
              )}
              {["declined", "unmatched"].includes(currentRide.status) && (
                <button onClick={cancelRide} style={s.bookBtn}>Try Again</button>
              )}
            </>
          ) : (
            <>
              <h2 style={s.cardTitle}>Book a Ride</h2>
              <label style={s.label}>Select zone</label>
              <div style={s.zoneGrid}>
                {ZONES.map(z => (
                  <button key={z} style={zone === z ? s.zoneActive : s.zoneBtn}
                    onClick={() => setZone(z)}>
                    {ZONE_LABELS[z]}
                  </button>
                ))}
              </div>
              <label style={s.label}>Ride duration: {rideDuration} mins</label>
              <input type="range" min={5} max={60} value={rideDuration}
                onChange={e => setRideDuration(Number(e.target.value))} style={s.slider} />
              <div style={s.checkRow}>
                <input type="checkbox" id="rain" checked={isRaining}
                  onChange={e => setIsRaining(e.target.checked)} />
                <label htmlFor="rain" style={s.checkLabel}>It is raining</label>
              </div>
              <label style={s.label}>Vehicle type</label>
              <div style={s.zoneGrid}>
                {["Economy", "Premium"].map(v => (
                  <button key={v} type="button"
                    style={vehicleType === v ? s.zoneActive : s.zoneBtn}
                    onClick={() => setVehicleType(v)}>
                    {v}
                  </button>
                ))}
              </div>
              <button onClick={handleBook} style={s.bookBtn} disabled={loading || !priceData}>
                {loading ? "Booking..." : `Book for Rs ${priceData ? Math.round(priceData.price) : "..."}`}
              </button>
            </>
          )}
        </div>

        {/* Right — price breakdown */}
        <div style={s.card}>
          <h2 style={s.cardTitle}>Price Breakdown</h2>
          {priceData ? (
            <>
              <div style={s.priceDisplay}>
                <span style={s.bigPrice}>Rs {Math.round(priceData.price)}</span>
                {priceData.surgeApplied && <span style={s.surgeBadge}>SURGE</span>}
              </div>
              {surgeRatio > 1.2 && (
                <div style={s.surgeWarning}>
                  {surgeRatio.toFixed(1)}x base price — high demand in this zone
                </div>
              )}
              {competitorData && (
                <div style={s.competitorRow}>
                  <span style={s.infoLabel}>Competitor ({competitorData.cheapest_competitor})</span>
                  <span style={s.crossedPrice}>Rs {competitorData.competitor_price}</span>
                  {priceData.price < competitorData.competitor_price && (
                    <span style={s.saveBadge}>
                      Save Rs {Math.round(competitorData.competitor_price - priceData.price)}
                    </span>
                  )}
                </div>
              )}
              <div style={s.breakdownSection}>
                <p style={s.breakdownTitle}>Why this price:</p>
                {Object.entries(priceData.explanation || {}).map(([key, val]) => (
                  val !== 0 && (
                    <div key={key} style={s.breakdownRow}>
                      <span style={s.infoLabel}>{key.replace(/([A-Z])/g, " $1").trim()}</span>
                      <span style={{ color: val < 0 ? "#4ade80" : "#f87171" }}>
                        {val > 0 ? "+" : ""}Rs {val}
                      </span>
                    </div>
                  )
                ))}
              </div>
            </>
          ) : (
            <p style={s.infoLabel}>Loading price...</p>
          )}
        </div>
      </div>

      {/* BOTTOM — Ride History always visible */}
      <div style={{ ...s.card, marginTop: 20 }}>
        <h2 style={s.cardTitle}>Ride History</h2>

        {activeRides.length > 0 && (
          <>
            <h3 style={s.sectionHeading}>Currently Active</h3>
            <div style={s.historyGrid}>
              {activeRides.map(ride => (
                <div key={ride.rideId} style={s.historyCard}>
                  <div style={s.historyTop}>
                    <span style={s.historyDriver}>
                      {ride.driverName || "Being assigned..."}
                    </span>
                    <span style={chipStyle(ride.status)}>{ride.status.toUpperCase()}</span>
                  </div>
                  <HistoryRows ride={ride} />
                </div>
              ))}
            </div>
          </>
        )}

        <h3 style={{ ...s.sectionHeading, marginTop: activeRides.length > 0 ? 24 : 0 }}>
          Past Rides
        </h3>
        {pastRides.length === 0 ? (
          <p style={s.emptyHint}>No past rides yet. Book your first ride above!</p>
        ) : (
          <div style={s.historyGrid}>
            {pastRides.map(ride => (
              <div key={ride.rideId} style={s.historyCard}>
                <div style={s.historyTop}>
                  <span style={s.historyDriver}>
                    {ride.driverName || "Not assigned"}
                  </span>
                  <span style={chipStyle(ride.status)}>{ride.status.toUpperCase()}</span>
                </div>
                <HistoryRows ride={ride} />
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

// Shared row renderer for history cards
function HistoryRows({ ride }) {
  return (
    <>
      <div style={s.historyRow}>
        <span style={s.historyLabel}>Zone</span>
        <span style={s.historyVal}>{ride.zone}</span>
      </div>
      <div style={s.historyRow}>
        <span style={s.historyLabel}>Price</span>
        <span style={{ ...s.historyVal, color: "#818cf8" }}>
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
    </>
  );
}

function statusBadgeStyle(status) {
  const cfg = {
    accepted:  { bg: "#052e16", color: "#4ade80" },
    matched:   { bg: "#1e1b4b", color: "#818cf8" },
    declined:  { bg: "#450a0a", color: "#f87171" },
    unmatched: { bg: "#450a0a", color: "#f87171" },
  };
  const c = cfg[status] || cfg.matched;
  return { display: "inline-block", padding: "6px 18px", borderRadius: 20,
    fontSize: 13, fontWeight: 700, marginBottom: 16, background: c.bg, color: c.color };
}

function chipStyle(status) {
  const cfg = {
    completed: { bg: "#052e16", color: "#4ade80" },
    accepted:  { bg: "#1e1b4b", color: "#818cf8" },
    matched:   { bg: "#1e1b4b", color: "#818cf8" },
    declined:  { bg: "#1c1917", color: "#94a3b8" },
  };
  const c = cfg[status] || cfg.matched;
  return { background: c.bg, color: c.color, padding: "2px 10px",
    borderRadius: 20, fontSize: 11, fontWeight: 700 };
}

const s = {
  page: { minHeight: "100vh", background: "#0f172a", padding: 20 },
  header: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 24 },
  headerTitle: { color: "#f1f5f9", fontSize: 20, fontWeight: 700, margin: 0 },
  badge: { background: "#6366f120", color: "#818cf8", padding: "3px 10px",
    borderRadius: 20, fontSize: 12, border: "1px solid #6366f140" },
  headerRight: { display: "flex", alignItems: "center", gap: 10 },
  homeBtn: { padding: "8px 16px", borderRadius: 8, border: "1px solid #6366f1",
    background: "#6366f120", color: "#818cf8", cursor: "pointer", fontWeight: 600 },
  logoutBtn: { padding: "8px 16px", borderRadius: 8, border: "1px solid #334155",
    background: "transparent", color: "#94a3b8", cursor: "pointer" },
  notifStack: { position: "fixed", top: 20, right: 20, zIndex: 100,
    display: "flex", flexDirection: "column", gap: 8 },
  notif: { padding: "12px 18px", borderRadius: 10, color: "#e2e8f0",
    fontSize: 14, maxWidth: 320, border: "1px solid #334155" },
  topGrid: { display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20 },
  card: { background: "#1e293b", borderRadius: 16, padding: 24 },
  cardTitle: { color: "#f1f5f9", fontSize: 18, fontWeight: 600, marginBottom: 20 },
  sectionHeading: { color: "#64748b", fontSize: 13, fontWeight: 600, marginBottom: 12,
    textTransform: "uppercase", letterSpacing: 1 },
  label: { color: "#94a3b8", fontSize: 13, display: "block", marginBottom: 8 },
  zoneGrid: { display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8, marginBottom: 16 },
  zoneBtn: { padding: "10px 8px", borderRadius: 8, border: "1px solid #334155",
    background: "transparent", color: "#94a3b8", cursor: "pointer", fontSize: 12 },
  zoneActive: { padding: "10px 8px", borderRadius: 8, border: "1px solid #6366f1",
    background: "#6366f120", color: "#818cf8", cursor: "pointer", fontSize: 12, fontWeight: 600 },
  slider: { width: "100%", marginBottom: 16 },
  checkRow: { display: "flex", alignItems: "center", gap: 8, marginBottom: 16 },
  checkLabel: { color: "#94a3b8", fontSize: 14 },
  bookBtn: { width: "100%", padding: 14, borderRadius: 10, border: "none",
    background: "#6366f1", color: "#fff", fontSize: 16, fontWeight: 700, cursor: "pointer" },
  forceCompleteBtn: { width: "100%", padding: 12, borderRadius: 10, border: "none",
    background: "#1d4ed8", color: "#fff", fontSize: 15, fontWeight: 700,
    cursor: "pointer", marginTop: 12, marginBottom: 8 },
  infoBlock: { marginBottom: 16 },
  infoRow: { display: "flex", justifyContent: "space-between",
    padding: "8px 0", borderBottom: "1px solid #334155" },
  infoLabel: { color: "#94a3b8", fontSize: 13 },
  infoVal: { color: "#e2e8f0", fontSize: 13 },
  waitText: { color: "#94a3b8", fontSize: 14, textAlign: "center", marginBottom: 8 },
  reasonBox: { background: "#0f172a", borderRadius: 8, padding: 12, marginTop: 8 },
  reasonSummary: { color: "#818cf8", cursor: "pointer", fontSize: 13 },
  reasonText: { color: "#94a3b8", fontSize: 13, marginTop: 8, lineHeight: 1.6 },
  priceDisplay: { display: "flex", alignItems: "center", gap: 12, marginBottom: 16 },
  bigPrice: { color: "#f1f5f9", fontSize: 36, fontWeight: 800 },
  surgeBadge: { background: "#7c2d12", color: "#fdba74", padding: "4px 10px",
    borderRadius: 20, fontSize: 12, fontWeight: 700 },
  surgeWarning: { background: "#431407", color: "#fed7aa", padding: "10px 14px",
    borderRadius: 8, fontSize: 13, marginBottom: 12 },
  competitorRow: { display: "flex", alignItems: "center", gap: 10, marginBottom: 16, flexWrap: "wrap" },
  crossedPrice: { color: "#f87171", textDecoration: "line-through", fontSize: 14 },
  saveBadge: { background: "#052e16", color: "#4ade80", padding: "3px 8px", borderRadius: 20, fontSize: 12 },
  breakdownSection: { borderTop: "1px solid #334155", paddingTop: 14 },
  breakdownTitle: { color: "#94a3b8", fontSize: 13, marginBottom: 8 },
  breakdownRow: { display: "flex", justifyContent: "space-between", marginBottom: 6, fontSize: 13 },
  emptyHint: { color: "#475569", fontSize: 14, textAlign: "center", padding: "20px 0" },
  historyGrid: { display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(220px, 1fr))", gap: 14 },
  historyCard: { background: "#0f172a", borderRadius: 12, padding: 16, border: "1px solid #334155" },
  historyTop: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 },
  historyDriver: { color: "#f1f5f9", fontWeight: 600, fontSize: 14 },
  historyRow: { display: "flex", justifyContent: "space-between", padding: "5px 0", borderBottom: "1px solid #1e293b" },
  historyLabel: { color: "#64748b", fontSize: 12 },
  historyVal: { color: "#cbd5e1", fontSize: 12, fontWeight: 500 },
};
