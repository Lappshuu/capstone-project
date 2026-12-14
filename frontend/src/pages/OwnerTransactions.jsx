import { useState } from "react";
import Layout from "../components/Layout";
import { formatRupiah } from "../utils/format";

export default function OwnerTransactions({ transactions = [] }) {
  const [searchQuery, setSearchQuery] = useState("");
  const [periodFilter, setPeriodFilter] = useState("all");

  const filteredTransactions = transactions.filter((trx) => {
    const q = searchQuery.toLowerCase();
    const matchesSearch =
      (trx.invoice_number || "").toLowerCase().includes(q) ||
      (trx.cashier_name || "").toLowerCase().includes(q) ||
      (trx.items_summary || "").toLowerCase().includes(q);

    const matchesPeriod =
      periodFilter === "all" || (trx.period || "today") === periodFilter;

    return matchesSearch && matchesPeriod;
  });

  const totalFilteredRevenue = filteredTransactions.reduce(
    (sum, trx) => sum + Number(trx.total_amount || 0),
    0,
  );

  return (
    <Layout role="owner">
      <main className="main-content">
        <div className="card table-card">
          {/* TOOLBAR PENCARIAN & FILTER PERIODE */}
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              gap: "12px",
              marginBottom: "16px",
              flexWrap: "wrap",
            }}
          >
            <div
              style={{
                display: "flex",
                gap: "10px",
                flex: 1,
                minWidth: "260px",
              }}
            >
              <input
                type="text"
                className="search-pill"
                placeholder="Cari no. invoice, nama kasir, atau barang..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />

              <select
                className="search-pill"
                style={{ maxWidth: "210px", cursor: "pointer" }}
                value={periodFilter}
                onChange={(e) => setPeriodFilter(e.target.value)}
              >
                <option value="all">Semua Periode</option>
                <option value="today">Hari Ini</option>
                <option value="7d">7 Hari Terakhir</option>
                <option value="30d">Bulan Ini</option>
              </select>
            </div>

            <div
              style={{
                backgroundColor: "var(--autumn-cream-light)",
                border: "1px solid var(--border-subtle)",
                padding: "8px 16px",
                borderRadius: "12px",
                fontSize: "13px",
              }}
            >
              Total ({filteredTransactions.length} transaksi):{" "}
              <strong
                style={{ color: "var(--autumn-espresso)", fontSize: "14px" }}
              >
                {formatRupiah(totalFilteredRevenue)}
              </strong>
            </div>
          </div>

          {/* TABEL RIWAYAT TRANSAKSI */}
          <div className="table-wrapper">
            <table className="data-table">
              <thead>
                <tr>
                  <th>No. Invoice</th>
                  <th>Waktu Transaksi</th>
                  <th>Kasir</th>
                  <th>Detail Barang</th>
                  <th>Total</th>
                </tr>
              </thead>
              <tbody>
                {filteredTransactions.length === 0 ? (
                  <tr>
                    <td
                      colSpan={5}
                      style={{ textAlign: "center", padding: "24px" }}
                      className="subtitle-text"
                    >
                      Belum ada riwayat transaksi untuk filter ini.
                    </td>
                  </tr>
                ) : (
                  filteredTransactions.map((trx) => (
                    <tr key={trx.id}>
                      <td>
                        <code>{trx.invoice_number}</code>
                      </td>
                      <td>{trx.created_at}</td>
                      <td>{trx.cashier_name}</td>
                      <td>{trx.items_summary}</td>
                      <td>
                        <strong>{formatRupiah(trx.total_amount)}</strong>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </main>
    </Layout>
  );
}
