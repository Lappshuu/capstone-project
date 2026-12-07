import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BASE_DIR / ".env")

DATA_DIR = Path(os.getenv("DATA_DIR", BASE_DIR / "data"))
PROCESSED_DATA = Path(os.getenv("PROCESSED_DATA", DATA_DIR / "processed" / "data_model_v3.csv"))
MODELS_DIR = Path(os.getenv("MODELS_DIR", BASE_DIR / "models"))

RAW_FILES = {
    "stok": Path(os.getenv("STOK_CSV", DATA_DIR / "stok_harian_V3.csv")),
    "produk": Path(os.getenv("PRODUK_CSV", DATA_DIR / "produk_V3.csv")),
    "kalender": Path(os.getenv("KALENDER_CSV", DATA_DIR / "kalender_V3.csv")),
    "transaksi": Path(os.getenv("TRANSAKSI_CSV", DATA_DIR / "transaksi_V3.csv")),
}
HOLIDAYS_FILE = Path(os.getenv("HOLIDAYS_CSV", DATA_DIR / "libur_nasional.csv"))

FITUR = [
    "hari",
    "akhir_pekan",
    "awal_bulan",
    "libur_nasional",
    "lag1",
    "lag7",
    "mean7",
    "stockout_kemarin",
]
REGRESSORS = ["akhir_pekan", "awal_bulan", "libur_nasional"]
TARGET = "terjual"
BATAS_TEST = os.getenv("BATAS_TEST", "2026-11-16")
TEST_END = os.getenv("TEST_END", "2026-11-29")
SAFETY_K = float(os.getenv("SAFETY_K", "1.5"))
MODEL_VERSION = os.getenv("MODEL_VERSION", "").strip()
API_KEY = os.getenv("API_KEY", "").strip()
REQUIRE_API_KEY = os.getenv("REQUIRE_API_KEY", "0") == "1"
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
GEMINI_TIMEOUT_SECONDS = float(os.getenv("GEMINI_TIMEOUT_SECONDS", "30"))
GEMINI_MAX_RETRIES = int(os.getenv("GEMINI_MAX_RETRIES", "2"))
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
MAX_DAYS = int(os.getenv("MAX_DAYS", "14"))
RESTOCK_MAX_DAYS = int(os.getenv("RESTOCK_MAX_DAYS", "30"))
INCLUDE_DEAD_SKU = os.getenv("INCLUDE_DEAD_SKU", "0") == "1"
MAX_INCOMING_SKUS = int(os.getenv("MAX_INCOMING_SKUS", "100"))
MAX_INCOMING_DATES_PER_SKU = int(os.getenv("MAX_INCOMING_DATES_PER_SKU", "60"))
MAX_INCOMING_ENTRIES = int(os.getenv("MAX_INCOMING_ENTRIES", "2000"))
def _restock_tuning_path():
    return Path(os.getenv("RESTOCK_TUNING_FILE", MODELS_DIR / "restock_tuning.json"))


def _load_restock_tuning():
    path = _restock_tuning_path()
    if not path.exists():
        return {}
    try:
        import json

        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    cfg = payload.get("selected_config") or {}
    if not isinstance(cfg, dict):
        return {}
    return cfg


RESTOCK_TUNING_FILE = _restock_tuning_path()
_RESTOCK_TUNING = _load_restock_tuning()
RESTOCK_RISK_FACTOR = float(os.getenv("RESTOCK_RISK_FACTOR", str(_RESTOCK_TUNING.get("risk_factor", "1.4"))))
RESTOCK_RISK_Q = float(os.getenv("RESTOCK_RISK_Q", str(_RESTOCK_TUNING.get("risk_q", "0.5"))))
RESTOCK_RISK_BUFFER = float(os.getenv("RESTOCK_RISK_BUFFER", str(_RESTOCK_TUNING.get("risk_buffer", "0.0"))))
RESTOCK_ALERT_WINDOW_DAYS = int(os.getenv("RESTOCK_ALERT_WINDOW_DAYS", str(_RESTOCK_TUNING.get("alert_window_days", "1"))))
USE_DEMAND_ADJUSTED = os.getenv("USE_DEMAND_ADJUSTED", "1") == "1"
DEMAND_ADJUST_METHOD = os.getenv("DEMAND_ADJUST_METHOD", "recent_non_stockout").strip().lower()
DEMAND_ADJUST_WINDOW = int(os.getenv("DEMAND_ADJUST_WINDOW", "7"))

