from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from src.config import MODELS_DIR, REGRESSORS, SAFETY_K, TARGET, USE_DEMAND_ADJUSTED
from src.models.train import recursive_xgb


def _version_name(base: str, version: str) -> str:
    return f"{base}_{version}"


def save_artifacts(xgb_model, prophet_models, metadata, version: str | None = None):
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    version = version or metadata.get("model_version") or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    metadata = {**metadata, "model_version": version, "saved_at": datetime.now(timezone.utc).isoformat()}
    xgb_path = MODELS_DIR / f"{_version_name('xgb_model', version)}.joblib"
    prophet_path = MODELS_DIR / f"{_version_name('prophet_models', version)}.joblib"
    meta_path = MODELS_DIR / f"{_version_name('metadata', version)}.json"
    joblib.dump(xgb_model, xgb_path)
    joblib.dump(prophet_models, prophet_path)
    meta_path.write_text(json.dumps(metadata, indent=2, default=str), encoding="utf-8")
    return {"version": version, "xgb_path": str(xgb_path), "prophet_path": str(prophet_path), "metadata_path": str(meta_path)}


def _resolve_artifact(name: str, version: str | None = None) -> Path:
    if version:
        p = MODELS_DIR / f"{name}_{version}.{'json' if name == 'metadata' else 'joblib'}"
        if p.exists():
            return p
    ext = "json" if name == "metadata" else "joblib"
    candidates = sorted(MODELS_DIR.glob(f"{name}_*.{ext}"), reverse=True)
    if candidates:
        return candidates[0]
    p = MODELS_DIR / f"{name}.{ext}"
    if p.exists():
        return p
    raise FileNotFoundError(f"Artifact not found: {name} (version={version}) in {MODELS_DIR}")


def load_artifacts(version: str | None = None):
    xgb_model = joblib.load(_resolve_artifact("xgb_model", version))
    prophet_models = joblib.load(_resolve_artifact("prophet_models", version))
    meta_path = _resolve_artifact("metadata", version)
    metadata = json.loads(meta_path.read_text(encoding="utf-8"))
    return xgb_model, prophet_models, metadata


def forecast_prophet_7d(prophet_models, future_df):
    rows = []
    for sku, fut in future_df.groupby("sku_id"):
        m = prophet_models.get(sku)
        fut = fut.sort_values("tanggal")
        if m is None:
            out = fut[["tanggal", "sku_id"]].copy()
            out["pred_prophet"] = np.nan
            rows.append(out)
            continue
        fc = m.predict(fut.rename(columns={"tanggal": "ds"})[["ds"] + [c for c in REGRESSORS if c in fut.columns]])
        out = fut[["tanggal", "sku_id"]].copy()
        out["pred_prophet"] = fc["yhat"].clip(lower=0).values
        rows.append(out)
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame(columns=["tanggal", "sku_id", "pred_prophet"])


def predict_daily_ensemble(df_hist, xgb_model, prophet_models, future_df, target_col: str | None = None):
    target_col = target_col or (("demand_adjusted" if USE_DEMAND_ADJUSTED else TARGET) if "demand_adjusted" in df_hist.columns else TARGET)
    preds = []
    for sku, fut in future_df.groupby("sku_id"):
        fut = fut.sort_values("tanggal")
        hist_df = df_hist[df_hist.sku_id == sku].sort_values("tanggal")
        hist = hist_df[target_col] if target_col in hist_df.columns else hist_df[TARGET]
        base = fut[["tanggal", "sku_id"]].copy()
        if hist.empty:
            base["pred_xgb"] = 0.0
        else:
            base["pred_xgb"] = recursive_xgb(xgb_model, hist, fut)
        preds.append(base)
    xgb_pred = pd.concat(preds, ignore_index=True) if preds else pd.DataFrame(columns=["tanggal", "sku_id", "pred_xgb"])
    p_pred = forecast_prophet_7d(prophet_models, future_df)
    cmp = xgb_pred.merge(p_pred, on=["tanggal", "sku_id"], how="outer")
    cmp["pred_xgb"] = cmp["pred_xgb"].fillna(cmp["pred_prophet"]).fillna(0)
    cmp["pred_prophet"] = cmp["pred_prophet"].fillna(cmp["pred_xgb"]).fillna(0)
    cmp["pred_ens"] = (cmp["pred_xgb"] + cmp["pred_prophet"]) / 2
    return cmp


def recommend_stock(df_hist, xgb_model, prophet_models, future_df, k=SAFETY_K):
    cmp = predict_daily_ensemble(df_hist, xgb_model, prophet_models, future_df)
    agg = cmp.groupby("sku_id").agg(pred_7d=("pred_ens", "sum")).reset_index()
    agg["safety_stock"] = float(k) * np.sqrt(agg["pred_7d"].clip(lower=1))
    agg["rekomendasi_stok"] = np.ceil(agg["pred_7d"] + agg["safety_stock"])
    for c in ["pred_7d", "safety_stock", "rekomendasi_stok"]:
        agg[c] = agg[c].astype(float)
    return agg, cmp
