import { useState, useMemo } from "react";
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

function getNormalizedItems(trx) {
  if (Array.isArray(trx.items) && trx.items.length > 0) {
    return trx.items.map((item) => ({
      name: item.name || item.product_name || item.bundle_name || "Item",
      qty: Number(item.qty ?? item.quantity ?? 1),
      subtotal: Number(item.subtotal ?? 0),
    }));
  }
  return [];
}

export default function OwnerDashboard({
  products = [],
  transactions = [],
  bundles = [],
}) {
  const [chartRange, setChartRange] = useState("7d");
  const [topPage, setTopPage] = useState(0);
  const [lowestPage, setLowestPage] = useState(0);

  // 1. Hitung KPI otomatis dari data live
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

  // 2. Hitung Grafik Tren Pendapatan langsung dari tanggal transaksi asli
  const chartData = useMemo(() => {
    const now = new Date();

    if (chartRange === "7d") {
      const days = [];
      for (let i = 6; i >= 0; i -= 1) {
        const d = new Date(now);
        d.setDate(now.getDate() - i);
        const key = d.toISOString().slice(0, 10);
        const label = d.toLocaleDateString("id-ID", {
          day: "2-digit",
          month: "short",
        });
        days.push({ key, label, revenue: 0 });
      }

      const dayMap = Object.fromEntries(days.map((d) => [d.key, d]));
      transactions.forEach((trx) => {
        if (!trx.created_at) return;
        const d = new Date(trx.created_at);
        if (Number.isNaN(d.getTime())) return;
        const key = d.toISOString().slice(0, 10);
        if (dayMap[key]) {
          dayMap[key].revenue += Number(trx.total_amount || 0);
        }
      });

      return days;
    }

    // 30 Hari terakhir dibagi jadi 4 minggu
    const weeks = [
      { label: "Minggu 1", revenue: 0 },
      { label: "Minggu 2", revenue: 0 },
      { label: "Minggu 3", revenue: 0 },
      { label: "Minggu 4", revenue: 0 },
    ];

    transactions.forEach((trx) => {
      if (!trx.created_at) return;
      const d = new Date(trx.created_at);
      if (Number.isNaN(d.getTime())) return;
      const diffDays = Math.floor((now - d) / (1000 * 60 * 60 * 24));
      if (diffDays >= 0 && diffDays < 30) {
        const bucket = Math.min(3, Math.floor((29 - diffDays) / 7.5));
        weeks[bucket].revenue += Number(trx.total_amount || 0);
      }
    });

    return weeks;
  }, [transactions, chartRange]);

  // 3. Hitung Produk Terlaris & Penjualan Terendah murni dari transactions
  const allProductsRanked = useMemo(() => {
    const salesMap = {};

    transactions.forEach((trx) => {
      const items = getNormalizedItems(trx);
      items.forEach((item) => {
        const key = item.name.trim().toLowerCase();
        if (!salesMap[key]) {
          salesMap[key] = { qty: 0, revenue: 0 };
        }
        salesMap[key].qty += item.qty;
        salesMap[key].revenue += item.subtotal;
      });
    });

    return products.map((item) => {
      const key = (item.name || item.product_name || "").trim().toLowerCase();
      const stat = salesMap[key] || { qty: 0, revenue: 0 };
      const unitPrice = Number(item.unit_price || 0);
      const revenue = stat.revenue > 0 ? stat.revenue : stat.qty * unitPrice;

      return {
        ...item,
        sold: stat.qty,
        revenue,
      };
    });
  }, [products, transactions]);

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
                    <stop offset="5%" stopColor="#d15c1d" stopOpacity={0.25} />
                    <stop offset="95%" stopColor="#d15c1d" stopOpacity={0} />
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
                  tickFormatter={(val) =>
                    val >= 1000000
                      ? `${(val / 1000000).toFixed(1)}jt`
                      : val >= 1000
                        ? `${Math.round(val / 1000)}rb`
                        : `${val}`
                  }
                  tick={{ fontSize: 12 }}
                  axisLine={false}
                  tickLine={false}
                  width={50}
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
                  stroke="#d15c1d"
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
