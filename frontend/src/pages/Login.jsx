import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../services/api";

const LOCAL_ACCOUNTS = {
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

    const res = await api.login({ username: cleanUser, password });
    const userData = res.data?.user || res.data || {};
    const token = res.data?.token || res.token || userData.token || null;

    const mappedRole =
      userData.role === "kasir"
        ? "cashier"
        : userData.role === "gudang"
          ? "warehouse"
          : userData.role || "owner";

    const session = {
      username: cleanUser,
      role: mappedRole,
      name: userData.name || cleanUser,
      token,
    };
    onLoginSuccess(session);

    if (!cleanUser || !password) {
      setErrorMsg("Nama pengguna dan kata sandi wajib diisi.");
      return;
    }

    setIsLoading(true);
    try {
      const res = await api.login({ username: cleanUser, password });
      const userData = res.data || {};
      const mappedRole =
        userData.role === "kasir"
          ? "cashier"
          : userData.role === "gudang"
            ? "warehouse"
            : userData.role || "owner";

      const session = {
        username: cleanUser,
        role: mappedRole,
        name: userData.name || cleanUser,
      };
      onLoginSuccess(session);

      if (mappedRole === "cashier") navigate("/cashier");
      else if (mappedRole === "warehouse") navigate("/products?role=warehouse");
      else navigate("/owner/dashboard");
    } catch {
      const matched = LOCAL_ACCOUNTS[cleanUser];
      if (matched && matched.password === password) {
        const session = {
          username: cleanUser,
          role: matched.role,
          name: matched.name,
        };
        onLoginSuccess(session);
        navigate(matched.redirect);
      } else {
        setErrorMsg("Nama pengguna atau kata sandi salah.");
      }
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="login-page app-shell">
      <main className="login-wrapper">
        <div className="card login-card">
          <div className="login-header">
            <h1 style={{ color: "var(--autumn-espresso)", fontSize: "26px" }}>
              AutoCuan
            </h1>
            <p className="subtitle-text" style={{ fontSize: "13.5px" }}>
              Masuk ke sistem kasir & manajemen Toko Arif Bulak
            </p>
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
                placeholder="Masukkan username (owner / kasir / gudang)"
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

          <div
            style={{
              backgroundColor: "var(--bg-page)",
              border: "1px dashed var(--border-subtle)",
              borderRadius: "12px",
              padding: "10px 14px",
              fontSize: "12px",
              color: "var(--text-muted)",
              lineHeight: "1.6",
            }}
          >
            <strong>Akun Akses Cepat (Kata Sandi: 123):</strong>
            <div>
              • <code>owner</code> — Dashboard, Harga Produk, Transaksi &
              Analitik AI
            </div>
            <div>
              • <code>kasir</code> — Kasir POS & Cek Stok
            </div>
            <div>
              • <code>gudang</code> — Tambah & Restock Inventaris
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
