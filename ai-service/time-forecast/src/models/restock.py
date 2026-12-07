from __future__ import annotations

import math

import pandas as pd

from src.config import RESTOCK_ALERT_WINDOW_DAYS, RESTOCK_RISK_BUFFER, RESTOCK_RISK_FACTOR, RESTOCK_RISK_Q, SAFETY_K
from src.models.predict import predict_daily_ensemble

OUTPUT_COLUMNS = [
    "sku_id",
    "stok_akhir",
    "tanggal_habis_prediksi",
    "tanggal_habis_risiko",
    "hari_menuju_habis",
    "hari_menuju_habis_risiko",
    "tanggal_pesanan_terakhir",
    "lead_time_hari",
    "demand_lead_time",
    "safety_stock",
    "draf_qty_restock",
    "aman_dalam_horizon",
    "urgent",
    "status",
    "risk_factor_used",
    "risk_buffer_used",
]


def _incoming_map(incoming_stock, sku):
    if incoming_stock is None:
        return {}
    if isinstance(incoming_stock, pd.DataFrame):
        if incoming_stock.empty or "tanggal" not in incoming_stock.columns or "qty" not in incoming_stock.columns:
            return {}
        sub = incoming_stock
        if "sku_id" in sub.columns:
            sub = sub[sub["sku_id"] == sku]
        result = {}
        for d, q in zip(sub["tanggal"], sub["qty"]):
            if pd.isna(d):
                continue
            try:
                qty = float(q)
            except Exception:
                continue
            if not math.isfinite(qty) or qty <= 0:
                continue
            result[pd.Timestamp(d).normalize()] = result.get(pd.Timestamp(d).normalize(), 0.0) + qty
        return result
    values = incoming_stock.get(sku, {}) or {}
    result = {}
    for d, q in values.items():
        try:
            qty = float(q)
            ts = pd.Timestamp(d).normalize()
        except Exception:
            continue
        if pd.isna(ts) or not math.isfinite(qty) or qty <= 0:
            continue
        result[ts] = result.get(ts, 0.0) + qty
    return result


def _lead_time(sku, hist, lead_times):
    if lead_times and sku in lead_times:
        return int(lead_times[sku])
    if "lead_time_hari" in hist.columns and pd.notna(hist["lead_time_hari"].iloc[-1]):
        return int(hist["lead_time_hari"].iloc[-1])
    return 1


def _depletion_date(stok, tanggal, nilai, incoming, as_of):
    if stok <= 0:
        return as_of
    kumulatif = 0.0
    penerimaan = 0.0
    for d, q in zip(tanggal, nilai):
        kumulatif += float(q)
        penerimaan += float(incoming.get(d, 0.0))
        if kumulatif >= stok + penerimaan:
            return d
    return None


def _risk_buffer(pred_daily: pd.DataFrame, sku: str, risk_buffers: dict | None, risk_q: float | None, risk_buffer: float | None):
    if risk_buffers and sku in risk_buffers:
        try:
            val = float(risk_buffers[sku])
            return max(val, 0.0) if math.isfinite(val) else 0.0
        except Exception:
            return 0.0
    base = float(RESTOCK_RISK_BUFFER if risk_buffer is None else risk_buffer)
    q = float(RESTOCK_RISK_Q if risk_q is None else risk_q)
    q = min(max(q, 0.0), 0.99)
    sub = pred_daily[pred_daily["sku_id"] == sku] if "sku_id" in pred_daily.columns else pred_daily
    resid = []
    if {"pred_ens", "pred_xgb", "pred_prophet"}.issubset(sub.columns):
        upper = sub[["pred_xgb", "pred_prophet", "pred_ens"]].max(axis=1)
        resid = (upper - sub["pred_ens"]).clip(lower=0).astype(float).tolist()
    if resid:
        resid_sorted = sorted(resid)
        idx = int(round(q * (len(resid_sorted) - 1)))
        idx = min(max(idx, 0), len(resid_sorted) - 1)
        base = max(base, float(resid_sorted[idx]))
    return max(base, 0.0)


def _risk_factor(risk_factor: float | None) -> float:
    value = float(RESTOCK_RISK_FACTOR if risk_factor is None else risk_factor)
    if not math.isfinite(value):
        return float(RESTOCK_RISK_FACTOR)
    return max(value, 0.0)


