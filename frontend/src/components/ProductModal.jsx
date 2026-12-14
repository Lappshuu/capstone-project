import { useState } from "react";
import { formatRupiah } from "../utils/format";

export default function ProductModal({
  isOpen,
  mode,
  product,
  onClose,
  onSave,
}) {
  // State Gudang (Tambah / Restock)
  const [skuBarcode, setSkuBarcode] = useState(product?.sku_barcode || "");
  const [name, setName] = useState(product?.name || "");
  const [category, setCategory] = useState(product?.category || "sembako");
  const [purchaseUnit, setPurchaseUnit] = useState("pcs");
  const [buyPriceInput, setBuyPriceInput] = useState(
    mode === "add" ? "" : String(product?.cost_price || ""),
  );
  const [qtyInput, setQtyInput] = useState("");
  const [pcsPerDus, setPcsPerDus] = useState("12");
  const [expDate, setExpDate] = useState(
    product?.expDate && product.expDate !== "-" ? product.expDate : "",
  );

  // State Owner (Sinkron 2 arah sebagai string agar tidak ada angka 0 nyangkut)
  const costPerPcs = Number(product?.cost_price || 0);
  const initialSell =
    product && Number(product.unit_price) > 0
      ? Number(product.unit_price)
      : costPerPcs + 500;

  const [sellPrice, setSellPrice] = useState(String(initialSell));
  const [profitAmount, setProfitAmount] = useState(
    String(Math.max(0, initialSell - costPerPcs)),
  );

  const handleSellPriceChange = (val) => {
    const cleaned = val.replace(/^0+(?=\d)/, "");
    setSellPrice(cleaned);
    if (cleaned === "") {
      setProfitAmount("");
      return;
    }
    const newSell = Math.max(0, Number(cleaned) || 0);
    setProfitAmount(String(Math.max(0, newSell - costPerPcs)));
  };

  const handleProfitChange = (val) => {
    const cleaned = val.replace(/^0+(?=\d)/, "");
    setProfitAmount(cleaned);
    if (cleaned === "") {
      setSellPrice("");
      return;
    }
    const newProfit = Math.max(0, Number(cleaned) || 0);
    setSellPrice(String(costPerPcs + newProfit));
  };

  if (!isOpen) return null;

  // Kalkulasi otomatis untuk Gudang
  const calculatedTotalPcs =
    purchaseUnit === "dus"
      ? Number(qtyInput || 0) * Math.max(1, Number(pcsPerDus || 1))
      : Number(qtyInput || 0);

  const calculatedCostPerPcs =
    purchaseUnit === "dus"
      ? Math.round(
          Number(buyPriceInput || 0) / Math.max(1, Number(pcsPerDus || 1)),
        )
      : Number(buyPriceInput || 0);

  // Kalkulasi otomatis untuk Owner
  const finalUnitPrice = Number(sellPrice || 0);
  const effectiveMarginPct =
    finalUnitPrice > 0
      ? (((finalUnitPrice - costPerPcs) / finalUnitPrice) * 100).toFixed(1)
      : "0.0";

  const titles = {
    add: "Tambah Produk Baru (Gudang)",
    restock: `Restock Barang — ${product?.name || ""}`,
    pricing: `Atur Harga Jual & Keuntungan — ${product?.name || ""}`,
  };

  const handleSubmit = (e) => {
    e.preventDefault();

    if (mode === "add") {
      onSave("add", {
        sku_barcode: skuBarcode.trim(),
        name: name.trim(),
        category,
        cost_price: calculatedCostPerPcs,
        unit_price: 0,
        current_stock: calculatedTotalPcs,
        expDate: expDate || "-",
      });
    } else if (mode === "restock") {
      onSave("restock", {
        id: product.id,
        added_stock: calculatedTotalPcs,
        cost_price:
          Number(buyPriceInput) > 0 ? calculatedCostPerPcs : product.cost_price,
        expDate: expDate || product.expDate || "-",
      });
    } else if (mode === "pricing") {
      onSave("pricing", {
        id: product.id,
        unit_price: finalUnitPrice,
      });
    }

    onClose();
  };

  return (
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
      onClick={onClose}
    >
      <div
        className="card"
        style={{
          width: "100%",
          maxWidth: "460px",
          padding: "24px",
          maxHeight: "90vh",
          overflowY: "auto",
        }}
        onClick={(e) => e.stopPropagation()}
      >
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            marginBottom: "16px",
            paddingBottom: "12px",
            borderBottom: "1px solid var(--border-subtle)",
          }}
        >
          <h3 style={{ margin: 0, fontSize: "17px" }}>{titles[mode]}</h3>
          <button type="button" className="icon-btn" onClick={onClose}>
            ✕
          </button>
        </div>

        <form
          onSubmit={handleSubmit}
          style={{ display: "flex", flexDirection: "column", gap: "14px" }}
        >
          {/* FORM GUDANG: TAMBAH PRODUK BARU */}
          {mode === "add" && (
            <>
              <div style={{ display: "flex", gap: "10px" }}>
                <label
                  style={{
                    flex: 1,
                    display: "flex",
                    flexDirection: "column",
                    gap: "4px",
                    fontSize: "13.5px",
                    fontWeight: 600,
                  }}
                >
                  Kode SKU / Barcode
                  <input
                    type="text"
                    className="search-pill full"
                    placeholder="Contoh: SKU031"
                    value={skuBarcode}
                    onChange={(e) => setSkuBarcode(e.target.value)}
                    required
                  />
                </label>

                <label
                  style={{
                    flex: 1,
                    display: "flex",
                    flexDirection: "column",
                    gap: "4px",
                    fontSize: "13.5px",
                    fontWeight: 600,
                  }}
                >
                  Kategori
                  <select
                    className="search-pill full"
                    value={category}
                    onChange={(e) => setCategory(e.target.value)}
                  >
                    <option value="sembako">Sembako</option>
                    <option value="minuman">Minuman</option>
                    <option value="camilan">Camilan</option>
                    <option value="bumbu">Bumbu</option>
                    <option value="mi instan">Mi Instan</option>
                    <option value="rumah tangga">Rumah Tangga</option>
                  </select>
                </label>
              </div>

              <label
                style={{
                  display: "flex",
                  flexDirection: "column",
                  gap: "4px",
                  fontSize: "13.5px",
                  fontWeight: 600,
                }}
              >
                Nama Produk
                <input
                  type="text"
                  className="search-pill full"
                  placeholder="Contoh: Beng - Beng 20g"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  required
                />
              </label>
            </>
          )}

          {/* FORM GUDANG: SATUAN BELI, HARGA BELI, KUANTITAS & KEDALUWARSA */}
          {(mode === "add" || mode === "restock") && (
            <>
              <div
                style={{
                  display: "flex",
                  gap: "8px",
                  backgroundColor: "var(--bg-page)",
                  padding: "4px",
                  borderRadius: "12px",
                  border: "1px solid var(--border-subtle)",
                }}
              >
                <button
                  type="button"
                  className={`pill-btn ${purchaseUnit === "pcs" ? "primary-btn" : ""}`}
                  style={{ flex: 1, height: "34px", border: "none" }}
                  onClick={() => setPurchaseUnit("pcs")}
                >
                  Input per Pcs
                </button>
                <button
                  type="button"
                  className={`pill-btn ${purchaseUnit === "dus" ? "primary-btn" : ""}`}
                  style={{ flex: 1, height: "34px", border: "none" }}
                  onClick={() => setPurchaseUnit("dus")}
                >
                  Input per Dus / Karton
                </button>
              </div>

              {purchaseUnit === "dus" && (
                <label
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    gap: "4px",
                    fontSize: "13.5px",
                    fontWeight: 600,
                  }}
                >
                  Isi per 1 Dus (Pcs)
                  <input
                    type="number"
                    className="search-pill full"
                    value={pcsPerDus}
                    onChange={(e) => setPcsPerDus(e.target.value)}
                    min="1"
                    required
                  />
                </label>
              )}

              <div style={{ display: "flex", gap: "10px" }}>
                <label
                  style={{
                    flex: 1,
                    display: "flex",
                    flexDirection: "column",
                    gap: "4px",
                    fontSize: "13.5px",
                    fontWeight: 600,
                  }}
                >
                  {purchaseUnit === "dus"
                    ? "Harga Beli per Dus (Rp)"
                    : "Harga Beli per Pcs (Rp)"}
                  <input
                    type="number"
                    className="search-pill full"
                    value={buyPriceInput}
                    onChange={(e) => setBuyPriceInput(e.target.value)}
                    min="0"
                    required={mode === "add"}
                  />
                </label>

                <label
                  style={{
                    flex: 1,
                    display: "flex",
                    flexDirection: "column",
                    gap: "4px",
                    fontSize: "13.5px",
                    fontWeight: 600,
                  }}
                >
                  {purchaseUnit === "dus"
                    ? "Jumlah Dus Masuk"
                    : "Kuantitas Masuk (Pcs)"}
                  <input
                    type="number"
                    className="search-pill full"
                    value={qtyInput}
                    onChange={(e) => setQtyInput(e.target.value)}
                    min="1"
                    required
                  />
                </label>
              </div>

              <div
                style={{
                  backgroundColor: "var(--autumn-aqua-soft)",
                  padding: "10px 14px",
                  borderRadius: "12px",
                  fontSize: "13px",
                }}
              >
                Konversi Sistem (untuk Kasir & AI):{" "}
                <strong>+{calculatedTotalPcs} pcs</strong> • Modal satuan:{" "}
                <strong>{formatRupiah(calculatedCostPerPcs)} / pcs</strong>
              </div>

              <label
                style={{
                  display: "flex",
                  flexDirection: "column",
                  gap: "4px",
                  fontSize: "13.5px",
                  fontWeight: 600,
                }}
              >
                Tanggal Kedaluwarsa
                <input
                  type="date"
                  className="search-pill full"
                  value={expDate}
                  onChange={(e) => setExpDate(e.target.value)}
                />
              </label>
            </>
          )}

          {/* FORM OWNER: ATUR HARGA JUAL + KEUNTUNGAN */}
          {mode === "pricing" && (
            <>
              <div
                style={{
                  backgroundColor: "var(--bg-page)",
                  padding: "12px 14px",
                  borderRadius: "12px",
                  border: "1px solid var(--border-subtle)",
                  fontSize: "13.5px",
                }}
              >
                Harga Beli (Modal Gudang):{" "}
                <strong>{formatRupiah(costPerPcs)} / pcs</strong>
              </div>

              <label
                style={{
                  display: "flex",
                  flexDirection: "column",
                  gap: "4px",
                  fontSize: "13.5px",
                  fontWeight: 600,
                }}
              >
                Harga Jual per Pcs (Rp)
                <input
                  type="number"
                  className="search-pill full"
                  value={sellPrice}
                  onChange={(e) => handleSellPriceChange(e.target.value)}
                  min="0"
                  required
                />
              </label>

              <label
                style={{
                  display: "flex",
                  flexDirection: "column",
                  gap: "4px",
                  fontSize: "13.5px",
                  fontWeight: 600,
                }}
              >
                Keuntungan yang Diambil per Pcs (Rp)
                <input
                  type="number"
                  className="search-pill full"
                  value={profitAmount}
                  onChange={(e) => handleProfitChange(e.target.value)}
                  min="0"
                  placeholder="Contoh: 500"
                  required
                />
              </label>

              <div
                style={{
                  backgroundColor: "var(--autumn-cream-light)",
                  border: "1px solid var(--border-subtle)",
                  padding: "12px 14px",
                  borderRadius: "12px",
                  display: "flex",
                  flexDirection: "column",
                  gap: "4px",
                  fontSize: "13.5px",
                }}
              >
                <div
                  style={{ display: "flex", justifyContent: "space-between" }}
                >
                  <span>Harga Jual Final di Kasir:</span>
                  <strong style={{ fontSize: "15px" }}>
                    {formatRupiah(finalUnitPrice)} / pcs
                  </strong>
                </div>
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    fontSize: "12.5px",
                  }}
                >
                  <span>Margin untuk Model AI:</span>
                  <strong>
                    {effectiveMarginPct}% (
                    {formatRupiah(Math.max(0, finalUnitPrice - costPerPcs))}
                    /pcs)
                  </strong>
                </div>
              </div>
            </>
          )}

          <div
            style={{
              display: "flex",
              justifyContent: "flex-end",
              gap: "8px",
              marginTop: "6px",
            }}
          >
            <button type="button" className="pill-btn" onClick={onClose}>
              Batal
            </button>
            <button type="submit" className="pill-btn btn-save">
              {mode === "restock" ? "Simpan Stok" : "Simpan"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
