"""Intent routing for the AI Warung Copilot.

Setiap intent diarahkan ke alur/konteks yang berbeda, bukan hanya ke kalimat
prompt yang berbeda. Routing ini sengaja tidak memakai vector database/RAG:
konteks dibangun langsung dari data operasional yang sudah dimuat (katalog,
laporan penjualan, forecast, restock) dan dari log eskalasi keluhan.
"""

from __future__ import annotations

import threading
from datetime import datetime, timezone
from typing import Any

import pandas as pd

# Nama route yang dipakai di response API.
PRODUCT_CATALOG = "product_catalog"
RESTOCK_PRIORITY = "restock_priority"
SALES_REPORT = "sales_report"
PROMO_GENERATOR = "promo_generator"
OWNER_ESCALATION = "owner_escalation"
GENERAL = "general"
REFUSAL = "refusal"

ROUTE_LABELS = {
    PRODUCT_CATALOG: "Katalog produk & harga",
    RESTOCK_PRIORITY: "Prioritas stok & restock",
    SALES_REPORT: "Laporan penjualan",
    PROMO_GENERATOR: "Generator draf promo",
    OWNER_ESCALATION: "Eskalasi keluhan ke pemilik",
    GENERAL: "Percakapan umum",
    REFUSAL: "Penolakan di luar konteks",
}

INTENT_ROUTES = {
    "tanya_produk": PRODUCT_CATALOG,
    "tanya_stok_restock": RESTOCK_PRIORITY,
    "tanya_rekomendasi": RESTOCK_PRIORITY,
    "tanya_laporan_penjualan": SALES_REPORT,
    "tanya_produk_promo": PROMO_GENERATOR,
    "keluhan": OWNER_ESCALATION,
    "tanya_umum": GENERAL,
    "di_luar_konteks": REFUSAL,
}


def route_for_intent(intent: str | None) -> str:
    """Kembalikan route untuk sebuah intent; intent tak dikenal masuk ke general."""
    return INTENT_ROUTES.get(str(intent or "").strip(), GENERAL)


def route_label(route: str) -> str:
    return ROUTE_LABELS.get(route, ROUTE_LABELS[GENERAL])


def _format_rupiah(value: Any) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "-"
    if not pd.notna(number):
        return "-"
    return f"Rp{number:,.0f}".replace(",", ".")


def _catalog_frame(df: pd.DataFrame) -> pd.DataFrame:
    columns = [c for c in ["sku_id", "nama_produk", "kategori", "satuan", "harga_jual", "perputaran"] if c in df.columns]
    if not columns or "sku_id" not in columns:
        return pd.DataFrame(columns=columns)
    return df.drop_duplicates("sku_id")[columns].sort_values("sku_id")


def build_product_context(df: pd.DataFrame) -> str:
    """Konteks katalog produk untuk intent ``tanya_produk``."""
    catalog = _catalog_frame(df)
    lines = [f"katalog_produk: jumlah_sku={len(catalog)}"]
    for row in catalog.itertuples(index=False):
        lines.append(
            "- "
            f"{getattr(row, 'sku_id', '-')}: "
            f"nama={getattr(row, 'nama_produk', '-')}, "
            f"kategori={getattr(row, 'kategori', '-')}, "
            f"satuan={getattr(row, 'satuan', '-')}, "
            f"harga_jual={_format_rupiah(getattr(row, 'harga_jual', None))}, "
            f"perputaran={getattr(row, 'perputaran', '-')}"
        )
    if not len(catalog):
        lines.append("- data katalog tidak tersedia")
    return "\n".join(lines)


def build_sales_report_context(df: pd.DataFrame, window_days: int = 7) -> str:
    """Konteks laporan penjualan untuk intent ``tanya_laporan_penjualan``."""
    if df.empty or "tanggal" not in df.columns:
        return "laporan_penjualan:\n- data penjualan tidak tersedia"

    working = df.copy()
    working["tanggal"] = pd.to_datetime(working["tanggal"])
    max_date = working["tanggal"].max()
    start_date = max_date - pd.Timedelta(days=max(1, window_days) - 1)
    window = working[working["tanggal"] >= start_date]

    total_units = float(working.get("terjual", pd.Series(dtype=float)).fillna(0).sum())
    window_units = float(window.get("terjual", pd.Series(dtype=float)).fillna(0).sum())
    revenue = 0.0
    window_revenue = 0.0
    if "harga_jual" in working.columns and "terjual" in working.columns:
        revenue = float((working["terjual"].fillna(0) * working["harga_jual"].fillna(0)).sum())
        window_revenue = float((window["terjual"].fillna(0) * window["harga_jual"].fillna(0)).sum())

    lines = [
        "laporan_penjualan:",
        f"periode_data={working['tanggal'].min().date()}..{max_date.date()}",
        f"total_terjual_semua={total_units:.0f} unit",
        f"estimasi_omzet_semua={_format_rupiah(revenue)}",
        (
            f"{window_days}_hari_terakhir: "
            f"periode={start_date.date()}..{max_date.date()} "
            f"total_terjual={window_units:.0f} unit "
            f"estimasi_omzet={_format_rupiah(window_revenue)}"
        ),
    ]

    if "stockout" in window.columns:
        lines.append(f"hari_stockout_{window_days}h={int(window['stockout'].fillna(0).sum())}")

    if "terjual" in window.columns and "sku_id" in window.columns:
        grouped = (
            window.groupby("sku_id", as_index=False)
            .agg(unit=("terjual", "sum"))
            .sort_values("unit", ascending=False)
            .head(10)
        )
        names = {}
        if {"sku_id", "nama_produk"}.issubset(window.columns):
            names = window.drop_duplicates("sku_id").set_index("sku_id")["nama_produk"].to_dict()
        lines.append(f"top_sku_{window_days}h:")
        for row in grouped.itertuples(index=False):
            lines.append(
                f"- {row.sku_id}: nama={names.get(row.sku_id, '-')}, unit={float(row.unit):.0f}"
            )
    return "\n".join(lines)


