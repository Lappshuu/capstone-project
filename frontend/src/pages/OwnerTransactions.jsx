import { useState } from "react";
import Layout from "../components/Layout";
import { formatRupiah } from "../utils/format";

function formatTxDate(dateStr) {
  if (!dateStr) return "-";
  const d = new Date(dateStr);
  if (Number.isNaN(d.getTime())) return dateStr;
  return d.toLocaleString("id-ID", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function getNormalizedItems(trx) {
  if (Array.isArray(trx.items) && trx.items.length > 0) {
    return trx.items.map((item, idx) => ({
      id: item.id || idx,
      name: item.name || item.product_name || item.bundle_name || "Item",
      qty: Number(item.qty ?? item.quantity ?? 1),
      subtotal: Number(item.subtotal ?? 0),
    }));
  }
  if (trx.items_summary) {
    return trx.items_summary.split(",").map((part, idx) => ({
      id: idx,
      name: part.trim(),
      qty: null,
      subtotal: null,
    }));
  }
  return [];
}

export default function OwnerTransactions({ transactions }) {
  const [searchQuery, setSearchQuery] = useState("");
  const [periodFilter, setPeriodFilter] = useState("all");
  const [selectedReceipt, setSelectedReceipt] = useState(null);

  const filteredTransactions = (transactions || []).filter((trx) => {
    const items = getNormalizedItems(trx);
    const itemsText = items
      .map((i) => i.name)
      .join(" ")
      .toLowerCase();
    const q = searchQuery.toLowerCase();

    const matchesSearch =
      (trx.invoice_number || "").toLowerCase().includes(q) ||
      itemsText.includes(q);

    if (!matchesSearch) return false;
    if (periodFilter === "all") return true;

    const txDate = new Date(trx.created_at);
    if (Number.isNaN(txDate.getTime())) return true;
    const now = new Date();

    if (periodFilter === "today") {
      return txDate.toDateString() === now.toDateString();
    }
    if (periodFilter === "7days") {
      const sevenDaysAgo = new Date();
      sevenDaysAgo.setDate(now.getDate() - 7);
      return txDate >= sevenDaysAgo;
    }
    return true;
  });

  const totalRevenue = filteredTransactions.reduce(
    (sum, trx) => sum + Number(trx.total_amount || 0),
    0,
  );

  const selectedItems = selectedReceipt
    ? getNormalizedItems(selectedReceipt)
    : [];
  const selectedItemsSubtotal = selectedItems.reduce(
    (sum, i) => sum + (i.subtotal || 0),
    0,
  );
  const selectedFinalTotal = Number(selectedReceipt?.total_amount || 0);
  const selectedDiscount =
    selectedItemsSubtotal > selectedFinalTotal
      ? selectedItemsSubtotal - selectedFinalTotal
      : 0;

  return (
    <Layout role="owner">
      <main
        className="card"
        style={{
          display: "flex",
          flexDirection: "column",
          gap: "16px",
          height: "calc(100vh - 108px)",
          width: "100%",
          overflow: "hidden",
        }}
      >
        {/* BAR FILTER & RINGKASAN TOTAL */}
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            gap: "12px",
            flexWrap: "wrap",
          }}
        >
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: "10px",
              flex: 1,
              minWidth: "260px",
            }}
          >
            <input
              type="text"
              className="search-pill"
              style={{ flex: 1, maxWidth: "360px" }}
              placeholder="Cari no. invoice atau nama barang..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />

            <select
              className="search-pill"
              value={periodFilter}
              onChange={(e) => setPeriodFilter(e.target.value)}
              style={{ cursor: "pointer" }}
            >
              <option value="all">Semua Periode</option>
              <option value="today">Hari Ini</option>
              <option value="7days">7 Hari Terakhir</option>
            </select>
          </div>

          <div
            style={{
              backgroundColor: "var(--autumn-cream-light)",
              border: "1px solid var(--border-subtle)",
              padding: "8px 16px",
              borderRadius: "999px",
              fontSize: "13.5px",
            }}
          >
            Total ({filteredTransactions.length} transaksi):{" "}
            <strong style={{ color: "var(--autumn-espresso)" }}>
              {formatRupiah(totalRevenue)}
            </strong>
          </div>
        </div>

        {/* TABEL RIWAYAT TRANSAKSI (FULL WIDTH, PROPORSIONAL & 1 BARIS RAPI) */}
        <div style={{ overflowY: "auto", flex: 1 }}>
          <table
            style={{
              width: "100%",
              tableLayout: "fixed",
              borderCollapse: "collapse",
              fontSize: "13.5px",
            }}
          >
            <thead>
              <tr
                style={{
                  backgroundColor: "var(--autumn-cream-light)",
                  textAlign: "left",
                  borderBottom: "1px solid var(--border-subtle)",
                }}
              >
                <th style={{ padding: "12px 14px", width: "20%" }}>
                  No. Invoice
                </th>
                <th style={{ padding: "12px 14px", width: "18%" }}>
                  Waktu Transaksi
                </th>
                <th style={{ padding: "12px 14px", width: "48%" }}>
                  Detail Barang
                </th>
                <th
                  style={{
                    padding: "12px 14px",
                    width: "14%",
                    textAlign: "right",
                  }}
                >
                  Total
                </th>
              </tr>
            </thead>
            <tbody>
              {filteredTransactions.length === 0 ? (
                <tr>
                  <td
                    colSpan={4}
                    className="subtitle-text"
                    style={{ padding: "24px", textAlign: "center" }}
                  >
                    Belum ada data transaksi yang sesuai.
                  </td>
                </tr>
              ) : (
                filteredTransactions.map((trx) => {
                  const items = getNormalizedItems(trx);
                  const previewItems = items.slice(0, 2);
                  const hasMore = items.length > 2;

                  const summaryLabel =
                    previewItems.length > 0
                      ? previewItems
                          .map((i) =>
                            i.qty ? `${i.name} (${i.qty}x)` : i.name,
                          )
                          .join(", ")
                      : "-";

                  return (
                    <tr
                      key={trx.id || trx.invoice_number}
                      onClick={() => setSelectedReceipt(trx)}
                      title="Klik untuk melihat detail struk"
                      style={{
                        borderBottom: "1px solid var(--border-subtle)",
                        cursor: "pointer",
                        transition: "background-color 0.15s ease",
                      }}
                      onMouseEnter={(e) =>
                        (e.currentTarget.style.backgroundColor =
                          "rgba(209, 92, 29, 0.04)")
                      }
                      onMouseLeave={(e) =>
                        (e.currentTarget.style.backgroundColor = "transparent")
                      }
                    >
                      <td
                        style={{
                          padding: "12px 14px",
                          fontWeight: 600,
                          whiteSpace: "nowrap",
                        }}
                      >
                        <span
                          style={{
                            color: "var(--autumn-flame)",
                            textDecoration: "underline",
                            textUnderlineOffset: "3px",
                          }}
                        >
                          {trx.invoice_number}
                        </span>
                      </td>

                      <td
                        className="subtitle-text"
                        style={{
                          padding: "12px 14px",
                          whiteSpace: "nowrap",
                        }}
                      >
                        {formatTxDate(trx.created_at)}
                      </td>

                      <td style={{ padding: "12px 14px" }}>
                        <div
                          style={{
                            display: "flex",
                            alignItems: "center",
                            gap: "8px",
                            width: "100%",
                          }}
                        >
                          <span
                            style={{
                              overflow: "hidden",
                              textOverflow: "ellipsis",
                              whiteSpace: "nowrap",
                              minWidth: 0,
                            }}
                          >
                            {summaryLabel}
                          </span>
                          {items.length > 0 && (
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                setSelectedReceipt(trx);
                              }}
                              title={
                                hasMore
                                  ? `Lihat semua (${items.length} item)`
                                  : "Lihat struk transaksi"
                              }
                              style={{
                                display: "inline-flex",
                                alignItems: "center",
                                justifyContent: "center",
                                padding: "2px 8px",
                                borderRadius: "999px",
                                border: "1px solid #d4cdc0",
                                backgroundColor: "var(--autumn-cream-light)",
                                color: "var(--text-main)",
                                fontSize: "12px",
                                fontWeight: 700,
                                letterSpacing: "1px",
                                cursor: "pointer",
                                lineHeight: 1.2,
                                flexShrink: 0,
                              }}
                            >
                              •••
                            </button>
                          )}
                        </div>
                      </td>

                      <td
                        style={{
                          padding: "12px 14px",
                          textAlign: "right",
                          fontWeight: 700,
                          whiteSpace: "nowrap",
                        }}
                      >
                        {formatRupiah(trx.total_amount)}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </main>

      {/* POP-UP MODAL STRUK TRANSAKSI */}
      {selectedReceipt && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            backgroundColor: "rgba(53, 43, 36, 0.5)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            zIndex: 1000,
            padding: "16px",
          }}
          onClick={() => setSelectedReceipt(null)}
        >
          <div
            className="card"
            style={{
              width: "100%",
              maxWidth: "400px",
              padding: "24px",
              display: "flex",
              flexDirection: "column",
              gap: "14px",
              maxHeight: "90vh",
              overflowY: "auto",
            }}
            onClick={(e) => e.stopPropagation()}
          >
            {/* Header Struk */}
            <div style={{ textAlign: "center" }}>
              <strong style={{ fontSize: "17px", display: "block" }}>
                Toko Arif Bulak
              </strong>
              <span className="subtitle-text" style={{ fontSize: "12.5px" }}>
                Struk Transaksi Penjualan • AutoCuan POS
              </span>
            </div>

            <div
              style={{
                borderTop: "1.5px dashed #d4cdc0",
                borderBottom: "1.5px dashed #d4cdc0",
                padding: "10px 0",
                display: "flex",
                flexDirection: "column",
                gap: "4px",
                fontSize: "12.5px",
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <span className="subtitle-text">No. Invoice</span>
                <strong>{selectedReceipt.invoice_number}</strong>
              </div>
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <span className="subtitle-text">Waktu</span>
                <span>{formatTxDate(selectedReceipt.created_at)}</span>
              </div>
            </div>

            {/* Daftar Item Belanja */}
            <div
              style={{
                display: "flex",
                flexDirection: "column",
                gap: "8px",
                fontSize: "13.5px",
              }}
            >
              {selectedItems.length === 0 ? (
                <p
                  className="subtitle-text"
                  style={{ textAlign: "center", margin: "8px 0" }}
                >
                  Rincian item tidak tersedia.
                </p>
              ) : (
                selectedItems.map((item) => (
                  <div
                    key={item.id}
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "flex-start",
                      gap: "10px",
                    }}
                  >
                    <div>
                      <strong style={{ display: "block" }}>{item.name}</strong>
                      {item.qty && (
                        <span
                          className="subtitle-text"
                          style={{ fontSize: "12px" }}
                        >
                          {item.qty} pcs
                        </span>
                      )}
                    </div>
                    {item.subtotal !== null && (
                      <span style={{ fontWeight: 600 }}>
                        {formatRupiah(item.subtotal)}
                      </span>
                    )}
                  </div>
                ))
              )}
            </div>

            {/* Ringkasan Pembayaran ala Order Summary */}
            <div
              style={{
                backgroundColor: "var(--autumn-cream-light)",
                borderRadius: "14px",
                padding: "12px 16px",
                display: "flex",
                flexDirection: "column",
                gap: "6px",
                fontSize: "13.5px",
                borderTop: "1.5px dashed #d4cdc0",
              }}
            >
              {selectedItemsSubtotal > 0 && (
                <div
                  style={{ display: "flex", justifyContent: "space-between" }}
                >
                  <span>Subtotal</span>
                  <span>{formatRupiah(selectedItemsSubtotal)}</span>
                </div>
              )}

              {selectedDiscount > 0 && (
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    color: "#15803d",
                    fontWeight: 700,
                  }}
                >
                  <span>Diskon Bundel / Promo</span>
                  <span>− {formatRupiah(selectedDiscount)}</span>
                </div>
              )}

              <hr className="summary-divider" />

              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  fontWeight: 800,
                  fontSize: "15.5px",
                }}
              >
                <span>Total Dibayar</span>
                <span>{formatRupiah(selectedFinalTotal)}</span>
              </div>
            </div>

            <button
              type="button"
              className="pill-btn btn-save"
              style={{ width: "100%" }}
              onClick={() => setSelectedReceipt(null)}
            >
              Tutup Struk
            </button>
          </div>
        </div>
      )}
    </Layout>
  );
}
