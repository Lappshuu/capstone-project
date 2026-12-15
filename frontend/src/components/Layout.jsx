import { NavLink, useNavigate } from "react-router-dom";
import iconCashier from "../assets/icons--cashier.svg";
import iconProduct from "../assets/icons--product.svg";
import iconReport from "../assets/icons--sales-report.svg";
import iconDashboard from "../assets/icons--dashboard.svg";
import iconAnalytic from "../assets/icons--analytics.svg";
import iconLogout from "../assets/icons--log-out.svg";

export default function Layout({ role = "cashier", children }) {
  const navigate = useNavigate();

  const handleLogoutClick = (e) => {
    e.preventDefault();
    localStorage.removeItem("autocuan_user");
    navigate("/", { replace: true });
    window.location.reload();
  };

  const roleLabels = {
    owner: "Pemilik Toko",
    cashier: "Kasir",
    warehouse: "Admin Gudang",
  };

  const todayFormatted = new Date().toLocaleDateString("id-ID", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });

  const menusByRole = {
    cashier: [
      { label: "Kasir", path: "/cashier", icon: iconCashier },
      { label: "Produk", path: "/products?role=cashier", icon: iconProduct },
    ],
    owner: [
      { label: "Dashboard", path: "/owner/dashboard", icon: iconDashboard },
      { label: "Produk", path: "/products?role=owner", icon: iconProduct },
      { label: "Transaksi", path: "/owner/transactions", icon: iconReport },
      { label: "Analitik AI", path: "/owner/analytics", icon: iconAnalytic },
    ],
    warehouse: [],
  };

  const menus = menusByRole[role] || [];

  return (
    <div className={`app-shell role-${role}`}>
      <header className="bar">
        <h1>AutoCuan</h1>
        <div className="header-content">
          {role === "warehouse" && (
            <a
              href="/"
              onClick={handleLogoutClick}
              className="topbar-logout-btn"
            >
              <img src={iconLogout} alt="keluar" className="icon" />
              <span>Keluar</span>
            </a>
          )}
          <span className="badge">{todayFormatted}</span>
          <span className="badge">
            Masuk sebagai {roleLabels[role] || role}
          </span>
        </div>
      </header>

      <div className="container">
        {menus.length > 0 && (
          <aside className="sidebar">
            <div className="menu">
              <h3>Menu Utama</h3>
              {menus.map((item) => (
                <NavLink
                  key={item.label}
                  to={item.path}
                  className={({ isActive }) =>
                    `menu-button ${isActive ? "active" : ""}`
                  }
                >
                  <img src={item.icon} alt={item.label} className="icon" />
                  <span>{item.label}</span>
                </NavLink>
              ))}
            </div>

            <div className="logout-section">
              <a href="/" onClick={handleLogoutClick} className="menu-button">
                <img src={iconLogout} alt="keluar" className="icon" />
                <span>Keluar</span>
              </a>
            </div>
          </aside>
        )}

        {children}
      </div>
    </div>
  );
}
