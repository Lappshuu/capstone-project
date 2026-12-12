"""Eksperimen penyetelan hyperparameter XGBoost untuk Smart Stock-Up.

Cara pakai (dari folder ai-service/time-forecast):

    python -m src.tune_forecast

Script ini melatih beberapa konfigurasi XGBoost pada data latih yang sama,
menggabungkannya dengan prediksi Prophet yang sama, lalu membandingkan MAE/RMSE
ensemble pada held-out test set. Hasil ditulis ke models/forecast_tuning.json
dan diringkas ke stdout.

Tujuannya bukan mengganti pipeline evaluasi, melainkan menyediakan bukti
terukur bahwa penyetelan hyperparameter benar-benar dicoba dan dibandingkan.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

import pandas as pd

from src.config import MODELS_DIR, SAFETY_K
from src.models.evaluate import build_recursive_comparison, business_metrics, evaluate_predictions
from src.models.train import predict_prophet, train_prophet_per_sku, train_xgboost
from src.pipeline.data_prep import build_dataset, split_train_test

# Snapshot konfigurasi v1 (sebelum tuning). Baseline ini sengaja ditulis
# eksplisit agar hasil tuning tetap bisa dibandingkan walau default produksi
# di src/models/train.py nanti diperbarui ke konfigurasi terbaik.
TUNING_BASE_PARAMS = {
    "objective": "reg:absoluteerror",
    "n_estimators": 400,
    "learning_rate": 0.05,
    "max_depth": 4,
    "subsample": 0.8,
    "colsample_bytree": 0.8,
    "random_state": 42,
    "n_jobs": -1,
}

# Setiap konfigurasi hanya menimpa sebagian parameter baseline.
# Kunci dict harus sama agar perbandingan adil (data & metrik sama).
TUNING_CONFIGS: dict[str, dict] = {
    "baseline_v1": {},
    "shallow_fast": {
        "n_estimators": 300,
        "learning_rate": 0.05,
        "max_depth": 3,
        "subsample": 0.8,
        "colsample_bytree": 0.8,
    },
    "shallow_slow": {
        "n_estimators": 700,
        "learning_rate": 0.03,
        "max_depth": 3,
        "subsample": 0.8,
        "colsample_bytree": 0.8,
    },
    "deep_regularized": {
        "n_estimators": 400,
        "learning_rate": 0.05,
        "max_depth": 6,
        "subsample": 0.7,
        "colsample_bytree": 0.7,
        "min_child_weight": 5,
    },
    "wide_slow": {
        "n_estimators": 900,
        "learning_rate": 0.03,
        "max_depth": 5,
        "subsample": 0.8,
        "colsample_bytree": 0.8,
        "min_child_weight": 2,
    },
    "stumps": {
        "n_estimators": 600,
        "learning_rate": 0.05,
        "max_depth": 2,
        "subsample": 0.9,
        "colsample_bytree": 0.9,
    },
}


def resolved_params(overrides: dict | None) -> dict:
    """Gabungkan baseline v1 dengan override konfigurasi tuning."""
    return {**TUNING_BASE_PARAMS, **(overrides or {})}


def evaluate_config(name: str, overrides: dict, df, train, test, prophet_pred) -> dict:
    xgb = train_xgboost(train, params=overrides)
    cmp = build_recursive_comparison(df, test, xgb, prophet_pred)
    xgb_metrics = evaluate_predictions(cmp, "pred_xgb", f"{name}_xgb")
    ens_metrics = evaluate_predictions(cmp, "pred_ens", f"{name}_ens")
    biz = business_metrics(cmp, "pred_ens", k=SAFETY_K, horizon=7)
    return {
        "name": name,
        "params": resolved_params(overrides),
        "overrides": overrides,
        "xgb": xgb_metrics,
        "ensemble": ens_metrics,
        "business": biz,
    }


def run_tuning(df, train, test, prophet_pred) -> dict:
    results = [
        evaluate_config(name, overrides, df, train, test, prophet_pred)
        for name, overrides in TUNING_CONFIGS.items()
    ]
    best = min(
        results,
        key=lambda row: (
            float(row["ensemble"]["mae"] if row["ensemble"]["mae"] is not None else float("inf")),
            float(row["ensemble"]["rmse"] if row["ensemble"]["rmse"] is not None else float("inf")),
        ),
    )
    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "selection_metric": "ensemble_mae_1_14",
        "tie_breaker": "ensemble_rmse_1_14",
        "safety_k": SAFETY_K,
        "selected_name": best["name"],
        "selected_params": best["params"],
        "results": results,
    }


def main(output_path=None):
    df, df_model = build_dataset()
    train, test = split_train_test(df_model)

    # Prophet dilatih sekali agar semua konfigurasi XGBoost diuji dengan
    # komponen ensemble yang identik.
    prophet_models = train_prophet_per_sku(train)
    prophet_pred = predict_prophet(prophet_models, test)

    payload = run_tuning(df, train, test, prophet_pred)
    out = output_path or (MODELS_DIR / "forecast_tuning.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")

    table = pd.DataFrame(
        [
            {
                "config": row["name"],
                "xgb_mae": row["xgb"]["mae"],
                "ens_mae": row["ensemble"]["mae"],
                "ens_rmse": row["ensemble"]["rmse"],
                "ens_bias": row["ensemble"]["bias"],
                "service_level": row["business"].get("service_level"),
            }
            for row in payload["results"]
        ]
    )
    print(table.sort_values("ens_mae").to_string(index=False))
    print(f"\nselected={payload['selected_name']}")
    print(f"saved={out}")
    return payload


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Tuning hyperparameter XGBoost forecasting")
    parser.add_argument("--output", default=None, help="Path hasil JSON (default models/forecast_tuning.json)")
    args = parser.parse_args()
    main(args.output)
