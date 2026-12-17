import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import Layout from "../components/Layout";
import ProductModal from "../components/ProductModal";
import { formatRupiah } from "../utils/format";
import { api } from "../services/api";

function getProductStatus(item) {
  const stock = Number(item.current_stock ?? item.stock ?? 0);
  const price = Number(item.unit_price ?? 0);

  if (stock <= 0) {
    return {
      code: "out",
      label: "Stok Habis",
      className: "status-out",
      style: { background: "#fee2e2", color: "#b91c1c" },
    };
  }
  if (price <= 0) {
    return {
      code: "unpriced",
      label: "Belum Diberi Harga",
      className: "status-unpriced",
      style: { background: "#e5e7eb", color: "#374151" },
    };
  }
  if (stock <= 10) {
    return {
      code: "low",
      label: "Stok Menipis",
      className: "status-low",
      style: { background: "#fef3c7", color: "#b45309" },
    };
  }
  return {
    code: "available",
    label: "Tersedia",
    className: "status-available",
    style: { background: "#dcfce7", color: "#15803d" },
  };
}

export default function Products({ products, setProducts, currentUser }) {
  const [searchParams] = useSearchParams();
  const role = currentUser?.role || searchParams.get("role") || "warehouse";

  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [openMenuId, setOpenMenuId] = useState(null);
  const [modalState, setModalState] = useState({
    isOpen: false,
    mode: "add",
    product: null,
  });
  const [deleteTarget, setDeleteTarget] = useState(null);

  const filteredProducts = products.filter((item) => {
    const q = searchQuery.toLowerCase();
    const matchesSearch =
      item.name.toLowerCase().includes(q) ||
      item.sku_barcode.toLowerCase().includes(q) ||
      (item.category || "").toLowerCase().includes(q);

    const status = getProductStatus(item);
    const matchesStatus =
      statusFilter === "all" || status.code === statusFilter;

    return matchesSearch && matchesStatus;
  });

  const handleSaveModal = async (mode, payload) => {
    if (mode === "add") {
      try {
        const res = await api.createProduct(payload);
        const created = res.data || { id: Date.now(), ...payload };
        setProducts((prev) => [created, ...prev]);
      } catch {
        setProducts((prev) => [{ id: Date.now(), ...payload }, ...prev]);
      }
    } else if (mode === "restock") {
      const target = products.find((p) => p.id === payload.id);
      const nextStock =
        (target?.current_stock || 0) + Number(payload.added_stock || 0);

      api.updateStock(payload.id, nextStock).catch(() => {});
      api
        .updateProduct(payload.id, {
          cost_price: payload.cost_price,
          expDate: payload.expDate,
        })
        .catch(() => {});

      setProducts((prev) =>
        prev.map((item) =>
          item.id === payload.id
            ? {
                ...item,
                current_stock: nextStock,
                cost_price: payload.cost_price,
                expDate: payload.expDate,
              }
            : item,
        ),
      );
    } else if (mode === "pricing") {
      api
        .updateProduct(payload.id, { unit_price: payload.unit_price })
        .catch(() => {});

      setProducts((prev) =>
        prev.map((item) =>
          item.id === payload.id
            ? { ...item, unit_price: payload.unit_price }
            : item,
        ),
      );
    }
  };

  const confirmDelete = () => {
    if (!deleteTarget) return;
    api.deleteProduct(deleteTarget.id).catch(() => {});
    setProducts((prev) => prev.filter((item) => item.id !== deleteTarget.id));
    setDeleteTarget(null);
  };

  return (
    <Layout role={role}>
      <main className="main-content">
        <div className="card table-card">
          {/* TOOLBAR PENCARIAN, FILTER & TOMBOL TAMBAH */}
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
                placeholder="Cari SKU, nama produk, atau kategori..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />

              <select
                className="search-pill"
                style={{ maxWidth: "220px", cursor: "pointer" }}
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
              >
                <option value="all">Filter: Semua Status</option>
                <option value="unpriced">Belum Diberi Harga</option>
                <option value="available">Tersedia</option>
                <option value="low">Stok Menipis</option>
                <option value="out">Stok Habis</option>
              </select>
            </div>

            {role === "warehouse" && (
              <button
                type="button"
                className="pill-btn primary-btn add-product-btn"
                onClick={() =>
                  setModalState({ isOpen: true, mode: "add", product: null })
                }
              >
                + Tambah Produk
              </button>
            )}
          </div>

          {/* TABEL INVENTARIS */}
          <div className="table-wrapper">
            <table className="data-table">
              <thead>
                <tr>
                  <th>SKU</th>
                  <th>Nama Produk</th>
                  <th>Kategori</th>
                  <th>Harga Beli / Pcs</th>
                  <th>Harga Jual / Pcs</th>
                  <th>Stok (Pcs)</th>
                  <th>Kedaluwarsa</th>
                  <th>Status</th>
                  {role !== "cashier" && <th>Aksi</th>}
                </tr>
              </thead>
              <tbody>
                {filteredProducts.length === 0 ? (
                  <tr>
                    <td
                      colSpan={role !== "cashier" ? 9 : 8}
                      style={{ textAlign: "center", padding: "24px" }}
                      className="subtitle-text"
                    >
                      Tidak ada produk yang sesuai.
                    </td>
                  </tr>
                ) : (
                  filteredProducts.map((item) => {
                    const status = getProductStatus(item);
                    return (
                      <tr key={item.id}>
                        <td>
                          <code>{item.sku_barcode}</code>
                        </td>
                        <td>
                          <strong>{item.name}</strong>
                        </td>
                        <td style={{ textTransform: "capitalize" }}>
                          {item.category || "-"}
                        </td>
                        <td>{formatRupiah(item.cost_price)}</td>
                        <td>
                          {Number(item.unit_price) > 0 ? (
                            <strong>{formatRupiah(item.unit_price)}</strong>
                          ) : (
                            <span
                              className="subtitle-text"
                              style={{ fontStyle: "italic" }}
                            >
                              Belum diatur
                            </span>
                          )}
                        </td>
                        <td>
                          <strong>{item.current_stock}</strong>
                        </td>
                        <td>{item.expDate || "-"}</td>
                        <td>
                          <span
                            className={`status-badge ${status.className}`}
                            style={{
                              ...status.style,
                              padding: "4px 10px",
                              borderRadius: "999px",
                              fontSize: "12px",
                              fontWeight: 600,
                              whiteSpace: "nowrap",
                            }}
                          >
                            {status.label}
                          </span>
                        </td>

                        {role !== "cashier" && (
                          <td style={{ position: "relative" }}>
                            <button
                              type="button"
                              className="dots-btn"
                              onClick={() =>
                                setOpenMenuId(
                                  openMenuId === item.id ? null : item.id,
                                )
                              }
                            >
                              ⋯
                            </button>

                            {openMenuId === item.id && (
                              <div
                                className="card"
                                style={{
                                  position: "absolute",
                                  right: "16px",
                                  top: "38px",
                                  width: "175px",
                                  padding: "6px",
                                  zIndex: 30,
                                  display: "flex",
                                  flexDirection: "column",
                                  gap: "4px",
                                }}
                              >
                                {role === "owner" && (
                                  <button
                                    type="button"
                                    className="menu-button"
                                    style={{
                                      height: "36px",
                                      padding: "0 10px",
                                    }}
                                    onClick={() => {
                                      setOpenMenuId(null);
                                      setModalState({
                                        isOpen: true,
                                        mode: "pricing",
                                        product: item,
                                      });
                                    }}
                                  >
                                    Atur Harga Jual
                                  </button>
                                )}

                                {role === "warehouse" && (
                                  <button
                                    type="button"
                                    className="menu-button"
                                    style={{
                                      height: "36px",
                                      padding: "0 10px",
                                    }}
                                    onClick={() => {
                                      setOpenMenuId(null);
                                      setModalState({
                                        isOpen: true,
                                        mode: "restock",
                                        product: item,
                                      });
                                    }}
                                  >
                                    + Restock Barang
                                  </button>
                                )}

                                <button
                                  type="button"
                                  className="menu-button btn-danger"
                                  style={{ height: "36px", padding: "0 10px" }}
                                  onClick={() => {
                                    setOpenMenuId(null);
                                    setDeleteTarget(item);
                                  }}
                                >
                                  Hapus
                                </button>
                              </div>
                            )}
                          </td>
                        )}
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>
      </main>

      <ProductModal
        key={`${modalState.mode}-${modalState.product?.id || "new"}-${modalState.isOpen}`}
        isOpen={modalState.isOpen}
        mode={modalState.mode}
        product={modalState.product}
        onClose={() => setModalState((prev) => ({ ...prev, isOpen: false }))}
        onSave={handleSaveModal}
      />

      {/* CUSTOM MODAL KONFIRMASI HAPUS PRODUK */}
      {deleteTarget && (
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
          onClick={() => setDeleteTarget(null)}
        >
          <div
            className="card"
            style={{
              width: "100%",
              maxWidth: "380px",
              padding: "26px",
              textAlign: "center",
              display: "flex",
              flexDirection: "column",
              gap: "14px",
            }}
            onClick={(e) => e.stopPropagation()}
          >
            <div
              style={{
                width: "48px",
                height: "48px",
                borderRadius: "999px",
                backgroundColor: "var(--autumn-flame-soft)",
                color: "var(--autumn-flame)",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                fontSize: "22px",
                fontWeight: "bold",
                margin: "0 auto",
              }}
            >
              !
            </div>

            <h3 style={{ margin: 0 }}>Hapus Produk?</h3>
            <p
              className="subtitle-text"
              style={{ fontSize: "13.5px", lineHeight: "1.5" }}
            >
              Produk <strong>{deleteTarget.name}</strong> (
              {deleteTarget.sku_barcode}) akan dihapus permanen dari daftar
              inventaris.
            </p>

            <div style={{ display: "flex", gap: "10px", marginTop: "6px" }}>
              <button
                type="button"
                className="pill-btn"
                style={{ flex: 1 }}
                onClick={() => setDeleteTarget(null)}
              >
                Batal
              </button>
              <button
                type="button"
                className="pill-btn btn-danger"
                style={{ flex: 1 }}
                onClick={confirmDelete}
              >
                Hapus Produk
              </button>
            </div>
          </div>
        </div>
      )}
    </Layout>
  );
}
