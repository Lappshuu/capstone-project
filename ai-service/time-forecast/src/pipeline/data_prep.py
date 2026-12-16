from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.config import (
    BATAS_TEST,
    DEMAND_ADJUST_METHOD,
    DEMAND_ADJUST_WINDOW,
    FITUR,
    INCLUDE_DEAD_SKU,
    PROCESSED_DATA,
    RAW_FILES,
    TARGET,
    TEST_END,
)

REQUIRED_STOK = {"tanggal", "sku_id", "stok_awal", "stok_masuk", "terjual", "stok_akhir", "stockout"}
REQUIRED_PRODUK = {"sku_id", "perputaran"}
REQUIRED_KAL = {"tanggal", "hari", "akhir_pekan", "awal_bulan", "libur_nasional"}


def _require_cols(df: pd.DataFrame, required: set[str], name: str) -> None:
    missing = sorted(required - set(df.columns))
    if missing:
        raise ValueError(f"{name} missing columns: {missing}")


def load_raw():
    paths = RAW_FILES
    for key, path in paths.items():
        if not path.exists():
            raise FileNotFoundError(f"Missing raw file '{key}': {path}")
    stok = pd.read_csv(paths["stok"], parse_dates=["tanggal"])
    produk = pd.read_csv(paths["produk"])
    kal = pd.read_csv(paths["kalender"], parse_dates=["tanggal"])
    trx_path = paths["transaksi"]
    trx = pd.read_csv(trx_path, parse_dates=["tanggal"]) if trx_path.exists() else pd.DataFrame()
    _require_cols(stok, REQUIRED_STOK, "stok")
    _require_cols(produk, REQUIRED_PRODUK, "produk")
    _require_cols(kal, REQUIRED_KAL, "kalender")
    return stok, produk, kal, trx


def _coerce_numeric(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    for c in cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def adjust_demand(df: pd.DataFrame, method: str | None = None, window: int | None = None) -> pd.DataFrame:
    method = (method or DEMAND_ADJUST_METHOD).lower()
    window = int(window or DEMAND_ADJUST_WINDOW)
    if method not in {"observed", "recent_non_stockout"}:
        raise ValueError(f"Unsupported DEMAND_ADJUST_METHOD: {method}")
    out = df.copy()
    out["demand_observed"] = pd.to_numeric(out[TARGET], errors="coerce").fillna(0).clip(lower=0)
    out["demand_adjusted"] = out["demand_observed"]
    if method == "observed":
        return out
    stockout_mask = pd.to_numeric(out["stockout"], errors="coerce").fillna(0).astype(int) == 1
    if not stockout_mask.any():
        return out
    observed_non_stockout = out[TARGET].astype(float).where(~stockout_mask)
    baseline = observed_non_stockout.groupby(out["sku_id"]).transform(
        lambda s: s.shift(1).rolling(window, min_periods=1).mean()
    )
    baseline = baseline.fillna(0).clip(lower=0)
    candidates = pd.concat(
        [out.loc[stockout_mask, "demand_observed"], baseline.loc[stockout_mask]],
        axis=1,
    )
    out.loc[stockout_mask, "demand_adjusted"] = candidates.max(axis=1)
    return out


def build_dataset(include_dead: bool | None = None):
    include_dead = INCLUDE_DEAD_SKU if include_dead is None else include_dead
    stok, produk, kal, _ = load_raw()
    stok = _coerce_numeric(stok.copy(), ["stok_awal", "stok_masuk", "terjual", "stok_akhir", "stockout"])
    kal = kal.copy()
    kal["tanggal"] = pd.to_datetime(kal["tanggal"], errors="coerce")
    stok["tanggal"] = pd.to_datetime(stok["tanggal"], errors="coerce")

    df = (
        stok.merge(produk, on="sku_id", how="left")
        .merge(kal, on="tanggal", how="left", suffixes=("", "_kal"))
        .sort_values(["sku_id", "tanggal"])
        .reset_index(drop=True)
    )

    if df["perputaran"].isna().any():
        missing_sku = sorted(df.loc[df["perputaran"].isna(), "sku_id"].unique().tolist())
        df = df[df["perputaran"].notna()].copy()
        df.attrs["missing_produk_sku"] = missing_sku

    if not include_dead and "perputaran" in df.columns:
        df = df[df["perputaran"] != "mati"].copy()

    df = df[df["tanggal"].notna()].copy()
    df[TARGET] = df[TARGET].fillna(0).clip(lower=0)
    df["stockout"] = df["stockout"].fillna(0).astype(int).clip(0, 1)

    df = adjust_demand(df)

    df["stockout_kemarin"] = df.groupby("sku_id")["stockout"].shift(1).fillna(0)
    g = df.groupby("sku_id")[TARGET]
    df["lag1"] = g.shift(1)
    df["lag7"] = g.shift(7)
    df["mean7"] = g.transform(lambda s: s.shift(1).rolling(7, min_periods=7).mean())

    df_model = df.dropna(subset=FITUR + [TARGET, "sku_id", "tanggal"]).copy()
    for c in ["hari", "akhir_pekan", "awal_bulan", "libur_nasional", "stockout_kemarin"]:
        if c in df_model.columns:
            df_model[c] = df_model[c].fillna(0).astype(int)
    # Operational monitoring hints
    df_model["demand_gap"] = (df_model["demand_adjusted"] - df_model[TARGET]).clip(lower=0)
    df_model["stockout_rate_7d"] = df_model.groupby("sku_id")["stockout"].transform(lambda s: s.shift(1).rolling(7, min_periods=1).mean()).fillna(0)
    return df, df_model


def split_train_test(df_model: pd.DataFrame, batas: str | None = None, test_end: str | None = None):
    batas_ts = pd.Timestamp(batas or BATAS_TEST)
    end_ts = pd.Timestamp(test_end or TEST_END)
    if end_ts < batas_ts:
        raise ValueError("TEST_END must be >= BATAS_TEST")
    train = df_model[df_model["tanggal"] < batas_ts].copy()
    test = df_model[(df_model["tanggal"] >= batas_ts) & (df_model["tanggal"] <= end_ts)].copy()
    return train, test


def save_processed(df_model: pd.DataFrame, path=None):
    out = Path(path) if path else PROCESSED_DATA
    out.parent.mkdir(parents=True, exist_ok=True)
    df_model.to_csv(out, index=False)
    return out


def data_quality_report(df: pd.DataFrame, df_model: pd.DataFrame) -> dict:
    rep = {
        "rows_raw_merged": int(len(df)),
        "rows_model": int(len(df_model)),
        "skus": int(df["sku_id"].nunique()) if "sku_id" in df else 0,
        "date_min": str(pd.to_datetime(df["tanggal"]).min().date()) if len(df) else None,
        "date_max": str(pd.to_datetime(df["tanggal"]).max().date()) if len(df) else None,
        "stockout_rows": int(df["stockout"].sum()) if "stockout" in df else 0,
        "stockout_rate": float(df["stockout"].mean()) if len(df) and "stockout" in df else 0.0,
        "missing_by_col": {k: int(v) for k, v in df.isna().sum().to_dict().items() if int(v) > 0},
    }
    if "perputaran" in df:
        rep["perputaran_counts"] = {k: int(v) for k, v in df["perputaran"].value_counts(dropna=False).to_dict().items()}
    return rep
