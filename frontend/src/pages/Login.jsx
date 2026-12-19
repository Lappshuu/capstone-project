import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../services/api";

const ACCOUNTS = {
  owner: {
    password: "123",
    role: "owner",
    name: "Owner Toko Arif",
    redirect: "/owner/dashboard",
  },
  kasir: {
    password: "123",
    role: "cashier",
    name: "Kasir Utama",
    redirect: "/cashier",
  },
  gudang: {
    password: "123",
    role: "warehouse",
    name: "Admin Gudang",
    redirect: "/products?role=warehouse",
  },
};

export default function Login({ onLoginSuccess }) {
  const navigate = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [errorMsg, setErrorMsg] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg("");

    const cleanUser = username.trim().toLowerCase();
    if (!cleanUser || !password) {
      setErrorMsg("Nama pengguna dan kata sandi wajib diisi.");
      return;
    }

    const matched = ACCOUNTS[cleanUser];
    if (!matched || matched.password !== password) {
      setErrorMsg("Nama pengguna atau kata sandi salah.");
      return;
    }

    setIsLoading(true);
    let token = null;

    try {
      // Backend Express meminta payload { role } untuk menerbitkan JWT token
      const res = await api.login({ role: matched.role });
      token =
        res.data?.token ||
        res.token ||
        res.data?.accessToken ||
        res.accessToken ||
        null;
    } catch (err) {
      console.warn("Login fallback tanpa token server:", err.message);
    } finally {
      setIsLoading(false);
    }

    const session = {
      username: cleanUser,
      role: matched.role,
      name: matched.name,
      token,
    };

    onLoginSuccess(session);
    navigate(matched.redirect);
  };

  return (
    <div className="login-page app-shell">
      <main className="login-wrapper">
        <div className="card login-card">
          <div className="login-header">
            <h1 style={{ color: "var(--autumn-espresso)", fontSize: "26px" }}>
              AutoCuan
            </h1>
          </div>

          {errorMsg && (
            <div
              style={{
                backgroundColor: "var(--autumn-flame-soft)",
                color: "var(--autumn-flame)",
                border: "1px solid var(--autumn-flame)",
                padding: "10px 14px",
                borderRadius: "12px",
                fontSize: "13px",
                fontWeight: 600,
                textAlign: "center",
              }}
            >
              {errorMsg}
            </div>
          )}

          <form
            onSubmit={handleSubmit}
            style={{ display: "flex", flexDirection: "column", gap: "14px" }}
          >
            <label
              style={{
                display: "flex",
                flexDirection: "column",
                gap: "6px",
                fontSize: "13.5px",
                fontWeight: 600,
              }}
            >
              Nama Pengguna
              <input
                type="text"
                className="search-pill full"
                placeholder="Masukkan username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                autoComplete="username"
                required
              />
            </label>

            <label
              style={{
                display: "flex",
                flexDirection: "column",
                gap: "6px",
                fontSize: "13.5px",
                fontWeight: 600,
              }}
            >
              Kata Sandi
              <input
                type="password"
                className="search-pill full"
                placeholder="Masukkan kata sandi"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="current-password"
                required
              />
            </label>

            <button
              type="submit"
              className="pill-btn primary-btn"
              style={{
                width: "100%",
                height: "44px",
                marginTop: "6px",
                fontSize: "14px",
              }}
              disabled={isLoading}
            >
              {isLoading ? "Memverifikasi..." : "Masuk"}
            </button>
          </form>
        </div>
      </main>
    </div>
  );
}
