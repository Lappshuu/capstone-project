from fastapi import FastAPI
from pydantic import BaseModel, Field

from src.pipeline import run_bundle_clear_pipeline

app = FastAPI(
    title="Bundle-Clear ML Service",
    description="API Rekomendasi Bundling 1-Harga (FP-Growth + Linear Programming)",
    version="1.0.0",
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
    bundle_name: str
    bundle_price: int
    total_margin: int
    items: list[BundleItemSchema]


class GenerateBundlesResponse(BaseModel):
    bundles: list[BundleSchema]


@app.get("/bundle-clear/health")
def health_check():
    return {"status": "ok", "service": "bundle-clear"}


@app.post("/ml/generate-bundles", response_model=GenerateBundlesResponse)
def generate_bundles(payload: GenerateBundlesRequest):
    margin_ratio = (
        payload.min_margin_pct / 100.0
        if payload.min_margin_pct >= 1.0
        else payload.min_margin_pct
    )

    raw_results = run_bundle_clear_pipeline(
        min_support=0.0003,
        min_lift=1.0,
        min_discount_pct=0.05,
        max_discount_pct=0.30,
        min_margin_pct=margin_ratio,
        top_k=10,
    )

    formatted_bundles = []
    for idx, res in enumerate(raw_results, start=1):
        nama_gabungan = " + ".join(res["nama_produk"])
        items = [
            BundleItemSchema(product_id=str(sku), quantity=1)
            for sku in res["skus"]
        ]
        formatted_bundles.append(
            BundleSchema(
                bundle_name=f"Paket Hemat #{idx}: {nama_gabungan}",
                bundle_price=res["harga_bundle"],
                total_margin=res["estimasi_profit"],
                items=items,
            )
        )

    return GenerateBundlesResponse(bundles=formatted_bundles)