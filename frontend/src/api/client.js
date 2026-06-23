// Central API client - all calls are relative so they work in both Docker and local dev
import axios from "axios";

const AUTH_URL      = process.env.REACT_APP_AUTH_URL      || "/api/auth";
const PRICING_URL   = process.env.REACT_APP_PRICING_URL   || "/api";
const MATCHING_URL  = process.env.REACT_APP_MATCHING_URL  || "/api/matching";
const ANALYTICS_URL = process.env.REACT_APP_ANALYTICS_URL || "/api/analytics";
const DEMAND_URL    = process.env.REACT_APP_DEMAND_URL    || "/api/demand";
const DRIVER_URL    = process.env.REACT_APP_DRIVER_URL    || "/api/drivers";
const AGENT_URL     = process.env.REACT_APP_AGENT_URL     || "/api/agent";
const COMPETITOR_URL= process.env.REACT_APP_COMPETITOR_URL|| "/api/compete";
const WS_BASE       = process.env.REACT_APP_NOTIFICATION_WS || "";

function getToken() {
  return localStorage.getItem("token");
}

function authHeaders() {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

function wsUrl(userId) {
  if (WS_BASE) return `${WS_BASE}/ws/${userId}`;
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}/ws/${userId}`;
}

// ---- Auth ----
export async function register(name, email, password, role, vehicleType, loyaltyTier) {
  const resp = await axios.post(`${AUTH_URL}/register`, { name, email, password, role, vehicleType, loyaltyTier });
  return resp.data;
}

export async function login(email, password) {
  const resp = await axios.post(`${AUTH_URL}/login`, { email, password });
  return resp.data;
}

// ---- Pricing ----
export async function fetchPrice(zone, hour, vehicleType, loyalty, rideDuration, numPastRides, avgRating, isWeekend, isRaining) {
  const resp = await axios.post(`${PRICING_URL}/price`, {
    zone, hour, vehicleType, loyalty, rideDuration,
    numPastRides, avgRating, isRaining: isRaining ? 1 : 0,
  });
  return resp.data;
}

// ---- Matching ----
export async function bookRide(riderId, riderName, zone, price, vehicleType, loyaltyTier, rideDuration) {
  const resp = await axios.post(`${MATCHING_URL}/book`,
    { riderId, riderName, zone, price, vehicleType, loyaltyTier, rideDuration },
    { headers: authHeaders() });
  return resp.data;
}

export async function getRideStatus(rideId) {
  const resp = await axios.get(`${MATCHING_URL}/ride/${rideId}`, { headers: authHeaders() });
  return resp.data;
}

export async function getRiderRideHistory(riderId) {
  // Returns all rides for a rider (active + past) with driver names resolved
  const resp = await axios.get(`${MATCHING_URL}/rider/${riderId}/rides`, { headers: authHeaders() });
  return resp.data;
}

export async function driverGoOnline(driverId, driverName, zone, vehicleType, avgRating) {
  const resp = await axios.post(`${MATCHING_URL}/driver/online`,
    { driverId, driverName, zone, vehicleType, avgRating },
    { headers: authHeaders() });
  return resp.data;
}

export async function driverGoOffline(driverId) {
  const resp = await axios.post(`${MATCHING_URL}/driver/offline`,
    { driverId }, { headers: authHeaders() });
  return resp.data;
}

export async function getDriverStatus(driverId) {
  // Returns current isOnline status and active ride from DB - used on page mount
  const resp = await axios.get(`${MATCHING_URL}/driver/${driverId}/status`,
    { headers: authHeaders() });
  return resp.data;
}

export async function getDriverRides(driverId) {
  const resp = await axios.get(`${MATCHING_URL}/driver/${driverId}/rides`,
    { headers: authHeaders() });
  return resp.data;
}

export async function respondToRide(rideId, driverId, action) {
  const resp = await axios.post(`${MATCHING_URL}/ride/${rideId}/respond`,
    { driverId, action }, { headers: authHeaders() });
  return resp.data;
}

export async function completeRide(rideId, driverId) {
  // Force-completes a ride immediately (demo shortcut triggered by rider)
  const resp = await axios.post(`${MATCHING_URL}/ride/${rideId}/complete`,
    { driverId }, { headers: authHeaders() });
  return resp.data;
}

// ---- Analytics ----
export async function fetchInsights() {
  const resp = await axios.get(`${ANALYTICS_URL}/insights`);
  return resp.data;
}

// ---- Demand + Driver ----
export async function fetchDemandScore(zone) {
  const resp = await axios.get(`${DEMAND_URL}/${zone}`);
  return resp.data;
}

export async function fetchDriverCount(zone) {
  const resp = await axios.get(`${DRIVER_URL}/${zone}`);
  return resp.data;
}

export async function fetchCompetitorPrice(zone) {
  const resp = await axios.get(`${COMPETITOR_URL}/${zone}`);
  return resp.data;
}

// ---- Agent ----
export async function fetchAgentLogs() {
  const resp = await axios.get(`${AGENT_URL}/dispatch/logs`);
  return resp.data;
}

export async function fetchAllRidesAdmin() {
  const resp = await axios.get(`${MATCHING_URL}/admin/rides`);
  return resp.data;
}

// ---- WebSocket ----
export function createNotificationSocket(userId) {
  return new WebSocket(wsUrl(userId));
}
