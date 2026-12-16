"""Tahap mining Bundle-Clear: FP-Growth + aturan asosiasi Leader-Follower.

Perbaikan penting dibanding versi sebelumnya: untuk setiap kombinasi SKU,
_rule_ yang dipakai dipilih secara deterministik (lift maksimum), bukan rule
pertama yang kebetulan muncul. Urutan ``frozenset`` di pandas/mlxtend bergantung
``PYTHONHASHSEED``, sehingga strategi lama menghasilkan lift dan peringkat yang
berubah-ubah antar proses. Dengan modul ini, hasil identik untuk seed apa pun.
"""

import pandas as pd
from mlxtend.frequent_patterns import association_rules, fpgrowth

from src.config import (
    DEFAULT_FOLLOWER_LABELS,
    DEFAULT_MAX_LEN,
    DEFAULT_MIN_LIFT,
    DEFAULT_MIN_SUPPORT,
    TURNOVER_WEIGHTS,
)

# Alias lama dipertahankan untuk kompatibilitas.
DEFAULT_WEIGHTS = TURNOVER_WEIGHTS

CANDIDATE_COLUMNS = [
    "skus",
    "support",
    "confidence",
    "lift",
    "skor_urgensi",
    "skor_akhir",
]


def _empty_candidates() -> pd.DataFrame:
    """Kembalikan DataFrame kandidat kosong dengan skema kolom yang tetap.

    Returns
    -------
    pd.DataFrame
        DataFrame tanpa baris tetapi memiliki kolom ``CANDIDATE_COLUMNS``,
        sehingga pemanggil tetap bisa mengakses ``df["skus"]`` dengan aman.
    """
    return pd.DataFrame(columns=CANDIDATE_COLUMNS)


