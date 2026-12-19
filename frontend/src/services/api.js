const BASE_URL =
  import.meta.env.VITE_API_BASE_URL ||
  "https://capstone-project-backend-express.vercel.app/api/v1";

async function request(endpoint, options = {}) {
  const saved = localStorage.getItem("autocuan_user");
  const token = saved ? JSON.parse(saved)?.token : null;

  const res = await fetch(`${BASE_URL}${endpoint}`, {
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers,
    },
    ...options,
  });
  const json = await res.json();
  if (!res.ok) throw new Error(json.message || "Terjadi kesalahan pada server");
  return json;
}
export const api = {
  // Autentikasi
  login: (credentials) =>
    request("/auth/login", {
      method: "POST",
      body: JSON.stringify(credentials),
    }),

  // Produk & Stok
  getProducts: () => request("/products"),
  createProduct: (payload) =>
    request("/products", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateProduct: (id, payload) =>
    request(`/products/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteProduct: (id) =>
    request(`/products/${id}`, {
      method: "DELETE",
    }),
  updateStock: (id, current_stock) =>
    request(`/products/${id}/stock`, {
      method: "PATCH",
      body: JSON.stringify({ current_stock }),
    }),

  // Transaksi (POS)
  getTransactions: () => request("/transactions"),
  createTransaction: (payload) =>
    request("/transactions", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getLatestBundles: () =>
    request("/ai/bundle-suggest/latest", { cache: "no-store" }),

  // Approval Bundel & Restock (Owner)
  getPendingApprovals: () => request("/approvals/pending"),
  updateApproval: (type, id, status) =>
    request(`/approvals/${type}/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),

  // AI Gateway (Express -> FastAPI)
  predictRestock: (product_id, horizon_days = 7) =>
    request("/ai/stock-forecast", {
      method: "POST",
      body: JSON.stringify({ product_id, horizon_days }),
    }),
  suggestBundles: (min_margin_pct = 10) =>
    request("/ai/bundle-suggest", {
      method: "POST",
      body: JSON.stringify({ min_margin_pct }),
    }),
  askCopilot: (user_role, prompt) =>
    request("/ai/copilot", {
      method: "POST",
      body: JSON.stringify({ user_role, prompt }),
    }),
  suggestDiscounts: () =>
    request("/ai/discount-suggest", {
      method: "POST",
    }),
};
