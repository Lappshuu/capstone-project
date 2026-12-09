from src.miner import mine_leader_follower_bundles
from src.optimizer import optimize_bundle_price
from src.preprocessing import (
    build_transaction_matrix,
    load_data,
    prepare_product_catalog,
)


def run_bundle_clear_pipeline(
    min_support: float = 0.0003,
    min_lift: float = 1.0,
    min_discount_pct: float = 0.05,
    max_discount_pct: float = 0.30,
    min_margin_pct: float = 0.10,
    top_k: int = 10,
) -> list[dict]:
    df_trx, df_prod, df_stok = load_data()
    catalog = prepare_product_catalog(df_prod, df_stok, min_stock=1)
    matrix = build_transaction_matrix(df_trx, set(catalog["sku_id"]))

    candidates = mine_leader_follower_bundles(
        basket_matrix=matrix,
        catalog=catalog,
        min_support=min_support,
        min_lift=min_lift,
    )

    recommendations = []
    for _, row in candidates.iterrows():
        optimized = optimize_bundle_price(
            skus=row["skus"],
            catalog=catalog,
            min_discount_pct=min_discount_pct,
            max_discount_pct=max_discount_pct,
            min_margin_pct=min_margin_pct,
        )
        if optimized:
            optimized["support"] = row["support"]
            optimized["confidence"] = row["confidence"]
            optimized["lift"] = row["lift"]
            recommendations.append(optimized)
        if len(recommendations) >= top_k:
            break

    return recommendations


if __name__ == "__main__":
    results = run_bundle_clear_pipeline()
    print(f"Total rekomendasi bundle ditemukan: {len(results)}")
    for idx, r in enumerate(results, 1):
        print(
            f"{idx}. {' + '.join(r['nama_produk'])} | "
            f"Normal: Rp{r['total_harga_normal']:,} -> Bundle: Rp{r['harga_bundle']:,} "
            f"(Diskon {r['diskon_persen']}%, Profit Rp{r['estimasi_profit']:,}, Lift {r['lift']})"
        )