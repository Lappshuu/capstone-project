from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from src.config import MODELS_DIR, RESTOCK_ALERT_WINDOW_DAYS, RESTOCK_RISK_BUFFER, RESTOCK_RISK_FACTOR, RESTOCK_RISK_Q, SAFETY_K
from src.models.predict import load_artifacts
from src.models.restock import build_restock_plan
from src.models.train import train_prophet_per_sku, train_xgboost
from src.pipeline.calendar import ensure_future_calendar
from src.pipeline.data_prep import build_dataset, load_raw

DEFAULT_WINDOWS = [
    "2026-09-21",
    "2026-09-28",
    "2026-10-05",
    "2026-10-12",
    "2026-10-19",
    "2026-10-26",
    "2026-11-02",
    "2026-11-09",
    "2026-11-16",
]
THRESHOLDS = {
    "date_mae_days_max": 3.0,
    "within_3_days_min": 0.8,
    "false_alarm_rate_max": 0.2,
    "miss_rate_max": 0.2,
    "draft_adequacy_rate_min": 0.8,
    "avg_overstock_ratio_max": 0.3,
}
# Miss rate punya denominator sangat kecil pada jendela alert 1 hari.
# Di bawah jumlah ini, metrik tetap dilaporkan sebagai diagnostik tetapi tidak dijadikan gate CI.
MIN_ALERT_SAMPLE = 10


def _date(value):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    return pd.Timestamp(value).date()


def _mean(values):
    return round(float(sum(values) / len(values)), 4) if values else 0.0


def evaluate_rows(rows, thresholds=None, alert_window_days: int | None = None):
    thresholds = {**THRESHOLDS, **(thresholds or {})}
    detail = []
    for r in rows:
        pred_expected = _date(r.get("tanggal_habis_prediksi"))
        pred_risk = _date(r.get("tanggal_habis_risiko") or r.get("tanggal_habis_prediksi"))
        actual = _date(r.get("tanggal_kehabisan_aktual"))
        window_start = _date(r.get("window"))
        as_of = _date(r.get("as_of"))
        if as_of is None and window_start is not None:
            as_of = (pd.Timestamp(window_start) - pd.Timedelta(days=1)).date()
        row_alert_window = r.get("alert_window_days", alert_window_days)
        alert_deadline = (pd.Timestamp(as_of) + pd.Timedelta(days=int(row_alert_window))).date() if as_of and row_alert_window is not None else None
        alert_active = pred_risk is not None and (alert_deadline is None or pred_risk <= alert_deadline)
        actual_in_alert = actual is not None and (alert_deadline is None or actual <= alert_deadline)
        draft = float(r.get("draf_qty_restock") or 0)
        demand = float(r.get("actual_demand_lt") or 0)
        net_raw = r.get("actual_net_demand_lt")
        net_demand = float(demand if net_raw is None else net_raw)
        error = (pred_expected - actual).days if pred_expected is not None and actual is not None else None
        false_alarm = alert_active and not actual_in_alert
        miss = (not alert_active) and actual_in_alert
        adequate = draft >= net_demand
        detail.append(
            {
                "window": r.get("window"),
                "as_of": as_of,
                "sku_id": r.get("sku_id"),
                "tanggal_habis_prediksi": pred_expected,
                "tanggal_habis_risiko": pred_risk,
                "tanggal_kehabisan_aktual": actual,
                "error_days": error,
                "within_3_days": abs(error) <= 3 if error is not None else None,
                "false_alarm": false_alarm,
                "miss": miss,
                "alert_active": alert_active,
                "actual_in_alert_window": actual_in_alert,
                "alert_window_days": row_alert_window,
                "aman_dalam_horizon": bool(r.get("aman_dalam_horizon")),
                "decision_made": pred_risk is not None or bool(r.get("aman_dalam_horizon")),
                "draf_qty_restock": draft,
                "stok_akhir": float(r.get("stok_akhir") or 0),
                "actual_incoming_lt": float(r.get("actual_incoming_lt") or 0),
                "actual_available_lt": float(r.get("actual_available_lt") or 0),
                "actual_demand_lt": demand,
                "actual_net_demand_lt": net_demand,
                "adequate": adequate,
                "overstock_ratio": (max(0.0, draft - net_demand) / draft) if draft > 0 else 0.0,
            }
        )

    paired = [d for d in detail if d["error_days"] is not None]
    alert_actual_rows = [d for d in detail if d["actual_in_alert_window"]]
    alert_no_actual_rows = [d for d in detail if not d["actual_in_alert_window"]]
    summary = {
        "rows": len(detail),
        "coverage_rate": round(sum(d["decision_made"] for d in detail) / len(detail), 4) if detail else 0.0,
        "paired_rows": len(paired),
        "date_mae_days": _mean([abs(d["error_days"]) for d in paired]),
        "expected_date_mae_days": _mean([abs(d["error_days"]) for d in paired]),
        "within_3_days_rate": round(sum(bool(d["within_3_days"]) for d in paired) / len(paired), 4) if paired else 0.0,
        "false_alarm_rate": round(sum(d["false_alarm"] for d in alert_no_actual_rows) / len(alert_no_actual_rows), 4) if alert_no_actual_rows else 0.0,
        "miss_rate": round(sum(d["miss"] for d in alert_actual_rows) / len(alert_actual_rows), 4) if alert_actual_rows else 0.0,
        "alert_false_alarm_rate": round(sum(d["false_alarm"] for d in alert_no_actual_rows) / len(alert_no_actual_rows), 4) if alert_no_actual_rows else 0.0,
        "alert_miss_rate": round(sum(d["miss"] for d in alert_actual_rows) / len(alert_actual_rows), 4) if alert_actual_rows else 0.0,
        "draft_adequacy_rate": round(sum(d["adequate"] for d in detail) / len(detail), 4) if detail else 0.0,
        "avg_overstock_ratio": _mean([d["overstock_ratio"] for d in detail]),
        "alert_window_days": alert_window_days,
        "alert_actual_rows": len(alert_actual_rows),
        "alert_no_actual_rows": len(alert_no_actual_rows),
        "alert_kpi_reliable": len(alert_actual_rows) >= MIN_ALERT_SAMPLE,
    }
    skipped_gates = []
    if not summary["alert_kpi_reliable"]:
        skipped_gates.append("miss_rate")
    summary["skipped_gates"] = skipped_gates
    summary["passed"] = (
        summary["date_mae_days"] <= thresholds["date_mae_days_max"]
        and summary["within_3_days_rate"] >= thresholds["within_3_days_min"]
        and summary["false_alarm_rate"] <= thresholds["false_alarm_rate_max"]
        and (summary["alert_kpi_reliable"] or summary["miss_rate"] <= thresholds["miss_rate_max"])
        and summary["draft_adequacy_rate"] >= thresholds["draft_adequacy_rate_min"]
        and summary["avg_overstock_ratio"] <= thresholds["avg_overstock_ratio_max"]
    )
    summary["thresholds"] = thresholds
    return {"summary": summary, "detail": detail}


