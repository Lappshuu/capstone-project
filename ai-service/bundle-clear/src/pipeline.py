"""Orkestrasi end-to-end Bundle-Clear.

Rangkaian: load -> catalog -> matriks -> mining -> optimasi harga -> top-K.
Semua parameter kunci memakai konstanta di ``src.config`` (sama seperti yang
dipakai notebook eksperimen), sehingga API dan eksperimen tidak bisa beda arah.
"""

from src.config import (
    DEFAULT_MAX_DISCOUNT_PCT,
    DEFAULT_MIN_DISCOUNT_PCT,
    DEFAULT_MIN_LIFT,
    DEFAULT_MIN_MARGIN_PCT,
    DEFAULT_MIN_SUPPORT,
    DEFAULT_TOP_K,
)
from src.miner import mine_leader_follower_bundles
from src.optimizer import optimize_bundle_price
from src.preprocessing import (
    build_transaction_matrix,
    load_data,
    prepare_product_catalog,
)


def run_bundle_clear_pipeline(
    min_support: float = DEFAULT_MIN_SUPPORT,
    min_lift: float = DEFAULT_MIN_LIFT,
    min_discount_pct: float = DEFAULT_MIN_DISCOUNT_PCT,
    max_discount_pct: float = DEFAULT_MAX_DISCOUNT_PCT,
    min_margin_pct: float = DEFAULT_MIN_MARGIN_PCT,
    top_k: int = DEFAULT_TOP_K,
) -> list[dict]:
    """Jalankan seluruh proses dan kembalikan maksimal ``top_k`` rekomendasi.

    Langkah
    -------
    1. ``load_data`` membaca tiga CSV dari ``data/raw`` (path relatif terhadap
       root paket, tidak bergantung folder eksekusi).
    2. ``prepare_product_catalog`` menyaring SKU dengan stok >= 1 dan memberi
       bobot urgensi.
    3. ``build_transaction_matrix`` membentuk keranjang boolean.
    4. ``mine_leader_follower_bundles`` menghasilkan kandidat terurut (rule
       dipilih deterministik, lihat modul ``miner``).
    5. Untuk tiap kandidat, ``optimize_bundle_price`` dihitung. Kandidat yang
       tidak memenuhi batas margin/diskon (``None``) dilewati.
    6. Berhenti setelah ``top_k`` rekomendasi valid terkumpul.

    Parameters
    ----------
    min_support : float, default ``config.DEFAULT_MIN_SUPPORT`` (0.0003)
        Diteruskan ke FP-Growth.
    min_lift : float, default ``config.DEFAULT_MIN_LIFT`` (1.0)
        Diteruskan ke ``association_rules``.
    min_discount_pct : float, default ``config.DEFAULT_MIN_DISCOUNT_PCT`` (0.05)
        Diskon minimum bundle.
    max_discount_pct : float, default ``config.DEFAULT_MAX_DISCOUNT_PCT`` (0.30)
        Diskon maksimum bundle.
    min_margin_pct : float, default ``config.DEFAULT_MIN_MARGIN_PCT`` (0.10)
        Margin minimum terhadap harga beli.
    top_k : int, default ``config.DEFAULT_TOP_K`` (10)
        Jumlah rekomendasi teratas yang dikembalikan.

    Returns
    -------
    list[dict]
        Tiap elemen adalah hasil ``optimize_bundle_price`` yang ditambahi
        ``support``, ``confidence``, dan ``lift`` dari kandidat mining.
        Urutan mengikuti peringkat kandidat (deterministik).

    Contoh
    ------
    >>> hasil = run_bundle_clear_pipeline(min_support=0.0003, top_k=10)
    >>> len(hasil)
    10
    >>> hasil[0]["skus"]
    ['SKU006', 'SKU012', 'SKU018']
    """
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
