import { useState, useEffect } from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import Login from "./pages/Login";
import Cashier from "./pages/Cashier";
import Products from "./pages/Products";
import OwnerDashboard from "./pages/OwnerDashboard";
import OwnerTransactions from "./pages/OwnerTransactions";
import OwnerAnalytics from "./pages/OwnerAnalytics";
import { api } from "./services/api";

function readCache(key, fallback = []) {
  try {
    const saved = localStorage.getItem(key);
    return saved ? JSON.parse(saved) : fallback;
  } catch {
    return fallback;
  }
}

function saveCache(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Abaikan jika storage penuh
  }
}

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
  const [currentUser, setCurrentUser] = useState(() =>
    readCache("autocuan_user", null),
  );

  // Gunakan cache data asli terakhir dari Neon (bukan data dummy)
  const [products, setProducts] = useState(() =>
    readCache("autocuan_products", []),
  );
  const [bundles, setBundles] = useState(() =>
    readCache("autocuan_bundles", []),
  );
  const [discounts, setDiscounts] = useState(() =>
    readCache("autocuan_discounts", []),
  );
  const [restocks, setRestocks] = useState(() =>
    readCache("autocuan_restocks", []),
  );
  const [transactions, setTransactions] = useState(() =>
    readCache("autocuan_transactions", []),
  );

  const handleLoginSuccess = (session) => {
    setCurrentUser(session);
    saveCache("autocuan_user", session);
  };

  useEffect(() => {
    if (!currentUser?.token) return;

    // Semua fetch berjalan paralel tanpa saling menahan
    api
      .getProducts()
      .then((res) => {
        const list = res.data?.products || res.data;
        if (Array.isArray(list)) {
          setProducts(list);
          saveCache("autocuan_products", list);
        }
      })
      .catch((err) => console.error("Gagal memuat produk:", err.message));

    api
      .getPendingApprovals()
      .then((res) => {
        if (Array.isArray(res.data?.restocks)) {
          setRestocks(res.data.restocks);
          saveCache("autocuan_restocks", res.data.restocks);
        }
        if (
          Array.isArray(res.data?.discounts) &&
          res.data.discounts.length > 0
        ) {
          setDiscounts(res.data.discounts);
          saveCache("autocuan_discounts", res.data.discounts);
        }
      })
      .catch((err) => console.error("Gagal memuat approvals:", err.message));

    api
      .suggestDiscounts()
      .then((res) => {
        const list = res.data?.discounts;
        if (Array.isArray(list)) {
          // Murni mengikuti status dari database Neon
          setDiscounts(list);
          saveCache("autocuan_discounts", list);
        }
      })
      .catch((err) => console.error("Gagal memuat diskon AI:", err.message));

    api
      .getLatestBundles()
      .then((res) => {
        const latest =
          res.data?.bundles || (Array.isArray(res.data) ? res.data : null);
        if (Array.isArray(latest)) {
          setBundles(latest);
          saveCache("autocuan_bundles", latest);
        }
      })
      .catch((err) => console.error("Gagal memuat bundel AI:", err.message));

    api
      .getTransactions()
      .then((res) => {
        const list = res.data?.transactions || res.data;
        if (Array.isArray(list)) {
          setTransactions(list);
          saveCache("autocuan_transactions", list);
        }
      })
      .catch((err) => console.error("Gagal memuat transaksi:", err.message));
  }, [currentUser]);

  // Sinkronkan cache lokal saat state berubah (mis. setelah Owner approve atau Kasir checkout)
  useEffect(() => saveCache("autocuan_products", products), [products]);
  useEffect(() => saveCache("autocuan_bundles", bundles), [bundles]);
  useEffect(() => saveCache("autocuan_discounts", discounts), [discounts]);
  useEffect(
    () => saveCache("autocuan_transactions", transactions),
    [transactions],
  );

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
