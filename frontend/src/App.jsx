import { useState, useEffect } from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import Login from "./pages/Login";
import Cashier from "./pages/Cashier";
import Products from "./pages/Products";
import OwnerDashboard from "./pages/OwnerDashboard";
import OwnerTransactions from "./pages/OwnerTransactions";
import OwnerAnalytics from "./pages/OwnerAnalytics";
import {
  INITIAL_PRODUCTS,
  INITIAL_BUNDLES,
  INITIAL_RESTOCK_RECOMMENDATIONS,
  INITIAL_TRANSACTIONS,
} from "./data/mockData";
import { api } from "./services/api";

const INITIAL_DISCOUNT_RECOMMENDATIONS = [
  {
    id: "DSC001",
    sku_barcode: "SKU003",
    product_name: "Cangkir Keramik",
    current_stock: 40,
    normal_price: 12000,
    discount_pct: 15,
    discounted_price: 10200,
    reason:
      "Perputaran stok sedang (pertengahan), cocok untuk promo dorong penjualan.",
    status: "pending_approval",
  },
  {
    id: "DSC002",
    sku_barcode: "SKU011",
    product_name: "Teh Celup 25 pcs",
    current_stock: 22,
    normal_price: 7500,
    discount_pct: 10,
    discounted_price: 6750,
    reason:
      "Stok aman di level menengah; diskon ringan meningkatkan frekuensi beli.",
    status: "pending_approval",
  },
];

function ProtectedRoute({ user, allowedRoles, children }) {
  if (!user) {
    return <Navigate to="/" replace />;
  }
  if (allowedRoles && !allowedRoles.includes(user.role)) {
    const fallback =
      user.role === "cashier"
        ? "/cashier"
        : user.role === "warehouse"
          ? "/products?role=warehouse"
          : "/owner/dashboard";
    return <Navigate to={fallback} replace />;
  }
  return children;
}

export default function App() {
  const [currentUser, setCurrentUser] = useState(() => {
    try {
      const saved = localStorage.getItem("autocuan_user");
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });

  const [products, setProducts] = useState(INITIAL_PRODUCTS);
  const [bundles, setBundles] = useState(() => {
    try {
      const saved = localStorage.getItem("autocuan_bundles");
      return saved ? JSON.parse(saved) : INITIAL_BUNDLES;
    } catch {
      return INITIAL_BUNDLES;
    }
  });

  useEffect(() => {
    try {
      localStorage.setItem("autocuan_bundles", JSON.stringify(bundles));
    } catch {
      // Abaikan jika storage penuh
    }
  }, [bundles]);
  const [discounts, setDiscounts] = useState(() => {
    try {
      const saved = localStorage.getItem("autocuan_discounts");
      return saved ? JSON.parse(saved) : INITIAL_DISCOUNT_RECOMMENDATIONS;
    } catch {
      return INITIAL_DISCOUNT_RECOMMENDATIONS;
    }
  });
  const [restocks, setRestocks] = useState(INITIAL_RESTOCK_RECOMMENDATIONS);
  const [transactions, setTransactions] = useState(INITIAL_TRANSACTIONS);

  const handleLoginSuccess = (session) => {
    setCurrentUser(session);
    localStorage.setItem("autocuan_user", JSON.stringify(session));
  };

  useEffect(() => {
    if (!currentUser?.token) return;

    api
      .getProducts()
      .then((res) => {
        const list = res.data?.products || res.data;
        if (Array.isArray(list) && list.length > 0) {
          setProducts(list);
        }
      })
      .catch((err) =>
        console.warn("Menggunakan data produk cadangan:", err.message),
      );

    api
      .getPendingApprovals()
      .then((res) => {
        if (
          Array.isArray(res.data?.discounts) &&
          res.data.discounts.length > 0
        ) {
          setDiscounts(res.data.discounts);
        }
        if (Array.isArray(res.data?.restocks) && res.data.restocks.length > 0) {
          setRestocks(res.data.restocks);
        }
      })
      .catch(() => {});
    api
      .suggestDiscounts()
      .then((res) => {
        const list = res.data?.discounts;
        if (Array.isArray(list) && list.length > 0) {
          setDiscounts((prev) => {
            const approvedIds = new Set(
              prev.filter((d) => d.status === "approved").map((d) => d.id),
            );
            return list.map((d) =>
              approvedIds.has(d.id) ? { ...d, status: "approved" } : d,
            );
          });
        }
      })
      .catch(() => {});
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
            return activeKeys.includes(key) || b.status === "approved"
              ? { ...b, status: "approved" }
              : b;
          });
          setBundles(merged);
        }
      })
      .catch(() => {});

    api
      .getTransactions()
      .then((res) => {
        const list = res.data?.transactions || res.data;
        if (Array.isArray(list) && list.length > 0) {
          setTransactions(list);
        }
      })
      .catch(() => {});
  }, [currentUser]);

  useEffect(() => {
    try {
      localStorage.setItem("autocuan_discounts", JSON.stringify(discounts));
    } catch {}
  }, [discounts]);

  return (
    <BrowserRouter>
      <Routes>
        <Route
          path="/"
          element={<Login onLoginSuccess={handleLoginSuccess} />}
        />
        <Route
          path="/cashier"
          element={
            <ProtectedRoute user={currentUser} allowedRoles={["cashier"]}>
              <Cashier
                products={products}
                setProducts={setProducts}
                bundles={bundles}
                discounts={discounts}
                setTransactions={setTransactions}
              />
            </ProtectedRoute>
          }
        />
        <Route
          path="/products"
          element={
            <ProtectedRoute
              user={currentUser}
              allowedRoles={["cashier", "warehouse", "owner"]}
            >
              <Products
                products={products}
                setProducts={setProducts}
                currentUser={currentUser}
              />
            </ProtectedRoute>
          }
        />
        <Route
          path="/owner/dashboard"
          element={
            <ProtectedRoute user={currentUser} allowedRoles={["owner"]}>
              <OwnerDashboard
                products={products}
                transactions={transactions}
                bundles={bundles}
              />
            </ProtectedRoute>
          }
        />
        <Route
          path="/owner/transactions"
          element={
            <ProtectedRoute user={currentUser} allowedRoles={["owner"]}>
              <OwnerTransactions transactions={transactions} />
            </ProtectedRoute>
          }
        />
        <Route
          path="/owner/analytics"
          element={
            <ProtectedRoute user={currentUser} allowedRoles={["owner"]}>
              <OwnerAnalytics
                bundles={bundles}
                setBundles={setBundles}
                discounts={discounts}
                setDiscounts={setDiscounts}
                restocks={restocks}
              />
            </ProtectedRoute>
          }
        />
      </Routes>
    </BrowserRouter>
  );
}
