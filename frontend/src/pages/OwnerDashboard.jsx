import { useState } from "react";
import { formatRupiah } from "../utils/format";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";
import Layout from "../components/Layout";

const ITEMS_PER_PAGE = 5;

const REVENUE_7_DAYS = [
  { label: "25 Nov", revenue: 3200000 },
  { label: "26 Nov", revenue: 3650000 },
  { label: "27 Nov", revenue: 3100000 },
  { label: "28 Nov", revenue: 4100000 },
  { label: "29 Nov", revenue: 4600000 },
  { label: "30 Nov", revenue: 4310000 },
  { label: "1 Des", revenue: 4850000 },
];

const REVENUE_30_DAYS = [
  { label: "Minggu 1", revenue: 21500000 },
  { label: "Minggu 2", revenue: 24800000 },
  { label: "Minggu 3", revenue: 23900000 },
  { label: "Minggu 4", revenue: 28400000 },
];

const BASE_SOLD_QTY = {
  SKU001: 142,
  SKU002: 118,
  SKU004: 96,
  SKU005: 84,
  SKU021: 71,
  SKU030: 49,
  SKU003: 32,
  SKU023: 15,
  SKU019: 11,
  SKU014: 8,
};

export default function OwnerDashboard({
  products = [],
  transactions = [],
  bundles = [],
}) {
  const [chartRange, setChartRange] = useState("7d");
  const [topPage, setTopPage] = useState(0);
  const [lowestPage, setLowestPage] = useState(0);

  // Hitung KPI otomatis dari data live
  const totalRevenue = transactions.reduce(
    (sum, trx) => sum + Number(trx.total_amount || 0),
    0,
  );
  const avgOrder =
    transactions.length > 0
      ? Math.round(totalRevenue / transactions.length)
      : 0;
  const activeBundlesCount = bundles.filter(
    (b) => b.status === "approved",
  ).length;
  const nearExpiredCount = products.filter(
    (p) => p.expDate && p.expDate !== "-",
  ).length;

  const chartData = chartRange === "7d" ? REVENUE_7_DAYS : REVENUE_30_DAYS;

  const allProductsRanked = products.map((item) => {
    const sold =
      BASE_SOLD_QTY[item.sku_barcode] !== undefined
        ? BASE_SOLD_QTY[item.sku_barcode]
        : 0;
    const revenue = sold * Number(item.unit_price || 0);
    return {
      ...item,
      sold,
      revenue,
    };
  });

  const topSellingAll = [...allProductsRanked].sort(
    (a, b) => b.sold - a.sold || b.revenue - a.revenue,
  );
  const lowestSellingAll = [...allProductsRanked].sort(
    (a, b) => a.sold - b.sold || a.current_stock - b.current_stock,
  );

  const topTotalPages = Math.max(
    1,
    Math.ceil(topSellingAll.length / ITEMS_PER_PAGE),
  );
  const lowestTotalPages = Math.max(
    1,
    Math.ceil(lowestSellingAll.length / ITEMS_PER_PAGE),
  );

  const safeTopPage = Math.min(topPage, topTotalPages - 1);
  const safeLowestPage = Math.min(lowestPage, lowestTotalPages - 1);

  const visibleTop = topSellingAll.slice(
    safeTopPage * ITEMS_PER_PAGE,
    (safeTopPage + 1) * ITEMS_PER_PAGE,
  );
  const visibleLowest = lowestSellingAll.slice(
    safeLowestPage * ITEMS_PER_PAGE,
    (safeLowestPage + 1) * ITEMS_PER_PAGE,
  );

  const getLowNote = (item) => {
    if (item.expDate && item.expDate !== "-")
      return `Mendekati Kedaluwarsa (${item.expDate})`;
    if (item.status_velocity === "dead") return "Perputaran lambat";
    if (Number(item.unit_price) === 0) return "Belum diberi harga";
    return "Margin rendah";
  };

  return (
    <Layout role="owner">
      <main
        className="main-content"
        style={{
          display: "flex",
          flexDirection: "column",
          gap: "16px",
          overflowY: "auto",
        }}
      >
        {/* 1. KARTU RINGKASAN KPI */}
        <section
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(3, 1fr)",
            gap: "16px",
          }}
        >
          <div className="card" style={{ padding: "20px" }}>
            <span className="subtitle-text">Pendapatan Tercatat</span>
            <h2 style={{ margin: "8px 0 4px" }}>
              {formatRupiah(totalRevenue)}
            </h2>
            <span style={{ fontSize: "13px", color: "#16a34a" }}>
              Akumulasi dari {transactions.length} transaksi
            </span>
          </div>

          <div className="card" style={{ padding: "20px" }}>
            <span className="subtitle-text">Total Transaksi</span>
            <h2 style={{ margin: "8px 0 4px" }}>
              {transactions.length} Pesanan
            </h2>
            <span style={{ fontSize: "13px", color: "#16a34a" }}>
              Rata-rata {formatRupiah(avgOrder)} / pesanan
            </span>
          </div>

          <div className="card" style={{ padding: "20px" }}>
            <span className="subtitle-text">Bundel AI Aktif</span>
            <h2 style={{ margin: "8px 0 4px" }}>{activeBundlesCount} Promo</h2>
            <span className="subtitle-text" style={{ fontSize: "13px" }}>
              {nearExpiredCount} item mendekati kedaluwarsa
            </span>
          </div>
        </section>

        {/* 2. GRAFIK TREN PENDAPATAN */}
        <section className="card" style={{ padding: "20px" }}>
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              marginBottom: "16px",
            }}
          >
            <div>
              <h3 style={{ margin: "0 0 4px" }}>Tren Pendapatan</h3>
              <span className="subtitle-text" style={{ fontSize: "13px" }}>
                Total omzet berdasarkan transaksi selesai
              </span>
            </div>

            <div style={{ display: "flex", gap: "8px" }}>
              <button
                type="button"
                className={`pill-btn ${chartRange === "7d" ? "primary-btn" : ""}`}
                onClick={() => setChartRange("7d")}
              >
                7 Hari
              </button>
              <button
                type="button"
                className={`pill-btn ${chartRange === "30d" ? "primary-btn" : ""}`}
                onClick={() => setChartRange("30d")}
              >
                30 Hari
              </button>
            </div>
          </div>

          <div style={{ width: "100%", height: 240 }}>
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart
                data={chartData}
                margin={{ top: 10, right: 16, left: 10, bottom: 0 }}
              >
                <defs>
                  <linearGradient id="revenueFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#2563eb" stopOpacity={0.25} />
                    <stop offset="95%" stopColor="#2563eb" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid
                  strokeDasharray="3 3"
                  vertical={false}
                  stroke="#e5e7eb"
                />
                <XAxis
                  dataKey="label"
                  tick={{ fontSize: 12 }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  tickFormatter={(val) => `${val / 1000000}jt`}
                  tick={{ fontSize: 12 }}
                  axisLine={false}
                  tickLine={false}
                  width={45}
                />
                <Tooltip
                  formatter={(value) => [formatRupiah(value), "Pendapatan"]}
                  contentStyle={{
                    borderRadius: "10px",
                    border: "1px solid #e5e7eb",
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="revenue"
                  stroke="#2563eb"
                  strokeWidth={2.5}
                  fillOpacity={1}
                  fill="url(#revenueFill)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </section>

        {/* 3. PRODUK TERLARIS VS PENJUALAN TERENDAH */}
        <section
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(2, 1fr)",
            gap: "16px",
          }}
        >
          {/* PRODUK TERLARIS */}
          <div className="card" style={{ padding: "20px" }}>
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                marginBottom: "14px",
              }}
            >
              <div>
                <h3 style={{ margin: 0 }}>Produk Terlaris</h3>
                <span className="subtitle-text" style={{ fontSize: "12px" }}>
                  Urutan {safeTopPage * ITEMS_PER_PAGE + 1}–
                  {Math.min(
                    (safeTopPage + 1) * ITEMS_PER_PAGE,
                    topSellingAll.length,
                  )}{" "}
                  dari {topSellingAll.length} produk
                </span>
              </div>

              <div
                style={{ display: "flex", alignItems: "center", gap: "6px" }}
              >
                <button
                  type="button"
                  className="qty-btn"
                  disabled={safeTopPage === 0}
                  onClick={() => setTopPage((p) => Math.max(0, p - 1))}
                >
                  ‹
                </button>
                <span
                  style={{
                    fontSize: "12px",
                    fontWeight: 700,
                    minWidth: "34px",
                    textAlign: "center",
                  }}
                >
                  {safeTopPage + 1}/{topTotalPages}
                </span>
                <button
                  type="button"
                  className="qty-btn"
                  disabled={safeTopPage >= topTotalPages - 1}
                  onClick={() =>
                    setTopPage((p) => Math.min(topTotalPages - 1, p + 1))
                  }
                >
                  ›
                </button>
              </div>
            </div>

            <div
              style={{ display: "flex", flexDirection: "column", gap: "12px" }}
            >
              {visibleTop.map((item, idx) => {
                const rank = safeTopPage * ITEMS_PER_PAGE + idx + 1;
                return (
                  <div
                    key={item.id}
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      paddingBottom: "10px",
                      borderBottom:
                        idx === visibleTop.length - 1
                          ? "none"
                          : "1px solid var(--border-subtle, #e5e7eb)",
                    }}
                  >
                    <div>
                      <strong>
                        {rank}. {item.name}
                      </strong>
                      <div
                        className="subtitle-text"
                        style={{ fontSize: "13px" }}
                      >
                        {item.sold} pcs terjual
                      </div>
                    </div>
                    <strong>{formatRupiah(item.revenue)}</strong>
                  </div>
                );
              })}
            </div>
          </div>

          {/* PENJUALAN TERENDAH */}
          <div className="card" style={{ padding: "20px" }}>
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                marginBottom: "14px",
              }}
            >
              <div>
                <h3 style={{ margin: 0 }}>Penjualan Terendah</h3>
                <span className="subtitle-text" style={{ fontSize: "12px" }}>
                  Urutan {safeLowestPage * ITEMS_PER_PAGE + 1}–
                  {Math.min(
                    (safeLowestPage + 1) * ITEMS_PER_PAGE,
                    lowestSellingAll.length,
                  )}{" "}
                  dari {lowestSellingAll.length} produk
                </span>
              </div>

              <div
                style={{ display: "flex", alignItems: "center", gap: "6px" }}
              >
                <button
                  type="button"
                  className="qty-btn"
                  disabled={safeLowestPage === 0}
                  onClick={() => setLowestPage((p) => Math.max(0, p - 1))}
                >
                  ‹
                </button>
                <span
                  style={{
                    fontSize: "12px",
                    fontWeight: 700,
                    minWidth: "34px",
                    textAlign: "center",
                  }}
                >
                  {safeLowestPage + 1}/{lowestTotalPages}
                </span>
                <button
                  type="button"
                  className="qty-btn"
                  disabled={safeLowestPage >= lowestTotalPages - 1}
                  onClick={() =>
                    setLowestPage((p) => Math.min(lowestTotalPages - 1, p + 1))
                  }
                >
                  ›
                </button>
              </div>
            </div>

            <div
              style={{ display: "flex", flexDirection: "column", gap: "12px" }}
            >
              {visibleLowest.map((item, idx) => {
                const rank = safeLowestPage * ITEMS_PER_PAGE + idx + 1;
                return (
                  <div
                    key={item.id}
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      paddingBottom: "10px",
                      borderBottom:
                        idx === visibleLowest.length - 1
                          ? "none"
                          : "1px solid var(--border-subtle, #e5e7eb)",
                    }}
                  >
                    <div>
                      <strong>
                        {rank}. {item.name}
                      </strong>
                      <div
                        className="subtitle-text"
                        style={{ fontSize: "13px" }}
                      >
                        {getLowNote(item)}
                      </div>
                    </div>
                    <span className="status-badge status-low">
                      {item.sold} pcs terjual
                    </span>
                  </div>
                );
              })}
            </div>
          </div>
        </section>
      </main>
    </Layout>
  );
}
