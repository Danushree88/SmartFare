// Admin page - shows analytics, live ride feed, and agent dispatch audit trail
import React, { useState, useEffect } from "react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer,
         LineChart, Line, CartesianGrid, Legend } from "recharts";
import { fetchInsights, fetchAgentLogs, fetchAllRidesAdmin } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function AdminPage() {
  const { logout } = useAuth();
  const [insights, setInsights] = useState(null);
  const [agentLogs, setAgentLogs] = useState([]);
  const [rides, setRides] = useState([]);
  const [activeTab, setActiveTab] = useState("overview");

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 10000);
    return () => clearInterval(interval);
  }, []);

  async function loadData() {
    // Loads all admin data in parallel
    try {
      const [ins, logs, rideData] = await Promise.all([
        fetchInsights(),
        fetchAgentLogs(),
        fetchAllRidesAdmin(),
      ]);
      setInsights(ins);
      setAgentLogs(logs);
      setRides(rideData);
    } catch (err) { /* services may not all be up */ }
  }

  const priceChartData = insights?.avgPriceByZone
    ? Object.entries(insights.avgPriceByZone).map(([zone, price]) => ({ zone, price }))
    : [];

  const surgeCount = rides.filter(r => r.status === "accepted").length;
  const totalRides = rides.length;

  return (
    <div style={styles.page}>
      <header style={styles.header}>
        <div>
          <h1 style={styles.title}>Admin Dashboard</h1>
          <p style={styles.subtitle}>Live pricing intelligence</p>
        </div>
        <button onClick={logout} style={styles.logoutBtn}>Sign Out</button>
      </header>

      {/* Summary cards */}
      <div style={styles.summaryGrid}>
        {[
          { label: "Total Rides", value: totalRides },
          { label: "Active Rides", value: surgeCount },
          { label: "Pricing Logs", value: insights?.totalLogs || 0 },
          { label: "Agent Dispatches", value: agentLogs.length },
        ].map(item => (
          <div key={item.label} style={styles.summaryCard}>
            <span style={styles.summaryNum}>{item.value}</span>
            <span style={styles.summaryLabel}>{item.label}</span>
          </div>
        ))}
      </div>

      {/* Tabs */}
      <div style={styles.tabs}>
        {["overview", "rides", "agent"].map(tab => (
          <button key={tab} style={activeTab === tab ? styles.tabActive : styles.tabInactive}
            onClick={() => setActiveTab(tab)}>
            {tab === "overview" ? "Price Overview" : tab === "rides" ? "Live Rides" : "Agent Audit Trail"}
          </button>
        ))}
      </div>

      {activeTab === "overview" && (
        <div style={styles.chartsGrid}>
          <div style={styles.card}>
            <h3 style={styles.cardTitle}>Average price by zone</h3>
            <ResponsiveContainer width="100%" height={220}>
              <BarChart data={priceChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
                <XAxis dataKey="zone" stroke="#94a3b8" />
                <YAxis stroke="#94a3b8" />
                <Tooltip contentStyle={{ background: "#1e293b", border: "none" }}
                  labelStyle={{ color: "#f1f5f9" }} />
                <Bar dataKey="price" fill="#6366f1" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div style={styles.card}>
            <h3 style={styles.cardTitle}>Peak hours</h3>
            {insights?.peakHours?.length > 0 ? (
              <div style={styles.peakList}>
                {insights.peakHours.map((h, i) => (
                  <div key={h} style={styles.peakRow}>
                    <span style={styles.peakRank}>#{i + 1}</span>
                    <span style={styles.peakHour}>{h}:00</span>
                    <span style={styles.peakLabel}>
                      {h >= 6 && h <= 11 ? "Morning" : h >= 12 && h <= 16 ? "Afternoon" : h >= 17 && h <= 21 ? "Evening" : "Night"}
                    </span>
                  </div>
                ))}
              </div>
            ) : (
              <p style={styles.emptyText}>No data yet</p>
            )}
          </div>
        </div>
      )}

      {activeTab === "rides" && (
        <div style={styles.card}>
          <h3 style={styles.cardTitle}>All rides ({rides.length})</h3>
          {rides.length === 0 ? (
            <p style={styles.emptyText}>No rides yet</p>
          ) : (
            <div style={styles.tableWrap}>
              <table style={styles.table}>
                <thead>
                  <tr>
                    {["Ride ID", "Rider", "Driver", "Zone", "Price", "Status", "Time"].map(h => (
                      <th key={h} style={styles.th}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {rides.map(r => (
                    <tr key={r.rideId}>
                      <td style={styles.td}>{r.rideId?.slice(0, 8)}...</td>
                      <td style={styles.td}>{r.riderName}</td>
                      <td style={styles.td}>{r.driverId?.slice(0, 8) || "—"}</td>
                      <td style={styles.td}>{r.zone}</td>
                      <td style={{ ...styles.td, color: "#818cf8", fontWeight: 600 }}>
                        Rs {Number(r.price).toFixed(0)}
                      </td>
                      <td style={styles.td}>
                        <span style={styles.statusChip(r.status)}>{r.status}</span>
                      </td>
                      <td style={styles.td}>
                        {new Date(r.createdAt).toLocaleTimeString()}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {activeTab === "agent" && (
        <div style={styles.card}>
          <h3 style={styles.cardTitle}>Agent dispatch audit trail</h3>
          <p style={styles.hintText}>
            Every dispatch shows which tools the agent called and why it chose a specific driver.
            This is the agent's reasoning — not pre-programmed rules.
          </p>
          {agentLogs.length === 0 ? (
            <p style={styles.emptyText}>No agent dispatches yet. Book a ride to see the agent reason.</p>
          ) : (
            agentLogs.map(log => (
              <div key={log.rideId} style={styles.logCard}>
                <div style={styles.logHeader}>
                  <span style={styles.logRideId}>Ride: {log.rideId?.slice(0, 12)}...</span>
                  <span style={styles.logDriver}>
                    Chose: {log.chosenDriverId === "none" ? "No driver found" : log.chosenDriverId?.slice(0, 8)}
                  </span>
                  <span style={styles.logTime}>{new Date(log.createdAt).toLocaleTimeString()}</span>
                </div>
                <div style={styles.toolTags}>
                  {(log.toolCallsMade || []).map((t, i) => (
                    <span key={i} style={styles.toolTag}>{t.tool}</span>
                  ))}
                </div>
                <details>
                  <summary style={styles.reasoningSummary}>Full reasoning</summary>
                  <p style={styles.reasoningText}>{log.reasoning}</p>
                </details>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}

const styles = {
  page: { minHeight: "100vh", background: "#0f172a", padding: 20 },
  header: { display: "flex", justifyContent: "space-between",
    alignItems: "flex-start", marginBottom: 24 },
  title: { color: "#f1f5f9", fontSize: 24, fontWeight: 700, margin: 0 },
  subtitle: { color: "#64748b", fontSize: 14, marginTop: 4 },
  logoutBtn: { padding: "8px 16px", borderRadius: 8, border: "1px solid #334155",
    background: "transparent", color: "#94a3b8", cursor: "pointer" },
  summaryGrid: { display: "grid", gridTemplateColumns: "repeat(4, 1fr)",
    gap: 16, marginBottom: 24 },
  summaryCard: { background: "#1e293b", borderRadius: 12, padding: 20,
    display: "flex", flexDirection: "column", gap: 6 },
  summaryNum: { color: "#f1f5f9", fontSize: 32, fontWeight: 800 },
  summaryLabel: { color: "#64748b", fontSize: 13 },
  tabs: { display: "flex", gap: 8, marginBottom: 20 },
  tabActive: { padding: "10px 20px", borderRadius: 8, border: "none",
    background: "#6366f1", color: "#fff", cursor: "pointer", fontWeight: 600 },
  tabInactive: { padding: "10px 20px", borderRadius: 8,
    border: "1px solid #334155", background: "transparent",
    color: "#94a3b8", cursor: "pointer" },
  chartsGrid: { display: "grid", gridTemplateColumns: "2fr 1fr", gap: 20 },
  card: { background: "#1e293b", borderRadius: 16, padding: 24, marginBottom: 20 },
  cardTitle: { color: "#f1f5f9", fontSize: 16, fontWeight: 600, marginBottom: 16 },
  peakList: { display: "flex", flexDirection: "column", gap: 12 },
  peakRow: { display: "flex", alignItems: "center", gap: 12 },
  peakRank: { color: "#818cf8", fontWeight: 700, fontSize: 16, width: 28 },
  peakHour: { color: "#f1f5f9", fontWeight: 700, fontSize: 18 },
  peakLabel: { color: "#64748b", fontSize: 13 },
  emptyText: { color: "#475569", fontSize: 14, textAlign: "center", padding: "30px 0" },
  tableWrap: { overflowX: "auto" },
  table: { width: "100%", borderCollapse: "collapse" },
  th: { color: "#64748b", fontSize: 12, fontWeight: 600, padding: "8px 12px",
    textAlign: "left", borderBottom: "1px solid #334155" },
  td: { color: "#e2e8f0", fontSize: 13, padding: "10px 12px",
    borderBottom: "1px solid #1e293b" },
  statusChip: (s) => ({
    padding: "3px 8px", borderRadius: 20, fontSize: 11, fontWeight: 700,
    background: s === "accepted" ? "#052e16" : s === "matched" ? "#1e1b4b" : "#1c1917",
    color: s === "accepted" ? "#4ade80" : s === "matched" ? "#818cf8" : "#94a3b8",
  }),
  hintText: { color: "#64748b", fontSize: 13, marginBottom: 20, lineHeight: 1.6 },
  logCard: { background: "#0f172a", borderRadius: 12, padding: 16,
    marginBottom: 14, border: "1px solid #334155" },
  logHeader: { display: "flex", gap: 16, alignItems: "center",
    marginBottom: 10, flexWrap: "wrap" },
  logRideId: { color: "#94a3b8", fontSize: 12, fontFamily: "monospace" },
  logDriver: { color: "#818cf8", fontWeight: 600, fontSize: 13 },
  logTime: { color: "#475569", fontSize: 12, marginLeft: "auto" },
  toolTags: { display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 10 },
  toolTag: { background: "#1e293b", color: "#93c5fd", padding: "3px 8px",
    borderRadius: 6, fontSize: 11, border: "1px solid #1e40af40" },
  reasoningSummary: { color: "#818cf8", cursor: "pointer", fontSize: 13 },
  reasoningText: { color: "#94a3b8", fontSize: 13, marginTop: 8,
    lineHeight: 1.7, whiteSpace: "pre-wrap" },
};