def plan_from_predictions(
    df_hist,
    pred_daily,
    lead_times=None,
    k=SAFETY_K,
    as_of=None,
    incoming_stock=None,
    risk_buffers=None,
    risk_q=None,
    risk_buffer=None,
    risk_factor=None,
    alert_window_days=None,
):
    hist = df_hist.copy()
    hist["tanggal"] = pd.to_datetime(hist["tanggal"], errors="coerce").dt.normalize()
    if hist.empty or "stok_akhir" not in hist.columns:
        return pd.DataFrame(columns=OUTPUT_COLUMNS)
    as_of = pd.Timestamp(as_of).normalize() if as_of is not None else hist["tanggal"].max()
    if pd.isna(as_of):
        return pd.DataFrame(columns=OUTPUT_COLUMNS)
    hist = hist[hist["tanggal"] <= as_of].sort_values("tanggal")
    alert_window = int(RESTOCK_ALERT_WINDOW_DAYS if alert_window_days is None else alert_window_days)

    pred = pred_daily.copy()
    pred["tanggal"] = pd.to_datetime(pred["tanggal"], errors="coerce").dt.normalize()
    if "pred_ens" not in pred.columns:
        cols = [c for c in ["pred_xgb", "pred_prophet"] if c in pred.columns]
        pred["pred_ens"] = pred[cols].mean(axis=1) if cols else 0.0
    pred = pred[pred["tanggal"] > as_of].sort_values("tanggal")
    pred["pred_ens"] = pred["pred_ens"].fillna(0).clip(lower=0).astype(float)
    if "pred_xgb" not in pred.columns:
        pred["pred_xgb"] = pred["pred_ens"]
    if "pred_prophet" not in pred.columns:
        pred["pred_prophet"] = pred["pred_ens"]
    pred["pred_xgb"] = pred["pred_xgb"].fillna(pred["pred_ens"]).clip(lower=0).astype(float)
    pred["pred_prophet"] = pred["pred_prophet"].fillna(pred["pred_ens"]).clip(lower=0).astype(float)
    factor = _risk_factor(risk_factor)

    rows = []
    for sku, daily in pred.groupby("sku_id"):
        h = hist[hist["sku_id"] == sku]
        if h.empty:
            continue
        stok = float(h["stok_akhir"].iloc[-1]) if pd.notna(h["stok_akhir"].iloc[-1]) else 0.0
        lead = _lead_time(sku, h, lead_times)
        incoming = _incoming_map(incoming_stock, sku)
        tanggal = list(daily["tanggal"])
        nilai_expected = list(daily["pred_ens"])
        buf = _risk_buffer(pred, sku, risk_buffers, risk_q, risk_buffer)
        nilai_risk = [float(v) * factor + buf for v in daily["pred_ens"].tolist()]

        habis_expected = _depletion_date(stok, tanggal, nilai_expected, incoming, as_of)
        habis_risk = _depletion_date(stok, tanggal, nilai_risk, incoming, as_of)

        akhir_lead = as_of + pd.Timedelta(days=lead)
        demand_lt = float(sum(q for d, q in zip(tanggal, nilai_expected) if d <= akhir_lead))
        incoming_lt = sum(q for d, q in incoming.items() if as_of < d <= akhir_lead)
        tersedia_lt = stok + incoming_lt
        safety = float(k) * math.sqrt(max(demand_lt, 1.0))
        draf = int(math.ceil(max(0.0, demand_lt + safety - tersedia_lt)))

        aman = habis_risk is None
        alert_limit = as_of + pd.Timedelta(days=max(alert_window, 0))
        alert_operasional = habis_risk is not None and habis_risk <= alert_limit
        pesanan_terakhir = habis_risk - pd.Timedelta(days=lead) if habis_risk is not None else None
        urgent = pesanan_terakhir is not None and pesanan_terakhir <= as_of
        if aman:
            status = "aman"
        elif habis_risk == as_of:
            status = "sudah_habis"
        elif urgent:
            status = "urgent"
        elif alert_operasional:
            status = "rencanakan"
        else:
            status = "pantau"

        rows.append(
            {
                "sku_id": sku,
                "stok_akhir": stok,
                "tanggal_habis_prediksi": habis_expected.date() if isinstance(habis_expected, pd.Timestamp) else None,
                "tanggal_habis_risiko": habis_risk.date() if isinstance(habis_risk, pd.Timestamp) else None,
                "hari_menuju_habis": int((habis_expected - as_of).days) if habis_expected is not None else None,
                "hari_menuju_habis_risiko": int((habis_risk - as_of).days) if habis_risk is not None else None,
                "tanggal_pesanan_terakhir": pesanan_terakhir.date() if pesanan_terakhir is not None else None,
                "lead_time_hari": lead,
                "demand_lead_time": round(demand_lt, 4),
                "safety_stock": round(safety, 4),
                "draf_qty_restock": draf,
                "aman_dalam_horizon": bool(aman),
                "urgent": bool(urgent),
                "status": status,
                "risk_factor_used": round(factor, 4),
                "risk_buffer_used": round(buf, 4),
            }
        )

    out = pd.DataFrame(rows, columns=OUTPUT_COLUMNS)
    for col in ["tanggal_habis_prediksi", "tanggal_habis_risiko", "tanggal_pesanan_terakhir", "hari_menuju_habis", "hari_menuju_habis_risiko"]:
        out[col] = out[col].map(lambda v: None if pd.isna(v) else v)
    return out


def build_restock_plan(
    df_hist,
    future_df,
    xgb_model,
    prophet_models,
    lead_times=None,
    k=SAFETY_K,
    as_of=None,
    incoming_stock=None,
    risk_buffers=None,
    risk_q=None,
    risk_buffer=None,
    risk_factor=None,
    alert_window_days=None,
):
    pred = predict_daily_ensemble(df_hist, xgb_model, prophet_models, future_df)
    return plan_from_predictions(
        df_hist,
        pred,
        lead_times=lead_times,
        k=k,
        as_of=as_of,
        incoming_stock=incoming_stock,
        risk_buffers=risk_buffers,
        risk_q=risk_q,
        risk_buffer=risk_buffer,
        risk_factor=risk_factor,
        alert_window_days=alert_window_days,
    )
