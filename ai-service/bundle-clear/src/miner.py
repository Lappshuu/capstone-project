import pandas as pd
from mlxtend.frequent_patterns import association_rules, fpgrowth


def mine_leader_follower_bundles(
    basket_matrix: pd.DataFrame,
    catalog: pd.DataFrame,
    min_support: float = 0.01,
    min_lift: float = 1.0,
    max_len: int = 3,
    follower_labels: tuple[str, ...] = ("lambat", "mati", "slow"),
) -> pd.DataFrame:
    """Mencari kandidat bundle yang menggabungkan produk cepat laku & lambat/mati."""
    freq_itemsets = fpgrowth(
        basket_matrix,
        min_support=min_support,
        use_colnames=True,
        max_len=max_len,
    )
    if freq_itemsets.empty:
        return pd.DataFrame()

    rules = association_rules(freq_itemsets, metric="lift", min_threshold=min_lift)
    if rules.empty:
        return pd.DataFrame()

    turnover_map = dict(zip(catalog["sku_id"], catalog["perputaran"]))
    candidates = []
    seen_bundles = set()

    for _, row in rules.iterrows():
        bundle_skus = tuple(sorted(row["antecedents"].union(row["consequents"])))
        if len(bundle_skus) < 2 or bundle_skus in seen_bundles:
            continue

        statuses = [turnover_map.get(sku, "") for sku in bundle_skus]
        has_leader = any(s == "cepat" for s in statuses)
        has_follower = any(s in follower_labels for s in statuses)

        if has_leader and has_follower:
            seen_bundles.add(bundle_skus)
            candidates.append(
                {
                    "skus": list(bundle_skus),
                    "support": round(float(row["support"]), 4),
                    "confidence": round(float(row["confidence"]), 4),
                    "lift": round(float(row["lift"]), 4),
                }
            )

    df_candidates = pd.DataFrame(candidates)
    if not df_candidates.empty:
        df_candidates = df_candidates.sort_values(
            by=["lift", "support"], ascending=False
        ).reset_index(drop=True)
    return df_candidates