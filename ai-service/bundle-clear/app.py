from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from src.config import (
    DEFAULT_MAX_DISCOUNT_PCT,
    DEFAULT_MIN_DISCOUNT_PCT,
    DEFAULT_MIN_LIFT,
    DEFAULT_MIN_SUPPORT,
    DEFAULT_TOP_K,
)
from src.pipeline import run_bundle_clear_pipeline

app = FastAPI(
    title="Bundle-Clear ML Service",
    description="API Rekomendasi Bundling 1-Harga (FP-Growth + Linear Programming)",
    version="1.0.0",
)

# --- Konfigurasi CORS ---
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Skema Request & Response ---
class GenerateBundlesRequest(BaseModel):
    min_margin_pct: float = Field(
        default=10.0,
        ge=0,
        le=100,
        description="Minimal margin keuntungan dalam persen (contoh: 10 untuk 10%)",
    )


class BundleItemSchema(BaseModel):
    product_id: str
    quantity: int


class BundleSchema(BaseModel):
    bundle_code: str
    bundle_name: str
    bundle_price: int
    total_margin: int
    items: list[BundleItemSchema]


class GenerateBundlesResponse(BaseModel):
    bundles: list[BundleSchema]


@app.get("/bundle-clear/health")
def health_check():
    """Health check sederhana.

    Returns
    -------
    dict
        ``{"status": "ok", "service": "bundle-clear"}``.
    """
    return {"status": "ok", "service": "bundle-clear"}


@app.post("/ml/generate-bundles", response_model=GenerateBundlesResponse)
def generate_bundles(payload: GenerateBundlesRequest):
    """Endpoint POST ``/ml/generate-bundles``.

    Parameters
    ----------
    payload : GenerateBundlesRequest
        ``min_margin_pct`` dalam persen (mis. 10 = 10%). Nilai < 1 dibaca
        sebagai rasio (mis. 0.1 = 10%) untuk kompatibilitas lama.

    Returns
    -------
    GenerateBundlesResponse
        Daftar bundle dengan ``bundle_code``, ``bundle_name``, ``bundle_price``,
        ``total_margin``, dan ``items`` berupa ``product_id`` + ``quantity``.
        Parameter pipeline diambil dari ``src.config`` (sama seperti notebook).
    """
    margin_ratio = (
        payload.min_margin_pct / 100.0
        if payload.min_margin_pct >= 1.0
        else payload.min_margin_pct
    )

    raw_results = run_bundle_clear_pipeline(
        min_support=DEFAULT_MIN_SUPPORT,
        min_lift=DEFAULT_MIN_LIFT,
        min_discount_pct=DEFAULT_MIN_DISCOUNT_PCT,
        max_discount_pct=DEFAULT_MAX_DISCOUNT_PCT,
        min_margin_pct=margin_ratio,
        top_k=DEFAULT_TOP_K,
    )

    today_str = datetime.now(ZoneInfo("Asia/Jakarta")).strftime("%Y%m%d")

    formatted_bundles = []
    for idx, res in enumerate(raw_results, start=1):
        nama_gabungan = " + ".join(res["nama_produk"])
        items = [
            BundleItemSchema(product_id=str(sku), quantity=1)
            for sku in res["skus"]
        ]
        formatted_bundles.append(
            BundleSchema(
                bundle_code=f"BND-{today_str}-{idx:02d}",
                bundle_name=f"Paket Hemat #{idx}: {nama_gabungan}",
                bundle_price=res["harga_bundle"],
                total_margin=res["estimasi_profit"],
                items=items,
            )
        )

    return GenerateBundlesResponse(bundles=formatted_bundles)