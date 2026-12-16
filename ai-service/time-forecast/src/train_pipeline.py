from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone

import pandas as pd

from src.config import (
    BATAS_TEST,
    DEMAND_ADJUST_METHOD,
    DEMAND_ADJUST_WINDOW,
    MODEL_VERSION,
    MODELS_DIR,
    RESTOCK_ALERT_WINDOW_DAYS,
    RESTOCK_RISK_BUFFER,
    RESTOCK_RISK_FACTOR,
    RESTOCK_RISK_Q,
    RESTOCK_TUNING_FILE,
    SAFETY_K,
    TARGET,
    TEST_END,
    USE_DEMAND_ADJUSTED,
)
from src.models.evaluate import build_recursive_comparison, business_metrics, evaluate_predictions, rolling_backtest
from src.models.predict import save_artifacts
from src.models.train import predict_prophet, recursive_xgb, train_prophet_per_sku, train_xgboost
from src.pipeline.data_prep import build_dataset, data_quality_report, save_processed, split_train_test


def _restock_config():
    cfg = {
        "risk_factor": RESTOCK_RISK_FACTOR,
        "risk_q": RESTOCK_RISK_Q,
        "risk_buffer": RESTOCK_RISK_BUFFER,
        "alert_window_days": RESTOCK_ALERT_WINDOW_DAYS,
        "tuning_file": str(RESTOCK_TUNING_FILE),
        "tuning_sha256": None,
    }
    if RESTOCK_TUNING_FILE.exists():
        cfg["tuning_sha256"] = hashlib.sha256(RESTOCK_TUNING_FILE.read_bytes()).hexdigest()
    return cfg


def _default_windows(df_model):
    candidates = [
        "2026-09-21",
        "2026-09-28",
        "2026-10-05",
        "2026-10-12",
        "2026-10-19",
        "2026-10-26",
        "2026-11-02",
        "2026-11-09",
        BATAS_TEST,
    ]
    if df_model.empty:
        return []
    min_date = pd.Timestamp(df_model["tanggal"].min())
    max_date = pd.Timestamp(df_model["tanggal"].max())
    return [
        c
        for c in candidates
        if pd.Timestamp(c) > min_date and pd.Timestamp(c) + pd.Timedelta(days=13) <= max_date
    ]


def main(run_backtest: bool = True):
    df, df_model = build_dataset()
    processed_path = save_processed(df_model)
    train, test = split_train_test(df_model)

    xgb_model = train_xgboost(train)
    prophet_models = train_prophet_per_sku(train)
    prophet_pred = predict_prophet(prophet_models, test)
    cmp = build_recursive_comparison(df, test, xgb_model, prophet_pred, batas=BATAS_TEST)

    metrics = []
    masks = [("all_1_14", cmp["h"] >= 1), ("h1_7", cmp["h"] <= 7), ("h8_14", cmp["h"] > 7)]
    for k in ["pred_flat", "pred_xgb", "pred_prophet", "pred_ens"]:
        for name, mask in masks:
            metrics.append(evaluate_predictions(cmp, k, f"{k}_{name}", mask=mask))
        if "demand_adjusted" in cmp.columns:
            for name, mask in masks:
                metrics.append(
                    evaluate_predictions(cmp, k, f"{k}_adj_{name}", mask=mask, target_col="demand_adjusted")
                )
        if "stockout" in cmp.columns:
            for name, mask in masks:
                metrics.append(
                    evaluate_predictions(cmp, k, f"{k}_non_stockout_{name}", mask=mask & (cmp["stockout"] == 0), target_col=TARGET)
                )

    biz = business_metrics(cmp, "pred_ens", k=SAFETY_K, horizon=7)
    backtest = []
    if run_backtest:
        windows = _default_windows(df_model)
        backtest = rolling_backtest(
            df_model,
            train_fn=train_xgboost,
            prophet_fn=train_prophet_per_sku,
            xgb_predict_fn=recursive_xgb,
            prophet_predict_fn=predict_prophet,
            windows=windows,
            k=SAFETY_K,
        )

    version = MODEL_VERSION or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    metadata = {
        "model_version": version,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "safety_k": SAFETY_K,
        "train_rows": int(len(train)),
        "test_rows": int(len(test)),
        "train_date_max": str(train["tanggal"].max().date()) if len(train) else None,
        "test_date_min": str(test["tanggal"].min().date()) if len(test) else None,
        "test_date_max": str(test["tanggal"].max().date()) if len(test) else None,
        "batas_test": BATAS_TEST,
        "test_end": TEST_END,
        "demand_adjust_method": DEMAND_ADJUST_METHOD,
        "demand_adjust_window": DEMAND_ADJUST_WINDOW,
        "use_demand_adjusted": USE_DEMAND_ADJUSTED,
        "skus": sorted(df_model["sku_id"].unique().tolist()),
        "metrics": metrics,
        "business_metrics": biz,
        "rolling_backtest": backtest,
        "restock_config": _restock_config(),
        "data_quality": data_quality_report(df, df_model),
        "processed_data_path": str(processed_path),
    }
    saved = save_artifacts(xgb_model, prophet_models, metadata, version=version)
    print(json.dumps({"status": "ok", "models_dir": str(MODELS_DIR), "model_version": version, "metrics_count": len(metrics), "saved": saved}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-backtest", action="store_true")
    args = parser.parse_args()
    main(run_backtest=not args.no_backtest)
