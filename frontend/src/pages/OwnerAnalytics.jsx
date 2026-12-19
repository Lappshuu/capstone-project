import { useState, useEffect } from "react";
import Layout from "../components/Layout";
import { formatRupiah } from "../utils/format";
import { api } from "../services/api";

function formatShortDate(dateStr) {
  if (!dateStr) return "-";
  const d = new Date(dateStr);
  if (Number.isNaN(d.getTime())) return dateStr;
  return d.toLocaleDateString("id-ID", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

function renderFormattedChat(text) {
  if (!text) return null;
  // Pisahkan baris jika ada pola " - **" yang nyambung dalam satu paragraf
  const normalized = String(text).replace(/\s+-\s+(?=\*\*)/g, "\n- ");
  const lines = normalized.split("\n");

  return lines.map((line, lineIdx) => {
    const parts = line.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
    return (
      <div
        key={lineIdx}
        style={{ marginBottom: lineIdx === lines.length - 1 ? 0 : "4px" }}
      >
        {parts.map((part, i) => {
          if (part.startsWith("**") && part.endsWith("**")) {
            return <strong key={i}>{part.slice(2, -2)}</strong>;
          }
          if (part.startsWith("`") && part.endsWith("`")) {
            return (
              <code
                key={i}
                style={{
                  backgroundColor: "rgba(73, 60, 51, 0.08)",
                  padding: "1px 5px",
                  borderRadius: "4px",
                  fontSize: "12.5px",
                }}
              >
                {part.slice(1, -1)}
              </code>
            );
          }
          return <span key={i}>{part}</span>;
        })}
      </div>
    );
  });
}

export default function OwnerAnalytics({
  bundles,
  setBundles,
  discounts,
  setDiscounts,
  restocks,
}) {
  const [minMarginPct, setMinMarginPct] = useState(10);
  const [isGeneratingBundle, setIsGeneratingBundle] = useState(false);
  const [bundleNotice, setBundleNotice] = useState("");

  const [messages, setMessages] = useState([]);
  const [inputMsg, setInputMsg] = useState("");
  const [isSendingChat, setIsSendingChat] = useState(false);

  // Ambil hasil generate bundel terakhir dari BE saat halaman dibuka / di-refresh
  useEffect(() => {
    if (typeof api.getLatestBundles !== "function") return;
    api
      .getLatestBundles()
      .then((res) => {
        const latest =
          res.data?.bundles || (Array.isArray(res.data) ? res.data : null);
        if (Array.isArray(latest) && latest.length > 0) {
          let activeKeys = [];
          try {
            activeKeys = JSON.parse(
              localStorage.getItem("autocuan_active_bundles") || "[]",
            );
          } catch {
            activeKeys = [];
          }

          const merged = latest.map((b, idx) => {
            const key = b.id ?? b.bundle_barcode ?? b.bundle_name ?? idx;
            return activeKeys.includes(key) ? { ...b, status: "approved" } : b;
          });
          setBundles(merged);
        }
      })
      .catch(() => {});
  }, [setBundles]);
  const handleGenerateBundles = async (e) => {
    e.preventDefault();
    const targetMargin = Math.max(1, Number(minMarginPct) || 10);
    setIsGeneratingBundle(true);
    setBundleNotice("");

    try {
      const res = await api.suggestBundles(targetMargin);
      const aiBundles =
        res.data?.bundles || (Array.isArray(res.data) ? res.data : null);

      if (Array.isArray(aiBundles) && aiBundles.length > 0) {
        setBundles(aiBundles);
        setBundleNotice(
          `Rekomendasi bundel diperbarui dengan target margin minimal ${targetMargin}%.`,
        );
      } else {
        setBundles((prev) =>
          prev.map((b) => {
            const normal = Number(
              b.normal_price ??
                b.original_price ??
                b.base_price ??
                b.total_normal_price ??
                0,
            );
            const adjustedPrice = Math.round(
              normal * (1 - Math.min(targetMargin, 40) / 200),
            );
            const estimatedMargin = Math.round(
              (adjustedPrice * targetMargin) / 100,
            );
            return {
              ...b,
              bundle_price: adjustedPrice > 0 ? adjustedPrice : b.bundle_price,
              total_margin:
                estimatedMargin > 0 ? estimatedMargin : b.total_margin,
            };
          }),
        );
        setBundleNotice(
          `Simulasi rekomendasi bundel disesuaikan untuk target margin minimal ${targetMargin}%.`,
        );
      }
    } catch (err) {
      const detail =
        err?.response?.data?.message ||
        err?.message ||
        "Layanan AI sedang tidak tersedia";
      setBundleNotice(
        `Gagal memproses rekomendasi bundel AI (${detail}). Menampilkan data simulasi sementara — silakan coba generate ulang beberapa saat lagi.`,
      );
      setBundles((prev) =>
        prev.map((b) => {
          const normal = Number(
            b.normal_price ??
              b.original_price ??
              b.base_price ??
              b.total_normal_price ??
              0,
          );
          const adjustedPrice = Math.round(
            normal * (1 - Math.min(targetMargin, 40) / 200),
          );
          const estimatedMargin = Math.round(
            (adjustedPrice * targetMargin) / 100,
          );
          return {
            ...b,
            bundle_price: adjustedPrice > 0 ? adjustedPrice : b.bundle_price,
            total_margin:
              estimatedMargin > 0 ? estimatedMargin : b.total_margin,
          };
        }),
      );
    } finally {
      setIsGeneratingBundle(false);
    }
  };

  // Aman dari spam 404 undefined & hanya toggle 1 kartu yang diklik
  const handleToggleBundle = (bundle, idx) => {
    const targetKey =
      bundle.id ?? bundle.bundle_barcode ?? bundle.bundle_name ?? idx;

    setBundles((prev) => {
      const updated = prev.map((b, i) => {
        const currentKey = b.id ?? b.bundle_barcode ?? b.bundle_name ?? i;
        if (currentKey !== targetKey) return b;

        const nextStatus =
          b.status === "approved" ? "pending_approval" : "approved";

        if (b.id) {
          api.updateApproval("bundle", b.id, nextStatus).catch(() => {});
        }
        return { ...b, status: nextStatus };
      });

      // Simpan daftar bundel yang aktif ke localStorage supaya awet saat F5
      try {
        const activeKeys = updated
          .filter((b) => b.status === "approved")
          .map((b, i) => b.id ?? b.bundle_barcode ?? b.bundle_name ?? i);
        localStorage.setItem(
          "autocuan_active_bundles",
          JSON.stringify(activeKeys),
        );
      } catch {
        // Abaikan jika storage penuh
      }

      return updated;
    });
  };

  const handleToggleDiscount = (id) => {
    setDiscounts((prev) =>
      prev.map((d) => {
        if (d.id !== id) return d;
        const nextStatus =
          d.status === "approved" ? "pending_approval" : "approved";
        if (d.id) {
          api.updateApproval("discount", id, nextStatus).catch(() => {});
        }
        return { ...d, status: nextStatus };
      }),
    );
  };

  const handleSendMessage = async (e) => {
    e.preventDefault();
    const text = inputMsg.trim();
    if (!text || isSendingChat) return;

    const userMsg = { sender: "user", text };
    setMessages((prev) => [...prev, userMsg]);
    setInputMsg("");
    setIsSendingChat(true);

    try {
      const res = await api.askCopilot("owner", text);
      setMessages((prev) => [
        ...prev,
        { sender: "ai", text: res.data?.reply || "Respons diterima dari AI." },
      ]);
    } catch (err) {
      const status = err?.response?.status;
      const reason =
        status === 503
          ? "Layanan AutoCuan AI sedang sibuk atau tidak tersedia (503)."
          : "Gagal terhubung ke layanan AutoCuan AI.";
      setMessages((prev) => [
        ...prev,
        {
          sender: "ai",
          isError: true,
          text: `Error! ${reason} Silakan coba kirim ulang pertanyaan beberapa saat lagi.`,
        },
      ]);
    } finally {
      setIsSendingChat(false);
    }
  };

  return (
    <Layout role="owner">
      <main className="cashier-layout">
        {/* KOLOM KIRI: BUNDEL (INPUT MARGIN), REKOMENDASI DISKON, & PENGINGAT RESTOCK */}
        <section className="card search-panel" style={{ overflowY: "auto" }}>
          {/* 1. REKOMENDASI BUNDEL AI DENGAN INPUT MARGIN */}
          <div>
            <h3 style={{ margin: "0 0 4px" }}>Rekomendasi Promo</h3>
            <p
              className="subtitle-text"
              style={{ margin: 0, fontSize: "13px" }}
            >
              Masukkan target margin (%) atau keuntungan minimal yang diinginkan
              untuk bundel agar AI menyesuaikan harga jual bundel
            </p>
          </div>

          <form
            onSubmit={handleGenerateBundles}
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              gap: "12px",
              flexWrap: "wrap",
              backgroundColor: "var(--autumn-cream-light)",
              border: "1px solid var(--border-subtle)",
              borderRadius: "14px",
              padding: "12px 16px",
            }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: "10px",
                flexWrap: "wrap",
              }}
            >
              <label
                htmlFor="bundle-margin-input"
                style={{ fontSize: "13.5px", fontWeight: 600 }}
              >
                Target Margin Bundel (%):
              </label>
              <div
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  backgroundColor: "var(--bg-surface)",
                  border: "1.5px solid #d4cdc0",
                  borderRadius: "10px",
                  padding: "4px 10px",
                  gap: "4px",
                }}
              >
                <input
                  id="bundle-margin-input"
                  type="number"
                  min="1"
                  max="100"
                  value={minMarginPct}
                  onChange={(e) => setMinMarginPct(e.target.value)}
                  style={{
                    width: "54px",
                    border: "none",
                    outline: "none",
                    background: "transparent",
                    fontFamily: "inherit",
                    fontSize: "14px",
                    fontWeight: 700,
                    color: "var(--text-main)",
                  }}
                />
                <span style={{ fontSize: "13.5px", fontWeight: 600 }}>%</span>
              </div>
            </div>

            <button
              type="submit"
              className="pill-btn btn-save"
              disabled={isGeneratingBundle}
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: "8px",
              }}
            >
              {isGeneratingBundle && <span className="ai-spinner" />}
              <span>
                {isGeneratingBundle ? "Memproses AI..." : "Generate Bundel AI"}
              </span>
            </button>
          </form>

          {bundleNotice && (
            <p
              style={{
                margin: "-4px 0 0",
                fontSize: "12.5px",
                color: bundleNotice.startsWith(" ! ") ? "#dc2626" : "#15803d",
                fontWeight: 600,
              }}
            >
              {bundleNotice}
            </p>
          )}

          <div
            style={{ display: "flex", flexDirection: "column", gap: "12px" }}
          >
            {(bundles || []).map((bundle, idx) => {
              const isActive = bundle.status === "approved";
              const normalPrice =
                bundle.normal_price ??
                bundle.original_price ??
                bundle.base_price ??
                bundle.total_normal_price ??
                0;
              const bundlePrice = bundle.bundle_price ?? bundle.price ?? 0;
              const estMargin =
                bundle.total_margin ??
                bundle.estimated_margin ??
                bundle.margin ??
                0;

              const componentsText =
                (bundle.items || [])
                  .map((i) => {
                    if (typeof i === "string") return `${i} (1x)`;
                    const label =
                      i?.name ||
                      i?.product_name ||
                      i?.item_name ||
                      i?.sku_name ||
                      i?.sku ||
                      "";
                    const qty = i?.quantity ?? i?.qty ?? 1;
                    return label ? `${label} (${qty}x)` : null;
                  })
                  .filter(Boolean)
                  .join(" + ") ||
                (bundle.bundle_name || "").split(":")[1]?.trim() ||
                "-";

              return (
                <div
                  key={bundle.id ?? bundle.bundle_barcode ?? idx}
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
                      {bundle.bundle_barcode && (
                        <code>{bundle.bundle_barcode}</code>
                      )}{" "}
                      <strong
                        style={{
                          fontSize: "15px",
                          marginLeft: bundle.bundle_barcode ? "6px" : 0,
                        }}
                      >
                        {bundle.bundle_name || bundle.name || "Paket Bundel"}
                      </strong>
                    </div>

                    <button
                      type="button"
                      className={`pill-btn ${isActive ? "btn-save" : ""}`}
                      onClick={() => handleToggleBundle(bundle, idx)}
                    >
                      {isActive ? "Aktif di Kasir" : "Aktifkan Bundel"}
                    </button>
                  </div>

                  <div style={{ fontSize: "13.5px" }}>
                    <strong>Komponen:</strong> {componentsText}
                  </div>

                  <div
                    style={{
                      display: "flex",
                      gap: "16px",
                      fontSize: "13.5px",
                      flexWrap: "wrap",
                    }}
                  >
                    <span style={{ color: "#15803d", fontWeight: 700 }}>
                      Harga Bundel: {formatRupiah(bundlePrice)}
                    </span>
                    <span>
                      Estimasi Margin:{" "}
                      <strong>{formatRupiah(estMargin)}</strong>
                    </span>
                  </div>
                </div>
              );
            })}
          </div>

          {/* 2. REKOMENDASI DISKON PRODUK (STOK MENENGAH / PERTENGAHAN) */}
          <div style={{ marginTop: "12px" }}>
            <h3 style={{ margin: "0 0 4px" }}>Rekomendasi Diskon Produk</h3>
          </div>

          <div
            style={{ display: "flex", flexDirection: "column", gap: "10px" }}
          >
            {(discounts || []).map((disc) => {
              const isDiscountActive = disc.status === "approved";
              return (
                <div
                  key={disc.id}
                  style={{
                    border: isDiscountActive
                      ? "1.5px solid #16a34a"
                      : "1.5px solid #d4cdc0",
                    backgroundColor: isDiscountActive
                      ? "rgba(22, 163, 74, 0.04)"
                      : "var(--autumn-cream-light)",
                    borderRadius: "14px",
                    padding: "14px 16px",
                    display: "flex",
                    flexDirection: "column",
                    gap: "8px",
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
                    <div
                      style={{
                        display: "flex",
                        alignItems: "center",
                        gap: "8px",
                        flexWrap: "wrap",
                      }}
                    >
                      <code>{disc.sku_barcode}</code>
                      <strong style={{ fontSize: "14.5px" }}>
                        {disc.product_name}
                      </strong>
                      <span
                        style={{
                          backgroundColor: "rgba(209, 92, 29, 0.12)",
                          color: "var(--autumn-flame)",
                          fontWeight: 700,
                          fontSize: "12px",
                          padding: "2px 9px",
                          borderRadius: "999px",
                        }}
                      >
                        Diskon {disc.discount_pct}%
                      </span>
                    </div>

                    <button
                      type="button"
                      className={`pill-btn ${isDiscountActive ? "btn-save" : ""}`}
                      onClick={() => handleToggleDiscount(disc.id)}
                    >
                      {isDiscountActive ? "Diskon Aktif" : "Terapkan Diskon"}
                    </button>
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
                      Sisa stok: <strong>{disc.current_stock} pcs</strong>
                    </span>
                    <span>
                      Harga Normal: <del>{formatRupiah(disc.normal_price)}</del>
                    </span>
                    <span style={{ color: "#15803d", fontWeight: 700 }}>
                      Harga Promo: {formatRupiah(disc.discounted_price)}
                    </span>
                  </div>

                  {disc.reason && (
                    <div
                      className="subtitle-text"
                      style={{ fontSize: "12.5px" }}
                    >
                      {disc.reason}
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          {/* 3. PENGINGAT STOK MENIPIS (AI) */}
          <div style={{ marginTop: "12px" }}>
            <h3 style={{ margin: "0 0 4px" }}>Pengingat Stok Menipis</h3>
          </div>

          <div
            style={{ display: "flex", flexDirection: "column", gap: "10px" }}
          >
            {(restocks || []).map((item) => (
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
                    <strong>
                      {formatShortDate(item.predicted_stockout_date)}
                    </strong>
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
            {messages.length === 0 && !isSendingChat ? (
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
              <>
                {messages.map((msg, index) => (
                  <div
                    key={index}
                    style={{
                      alignSelf:
                        msg.sender === "user" ? "flex-end" : "flex-start",
                      backgroundColor:
                        msg.sender === "user"
                          ? "var(--autumn-flame)"
                          : msg.isError
                            ? "#fef2f2"
                            : "var(--autumn-cream-light)",
                      border:
                        msg.sender === "user"
                          ? "none"
                          : msg.isError
                            ? "1px solid #fecaca"
                            : "1px solid var(--border-subtle)",
                      color:
                        msg.sender === "user"
                          ? "#ffffff"
                          : msg.isError
                            ? "#b91c1c"
                            : "var(--text-main)",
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
                    {msg.sender === "user"
                      ? msg.text
                      : renderFormattedChat(msg.text)}
                  </div>
                ))}

                {isSendingChat && (
                  <div
                    style={{
                      alignSelf: "flex-start",
                      backgroundColor: "var(--autumn-cream-light)",
                      border: "1px solid var(--border-subtle)",
                      color: "var(--text-muted)",
                      padding: "11px 15px",
                      borderRadius: "16px 16px 16px 4px",
                      fontSize: "13px",
                      display: "inline-flex",
                      alignItems: "center",
                      gap: "9px",
                    }}
                  >
                    <span className="ai-spinner dark" />
                    <span>AutoCuan AI sedang berpikir...</span>
                  </div>
                )}
              </>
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
                disabled={!inputMsg.trim() || isSendingChat}
                style={{
                  width: "36px",
                  height: "36px",
                  borderRadius: "999px",
                  border: "none",
                  backgroundColor:
                    inputMsg.trim() && !isSendingChat
                      ? "var(--autumn-flame)"
                      : "#d4cdc0",
                  color: "#ffffff",
                  display: "inline-flex",
                  alignItems: "center",
                  justifyContent: "center",
                  cursor:
                    inputMsg.trim() && !isSendingChat ? "pointer" : "default",
                  flexShrink: 0,
                  transition: "background-color 0.15s ease",
                }}
              >
                {isSendingChat ? (
                  <span className="ai-spinner" />
                ) : (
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
                )}
              </button>
            </div>
          </form>
        </aside>
      </main>
    </Layout>
  );
}
