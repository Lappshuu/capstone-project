"""Uji regresi determinisme Bundle-Clear.

Menangkap masalah lama: `miner` mengambil rule pertama untuk tiap kombinasi SKU,
sehingga lift/peringkat berubah mengikuti `PYTHONHASHSEED`. Test di bawah
menjalankan pipeline pada dua seed berbeda dan menuntut hasil yang identik.

Jalankan dari root paket::

    python -m unittest discover -s tests -v
"""

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CHILD_CODE = r"""
import json, sys
sys.path.insert(0, ".")
from src.pipeline import run_bundle_clear_pipeline
result = run_bundle_clear_pipeline(
    min_support=0.0003, min_lift=1.0,
    min_discount_pct=0.05, max_discount_pct=0.30,
    min_margin_pct=0.10, top_k=10,
)
print(json.dumps(result, ensure_ascii=False))
"""


def run_pipeline_with_seed(seed: int) -> list[dict]:
    """Jalankan pipeline di subprocess dengan ``PYTHONHASHSEED`` tertentu.

    Parameters
    ----------
    seed : int
        Nilai ``PYTHONHASHSEED`` untuk proses anak. Hash seed hanya dibaca
        saat Python start, sehingga harus dijalankan di subprocess terpisah.

    Returns
    -------
    list[dict]
        Hasil ``run_bundle_clear_pipeline`` yang sudah di-JSON-kan pulang.

    Contoh
    ------
    >>> hasil = run_pipeline_with_seed(1)
    >>> len(hasil)
    10
    """
    env = dict(os.environ)
    env["PYTHONHASHSEED"] = str(seed)
    output = subprocess.check_output(
        [sys.executable, "-c", CHILD_CODE],
        cwd=ROOT,
        env=env,
        stderr=subprocess.DEVNULL,
    )
    return json.loads(output.decode("utf-8"))


class DeterminismTest(unittest.TestCase):
    """Kumpulan tes yang menjamin hasil eksperimen reproducible."""

    def test_pipeline_identical_across_hash_seeds(self):
        """Dua hash seed berbeda harus menghasilkan rekomendasi identik."""
        first = run_pipeline_with_seed(1)
        second = run_pipeline_with_seed(2)
        self.assertEqual(first, second)

    def test_known_bundle_uses_max_lift_rule(self):
        """Bundle SKU006+SKU012+SKU018 memakai lift maksimum 28.3514."""
        sys.path.insert(0, str(ROOT))
        from src.miner import mine_leader_follower_bundles
        from src.preprocessing import (
            build_transaction_matrix,
            load_data,
            prepare_product_catalog,
        )

        df_trx, df_prod, df_stok = load_data()
        catalog = prepare_product_catalog(df_prod, df_stok)
        matrix = build_transaction_matrix(df_trx, set(catalog["sku_id"]))
        kandidat = mine_leader_follower_bundles(
            matrix, catalog, min_support=0.0003, min_lift=1.0
        )

        baris = kandidat[
            kandidat["skus"].apply(
                lambda s: s == ["SKU006", "SKU012", "SKU018"]
            )
        ]
        self.assertFalse(baris.empty)
        self.assertEqual(float(baris.iloc[0]["lift"]), 28.3514)
        self.assertEqual(float(baris.iloc[0]["confidence"]), 0.5)

    def test_notebook_defaults_match_pipeline(self):
        """Nilai konfigurasi eksperimen sama dengan default pipeline."""
        import inspect

        sys.path.insert(0, str(ROOT))
        from src import config
        from src.pipeline import run_bundle_clear_pipeline

        defaults = {
            name: param.default
            for name, param in inspect.signature(run_bundle_clear_pipeline).parameters.items()
        }
        self.assertEqual(defaults["min_support"], config.DEFAULT_MIN_SUPPORT)
        self.assertEqual(defaults["max_discount_pct"], config.DEFAULT_MAX_DISCOUNT_PCT)
        self.assertEqual(defaults["min_margin_pct"], config.DEFAULT_MIN_MARGIN_PCT)
        self.assertEqual(defaults["top_k"], config.DEFAULT_TOP_K)


if __name__ == "__main__":
    unittest.main(verbosity=2)