def build_promo_context(df: pd.DataFrame, window_days: int = 7) -> str:
    """Konteks untuk intent ``tanya_produk_promo``: produk laris + harga."""
    if df.empty or "tanggal" not in df.columns:
        return "promo_basis:\n- data produk tidak tersedia"

    working = df.copy()
    working["tanggal"] = pd.to_datetime(working["tanggal"])
    max_date = working["tanggal"].max()
    window = working[working["tanggal"] >= max_date - pd.Timedelta(days=max(1, window_days) - 1)]

    lines = [
        "promo_basis:",
        f"periode_penjualan={window['tanggal'].min().date()}..{max_date.date()}",
        "aturan=gunakan hanya nama produk, harga, dan angka pada konteks; jangan mengarang diskon.",
    ]

    if {"sku_id", "terjual"}.issubset(window.columns):
        grouped = (
            window.groupby("sku_id", as_index=False)
            .agg(unit=("terjual", "sum"))
            .sort_values("unit", ascending=False)
            .head(8)
        )
        info = _catalog_frame(working).set_index("sku_id") if "sku_id" in working.columns else pd.DataFrame()
        lines.append("produk_terlaris:")
        for row in grouped.itertuples(index=False):
            detail = info.loc[row.sku_id] if not info.empty and row.sku_id in info.index else None
            if detail is None:
                lines.append(f"- {row.sku_id}: unit={float(row.unit):.0f}")
            else:
                lines.append(
                    "- "
                    f"{row.sku_id}: nama={detail.get('nama_produk', '-')}, "
                    f"harga_jual={_format_rupiah(detail.get('harga_jual'))}, "
                    f"kategori={detail.get('kategori', '-')}, "
                    f"unit_{window_days}h={float(row.unit):.0f}"
                )
    return "\n".join(lines)


# --- Log eskalasi keluhan -------------------------------------------------

_ESCALATION_LOCK = threading.Lock()
_ESCALATIONS: list[dict[str, Any]] = []
_ESCALATION_COUNTER = 0
_ESCALATION_MAX_ROWS = 200


def record_escalation(message: str, user_role: str | None = None) -> dict[str, Any]:
    """Catat keluhan sebagai tiket dan tandai diteruskan ke pemilik toko."""
    global _ESCALATION_COUNTER
    with _ESCALATION_LOCK:
        _ESCALATION_COUNTER += 1
        record = {
            "ticket_id": f"KEL-{_ESCALATION_COUNTER:04d}",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "user_role": (str(user_role).strip()[:50] if user_role else "tidak disebutkan"),
            "message": str(message or "").strip()[:1000],
            "assigned_to": "pemilik_toko",
            "status": "open",
        }
        _ESCALATIONS.append(record)
        if len(_ESCALATIONS) > _ESCALATION_MAX_ROWS:
            del _ESCALATIONS[: len(_ESCALATIONS) - _ESCALATION_MAX_ROWS]
        return dict(record)


def list_escalations(limit: int = 20) -> list[dict[str, Any]]:
    with _ESCALATION_LOCK:
        return [dict(item) for item in _ESCALATIONS[-max(1, int(limit)) :]]


def clear_escalations() -> None:
    global _ESCALATION_COUNTER
    with _ESCALATION_LOCK:
        _ESCALATIONS.clear()
        _ESCALATION_COUNTER = 0


def build_escalation_context(record: dict[str, Any]) -> str:
    return "\n".join(
        [
            "eskalasi_pemilik:",
            f"ticket_id={record.get('ticket_id')}",
            f"waktu={record.get('created_at')}",
            "diteruskan_ke=pemilik_toko",
            f"status={record.get('status')}",
            f"pesan_pelanggan={record.get('message')}",
        ]
    )
