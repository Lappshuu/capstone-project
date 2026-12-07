from __future__ import annotations

import numpy as np
import pandas as pd

from src.config import BATAS_TEST, SAFETY_K, TARGET
from src.models.train import recursive_xgb


def mae(y, p):
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    return float(np.mean(np.abs(y - p)))


def rmse(y, p):
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    return float(np.sqrt(np.mean((y - p) ** 2)))


def evaluate_predictions(df, pred_col, label, mask=None, target_col=TARGET):
    sub = df if mask is None else df[mask]
    if len(sub) == 0:
        return {"label": label, "target_col": target_col, "mae": None, "rmse": None, "bias": None, "n": 0}
    return {
        "label": label,
        "target_col": target_col,
        "mae": mae(sub[target_col], sub[pred_col]),
        "rmse": rmse(sub[target_col], sub[pred_col]),
        "bias": float((sub[pred_col] - sub[target_col]).mean()),
        "n": int(len(sub)),
    }


def build_recursive_comparison(df, test, xgb_model, prophet_pred, batas=None):
    batas_ts = pd.Timestamp(batas or BATAS_TEST)
    rows = []
    for sku, te in test.groupby("sku_id"):
        te = te.sort_values("tanggal")
        hist = df[(df.sku_id == sku) & (df.tanggal < batas_ts)].sort_values("tanggal")[TARGET]
        if hist.empty:
            continue
        keep = ["tanggal", "sku_id", TARGET]
        if "demand_adjusted" in te.columns:
            keep.append("demand_adjusted")
        o = te[keep].copy()
        if "stockout" in te.columns:
            o["stockout"] = te["stockout"].values
        o["pred_flat"] = float(hist.tail(7).mean()) if len(hist) else 0.0
        o["pred_xgb"] = recursive_xgb(xgb_model, hist, te)
        rows.append(o)
    if not rows:
        return pd.DataFrame()
    cmp = pd.concat(rows, ignore_index=True)
    if prophet_pred is not None and not prophet_pred.empty:
        cmp = cmp.merge(
            prophet_pred[["tanggal", "sku_id", "pred_prophet"]],
            on=["tanggal", "sku_id"],
            how="left",
        )
    else:
        cmp["pred_prophet"] = np.nan
    cmp["pred_prophet"] = cmp["pred_prophet"].fillna(cmp["pred_xgb"])
    cmp["pred_ens"] = (cmp["pred_xgb"] + cmp["pred_prophet"]) / 2
    cmp["h"] = (cmp["tanggal"] - batas_ts).dt.days + 1
    return cmp


def business_metrics(cmp: pd.DataFrame, pred_col: str = "pred_ens", k: float = SAFETY_K, horizon: int = 7):
    if cmp.empty:
        return {}
    w = cmp[cmp["h"] <= horizon].copy()
    if w.empty:
        return {}
    agg = w.groupby("sku_id").agg(actual_7d=(TARGET, "sum"), pred_7d=(pred_col, "sum")).reset_index()
    agg["safety_stock"] = k * np.sqrt(agg["pred_7d"].clip(lower=1))
    agg["rekomendasi"] = np.ceil(agg["pred_7d"] + agg["safety_stock"])
    agg["served"] = agg["actual_7d"] <= agg["rekomendasi"]
    agg["overstock"] = (agg["rekomendasi"] - agg["actual_7d"]).clip(lower=0)
    agg["understock"] = (agg["actual_7d"] - agg["rekomendasi"]).clip(lower=0)
    err = agg["pred_7d"] - agg["actual_7d"]
    return {
        "service_level": float(agg["served"].mean()),
        "avg_overstock_units": float(agg["overstock"].mean()),
        "avg_understock_units": float(agg["understock"].mean()),
        "total_overstock_units": float(agg["overstock"].sum()),
        "total_understock_units": float(agg["understock"].sum()),
        "mae_total_7d": float(err.abs().mean()),
        "bias_total_7d": float(err.mean()),
        "skus_evaluated": int(len(agg)),
    }


def rolling_backtest(df_model: pd.DataFrame, train_fn, prophet_fn, xgb_predict_fn, prophet_predict_fn, windows: list[str], k: float = SAFETY_K):
    results = []
    for start in windows:
        start_ts = pd.Timestamp(start)
        end_ts = start_ts + pd.Timedelta(days=13)
        train = df_model[df_model["tanggal"] < start_ts].copy()
        test = df_model[(df_model["tanggal"] >= start_ts) & (df_model["tanggal"] <= end_ts)].copy()
        if train.empty or test.empty:
            continue
        xgb = train_fn(train)
        pmodels = prophet_fn(train)
        ppred = prophet_predict_fn(pmodels, test)
        cmp = build_recursive_comparison(df_model, test, xgb, ppred, batas=start_ts)
        if cmp.empty:
            continue
        row = {"window_start": str(start_ts.date())}
        masks = [("h1_7", cmp["h"] <= 7), ("h8_14", cmp["h"] > 7), ("all_1_14", cmp["h"] >= 1)]
        for name, mask in masks:
            sub = cmp[mask]
            if sub.empty:
                continue
            row[f"mae_ens_{name}"] = mae(sub[TARGET], sub["pred_ens"])
            row[f"bias_ens_{name}"] = float((sub["pred_ens"] - sub[TARGET]).mean())
            if "stockout" in sub.columns:
                clean = sub[sub["stockout"] == 0]
                if not clean.empty:
                    row[f"mae_ens_non_stockout_{name}"] = mae(clean[TARGET], clean["pred_ens"])
                    row[f"bias_ens_non_stockout_{name}"] = float((clean["pred_ens"] - clean[TARGET]).mean())
            if "demand_adjusted" in sub.columns:
                row[f"mae_ens_adj_{name}"] = mae(sub["demand_adjusted"], sub["pred_ens"])
                row[f"bias_ens_adj_{name}"] = float((sub["pred_ens"] - sub["demand_adjusted"]).mean())
        row.update({f"biz_{k2}": v for k2, v in business_metrics(cmp, "pred_ens", k=k, horizon=7).items()})
        results.append(row)
    return results