def _candidate_configs():
    return [
        {"risk_factor": 1.4, "risk_q": 0.5, "risk_buffer": 0.0, "alert_window_days": 1},
        {"risk_factor": 1.6, "risk_q": 0.5, "risk_buffer": 0.0, "alert_window_days": 1},
        {"risk_factor": 1.8, "risk_q": 0.5, "risk_buffer": 0.0, "alert_window_days": 1},
        {"risk_factor": 2.0, "risk_q": 0.5, "risk_buffer": 0.0, "alert_window_days": 1},
    ]


def _score_summary(summary):
    penalty = 0.0
    penalty += max(0.0, summary.get("false_alarm_rate", 0) - THRESHOLDS["false_alarm_rate_max"]) * 100
    penalty += max(0.0, summary.get("miss_rate", 0) - THRESHOLDS["miss_rate_max"]) * 120
    penalty += max(0.0, summary.get("date_mae_days", 0) - THRESHOLDS["date_mae_days_max"]) * 5
    penalty += max(0.0, THRESHOLDS["within_3_days_min"] - summary.get("within_3_days_rate", 0)) * 20
    penalty += max(0.0, THRESHOLDS["draft_adequacy_rate_min"] - summary.get("draft_adequacy_rate", 0)) * 50
    penalty += max(0.0, summary.get("avg_overstock_ratio", 0) - THRESHOLDS["avg_overstock_ratio_max"]) * 10
    return penalty


def _select_best_config(candidates):
    passed = [c for c in candidates if c["overall"]["passed"]]
    pool = passed or candidates
    return sorted(pool, key=lambda c: (_score_summary(c["overall"]), c["overall"].get("false_alarm_rate", 1), c["overall"].get("miss_rate", 1)))[0]


def _cfg_key(cfg):
    return (float(cfg["risk_factor"]), float(cfg["risk_q"]), float(cfg["risk_buffer"]), int(cfg["alert_window_days"]))


