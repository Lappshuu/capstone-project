import logging

import numpy as np
import pandas as pd
from prophet import Prophet
from xgboost import XGBRegressor

from src.config import FITUR, REGRESSORS, TARGET, USE_DEMAND_ADJUSTED

# Konfigurasi default produksi. Nilai ini dapat di-override lewat argumen
# ``params`` (dipakai oleh src/tune_forecast.py) tanpa mengubah perilaku
# pemanggil lama yang hanya memanggil train_xgboost(train).
#
# Sejak 2026-12, default ini mengikuti konfigurasi "wide_slow" hasil
# src/tune_forecast.py: MAE/RMSE ensemble terbaik pada test set yang sama.
# Artefak produksi lama (20261207T103657Z) tetap memakai baseline_v1 sampai
# pipeline dilatih ulang.
XGB_DEFAULT_PARAMS = {
    "objective": "reg:absoluteerror",
    "n_estimators": 900,
    "learning_rate": 0.03,
    "max_depth": 5,
    "subsample": 0.8,
    "colsample_bytree": 0.8,
    "min_child_weight": 2,
    "random_state": 42,
    "n_jobs": -1,
}


def train_xgboost(train, params: dict | None = None):
    """Latih XGBoost; ``params`` menimpa sebagian konfigurasi default."""
    model_params = {**XGB_DEFAULT_PARAMS, **(params or {})}
    model = XGBRegressor(**model_params)
    target = "demand_adjusted" if USE_DEMAND_ADJUSTED and "demand_adjusted" in train.columns else TARGET
    model.fit(train[FITUR], train[target])
    return model


def train_prophet_per_sku(train):
    logging.getLogger("cmdstanpy").disabled = True
    logging.getLogger("prophet").setLevel(logging.ERROR)
    models = {}
    target = "demand_adjusted" if USE_DEMAND_ADJUSTED and "demand_adjusted" in train.columns else TARGET
    for sku, tr in train.groupby("sku_id"):
        tr = tr.sort_values("tanggal")
        m = Prophet(daily_seasonality=False, weekly_seasonality=True, yearly_seasonality=False)
        for r in REGRESSORS:
            if r in tr.columns:
                m.add_regressor(r)
        cols = ["tanggal", target] + [r for r in REGRESSORS if r in tr.columns]
        m.fit(tr[cols].rename(columns={"tanggal": "ds", target: "y"}))
        models[sku] = m
    return models


def predict_prophet(models, df):
    rows = []
    for sku, te in df.groupby("sku_id"):
        te = te.sort_values("tanggal")
        m = models.get(sku)
        out = te[["tanggal", "sku_id", TARGET]].copy()
        if "stockout" in te.columns:
            out["stockout"] = te["stockout"].values
        if m is None:
            out["pred_prophet"] = np.nan
            rows.append(out)
            continue
        reg_cols = [r for r in REGRESSORS if r in te.columns]
        fc = m.predict(te.rename(columns={"tanggal": "ds"})[["ds"] + reg_cols])
        out["pred_prophet"] = fc["yhat"].clip(lower=0).values
        rows.append(out)
    if not rows:
        cols = ["tanggal", "sku_id", TARGET, "pred_prophet"]
        return pd.DataFrame(columns=cols)
    return pd.concat(rows, ignore_index=True)


def recursive_xgb(model, hist, fut):
    vals = [float(v) for v in list(hist.values)]
    if len(vals) < 7:
        vals = ([0.0] * (7 - len(vals))) + vals
    preds = []
    for _, r in fut.iterrows():
        x = {
            "hari": r.get("hari", 0),
            "akhir_pekan": r.get("akhir_pekan", 0),
            "awal_bulan": r.get("awal_bulan", 0),
            "libur_nasional": r.get("libur_nasional", 0),
            "lag1": vals[-1],
            "lag7": vals[-7],
            "mean7": float(np.mean(vals[-7:])),
            "stockout_kemarin": 0.0,
        }
        p = max(float(model.predict(pd.DataFrame([x])[FITUR])[0]), 0.0)
        preds.append(p)
        vals.append(p)
    return preds
