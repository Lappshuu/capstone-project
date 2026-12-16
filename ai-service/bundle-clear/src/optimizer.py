"""Optimasi harga tunggal bundle dengan Linear Programming.

Model satu variabel: harga bundle ``p``. Karena fungsi tujuan hanya
meminimalkan ``p``, solver selalu memilih batas bawah yang masih memenuhi
margin dan batas diskon. Pembulatan ke Rp500 dilakukan setelahnya, lalu
dijaga agar tidak keluar dari rentang yang diizinkan.
"""

import pandas as pd
import pulp
from scipy.optimize import linprog

from src.config import (
    DEFAULT_MAX_DISCOUNT_PCT,
    DEFAULT_MIN_DISCOUNT_PCT,
    DEFAULT_MIN_MARGIN_PCT,
    DEFAULT_ROUND_TO,
)


def optimize_bundle_price(
    skus: list[str],
    catalog: pd.DataFrame,
    min_discount_pct: float = DEFAULT_MIN_DISCOUNT_PCT,
    max_discount_pct: float = DEFAULT_MAX_DISCOUNT_PCT,
    min_margin_pct: float = DEFAULT_MIN_MARGIN_PCT,
    round_to: int = DEFAULT_ROUND_TO,
) -> dict | None:
    """Tentukan harga satu paket (1 harga untuk semua SKU) yang layak.

    Batas harga
    -----------
    - ``min_allowed_price = total_harga_beli * (1 + min_margin_pct)``
    - ``floor_discount_price = total_harga_normal * (1 - max_discount_pct)``
    - ``lower_bound = max(min_allowed_price, floor_discount_price)``
    - ``upper_bound = total_harga_normal * (1 - min_discount_pct)``

    Jika ``lower_bound > upper_bound`` tidak ada harga yang memenuhi syarat,
    fungsi mengembalikan ``None`` sehingga kandidat dilewati pipeline.

    Solver
    ------
    Memakai PuLP (API ``LpProblem.add_variable``, PuLP v3+). Jika PuLP gagal,
    fallback ke ``scipy.optimize.linprog`` dengan satu variabel dan bound yang
    sama, sehingga hasil tetap identik secara matematis.

    Parameters
    ----------
    skus : list[str]
        SKU yang akan dibundel. Harus semuanya ada di ``catalog``.
    catalog : pd.DataFrame
        Katalog dari ``prepare_product_catalog``; kolom yang dipakai:
        ``sku_id``, ``nama_produk``, ``perputaran``, ``stok_akhir``,
        ``harga_jual``, ``harga_beli``.
    min_discount_pct : float, default ``config.DEFAULT_MIN_DISCOUNT_PCT`` (0.05)
        Diskon minimum (dipakai sebagai batas atas harga).
    max_discount_pct : float, default ``config.DEFAULT_MAX_DISCOUNT_PCT`` (0.30)
        Diskon maksimum (dipakai sebagai batas bawah harga tambahan).
    min_margin_pct : float, default ``config.DEFAULT_MIN_MARGIN_PCT`` (0.10)
        Margin minimum terhadap total harga beli.
    round_to : int, default ``config.DEFAULT_ROUND_TO`` (500)
        Kelipatan pembulatan harga akhir (Rp500).

    Returns
    -------
    dict | None
        ``None`` bila SKU tidak lengkap atau tidak ada harga yang layak.
        Jika layak, dict berisi: ``skus``, ``nama_produk``, ``perputaran``,
        ``stok_tersedia`` (stok minimum anggota), ``total_harga_normal``,
        ``total_harga_beli``, ``harga_bundle``, ``hemat_rp``,
        ``diskon_persen``, ``estimasi_profit``.

    Contoh
    ------
    >>> opt = optimize_bundle_price(["SKU006", "SKU012", "SKU018"], catalog)
    >>> opt["harga_bundle"], opt["diskon_persen"]
    (9000, 10.0)
    """
    items = catalog[catalog["sku_id"].isin(skus)]
    if len(items) != len(skus):
        return None

    total_normal = float(items["harga_jual"].sum())
    total_cost = float(items["harga_beli"].sum())

    # Batas bawah harga agar margin tetap terjaga, batas atas agar diskon terasa
    min_allowed_price = total_cost * (1.0 + min_margin_pct)
    max_allowed_price = total_normal * (1.0 - min_discount_pct)
    floor_discount_price = total_normal * (1.0 - max_discount_pct)

    lower_bound = max(min_allowed_price, floor_discount_price)
    upper_bound = max_allowed_price

    if lower_bound > upper_bound:
        return None

    # Model Linear Programming (PuLP v3 API dengan fallback SciPy linprog)
    try:
        prob = pulp.LpProblem("Bundle_Price_Optimization", pulp.LpMinimize)
        bundle_price = prob.add_variable(
            "bundle_price", low_bound=lower_bound, up_bound=upper_bound
        )
        prob += bundle_price
        prob.solve()
        raw_price = float(pulp.value(bundle_price))
    except Exception:
        res = linprog(c=[1.0], bounds=[(lower_bound, upper_bound)], method="highs")
        if not res.success:
            return None
        raw_price = float(res.x[0])

    # Pembulatan ke kelipatan Rp500 terdekat sambil menjaga batas atas & bawah
    final_price = round(raw_price / round_to) * round_to
    final_price = max(lower_bound, min(upper_bound, final_price))

    profit = final_price - total_cost
    discount_pct = ((total_normal - final_price) / total_normal) * 100

    return {
        "skus": skus,
        "nama_produk": items["nama_produk"].tolist(),
        "perputaran": items["perputaran"].tolist(),
        "stok_tersedia": int(items["stok_akhir"].min()),
        "total_harga_normal": int(total_normal),
        "total_harga_beli": int(total_cost),
        "harga_bundle": int(round(final_price)),
        "hemat_rp": int(round(total_normal - final_price)),
        "diskon_persen": round(discount_pct, 2),
        "estimasi_profit": int(round(profit)),
    }
