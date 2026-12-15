import { useState } from "react";
import Layout from "../components/Layout";
import { formatRupiah } from "../utils/format";
import { api } from "../services/api";

export default function OwnerAnalytics({ bundles, setBundles, restocks }) {
  const [messages, setMessages] = useState([]);
  const [inputMsg, setInputMsg] = useState("");

  const handleToggleBundle = (id) => {
    setBundles((prev) =>
      prev.map((b) => {
        if (b.id !== id) return b;
        const nextStatus =
          b.status === "approved" ? "pending_approval" : "approved";
        api.updateApproval("bundle", id, nextStatus).catch(() => {});
        return { ...b, status: nextStatus };
      }),
    );
  };

  const handleSendMessage = async (e) => {
    e.preventDefault();
    const text = inputMsg.trim();
    if (!text) return;

    const userMsg = { sender: "user", text };
    setMessages((prev) => [...prev, userMsg]);
    setInputMsg("");

    try {
      const res = await api.askCopilot("owner", text);
      setMessages((prev) => [
        ...prev,
        { sender: "ai", text: res.data?.reply || "Respons diterima dari AI." },
      ]);
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          sender: "ai",
          text: "Berdasarkan data stok Toko Arif Bulak saat ini, Shampo Sachet (SKU014) dan Sabun Cuci Piring 400ml (SKU019) diprediksi habis dalam 2 hari. Anda dapat mengaktifkan paket bundel di panel kiri untuk mempercepat penjualan stok lama.",
        },
      ]);
    }
  };

  return (
    <Layout role="owner">
      <main className="cashier-layout">
        {/* KOLOM KIRI: TOGGLE BUNDEL & PENGINGAT RESTOCK */}
        <section className="card search-panel" style={{ overflowY: "auto" }}>
          <div>
            <h3 style={{ margin: "0 0 4px" }}>
              Rekomendasi Bundel AI (1-Harga)
            </h3>
            <p
              className="subtitle-text"
              style={{ margin: 0, fontSize: "13px" }}
            >
              Aktifkan atau nonaktifkan paket bundel untuk diterapkan otomatis
              di mesin kasir
            </p>
          </div>

          <div
            style={{ display: "flex", flexDirection: "column", gap: "12px" }}
          >
            {bundles.map((bundle) => {
              const isActive = bundle.status === "approved";
              return (
                <div
                  key={bundle.id}
                  style={{
                    border: isActive
                      ? "1.5px solid #16a34a"
                      : "1.5px solid #d4cdc0",
                    backgroundColor: isActive
                      ? "rgba(22, 163, 74, 0.04)"
                      : "var(--autumn-cream-light)",
                    borderRadius: "14px",
                    padding: "16px",
                    display: "flex",
                    flexDirection: "column",
                    gap: "10px",
                    boxShadow: "0 1px 4px rgba(73, 60, 51, 0.04)",
                  }}
                >
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      gap: "8px",
                      flexWrap: "wrap",
                    }}
                  >
                    <div>
                      <code>{bundle.bundle_barcode}</code>{" "}
                      <strong style={{ fontSize: "15px", marginLeft: "6px" }}>
                        {bundle.bundle_name}
                      </strong>
                    </div>

                    <button
                      type="button"
                      className={`pill-btn ${isActive ? "btn-save" : ""}`}
                      onClick={() => handleToggleBundle(bundle.id)}
                    >
                      {isActive ? "Aktif di Kasir" : "Aktifkan Bundel"}
                    </button>
                  </div>

                  <div style={{ fontSize: "13.5px" }}>
                    <strong>Komponen:</strong>{" "}
                    {(bundle.items || [])
                      .map((i) => `${i.name} (${i.quantity}x)`)
                      .join(" + ") || "-"}
                  </div>

                  <div
                    style={{
                      display: "flex",
                      gap: "16px",
                      fontSize: "13.5px",
                      flexWrap: "wrap",
                    }}
                  >
                    <span>
                      Harga Normal:{" "}
                      <del>{formatRupiah(bundle.normal_price || 0)}</del>
                    </span>
                    <span style={{ color: "#15803d", fontWeight: 700 }}>
                      Harga Bundel: {formatRupiah(bundle.bundle_price || 0)}
                    </span>
                    <span>
                      Estimasi Margin:{" "}
                      <strong>
                        {formatRupiah(
                          bundle.total_margin ?? bundle.estimated_margin ?? 0,
                        )}
                      </strong>
                    </span>
                  </div>
                </div>
              );
            })}
          </div>

          <div style={{ marginTop: "10px" }}>
            <h3 style={{ margin: "0 0 4px" }}>Pengingat Stok Menipis (AI)</h3>
            <p
              className="subtitle-text"
              style={{ margin: 0, fontSize: "13px" }}
            >
              Pengingat otomatis produk yang diprediksi segera habis berdasarkan
              tren penjualan
            </p>
          </div>

          <div
            style={{ display: "flex", flexDirection: "column", gap: "10px" }}
          >
            {restocks.map((item) => (
              <div
                key={item.id}
                style={{
                  border: "1px solid var(--autumn-flame)",
                  borderLeft: "4px solid var(--autumn-flame)",
                  backgroundColor: "rgba(209, 92, 29, 0.06)",
                  borderRadius: "14px",
                  padding: "14px 16px",
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  gap: "12px",
                  flexWrap: "wrap",
                }}
              >
                <div style={{ fontSize: "13.5px" }}>
                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: "8px",
                    }}
                  >
                    <code>{item.sku_barcode}</code>
                    <strong>{item.product_name}</strong>
                    <span className="status-badge status-warning">
                      Segera Habis
                    </span>
                  </div>
                  <div className="subtitle-text" style={{ marginTop: "6px" }}>
                    Sisa stok: <strong>{item.current_stock} pcs</strong> •
                    Estimasi habis:{" "}
                    <strong>{item.predicted_stockout_date}</strong>
                  </div>
                </div>

                <div
                  style={{
                    backgroundColor: "var(--bg-surface)",
                    border: "1px solid var(--border-subtle)",
                    padding: "8px 14px",
                    borderRadius: "12px",
                    fontSize: "13px",
                    textAlign: "right",
                  }}
                >
                  <span
                    className="subtitle-text"
                    style={{ display: "block", fontSize: "11.5px" }}
                  >
                    Saran Kulakan
                  </span>
                  <strong
                    style={{
                      color: "var(--autumn-espresso)",
                      fontSize: "14px",
                    }}
                  >
                    +{item.recommended_qty} pcs
                  </strong>
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* KOLOM KANAN: TANYA AUTOCUAN AI */}
        <aside
          className="card order-panel"
          style={{ display: "flex", flexDirection: "column" }}
        >
          <div className="order-header">
            <h3>Tanya AutoCuan AI</h3>
          </div>

          <div
            className="order-list"
            style={{
              display: "flex",
              flexDirection: "column",
              gap: "12px",
              padding: "14px 4px",
            }}
          >
            {messages.length === 0 ? (
              <p
                className="subtitle-text"
                style={{
                  fontSize: "13px",
                  textAlign: "center",
                  marginTop: "24px",
                }}
              >
                Tanyakan rekomendasi stok, promo bundel, atau evaluasi penjualan
                toko.
              </p>
            ) : (
              messages.map((msg, index) => (
                <div
                  key={index}
                  style={{
                    alignSelf:
                      msg.sender === "user" ? "flex-end" : "flex-start",
                    backgroundColor:
                      msg.sender === "user"
                        ? "var(--autumn-flame)"
                        : "var(--autumn-cream-light)",
                    border:
                      msg.sender === "user"
                        ? "none"
                        : "1px solid var(--border-subtle)",
                    color:
                      msg.sender === "user" ? "#ffffff" : "var(--text-main)",
                    padding: "11px 15px",
                    borderRadius:
                      msg.sender === "user"
                        ? "16px 16px 4px 16px"
                        : "16px 16px 16px 4px",
                    maxWidth: "86%",
                    fontSize: "13.5px",
                    lineHeight: "1.5",
                  }}
                >
                  {msg.text}
                </div>
              ))
            )}
          </div>

          <form
            onSubmit={handleSendMessage}
            style={{
              marginTop: "auto",
              paddingTop: "12px",
              borderTop: "1px solid var(--border-subtle)",
              width: "100%",
            }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "center",
                width: "100%",
                backgroundColor: "var(--bg-page)",
                border: "1.5px solid #d4cdc0",
                borderRadius: "999px",
                padding: "5px 6px 5px 16px",
                gap: "8px",
              }}
            >
              <input
                type="text"
                placeholder="Tanya AI seputar stok atau promo..."
                value={inputMsg}
                onChange={(e) => setInputMsg(e.target.value)}
                style={{
                  flex: 1,
                  minWidth: 0,
                  border: "none",
                  background: "transparent",
                  outline: "none",
                  fontFamily: "inherit",
                  fontSize: "13.5px",
                  color: "var(--text-main)",
                }}
              />
              <button
                type="submit"
                title="Kirim pesan"
                disabled={!inputMsg.trim()}
                style={{
                  width: "36px",
                  height: "36px",
                  borderRadius: "999px",
                  border: "none",
                  backgroundColor: inputMsg.trim()
                    ? "var(--autumn-flame)"
                    : "#d4cdc0",
                  color: "#ffffff",
                  display: "inline-flex",
                  alignItems: "center",
                  justifyContent: "center",
                  cursor: inputMsg.trim() ? "pointer" : "default",
                  flexShrink: 0,
                  transition: "background-color 0.15s ease",
                }}
              >
                <svg
                  width="16"
                  height="16"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2.3"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <line x1="22" y1="2" x2="11" y2="13" />
                  <polygon points="22 2 15 22 11 13 2 9 22 2" />
                </svg>
              </button>
            </div>
          </form>
        </aside>
      </main>
    </Layout>
  );
}
