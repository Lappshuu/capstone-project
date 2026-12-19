import { useState } from "react";
import Layout from "../components/Layout";
import iconTrashcan from "../assets/icons--trash-can.svg";
import { formatRupiah } from "../utils/format";
import { api } from "../services/api";

let txCounter = 100;
function createLocalTransactionRecord(itemsSummary, totalAmount) {
  txCounter += 1;
  const now = new Date();
  const datePart = now.toISOString().slice(0, 10).replace(/-/g, "");
  return {
    id: txCounter,
    invoice_number: `INV-${datePart}-${txCounter}`,
    created_at: now.toLocaleString("sv-SE").slice(0, 16),
    period: "today",
    cashier_name: "Kasir Utama",
    items_summary: itemsSummary,
    total_amount: totalAmount,
  };
}

export default function Cashier({
  products,
  setProducts,
  bundles,
  discounts,
  setTransactions,
}) {
  const [searchQuery, setSearchQuery] = useState("");
  const [cart, setCart] = useState([]);
  const [savedOrderSummary, setSavedOrderSummary] = useState(null);

  const sellableProducts = products.filter((p) => p.unit_price > 0);

  const filteredProducts = sellableProducts.filter((item) => {
    const q = searchQuery.toLowerCase();
    return (
      item.name.toLowerCase().includes(q) ||
      item.sku_barcode.toLowerCase().includes(q)
    );
  });

  const activeDiscounts = (discounts || []).filter(
    (d) => d.status === "approved" && Number(d.discount_pct) > 0,
  );

  const getItemQty = (id) => {
    const found = cart.find((item) => item.id === id);
    return found ? found.qty : 0;
  };

  const handleAdd = (product) => {
    if (product.current_stock <= 0) return;
    setCart((prevCart) => {
      const existing = prevCart.find((item) => item.id === product.id);
      if (existing) {
        if (existing.qty >= product.current_stock) return prevCart;
        return prevCart.map((item) =>
          item.id === product.id ? { ...item, qty: item.qty + 1 } : item,
        );
      }
      return [...prevCart, { ...product, qty: 1 }];
    });
  };

  const handleDecrease = (id) => {
    setCart((prevCart) =>
      prevCart
        .map((item) => (item.id === id ? { ...item, qty: item.qty - 1 } : item))
        .filter((item) => item.qty > 0),
    );
  };

  const handleRemoveItem = (id) => {
    setCart((prevCart) => prevCart.filter((item) => item.id !== id));
  };

  const handleClearCart = () => setCart([]);

  const subtotal = cart.reduce(
    (sum, item) => sum + item.unit_price * item.qty,
    0,
  );

  const matchedBundles = (bundles || [])
    .filter((b) => b.status === "approved")
    .map((b) => {
      const rawItems =
        Array.isArray(b.items) && b.items.length > 0
          ? b.items
          : (b.bundle_name || "").includes(":")
            ? b.bundle_name
                .split(":")[1]
                .split("+")
                .map((s) => s.trim())
            : [];

      if (rawItems.length === 0) return null;

      let matchedCartTotal = 0;

      const allPresent = rawItems.every((req) => {
        const reqQty =
          typeof req === "object" ? Number(req.quantity ?? req.qty ?? 1) : 1;
        const reqId = typeof req === "object" ? req.product_id : null;
        const reqSku = typeof req === "object" ? req.sku : null;
        const reqName = (
          typeof req === "string"
            ? req
            : req.name ||
              req.product_name ||
              req.item_name ||
              req.sku_name ||
              ""
        )
          .toLowerCase()
          .trim();

        const found = cart.find((cartItem) => {
          if (reqId) {
            if (cartItem.id === reqId || cartItem.sku_barcode === reqId) {
              return true;
            }
          }
          if (reqSku && cartItem.sku_barcode === reqSku) return true;
          return (
            reqName && (cartItem.name || "").toLowerCase().trim() === reqName
          );
        });

        if (!found || found.qty < reqQty) return false;

        matchedCartTotal += Number(found.unit_price || 0) * reqQty;
        return true;
      });

      if (!allPresent) return null;

      const bundlePrice = Number(b.bundle_price ?? b.price ?? 0);
      const normalPrice =
        Number(
          b.normal_price ??
            b.original_price ??
            b.base_price ??
            b.total_normal_price ??
            0,
        ) || matchedCartTotal;

      const discount = Math.max(0, normalPrice - bundlePrice);
      if (discount <= 0) return null;

      return {
        ...b,
        discount,
      };
    })
    .filter(Boolean);

  const matchedDiscounts = cart
    .map((cartItem) => {
      const disc = activeDiscounts.find(
        (d) => d.sku_barcode === cartItem.sku_barcode,
      );
      if (!disc) return null;
      const perUnitDiscount = Math.round(
        (Number(cartItem.unit_price) * Number(disc.discount_pct)) / 100,
      );
      return {
        id: disc.id,
        name: `${cartItem.name} (${disc.discount_pct}%)`,
        discount: perUnitDiscount * cartItem.qty,
      };
    })
    .filter((d) => d && d.discount > 0);

  const bundleDiscountTotal = matchedBundles.reduce(
    (sum, b) => sum + b.discount,
    0,
  );
  const productDiscountTotal = matchedDiscounts.reduce(
    (sum, d) => sum + d.discount,
    0,
  );
  const totalDiscount = bundleDiscountTotal + productDiscountTotal;
  const total = subtotal - totalDiscount;

  const handleSaveOrder = () => {
    if (cart.length === 0) return;

    const currentCart = [...cart];
    const currentSubtotal = subtotal;
    const currentDiscount = totalDiscount;
    const currentTotal = total;

    // 1. Optimistic UI: langsung tampilkan pop-up & update stok dalam 0 detik
    setProducts((prevProducts) =>
      prevProducts.map((prod) => {
        const bought = currentCart.find((c) => c.id === prod.id);
        if (!bought) return prod;
        return {
          ...prod,
          current_stock: Math.max(0, prod.current_stock - bought.qty),
        };
      }),
    );

    const tempTrx = createLocalTransactionRecord(
      currentCart.map((c) => `${c.name} (${c.qty})`).join(", "),
      currentTotal,
    );
    setTransactions((prev) => [tempTrx, ...prev]);

    setSavedOrderSummary({
      totalItems: currentCart.reduce((sum, item) => sum + item.qty, 0),
      subtotal: currentSubtotal,
      totalDiscount: currentDiscount,
      total: currentTotal,
    });
    setCart([]);

    // 2. Sinkron ke back-end Express di latar belakang tanpa menahan layar kasir
    const payload = {
      cashier_name: "Kasir Utama",
      total_amount: currentTotal,
      items: currentCart.map((item) => ({
        type: "product",
        id: item.id,
        quantity: item.qty,
      })),
    };

    api
      .createTransaction(payload)
      .then((res) => {
        const savedTrx = res.data?.transaction || res.data;
        if (savedTrx?.invoice_number) {
          setTransactions((prev) =>
            prev.map((t) =>
              t.invoice_number === tempTrx.invoice_number
                ? { ...savedTrx, items: res.data?.items || [] }
                : t,
            ),
          );
        }
      })
      .catch((err) => {
        console.error("Gagal sinkron transaksi ke server:", err.message);
      });
  };

  return (
    <Layout role="cashier">
      <main className="cashier-layout">
        {/* KOLOM KIRI: KATALOG PRODUK SATUAN */}
        <section className="card search-panel">
          <input
            type="text"
            className="search-pill full"
            placeholder="Cari nama produk..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            autoComplete="off"
          />

          <div className="pos-grid">
            {filteredProducts.length === 0 ? (
              <p className="subtitle-text" style={{ padding: "16px 0" }}>
                Produk tidak ditemukan.
              </p>
            ) : (
              filteredProducts.map((product) => {
                const qty = getItemQty(product.id);
                const activeDisc = activeDiscounts.find(
                  (d) => d.sku_barcode === product.sku_barcode,
                );

                return (
                  <div
                    key={product.id}
                    className={`pos-item-card ${qty > 0 ? "in-cart" : ""}`}
                  >
                    <div className="item-info">
                      <div
                        style={{
                          display: "flex",
                          justifyContent: "space-between",
                          alignItems: "center",
                          gap: "6px",
                        }}
                      >
                        <div
                          style={{
                            display: "flex",
                            alignItems: "center",
                            gap: "6px",
                          }}
                        >
                          <code>{product.sku_barcode}</code>
                          {activeDisc && (
                            <span
                              style={{
                                backgroundColor: "rgba(22, 163, 74, 0.12)",
                                color: "#15803d",
                                fontWeight: 700,
                                fontSize: "11px",
                                padding: "1px 7px",
                                borderRadius: "999px",
                              }}
                            >
                              -{activeDisc.discount_pct}%
                            </span>
                          )}
                        </div>
                        <span>Stok: {product.current_stock}</span>
                      </div>
                      <strong style={{ marginTop: "4px" }}>
                        {product.name}
                      </strong>
                    </div>

                    <div
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                        marginTop: "6px",
                      }}
                    >
                      <strong
                        style={{
                          color: "var(--autumn-espresso)",
                          fontSize: "14.5px",
                        }}
                      >
                        {formatRupiah(product.unit_price)}
                      </strong>

                      <div className="qty-control">
                        <button
                          type="button"
                          className="qty-btn"
                          onClick={() => handleDecrease(product.id)}
                        >
                          −
                        </button>
                        <span className="qty-value">{qty}</span>
                        <button
                          type="button"
                          className="qty-btn"
                          onClick={() => handleAdd(product)}
                          disabled={product.current_stock <= 0}
                        >
                          +
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </section>

        {/* KOLOM KANAN: PESANAN SAAT INI & RINGKASAN PEMBAYARAN */}
        <aside className="card order-panel">
          <div className="order-header">
            <h3>Pesanan Saat Ini</h3>
            <button
              type="button"
              className="icon-btn icon-danger"
              title="Kosongkan keranjang"
              onClick={handleClearCart}
            >
              <img src={iconTrashcan} alt="Kosongkan" className="icon" />
            </button>
          </div>

          <div className="order-list">
            {cart.length === 0 ? (
              <p
                className="subtitle-text"
                style={{ padding: "24px 0", textAlign: "center" }}
              >
                Klik produk di katalog untuk memulai transaksi.
              </p>
            ) : (
              cart.map((item) => (
                <div className="order-item" key={item.id}>
                  <div className="item-info">
                    <strong>{item.name}</strong>
                    <span>{formatRupiah(item.unit_price * item.qty)}</span>
                  </div>
                  <div className="order-item-actions">
                    <button
                      type="button"
                      className="icon-btn icon-danger"
                      title="Hapus item"
                      onClick={() => handleRemoveItem(item.id)}
                    >
                      <img src={iconTrashcan} alt="Hapus" className="icon" />
                    </button>
                    <div className="qty-control">
                      <button
                        type="button"
                        className="qty-btn"
                        onClick={() => handleDecrease(item.id)}
                      >
                        −
                      </button>
                      <span className="qty-value">{item.qty}</span>
                      <button
                        type="button"
                        className="qty-btn"
                        onClick={() => handleAdd(item)}
                      >
                        +
                      </button>
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>

          <div className="payment-summary">
            <p className="summary-title">Ringkasan Pembayaran</p>
            <div className="summary-row">
              <span>Subtotal</span>
              <span>{formatRupiah(subtotal)}</span>
            </div>

            {matchedBundles.map((b) => (
              <div
                key={b.id}
                className="summary-row"
                style={{ color: "#15803d", fontWeight: 700 }}
              >
                <span>Diskon ({b.bundle_name})</span>
                <span>− {formatRupiah(b.discount)}</span>
              </div>
            ))}

            {matchedDiscounts.map((d) => (
              <div
                key={d.id}
                className="summary-row"
                style={{ color: "#15803d", fontWeight: 700 }}
              >
                <span>Diskon ({d.name})</span>
                <span>− {formatRupiah(d.discount)}</span>
              </div>
            ))}

            <hr className="summary-divider" />
            <div className="summary-row total-row">
              <span>Total</span>
              <span>{formatRupiah(total)}</span>
            </div>
            <div className="summary-footer">
              <button
                type="button"
                className="pill-btn btn-save"
                style={{ width: "100%" }}
                onClick={handleSaveOrder}
                disabled={cart.length === 0}
              >
                Simpan Pesanan
              </button>
            </div>
          </div>
        </aside>
      </main>

      {/* POP-UP KONFIRMASI PESANAN TERSIMPAN */}
      {savedOrderSummary && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            backgroundColor: "rgba(53, 43, 36, 0.5)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            zIndex: 1000,
          }}
          onClick={() => setSavedOrderSummary(null)}
        >
          <div
            className="card"
            style={{
              width: "100%",
              maxWidth: "380px",
              padding: "28px",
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
                backgroundColor: "#dcfce7",
                color: "#16a34a",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                fontSize: "24px",
                fontWeight: "bold",
                margin: "0 auto",
              }}
            >
              ✓
            </div>
            <h3 style={{ margin: 0 }}>Pesanan Tersimpan!</h3>
            <div
              style={{
                backgroundColor: "var(--autumn-cream-light)",
                borderRadius: "14px",
                padding: "12px 16px",
                display: "flex",
                flexDirection: "column",
                gap: "6px",
                fontSize: "14px",
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <span>Subtotal</span>
                <span>{formatRupiah(savedOrderSummary.subtotal)}</span>
              </div>
              {savedOrderSummary.totalDiscount > 0 && (
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    color: "#15803d",
                    fontWeight: 700,
                  }}
                >
                  <span>Total Diskon</span>
                  <span>− {formatRupiah(savedOrderSummary.totalDiscount)}</span>
                </div>
              )}
              <hr className="summary-divider" />
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  fontWeight: 800,
                  fontSize: "16px",
                }}
              >
                <span>Total Dibayar</span>
                <span>{formatRupiah(savedOrderSummary.total)}</span>
              </div>
            </div>
            <button
              type="button"
              className="pill-btn btn-save"
              style={{ width: "100%", marginTop: "4px" }}
              onClick={() => setSavedOrderSummary(null)}
            >
              Selesai
            </button>
          </div>
        </div>
      )}
    </Layout>
  );
}
