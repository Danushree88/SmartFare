// Login and register page - shared entry point for riders and drivers
import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { login, register } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function LoginPage() {
  const { saveUser } = useAuth();
  const navigate = useNavigate();
  const [isRegister, setIsRegister] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [form, setForm] = useState({
    name: "", email: "", password: "",
    role: "rider", vehicleType: "Economy", loyaltyTier: "Regular",
  });

  function handleChange(e) {
    setForm({ ...form, [e.target.name]: e.target.value });
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      let userData;
      if (isRegister) {
        userData = await register(form.name, form.email, form.password,
          form.role, form.vehicleType, form.loyaltyTier);
      } else {
        userData = await login(form.email, form.password);
      }
      saveUser(userData);
      navigate(userData.role === "driver" ? "/driver" : "/rider");
    } catch (err) {
      setError(err.response?.data?.detail || "Something went wrong");
    }
    setLoading(false);
  }

  return (
    <div style={styles.page}>
      <div style={styles.card}>
        <h1 style={styles.title}>Dynamic Pricing System</h1>
        <p style={styles.subtitle}>Intelligent ride pricing powered by ML</p>
        <div style={styles.tabs}>
          <button style={isRegister ? styles.tabInactive : styles.tabActive} onClick={() => setIsRegister(false)}>
            Sign In
          </button>
          <button style={isRegister ? styles.tabActive : styles.tabInactive} onClick={() => setIsRegister(true)}>
            Register
          </button>
        </div>
        <form onSubmit={handleSubmit} style={styles.form}>
          {isRegister && (
            <input name="name" placeholder="Full name" value={form.name}
              onChange={handleChange} style={styles.input} required />
          )}
          <input name="email" type="email" placeholder="Email" value={form.email}
            onChange={handleChange} style={styles.input} required />
          <input name="password" type="password" placeholder="Password" value={form.password}
            onChange={handleChange} style={styles.input} required />
          {isRegister && (
            <>
              <label style={styles.label}>I am a:</label>
              <div style={styles.roleRow}>
                {["rider", "driver"].map(r => (
                  <button key={r} type="button"
                    style={form.role === r ? styles.roleActive : styles.roleBtn}
                    onClick={() => setForm({ ...form, role: r })}>
                    {r === "rider" ? "Rider" : "Driver"}
                  </button>
                ))}
              </div>
              {form.role === "driver" && (
                <>
                  <label style={styles.label}>Vehicle type:</label>
                  <select name="vehicleType" value={form.vehicleType}
                    onChange={handleChange} style={styles.input}>
                    <option>Economy</option>
                    <option>Premium</option>
                  </select>
                </>
              )}
              {form.role === "rider" && (
                <>
                  <label style={styles.label}>Loyalty tier:</label>
                  <select name="loyaltyTier" value={form.loyaltyTier}
                    onChange={handleChange} style={styles.input}>
                    <option>Regular</option>
                    <option>Silver</option>
                    <option>Gold</option>
                  </select>
                </>
              )}
            </>
          )}
          {error && <p style={styles.error}>{error}</p>}
          <button type="submit" style={styles.submitBtn} disabled={loading}>
            {loading ? "Loading..." : (isRegister ? "Create Account" : "Sign In")}
          </button>
        </form>
      </div>
    </div>
  );
}

const styles = {
  page: { minHeight: "100vh", background: "#0f172a", display: "flex",
    alignItems: "center", justifyContent: "center", padding: 20 },
  card: { background: "#1e293b", borderRadius: 16, padding: 40,
    width: "100%", maxWidth: 420, boxShadow: "0 25px 50px rgba(0,0,0,0.5)" },
  title: { color: "#f1f5f9", fontSize: 24, fontWeight: 700,
    textAlign: "center", margin: "0 0 8px" },
  subtitle: { color: "#94a3b8", fontSize: 14, textAlign: "center", marginBottom: 28 },
  tabs: { display: "flex", marginBottom: 24, borderRadius: 8,
    overflow: "hidden", border: "1px solid #334155" },
  tabActive: { flex: 1, padding: "10px 0", background: "#6366f1",
    color: "#fff", border: "none", cursor: "pointer", fontWeight: 600 },
  tabInactive: { flex: 1, padding: "10px 0", background: "transparent",
    color: "#94a3b8", border: "none", cursor: "pointer" },
  form: { display: "flex", flexDirection: "column", gap: 12 },
  label: { color: "#94a3b8", fontSize: 13 },
  input: { padding: "12px 14px", borderRadius: 8, border: "1px solid #334155",
    background: "#0f172a", color: "#f1f5f9", fontSize: 14, outline: "none" },
  roleRow: { display: "flex", gap: 10 },
  roleBtn: { flex: 1, padding: "10px 0", borderRadius: 8,
    border: "1px solid #334155", background: "transparent",
    color: "#94a3b8", cursor: "pointer" },
  roleActive: { flex: 1, padding: "10px 0", borderRadius: 8,
    border: "1px solid #6366f1", background: "#6366f120",
    color: "#818cf8", cursor: "pointer", fontWeight: 600 },
  submitBtn: { padding: "14px 0", borderRadius: 8, border: "none",
    background: "#6366f1", color: "#fff", fontSize: 16,
    fontWeight: 600, cursor: "pointer", marginTop: 8 },
  error: { color: "#f87171", fontSize: 13, margin: 0 },
};
