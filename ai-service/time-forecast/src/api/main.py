from __future__ import annotations

import hmac
import logging
import math
import os
import threading
from datetime import date, datetime, timedelta, timezone
from typing import Any

import pandas as pd
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from pydantic import BaseModel, Field

from src.api.prompts import OUT_OF_CONTEXT_REPLY, build_chat_prompt
from src.api.routing import (
    GENERAL,
    OWNER_ESCALATION,
    PRODUCT_CATALOG,
    PROMO_GENERATOR,
    REFUSAL,
    RESTOCK_PRIORITY,
    ROUTE_LABELS,
    SALES_REPORT,
    build_escalation_context,
    build_product_context,
    build_promo_context,
    build_sales_report_context,
    list_escalations,
    record_escalation,
    route_for_intent,
    route_label,
)
from src.config import (
    API_KEY,
    GEMINI_API_KEY,
    GEMINI_MAX_RETRIES,
    GEMINI_MODEL,
    GEMINI_TIMEOUT_SECONDS,
    LOG_LEVEL,
    MAX_DAYS,
    MAX_INCOMING_DATES_PER_SKU,
    MAX_INCOMING_ENTRIES,
    MAX_INCOMING_SKUS,
    REQUIRE_API_KEY,
    RESTOCK_ALERT_WINDOW_DAYS,
    RESTOCK_MAX_DAYS,
    RESTOCK_RISK_BUFFER,
    RESTOCK_RISK_FACTOR,
    RESTOCK_RISK_Q,
    SAFETY_K,
)
from src.models.intent import OUT_OF_CONTEXT, predict_intent
from src.models.predict import load_artifacts, recommend_stock
from src.models.restock import build_restock_plan
from src.pipeline.calendar import ensure_future_calendar
from src.pipeline.data_prep import build_dataset, data_quality_report, load_raw