def mine_leader_follower_bundles(
    basket_matrix: pd.DataFrame,
    catalog: pd.DataFrame,
    min_support: float = DEFAULT_MIN_SUPPORT,
    min_lift: float = DEFAULT_MIN_LIFT,
    max_len: int = DEFAULT_MAX_LEN,
    follower_labels: tuple[str, ...] = DEFAULT_FOLLOWER_LABELS,
) -> pd.DataFrame:
    """Cari kandidat bundle yang memasangkan leader (cepat) dengan follower.

    Cara kerja
    ----------
    1. ``fpgrowth`` menghasilkan frequent itemset sampai ``max_len`` SKU.
    2. ``association_rules`` membentuk aturan dengan ambang ``min_lift``.
    3. Setiap aturan dikelompokkan berdasarkan ``antecedents ∪ consequents``
       (= satu kombinasi bundle). Untuk bundle 3 SKU, ada 3 Kemungkinan split
       antecedent/consequent dengan lift berbeda; yang diambil adalah split
       dengan **lift terbesar**. Tie-break: confidence, support, lalu antecedent
       dan consequent terurut. Ini membuat pilihan rule tidak bergantung pada
       urutan iterasi ``frozenset`` / ``PYTHONHASHSEED``.
    4. Bundel harus memuat minimal satu "cepat" dan satu follower
       (``"lambat"`` atau ``"mati"``).
    5. ``skor_urgensi`` = jumlah bobot perputaran (cepat=0, lambat=1, mati=2);
       ``skor_akhir = skor_urgensi * lift`` dipakai untuk mengurutkan hasil.

    Parameters
    ----------
    basket_matrix : pd.DataFrame
        Matriks boolean one-hot dari ``build_transaction_matrix``.
    catalog : pd.DataFrame
        Katalog dari ``prepare_product_catalog``. Jika memiliki kolom
        ``bobot_prioritas``, kolom itu dipakai; jika tidak, bobot dihitung dari
        ``perputaran`` memakai ``config.TURNOVER_WEIGHTS``.
    min_support : float, default ``config.DEFAULT_MIN_SUPPORT`` (0.0003)
        Support minimum itemset.
    min_lift : float, default ``config.DEFAULT_MIN_LIFT`` (1.0)
        Lift minimum aturan asosiasi.
    max_len : int, default ``config.DEFAULT_MAX_LEN`` (3)
        Ukuran maksimum itemset/bundle.
    follower_labels : tuple[str, ...], default ``("lambat", "mati")``
        Status perputaran yang diizinkan menjadi follower.

    Returns
    -------
    pd.DataFrame
        Baris kandidat terurut menurun berdasarkan ``skor_akhir``,
        ``skor_urgensi``, ``lift``, ``support``, dan kunci SKU. Kolom:
        ``skus`` (list[str]), ``support``, ``confidence``, ``lift``,
        ``skor_urgensi`` (int), ``skor_akhir`` (float). DataFrame kosong
        dikembalikan dengan kolom yang sama bila tidak ada kandidat.

    Contoh
    ------
    >>> kandidat = mine_leader_follower_bundles(matrix, catalog, min_support=0.0003)
    >>> kandidat[["skus", "lift", "skor_akhir"]].head(3)
    """
    freq_itemsets = fpgrowth(
        basket_matrix,
        min_support=min_support,
        use_colnames=True,
        max_len=max_len,
    )
    if freq_itemsets.empty:
        return _empty_candidates()

    rules = association_rules(freq_itemsets, metric="lift", min_threshold=min_lift)
    if rules.empty:
        return _empty_candidates()

    turnover_map = dict(zip(catalog["sku_id"], catalog["perputaran"]))
    if "bobot_prioritas" in catalog.columns:
        weight_map = dict(zip(catalog["sku_id"], catalog["bobot_prioritas"]))
    else:
        weight_map = {
            sku: DEFAULT_WEIGHTS.get(status, 0)
            for sku, status in turnover_map.items()
        }

    # Kunci: kombinasi SKU -> (kunci pemilih rule, payload kandidat).
    # Kunci pemilih dibandingkan dengan `>` sehingga hasilnya tidak bergantung
    # pada urutan baris `rules` (yang diacak oleh PYTHONHASHSEED).
    best_by_bundle: dict[tuple[str, ...], tuple[tuple, dict]] = {}

    for _, row in rules.iterrows():
        antecedent = tuple(sorted(row["antecedents"]))
        consequent = tuple(sorted(row["consequents"]))
        bundle_skus = tuple(sorted(antecedent + consequent))

        if len(bundle_skus) < 2:
            continue

        statuses = [turnover_map.get(sku, "") for sku in bundle_skus]
        has_leader = any(s == "cepat" for s in statuses)
        has_follower = any(s in follower_labels for s in statuses)
        if not (has_leader and has_follower):
            continue

        lift_val = round(float(row["lift"]), 4)
        confidence_val = round(float(row["confidence"]), 4)
        support_val = round(float(row["support"]), 4)
        # Lift terbesar menang; tie-break deterministik di bawahnya.
        rank_key = (lift_val, confidence_val, support_val, antecedent, consequent)

        if bundle_skus not in best_by_bundle or rank_key > best_by_bundle[bundle_skus][0]:
            skor_urgensi = int(sum(weight_map.get(sku, 0) for sku in bundle_skus))
            payload = {
                "skus": list(bundle_skus),
                "support": support_val,
                "confidence": confidence_val,
                "lift": lift_val,
                "skor_urgensi": skor_urgensi,
                "skor_akhir": round(skor_urgensi * lift_val, 4),
            }
            best_by_bundle[bundle_skus] = (rank_key, payload)

    candidates = [best_by_bundle[key][1] for key in sorted(best_by_bundle)]
    df_candidates = pd.DataFrame(candidates, columns=CANDIDATE_COLUMNS)

    if not df_candidates.empty:
        # Kolom bantu berupa string membuat tie-break akhir ikut deterministik.
        df_candidates["_skus_key"] = df_candidates["skus"].apply("|".join)
        df_candidates = (
            df_candidates.sort_values(
                by=["skor_akhir", "skor_urgensi", "lift", "support", "_skus_key"],
                ascending=False,
            )
            .drop(columns="_skus_key")
            .reset_index(drop=True)
        )
    return df_candidates
