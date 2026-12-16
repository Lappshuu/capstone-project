"""Bundle-Clear: paket machine learning rekomendasi bundling Leader-Follower.

Modul
-----
config
    Konstanta tunggal (support, lift, diskon, margin, bobot urgensi) yang
    dipakai bersama oleh eksperimen, pipeline, dan API.
preprocessing
    ``load_data``, ``prepare_product_catalog``, ``build_transaction_matrix``.
miner
    ``mine_leader_follower_bundles``: FP-Growth + aturan asosiasi dengan
    pemilihan rule deterministik.
optimizer
    ``optimize_bundle_price``: Linear Programming untuk harga paket tunggal.
pipeline
    ``run_bundle_clear_pipeline``: orkestrasi lengkap, hasil siap dipakai API.

Contoh
------
>>> from src.pipeline import run_bundle_clear_pipeline
>>> rekomendasi = run_bundle_clear_pipeline(top_k=10)
"""

__all__ = [
    "config",
    "preprocessing",
    "miner",
    "optimizer",
    "pipeline",
]