logging.basicConfig(level=getattr(logging, LOG_LEVEL, logging.INFO), format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("ai-service")

app = FastAPI(title="AI Demand Forecasting Service", version="1.0.0")
_state: dict[str, Any] = {"ready": False, "loaded_at": None, "error": None, "error_code": None}
_state_lock = threading.RLock()


def _validate_api_key_config():
    if REQUIRE_API_KEY and not API_KEY:
        raise RuntimeError("API_KEY wajib di-set ketika REQUIRE_API_KEY=1")
    if not REQUIRE_API_KEY and not API_KEY:
        logger.warning("API_KEY kosong; endpoint data/bisnis tidak terproteksi. Set API_KEY atau REQUIRE_API_KEY=1.")


_validate_api_key_config()


def _state_snapshot():
    with _state_lock:
        return dict(_state)


def _require_api_key(x_api_key: str | None = Header(default=None, alias="X-API-Key")):
    if API_KEY and not hmac.compare_digest(str(x_api_key or ""), API_KEY):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")
    return True


def _public_ready_payload():
    s = _state_snapshot()
    return {
        "ready": bool(s.get("ready")),
        "loaded_at": s.get("loaded_at"),
        "error_code": s.get("error_code"),
    }


def _load_state(force: bool = False):
    with _state_lock:
        if _state.get("ready") and not force:
            return dict(_state)
        try:
            xgb_model, prophet_models, metadata = load_artifacts()
            df, df_model = build_dataset()
            _, _, kal, _ = load_raw()
            _state.update(
                {
                    "ready": True,
                    "loaded_at": datetime.now(timezone.utc).isoformat(),
                    "error": None,
                    "xgb": xgb_model,
                    "prophet": prophet_models,
                    "metadata": metadata,
                    "df": df,
                    "df_model": df_model,
                    "kal": kal,
                }
            )
            logger.info("state loaded: skus=%s version=%s", len(metadata.get("skus", [])), metadata.get("model_version"))
        except Exception as e:
            _state.update({"ready": False, "error": str(e), "error_code": type(e).__name__})
            logger.exception("failed to load state")
            raise
        return dict(_state)


def _ensure_ready():
    s = _state_snapshot()
    if not s.get("ready"):
        raise HTTPException(
            status_code=503,
            detail={"message": "Service belum siap", "error_code": s.get("error_code") or "NOT_LOADED"},
        )
    return s


def _load_or_ensure_ready():
    if not _state_snapshot().get("ready"):
        try:
            _load_state(force=False)
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(status_code=503, detail={"message": "Service belum siap", "error_code": "LOAD_FAILED"})
    return _ensure_ready()


class RecommendRequest(BaseModel):
    days: int = Field(default=7, ge=1, le=MAX_DAYS)
    k: float = Field(default=SAFETY_K, gt=0, le=10)
    sku_ids: list[str] | None = None


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    days: int = Field(default=7, ge=1, le=MAX_DAYS)
    k: float = Field(default=SAFETY_K, gt=0, le=10)
    sku_ids: list[str] | None = None


class RestockRequest(BaseModel):
    horizon: int = Field(default=RESTOCK_MAX_DAYS, ge=1, le=RESTOCK_MAX_DAYS)
    k: float = Field(default=SAFETY_K, gt=0, le=10)
    sku_ids: list[str] | None = None
    only_fast_moving: bool = True
    as_of_date: date | None = None
    incoming_stock: dict[str, dict[str, Any]] | None = None


class MLPredictRestockRequest(BaseModel):
    product_id: int = Field(ge=1)
    horizon_days: int = Field(default=7, ge=1, le=RESTOCK_MAX_DAYS)


@app.get("/health")
def health():
    s = _state_snapshot()
    ready = bool(s.get("ready"))
    return {
        "status": "ok" if ready else "degraded",
        "ready": ready,
        "loaded_at": s.get("loaded_at"),
        "error_code": s.get("error_code"),
    }


@app.get("/ready")
def ready():
    _ensure_ready()
    return _public_ready_payload()


@app.post("/reload", dependencies=[Depends(_require_api_key)])
def reload_state():
    s = _load_state(force=True)
    return {"status": "reloaded", "loaded_at": s.get("loaded_at"), "model_version": s.get("metadata", {}).get("model_version")}


@app.get("/metadata", dependencies=[Depends(_require_api_key)])
def metadata():
    s = _load_or_ensure_ready()
    m = dict(s["metadata"])
    m["runtime"] = {"loaded_at": s.get("loaded_at"), "max_days": MAX_DAYS, "api_auth_enabled": bool(API_KEY)}
    return m


@app.get("/data-quality", dependencies=[Depends(_require_api_key)])
def data_quality():
    s = _load_or_ensure_ready()
    return data_quality_report(s["df"], s["df_model"])


def _recommend_items(req: RecommendRequest):
    if req.days > MAX_DAYS:
        raise HTTPException(status_code=400, detail=f"days harus 1-{MAX_DAYS}")
    s = _load_or_ensure_ready()
    df = s["df"]
    kal = s["kal"]
    skus = sorted(df["sku_id"].unique().tolist())
    if req.sku_ids:
        requested = [str(x).strip() for x in req.sku_ids if str(x).strip()]
        missing = [x for x in requested if x not in skus]
        if missing:
            raise HTTPException(status_code=400, detail={"message": "Unknown sku_ids", "missing": missing})
        skus = requested
    start = pd.Timestamp(df["tanggal"].max()) + timedelta(days=1)
    fut = ensure_future_calendar(kal, start=start, periods=req.days)
    future_df = pd.concat([fut.assign(sku_id=sku) for sku in skus], ignore_index=True)
    agg, detail = recommend_stock(df, s["xgb"], s["prophet"], future_df, k=req.k)
    items = agg.sort_values("sku_id").to_dict(orient="records")
    for it in items:
        it["pred_7d"] = round(float(it["pred_7d"]), 4)
        it["safety_stock"] = round(float(it["safety_stock"]), 4)
        it["rekomendasi_stok"] = int(float(it["rekomendasi_stok"]))
    return {
        "start_date": str(start.date()),
        "days": req.days,
        "k": req.k,
        "model_version": s.get("metadata", {}).get("model_version"),
        "items": items,
    }, detail


@app.post("/recommend", dependencies=[Depends(_require_api_key)])
def recommend(req: RecommendRequest):
    resp, _ = _recommend_items(req)
    return resp


def _validate_incoming_stock(incoming_stock, valid_skus, as_of, horizon):
    if incoming_stock is None:
        return None
    if not isinstance(incoming_stock, dict):
        raise HTTPException(status_code=400, detail={"message": "incoming_stock tidak valid", "errors": ["incoming_stock harus berupa object SKU -> {YYYY-MM-DD: qty}"]})

    errors: list[str] = []
    normalized: dict[str, dict[str, float]] = {}
    total_entries = 0
    valid_sku_set = set(valid_skus)
    min_date = (as_of + timedelta(days=1)).date()
    max_date = (as_of + timedelta(days=horizon)).date()

    if len(incoming_stock) > MAX_INCOMING_SKUS:
        errors.append(f"jumlah SKU incoming_stock melebihi batas {MAX_INCOMING_SKUS}")

    for sku_raw, dates_raw in incoming_stock.items():
        sku = str(sku_raw).strip()
        if not sku:
            errors.append("sku_id kosong pada incoming_stock")
            continue
        if sku not in valid_sku_set:
            errors.append(f"sku_id tidak valid/di luar scope: {sku}")
            continue
        if not isinstance(dates_raw, dict):
            errors.append(f"incoming_stock[{sku}] harus berupa object tanggal -> qty")
            continue
        if len(dates_raw) > MAX_INCOMING_DATES_PER_SKU:
            errors.append(f"incoming_stock[{sku}] melebihi batas {MAX_INCOMING_DATES_PER_SKU} tanggal")

        sku_entries: dict[str, float] = {}
        for date_raw, qty_raw in dates_raw.items():
            total_entries += 1
            if total_entries > MAX_INCOMING_ENTRIES:
                errors.append(f"total entri incoming_stock melebihi batas {MAX_INCOMING_ENTRIES}")
                break
            date_str = str(date_raw).strip()
            try:
                parsed = pd.Timestamp(date_str)
                if pd.isna(parsed):
                    raise ValueError("invalid date")
                parsed_date = parsed.date()
                if parsed_date.isoformat() != date_str:
                    # allow non-zero-padded? enforce ISO exact
                    raise ValueError("format")
            except Exception:
                errors.append(f"incoming_stock[{sku}] tanggal tidak valid: {date_raw!r} (gunakan YYYY-MM-DD)")
                continue
            if parsed_date < min_date or parsed_date > max_date:
                errors.append(f"incoming_stock[{sku}][{date_str}] di luar horizon: harus {min_date.isoformat()}..{max_date.isoformat()}")
                continue
            if isinstance(qty_raw, bool) or not isinstance(qty_raw, (int, float)):
                errors.append(f"incoming_stock[{sku}][{date_str}] qty harus angka > 0")
                continue
            qty = float(qty_raw)
            if not math.isfinite(qty) or qty <= 0:
                errors.append(f"incoming_stock[{sku}][{date_str}] qty harus finite dan > 0")
                continue
            if date_str in sku_entries:
                errors.append(f"incoming_stock[{sku}][{date_str}] duplikat")
                continue
            sku_entries[date_str] = qty
        if sku_entries:
            normalized[sku] = sku_entries
        if total_entries > MAX_INCOMING_ENTRIES:
            break

    if errors:
        # dedupe preserving order
        deduped = list(dict.fromkeys(errors))
        raise HTTPException(status_code=400, detail={"message": "incoming_stock tidak valid", "errors": deduped[:50], "error_count": len(deduped)})
    return normalized or None


def _sku_for_product_id(df: pd.DataFrame, product_id: int) -> str:
    skus = sorted(df["sku_id"].astype(str).unique().tolist())
    # Primary mapping: numeric suffix of SKU id, e.g. SKU001 -> 1
    matches: list[str] = []
    for sku in skus:
        digits = "".join(ch for ch in sku if ch.isdigit())
        if digits and int(digits) == int(product_id):
            matches.append(sku)
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        # deterministic fallback
        return sorted(matches)[0]
    raise HTTPException(
        status_code=400,
        detail={
            "message": "product_id tidak ditemukan",
            "product_id": int(product_id),
            "hint": "Gunakan product_id yang sesuai suffix numerik sku_id (contoh: 1 -> SKU001).",
        },
    )


def _restock_items(req: RestockRequest):
    s = _load_or_ensure_ready()
    df = s["df"]
    kal = s["kal"]

    all_skus = sorted(df["sku_id"].unique().tolist())
    if req.sku_ids:
        requested = [str(x).strip() for x in req.sku_ids if str(x).strip()]
        missing = [x for x in requested if x not in all_skus]
        if missing:
            raise HTTPException(status_code=400, detail={"message": "Unknown sku_ids", "missing": missing})
        skus = requested
    elif req.only_fast_moving and "perputaran" in df.columns:
        skus = sorted(df.loc[df["perputaran"] == "cepat", "sku_id"].unique().tolist())
    else:
        skus = all_skus

    min_date = pd.Timestamp(df["tanggal"].min()).normalize()
    max_date = pd.Timestamp(df["tanggal"].max()).normalize()
    as_of = pd.Timestamp(req.as_of_date).normalize() if req.as_of_date else max_date
    if as_of < min_date or as_of > max_date:
        raise HTTPException(
            status_code=400,
            detail={"message": "as_of_date di luar rentang data", "min": str(min_date.date()), "max": str(max_date.date())},
        )

    hist = df[df["tanggal"] <= as_of].copy()
    available = set(hist["sku_id"].unique().tolist())
    missing_hist = [x for x in skus if x not in available]
    if missing_hist:
        raise HTTPException(status_code=400, detail={"message": "SKU tanpa historis pada as_of_date", "missing": missing_hist})
    skus = [x for x in skus if x in available]

    incoming_stock = _validate_incoming_stock(req.incoming_stock, skus, as_of, req.horizon)

    start = as_of + timedelta(days=1)
    fut = ensure_future_calendar(kal, start=start, periods=req.horizon)
    future_df = pd.concat([fut.assign(sku_id=x) for x in skus], ignore_index=True)
    lead_times = None
    if "lead_time_hari" in hist.columns:
        lead_times = hist.drop_duplicates("sku_id").set_index("sku_id")["lead_time_hari"].astype(int).to_dict()
    plan = build_restock_plan(
        hist,
        future_df,
        s["xgb"],
        s["prophet"],
        lead_times=lead_times,
        k=req.k,
        as_of=as_of,
        incoming_stock=incoming_stock,
        risk_q=RESTOCK_RISK_Q,
        risk_buffer=RESTOCK_RISK_BUFFER,
        risk_factor=RESTOCK_RISK_FACTOR,
        alert_window_days=RESTOCK_ALERT_WINDOW_DAYS,
    )

    items = plan.sort_values("sku_id").to_dict(orient="records")
    for it in items:
        it["stok_akhir"] = round(float(it["stok_akhir"]), 4)
        it["demand_lead_time"] = round(float(it["demand_lead_time"]), 4)
        it["safety_stock"] = round(float(it["safety_stock"]), 4)
        it["draf_qty_restock"] = int(it["draf_qty_restock"])
        for col in ["hari_menuju_habis", "hari_menuju_habis_risiko"]:
            val = it.get(col)
            it[col] = int(val) if val is not None and not pd.isna(val) else None
        for col in ["tanggal_habis_prediksi", "tanggal_habis_risiko", "tanggal_pesanan_terakhir"]:
            if col in it and it.get(col) is not None and pd.isna(it[col]):
                it[col] = None

    dates = [it["tanggal_habis_prediksi"] for it in items if it.get("tanggal_habis_prediksi")]
    risk_dates = [it["tanggal_habis_risiko"] for it in items if it.get("tanggal_habis_risiko")]
    summary = {
        "sku_count": len(items),
        "as_of_date": str(as_of.date()),
        "start_date": str(start.date()),
        "horizon": req.horizon,
        "k": req.k,
        "urgent_count": int(plan["urgent"].sum()) if "urgent" in plan.columns else 0,
        "already_out_count": int((plan["status"] == "sudah_habis").sum()) if "status" in plan.columns else 0,
        "safe_count": int(plan["aman_dalam_horizon"].sum()) if "aman_dalam_horizon" in plan.columns else 0,
        "at_risk_count": int((~plan["aman_dalam_horizon"].astype(bool)).sum()) if "aman_dalam_horizon" in plan.columns else 0,
        "total_draft_qty": int(plan["draf_qty_restock"].sum()) if "draf_qty_restock" in plan.columns else 0,
        "earliest_stockout_date": str(min(dates)) if dates else None,
        "earliest_risk_date": str(min(risk_dates)) if risk_dates else None,
        "incoming_assumed_zero": not bool(incoming_stock),
    }
    return {
        "summary": summary,
        "items": items,
        "model_version": s.get("metadata", {}).get("model_version"),
    }


@app.post("/restock", dependencies=[Depends(_require_api_key)])
def restock(req: RestockRequest):
    return _restock_items(req)


@app.post("/ml/predict-restock", dependencies=[Depends(_require_api_key)])
def ml_predict_restock(req: MLPredictRestockRequest):
    s = _load_or_ensure_ready()
    df = s["df"]
    sku_id = _sku_for_product_id(df, req.product_id)
    resp = _restock_items(
        RestockRequest(
            horizon=req.horizon_days,
            k=SAFETY_K,
            sku_ids=[sku_id],
            only_fast_moving=False,
        )
    )
    item = (resp.get("items") or [{}])[0]
    predicted_stockout_date = item.get("tanggal_habis_risiko") or item.get("tanggal_habis_prediksi")
    recommended_qty = int(item.get("draf_qty_restock", 0) or 0)
    return {
        "product_id": int(req.product_id),
        "sku_id": sku_id,
        "predicted_stockout_date": predicted_stockout_date,
        "recommended_qty": recommended_qty,
        "basis": "tanggal_habis_risiko_or_prediksi",
        "model_version": resp.get("model_version"),
    }


def _context_date(value: Any) -> str:
    if value is None:
        return "-"
    try:
        if pd.isna(value):
            return "-"
    except (TypeError, ValueError):
        pass
    try:
        return str(pd.Timestamp(value).date())
    except Exception:
        return str(value)


def _build_chat_context(
    reco: dict[str, Any],
    restock: dict[str, Any],
    meta: dict[str, Any],
    df: pd.DataFrame,
) -> str:
    items = reco.get("items", [])
    restock_items = restock.get("items", [])
    summary = restock.get("summary", {})

    top_reco = sorted(items, key=lambda x: float(x.get("rekomendasi_stok", 0) or 0), reverse=True)[:8]
    risky = [i for i in restock_items if i.get("status") != "aman"]
    top_risky = sorted(
        risky,
        key=lambda x: str(x.get("tanggal_habis_risiko") or x.get("tanggal_habis_prediksi") or "9999-12-31"),
    )[:20]
    priority_ids = {str(i.get("sku_id")) for i in top_risky}
    top_draft = [
        i
        for i in sorted(
            restock_items,
            key=lambda x: int(float(x.get("draf_qty_restock", 0) or 0)),
            reverse=True,
        )
        if str(i.get("sku_id")) not in priority_ids
        and int(float(i.get("draf_qty_restock", 0) or 0)) > 0
    ][:5]

    lines = [
        f"model_version={reco.get('model_version')}",
        f"data_end={pd.Timestamp(df['tanggal'].max()).date()}",
        (
            f"forecast: start_date={reco.get('start_date')} days={reco.get('days')} "
            f"k={reco.get('k')} skus={len(items)}"
        ),
        (
            "forecast_total: "
            f"pred={sum(float(i.get('pred_7d', 0) or 0) for i in items):.2f} "
            f"rekomendasi_stok={sum(int(float(i.get('rekomendasi_stok', 0) or 0)) for i in items)}"
        ),
        (
            f"restock: as_of={summary.get('as_of_date')} horizon={summary.get('horizon')} "
            f"k={summary.get('k')} sku_count={summary.get('sku_count')} "
            f"urgent={summary.get('urgent_count')} sudah_habis={summary.get('already_out_count')} "
            f"berisiko={summary.get('at_risk_count')} aman={summary.get('safe_count')} "
            f"total_draf={summary.get('total_draft_qty')}"
        ),
        (
            "restock_tanggal: "
            f"habis_paling_awal={summary.get('earliest_stockout_date') or '-'} "
            f"risiko_paling_awal={summary.get('earliest_risk_date') or '-'}"
        ),
        f"restock_incoming_diasumsikan_nol={summary.get('incoming_assumed_zero')}",
    ]

    bm = meta.get("business_metrics") or {}
    if bm:
        lines.append("business_metrics=" + ", ".join(f"{k}:{v}" for k, v in bm.items()))

    lines.append("prioritas_restock:")
    if top_risky:
        for i in top_risky:
            lines.append(
                f"- {i.get('sku_id')}: status={i.get('status')}, "
                f"stok_akhir={round(float(i.get('stok_akhir', 0) or 0), 2)}, "
                f"habis_prediksi={_context_date(i.get('tanggal_habis_prediksi'))}, "
                f"habis_risiko={_context_date(i.get('tanggal_habis_risiko'))}, "
                f"hari_risiko={i.get('hari_menuju_habis_risiko')}, "
                f"pesan_terakhir={_context_date(i.get('tanggal_pesanan_terakhir'))}, "
                f"lead_time={i.get('lead_time_hari')}, "
                f"demand_lead_time={round(float(i.get('demand_lead_time', 0) or 0), 2)}, "
                f"safety={round(float(i.get('safety_stock', 0) or 0), 2)}, "
                f"draf={i.get('draf_qty_restock')}"
            )
        if len(risky) > len(top_risky):
            lines.append(f"- ... dan {len(risky) - len(top_risky)} SKU berisiko lainnya")
    else:
        lines.append("- tidak ada SKU berisiko pada horizon ini")

    if top_draft:
        lines.append("draf_restock_terbesar_lainnya:")
        for i in top_draft:
            lines.append(
                f"- {i.get('sku_id')}: status={i.get('status')}, "
                f"stok_akhir={round(float(i.get('stok_akhir', 0) or 0), 2)}, "
                f"habis_risiko={_context_date(i.get('tanggal_habis_risiko'))}, "
                f"draf={i.get('draf_qty_restock')}"
            )

    lines.append("rekomendasi_forecast_teratas:")
    if top_reco:
        for i in top_reco:
            lines.append(
                f"- {i.get('sku_id')}: pred={i.get('pred_7d') }, "
                f"safety={i.get('safety_stock')}, rekom={i.get('rekomendasi_stok')}"
            )
    else:
        lines.append("- tidak ada data rekomendasi")

    return "\n".join(lines)


def _build_chat_prompt(
    context: str,
    question: str,
    user_role: str | None = None,
    intent: str | None = None,
) -> str:
    return build_chat_prompt(context, question, user_role=user_role, intent=intent)


class GenaiChatRequest(BaseModel):
    user_role: str | None = Field(default=None, max_length=50)
    prompt: str = Field(min_length=1, max_length=4000)
    days: int = Field(default=7, ge=1, le=MAX_DAYS)
    k: float = Field(default=SAFETY_K, gt=0, le=10)
    sku_ids: list[str] | None = None


def _generate_gemini_text(prompt_text: str) -> str:
    last_error = None
    for attempt in range(GEMINI_MAX_RETRIES + 1):
        try:
            from google import genai  # type: ignore

            client = genai.Client(
                api_key=GEMINI_API_KEY,
                http_options={"timeout": int(GEMINI_TIMEOUT_SECONDS * 1000)},
            )
            resp = client.models.generate_content(model=GEMINI_MODEL, contents=prompt_text)
            return getattr(resp, "text", None) or str(resp)
        except Exception as e:
            last_error = e
            logger.warning("gemini attempt %s/%s failed: %s", attempt + 1, GEMINI_MAX_RETRIES + 1, type(e).__name__)
            if attempt < GEMINI_MAX_RETRIES:
                continue
            error_name = type(e).__name__.lower()
            error_text = str(e).lower()
            quota_hit = any(
                token in error_text
                for token in ("429", "quota", "resource_exhausted", "rate limit", "too many requests")
            )
            if "timeout" in error_name:
                status = 504
                message = "Gemini timeout. Silakan coba lagi."
            elif quota_hit:
                status = 429
                message = "Kuota API Gemini habis atau terlalu banyak permintaan. Silakan coba lagi nanti atau hubungi admin."
            else:
                status = 502
                message = "Gemini request failed"
            raise HTTPException(
                status_code=status,
                detail={"message": message, "error_code": type(e).__name__},
            ) from last_error
    raise HTTPException(status_code=502, detail={"message": "Gemini request failed"})


def _detect_genai_intent(prompt: str, user_role: str | None = None) -> str:
    _ = user_role
    return predict_intent(prompt).label


def _refusal_payload(prediction) -> dict[str, Any]:
    return {
        "detected_intent": prediction.label,
        "intent_confidence": round(float(prediction.confidence), 4),
        "intent_source": prediction.source,
        "refused": True,
        "route": REFUSAL,
        "route_label": ROUTE_LABELS[REFUSAL],
        "escalated_to_owner": False,
        "answer": OUT_OF_CONTEXT_REPLY,
        "reply": OUT_OF_CONTEXT_REPLY,
        "model": GEMINI_MODEL,
        "context": None,
    }


def _chat_context(reco: dict[str, Any] | None, restock: dict[str, Any] | None) -> dict[str, Any]:
    """Konteks ringkas yang aman ditampilkan ke klien, apa pun route-nya."""
    reco = reco or {}
    restock = restock or {}
    return {
        "start_date": reco.get("start_date"),
        "days": reco.get("days"),
        "k": reco.get("k"),
        "sku_count": len(reco.get("items", [])),
        "restock_summary": restock.get("summary", {}),
    }


def _escalation_reply(record: dict[str, Any]) -> str:
    return (
        "Mohon maaf atas ketidaknyamanannya. Keluhan Anda sudah kami catat sebagai tiket "
        f"{record.get('ticket_id')} dan diteruskan ke pemilik Toko Arif Bulak untuk "
        "ditindaklanjuti. Pemilik akan menindaklanjuti melalui kanal operasional toko."
    )


def _run_chat(
    question: str,
    user_role: str | None = None,
    days: int = 7,
    k: float = SAFETY_K,
    sku_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Satu jalur chat dengan routing per intent.

    Urutan: klasifikasi intent -> tolak jika di luar konteks -> route ->
    bangun konteks khusus route -> panggil Gemini hanya bila route memerlukannya.
    """
    prediction = predict_intent(question)
    if prediction.label == OUT_OF_CONTEXT:
        return _refusal_payload(prediction)

    route = route_for_intent(prediction.label)
    base = {
        "detected_intent": prediction.label,
        "intent_confidence": round(float(prediction.confidence), 4),
        "intent_source": prediction.source,
        "refused": False,
        "route": route,
        "route_label": route_label(route),
        "escalated_to_owner": route == OWNER_ESCALATION,
        "model": GEMINI_MODEL,
    }

    # Keluhan tidak memanggil Gemini: langsung dicatat dan dieskalasi ke pemilik.
    if route == OWNER_ESCALATION:
        record = record_escalation(question, user_role=user_role)
        text = _escalation_reply(record)
        return {
            **base,
            "answer": text,
            "reply": text,
            "escalation": record,
            "context": _chat_context(None, None),
        }

    if not GEMINI_API_KEY:
        raise HTTPException(status_code=503, detail="GEMINI_API_KEY belum dikonfigurasi")

    s = _load_or_ensure_ready()
    df = s["df"]
    reco: dict[str, Any] | None = None
    restock: dict[str, Any] | None = None

    if route in (RESTOCK_PRIORITY, GENERAL):
        reco, _ = _recommend_items(RecommendRequest(days=days, k=k, sku_ids=sku_ids))
        restock = _restock_items(
            RestockRequest(
                horizon=RESTOCK_MAX_DAYS,
                k=k,
                sku_ids=sku_ids,
                only_fast_moving=False,
            )
        )
        context = _build_chat_context(reco, restock, s.get("metadata", {}), df)
    elif route == PRODUCT_CATALOG:
        context = build_product_context(df)
    elif route == SALES_REPORT:
        context = build_sales_report_context(df)
    elif route == PROMO_GENERATOR:
        context = build_promo_context(df)
    else:
        # Fallback aman: route general memakai konteks operasional lengkap.
        reco, _ = _recommend_items(RecommendRequest(days=days, k=k, sku_ids=sku_ids))
        restock = _restock_items(
            RestockRequest(
                horizon=RESTOCK_MAX_DAYS,
                k=k,
                sku_ids=sku_ids,
                only_fast_moving=False,
            )
        )
        context = _build_chat_context(reco, restock, s.get("metadata", {}), df)

    prompt_text = _build_chat_prompt(context, question, user_role, prediction.label)
    text = _generate_gemini_text(prompt_text)
    return {
        **base,
        "answer": text,
        "reply": text,
        "context": _chat_context(reco, restock),
    }


@app.post("/chat", dependencies=[Depends(_require_api_key)])
def chat(req: ChatRequest):
    return _run_chat(req.message, user_role=None, days=req.days, k=req.k, sku_ids=req.sku_ids)


@app.post("/genai/chat", dependencies=[Depends(_require_api_key)])
def genai_chat(req: GenaiChatRequest):
    return _run_chat(req.prompt, user_role=req.user_role, days=req.days, k=req.k, sku_ids=req.sku_ids)


@app.get("/escalations", dependencies=[Depends(_require_api_key)])
def escalations(limit: int = Query(default=20, ge=1, le=100)):
    """Daftar tiket keluhan yang sudah dieskalasi ke pemilik toko."""
    items = list_escalations(limit=limit)
    return {"count": len(items), "items": items}