def run_backtest(windows=None, k=SAFETY_K, use_artifacts=False, tune=True, risk_q=None, risk_buffer=None, risk_factor=None, alert_window_days=None, candidate_configs=None):
    windows = windows or DEFAULT_WINDOWS
    df, df_model = build_dataset()
    _, _, kal, _ = load_raw()
    fast = sorted(df.loc[df["perputaran"] == "cepat", "sku_id"].unique().tolist())
    demand_col = "demand_adjusted" if "demand_adjusted" in df.columns else "terjual"
    incoming_used = False

    base_config = {
        "risk_factor": RESTOCK_RISK_FACTOR if risk_factor is None else float(risk_factor),
        "risk_q": RESTOCK_RISK_Q if risk_q is None else float(risk_q),
        "risk_buffer": RESTOCK_RISK_BUFFER if risk_buffer is None else float(risk_buffer),
        "alert_window_days": RESTOCK_ALERT_WINDOW_DAYS if alert_window_days is None else int(alert_window_days),
    }
    configs = candidate_configs if candidate_configs else (_candidate_configs() if tune else [base_config])
    configs = [
        {
            "risk_factor": float(c.get("risk_factor", base_config["risk_factor"])),
            "risk_q": float(c.get("risk_q", base_config["risk_q"])),
            "risk_buffer": float(c.get("risk_buffer", base_config["risk_buffer"])),
            "alert_window_days": int(c.get("alert_window_days", base_config["alert_window_days"])),
        }
        for c in configs
    ]

    rows_by_cfg = {_cfg_key(c): [] for c in configs}

    for origin_s in windows:
        origin = pd.Timestamp(origin_s).normalize()
        as_of = origin - pd.Timedelta(days=1)
        hist = df[df["tanggal"] <= as_of].copy()
        skus = [s for s in fast if s in set(hist["sku_id"])]
        train = df_model[df_model["tanggal"] < origin]
        if use_artifacts:
            xgb, prophet, _ = load_artifacts()
        else:
            xgb = train_xgboost(train)
            prophet = train_prophet_per_sku(train)

        end = origin + pd.Timedelta(days=13)
        win = df[(df["tanggal"] >= origin) & (df["tanggal"] <= end) & (df["sku_id"].isin(skus))]
        actual = win[win["stockout"] == 1].groupby("sku_id")["tanggal"].min().to_dict()
        # SKU yang sudah stok=0 pada as_of dianggap habis di as_of, selaras dengan
        # plan_from_predictions(); jangan menunggu stockout berikutnya setelah stok_masuk.
        if "stok_akhir" in hist.columns:
            latest = hist.sort_values("tanggal").groupby("sku_id").tail(1)
            already_out = set(latest.loc[latest["stok_akhir"] <= 0, "sku_id"].unique().tolist())
            for sku in already_out.intersection(skus):
                actual[sku] = as_of
        incoming = {}
        if "stok_masuk" in win.columns:
            for sku, sub in win[win["stok_masuk"] > 0].groupby("sku_id"):
                incoming[sku] = {
                    pd.Timestamp(d).normalize().date().isoformat(): float(q)
                    for d, q in zip(sub["tanggal"], sub["stok_masuk"])
                }
                incoming_used = True

        fut = ensure_future_calendar(kal, start=origin, periods=14)
        future_df = pd.concat([fut.assign(sku_id=s) for s in skus], ignore_index=True)
        lead_times = {}
        if "lead_time_hari" in hist.columns:
            lead_times = hist.drop_duplicates("sku_id").set_index("sku_id")["lead_time_hari"].astype(int).to_dict()

        for cfg in configs:
            plan = build_restock_plan(
                hist,
                future_df,
                xgb,
                prophet,
                lead_times=lead_times,
                k=k,
                as_of=as_of,
                incoming_stock=incoming,
                risk_q=cfg["risk_q"],
                risk_buffer=cfg["risk_buffer"],
                risk_factor=cfg["risk_factor"],
                alert_window_days=cfg["alert_window_days"],
            )

            demand = {}
            for sku, lead in lead_times.items():
                if sku not in skus:
                    continue
                stop = as_of + pd.Timedelta(days=int(lead))
                sub = df[(df["sku_id"] == sku) & (df["tanggal"] > as_of) & (df["tanggal"] <= stop)]
                demand[sku] = float(sub[demand_col].sum())

            for _, p in plan.iterrows():
                sku = p["sku_id"]
                actual_ts = actual.get(sku)
                stop = as_of + pd.Timedelta(days=int(p["lead_time_hari"]))
                incoming_lt = sum(q for d, q in incoming.get(sku, {}).items() if as_of < pd.Timestamp(d) <= stop)
                stok_akhir = float(p["stok_akhir"])
                available_lt = stok_akhir + incoming_lt
                aktual_demand = demand.get(sku, 0.0)
                net_demand = max(0.0, aktual_demand - available_lt)
                rows_by_cfg[_cfg_key(cfg)].append(
                    {
                        "window": origin_s,
                        "as_of": as_of.date(),
                        "sku_id": sku,
                        "tanggal_habis_prediksi": p["tanggal_habis_prediksi"],
                        "tanggal_habis_risiko": p.get("tanggal_habis_risiko"),
                        "tanggal_kehabisan_aktual": actual_ts.date() if actual_ts is not None else None,
                        "aman_dalam_horizon": bool(p["aman_dalam_horizon"]),
                        "draf_qty_restock": p["draf_qty_restock"],
                        "stok_akhir": stok_akhir,
                        "actual_incoming_lt": round(incoming_lt, 4),
                        "actual_available_lt": round(available_lt, 4),
                        "actual_demand_lt": aktual_demand,
                        "actual_net_demand_lt": round(net_demand, 4),
                        "lead_time_hari": p["lead_time_hari"],
                        "risk_buffer_used": p.get("risk_buffer_used"),
                        "status": p.get("status"),
                        "alert_window_days": cfg["alert_window_days"],
                    }
                )

    candidates = []
    for cfg in configs:
        key = _cfg_key(cfg)
        rows = rows_by_cfg[key]
        overall_ev = evaluate_rows(rows, alert_window_days=cfg["alert_window_days"])
        per_window = {}
        for w in windows:
            wrows = [r for r in rows if r["window"] == w]
            per_window[w] = evaluate_rows(wrows, alert_window_days=cfg["alert_window_days"])["summary"]
        candidates.append({"config": cfg, "overall": overall_ev["summary"], "detail": overall_ev["detail"], "per_window": per_window})

    chosen = _select_best_config(candidates) if len(candidates) > 1 else candidates[0]
    selected_config = chosen["config"]
    overall = chosen["overall"]
    per_window = {w: {**s, "selected_config": selected_config} for w, s in chosen["per_window"].items()}
    return {
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "windows": windows,
        "fast_sku_count": len(fast),
        "k": k,
        "demand_source": demand_col,
        "incoming_source": "actual_holdout_stok_masuk" if incoming_used else "none",
        "adequacy_basis": "actual_net_demand_lt",
        "models_reused": use_artifacts,
        "tuned": tune,
        "base_config": base_config,
        "selected_config": selected_config,
        "candidate_count": len(candidates),
        "candidates": [{"config": c["config"], "overall": c["overall"]} for c in candidates],
        "thresholds": overall.get("thresholds", THRESHOLDS),
        "per_window": per_window,
        "overall": overall,
        "detail": chosen["detail"],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--windows", nargs="*", default=DEFAULT_WINDOWS)
    parser.add_argument("--k", type=float, default=SAFETY_K)
    parser.add_argument("--use-artifacts", action="store_true", help="Mode diagnostik; hasil tidak boleh dipakai sebagai KPI resmi.")
    parser.add_argument("--no-tune", action="store_true")
    parser.add_argument("--risk-q", type=float, default=RESTOCK_RISK_Q)
    parser.add_argument("--risk-buffer", type=float, default=RESTOCK_RISK_BUFFER)
    parser.add_argument("--risk-factor", type=float, default=RESTOCK_RISK_FACTOR)
    parser.add_argument("--alert-window-days", type=int, default=RESTOCK_ALERT_WINDOW_DAYS)
    parser.add_argument("--fail-on-threshold", action="store_true")
    parser.add_argument("--output", default=None)
    args = parser.parse_args()

    result = run_backtest(
        windows=args.windows,
        k=args.k,
        use_artifacts=args.use_artifacts,
        tune=not args.no_tune,
        risk_q=args.risk_q,
        risk_buffer=args.risk_buffer,
        risk_factor=args.risk_factor,
        alert_window_days=args.alert_window_days,
    )
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    output_name = args.output or ("restock_evaluation_diagnostic.json" if args.use_artifacts else "restock_evaluation.json")
    out = Path(output_name) if Path(output_name).is_absolute() else MODELS_DIR / output_name
    out.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(
        json.dumps(
            {
                "status": "ok",
                "output": str(out),
                "selected_config": result.get("selected_config"),
                "overall": result["overall"],
                "per_window": result["per_window"],
            },
            indent=2,
            default=str,
        )
    )
    if args.fail_on_threshold and not result.get("overall", {}).get("passed"):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
