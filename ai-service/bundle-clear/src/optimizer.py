import pandas as pd
import pulp


def optimize_bundle_price(
    skus: list[str],
    catalog: pd.DataFrame,
    min_discount_pct: float = 0.05,
    max_discount_pct: float = 0.25,
    min_margin_pct: float = 0.05,
    round_to: int = 500,
) -> dict | None:
    """Menentukan harga tunggal bundle optimal menggunakan Linear Programming."""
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

    # Model Linear Programming: cari harga kompetitif dalam batas margin aman
    prob = pulp.LpProblem("Bundle_Price_Optimization", pulp.LpMinimize)
    bundle_price = pulp.LpVariable("bundle_price")

    prob += bundle_price
    prob += bundle_price >= lower_bound
    prob += bundle_price <= upper_bound

    prob.solve(pulp.PULP_CBC_CMD(msg=False))

    if pulp.LpStatus[prob.status] != "Optimal":
        return None

    raw_price = pulp.value(bundle_price)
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