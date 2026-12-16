"""Konfigurasi tunggal untuk seluruh modul Bundle-Clear.

Semua angka yang dipakai eksperimen (notebook) maupun produksi (API/pipeline)
ditaruh di sini supaya tidak ada nilai yang dobel dan berbeda antar file.
Notebook ``notebooks/bundle_clear_exp.ipynb`` mengimpor konstanta-konstanta ini
pada cell import, sehingga hasil eksperimen selalu sejalan dengan kode sumber.

Konstanta
---------
DEFAULT_MIN_SUPPORT : float
    Support minimum itemset FP-Growth. Nilai eksperimen final: 0.0003.
    ~0,03% dari 4.237 transaksi, cukup rendah untuk menangkap pasangan
    leader-follower yang jarang tapi strategis.
DEFAULT_MIN_LIFT : float
    Lift minimum aturan asosiasi. 1.0 berarti pasangan lebih sering muncul
    bersama daripada dugaan independen.
DEFAULT_MAX_LEN : int
    Panjang maksimum itemset (3 SKU per paket).
DEFAULT_FOLLOWER_LABELS : tuple[str, ...]
    Status perputaran yang boleh menjadi follower: "lambat" dan "mati".
DEFAULT_MIN_DISCOUNT_PCT : float
    Diskon minimum yang dirasakan pembeli (5%).
DEFAULT_MAX_DISCOUNT_PCT : float
    Diskon maksimum (30%). Dipakai eksperimen dan ``pipeline.py``/``app.py``.
DEFAULT_MIN_MARGIN_PCT : float
    Margin minimum atas harga beli (10%).
DEFAULT_TOP_K : int
    Jumlah rekomendasi teratas yang dikembalikan pipeline.
DEFAULT_ROUND_TO : int
    Pembulatan harga akhir ke kelipatan Rp500.
TURNOVER_WEIGHTS : dict[str, int]
    Bobot urgensi per status perputaran: cepat=0 (leader), lambat=1,
    mati=2 (dead-stock prioritas utama).
"""

DEFAULT_MIN_SUPPORT: float = 0.0003
DEFAULT_MIN_LIFT: float = 1.0
DEFAULT_MAX_LEN: int = 3
DEFAULT_FOLLOWER_LABELS: tuple[str, ...] = ("lambat", "mati")

DEFAULT_MIN_DISCOUNT_PCT: float = 0.05
DEFAULT_MAX_DISCOUNT_PCT: float = 0.30
DEFAULT_MIN_MARGIN_PCT: float = 0.10
DEFAULT_TOP_K: int = 10
DEFAULT_ROUND_TO: int = 500

TURNOVER_WEIGHTS: dict[str, int] = {
    "cepat": 0,
    "lambat": 1,
    "mati": 2,
}
