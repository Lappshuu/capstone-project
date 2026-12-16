# Bundle-Clear

Modul ML untuk merekomendasikan **bundling produk UMKM** dengan strategi
**Leader-Follower**: produk cepat laku (leader) dipasangkan dengan produk
lambat/mati (follower) supaya dead-stock ikut terserap. Pipeline memakai
**FP-Growth + association rules** (`mlxtend`) lalu **Linear Programming**
(PuLP, fallback SciPy `linprog`) untuk menentukan **satu harga paket**.

Semua parameter utama ada di satu tempat: [`src/config.py`](src/config.py).
Notebook, pipeline, dan API memakai konstanta yang sama.

---

## 1. Instalasi

```bash
pip install -r requirements.txt
```

Versi yang dipakai eksperimen: `pandas==3.1.2`, `mlxtend==0.25.0`,
`PuLP==4.3.1`, `scipy==1.18.1`, `fastapi==0.165.0`, `pydantic==2.14.4`.

---

## 2. Struktur folder

```
bundle-clear/
├── app.py                     # FastAPI: /bundle-clear/health, /ml/generate-bundles
├── src/
│   ├── __init__.py            # Dokumentasi paket
│   ├── config.py              # Konstanta tunggal (support, diskon, margin, bobot)
│   ├── preprocessing.py       # load_data, prepare_product_catalog, build_transaction_matrix
│   ├── miner.py               # mine_leader_follower_bundles (FP-Growth, deterministik)
│   ├── optimizer.py           # optimize_bundle_price (Linear Programming)
│   └── pipeline.py            # run_bundle_clear_pipeline (orkestrasi)
├── notebooks/bundle_clear_exp.ipynb
├── tests/test_determinism.py
└── data/raw/                  # transaksi_V3, produk_V3, stok_harian_V3, kalender_V3
```

---

## 3. Konfigurasi (`src/config.py`)

| Konstanta | Nilai | Arti |
|---|---|---|
| `DEFAULT_MIN_SUPPORT` | `0.0003` | Support minimum FP-Growth (~2 transaksi dari 4.237) |
| `DEFAULT_MIN_LIFT` | `1.0` | Lift minimum aturan asosiasi |
| `DEFAULT_MAX_LEN` | `3` | Maksimal SKU per bundle |
| `DEFAULT_FOLLOWER_LABELS` | `("lambat", "mati")` | Status yang boleh jadi follower |
| `DEFAULT_MIN_DISCOUNT_PCT` | `0.05` | Diskon minimum |
| `DEFAULT_MAX_DISCOUNT_PCT` | `0.30` | Diskon maksimum |
| `DEFAULT_MIN_MARGIN_PCT` | `0.10` | Margin minimum atas harga beli |
| `DEFAULT_TOP_K` | `10` | Jumlah rekomendasi teratas |
| `DEFAULT_ROUND_TO` | `500` | Pembulatan harga ke kelipatan Rp500 |
| `TURNOVER_WEIGHTS` | `{"cepat":0, "lambat":1, "mati":2}` | Bobot urgensi dead-stock |

Sintaks pakai:

```python
from src.config import DEFAULT_MIN_SUPPORT, TURNOVER_WEIGHTS
```

---

## 4. Dokumentasi fungsi

### `src.preprocessing.load_data(...)`

```python
load_data(
    transaksi_path: str | Path = BASE_DIR / "data/raw/transaksi_V3.csv",
    produk_path: str | Path = BASE_DIR / "data/raw/produk_V3.csv",
    stok_path: str | Path = BASE_DIR / "data/raw/stok_harian_V3.csv",
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]
```

- **Parameter**: path tiga CSV. Path default dihitung relatif terhadap root paket,
  jadi aman dipanggil dari folder mana pun.
- **Return**: `(df_trx, df_prod, df_stok)`.
- **Contoh**: `trx, prod, stok = load_data()`

Kolom wajib: transaksi → `transaksi_id`, `sku_id`; produk → `sku_id`,
`nama_produk`, `harga_jual`, `harga_beli`, `perputaran`, `kategori`;
stok → `tanggal`, `sku_id`, `stok_akhir`.

### `src.preprocessing.prepare_product_catalog(df_prod, df_stok, min_stock=1)`

- **Langkah**: ambil stok pada tanggal terakhir → left-join ke master produk →
  normalize `perputaran` → tambah `bobot_prioritas` → buang stok `< min_stock`.
- **Return**: `pd.DataFrame` dengan kolom tambahan `stok_akhir`, `bobot_prioritas`.
- **Contoh**: `catalog = prepare_product_catalog(prod, stok, min_stock=1)`
- Hasil dataset: 49 SKU aktif (`cepat 17`, `lambat 20`, `mati 12`).

### `src.preprocessing.build_transaction_matrix(df_trx, valid_skus)`

- **Parameter**: `valid_skus` = himpunan SKU yang lolos filter stok.
- **Return**: matriks boolean `(4.237 transaksi × 49 SKU)` dari `TransactionEncoder`.
- Duplikat SKU dalam satu transaksi dihapus (keranjang = himpunan).

### `src.miner.mine_leader_follower_bundles(...)`

```python
mine_leader_follower_bundles(
    basket_matrix: pd.DataFrame,
    catalog: pd.DataFrame,
    min_support: float = DEFAULT_MIN_SUPPORT,   # 0.0003
    min_lift: float = DEFAULT_MIN_LIFT,         # 1.0
    max_len: int = DEFAULT_MAX_LEN,             # 3
    follower_labels: tuple[str, ...] = DEFAULT_FOLLOWER_LABELS,
) -> pd.DataFrame
```

- **Return**: kandidat terurut dengan kolom `skus`, `support`, `confidence`,
  `lift`, `skor_urgensi`, `skor_akhir = skor_urgensi × lift`.
- **Seleksi rule (perbaikan utama)**: rule dikelompokkan berdasarkan
  `antecedents ∪ consequents`. Untuk satu bundle diambil rule dengan **lift
  maksimum**; tie-break: `confidence`, `support`, antecedent, consequent.
  Sebelumnya rule pertama dipakai, dan urutan `frozenset` bergantung
  `PYTHONHASHSEED` → lift bisa berubah (`28,3514` / `25,4303` / `6,2909`
  untuk bundle yang sama). Sekarang hasil selalu sama.
- **Contoh**:

```python
from src.miner import mine_leader_follower_bundles
kandidat = mine_leader_follower_bundles(matrix, catalog, min_support=0.0003)
```

### `src.optimizer.optimize_bundle_price(...)`

```python
optimize_bundle_price(
    skus: list[str],
    catalog: pd.DataFrame,
    min_discount_pct: float = 0.05,
    max_discount_pct: float = 0.30,
    min_margin_pct: float = 0.10,
    round_to: int = 500,
) -> dict | None
```

- **Model LP**: variabel tunggal `p` (harga bundle), minimumkan `p` dengan
  `lower_bound = max(biaya×(1+margin), normal×(1−diskon_maks))` dan
  `upper_bound = normal×(1−diskon_min)`.
- **Solver**: PuLP `LpProblem.add_variable` (v3+), fallback `scipy.optimize.linprog`.
- **Return**: `None` kalau SKU tidak lengkap / batas tidak memungkinkan;
  selain itu dict berisi `skus`, `nama_produk`, `perputaran`, `stok_tersedia`,
  `total_harga_normal`, `total_harga_beli`, `harga_bundle`, `hemat_rp`,
  `diskon_persen`, `estimasi_profit`.
- **Pembulatan**: `round(p / 500) * 500`, lalu dijaga tetap di `[lower, upper]`.
  Karena itu harga seperti `Rp34.100` tetap boleh (batas bawah lebih tinggi
  dari kelipatan Rp500 terdekat).
- **Contoh**: `opt = optimize_bundle_price(["SKU006", "SKU012", "SKU018"], catalog)`

### `src.pipeline.run_bundle_clear_pipeline(...)`

```python
run_bundle_clear_pipeline(
    min_support: float = 0.0003,
    min_lift: float = 1.0,
    min_discount_pct: float = 0.05,
    max_discount_pct: float = 0.30,
    min_margin_pct: float = 0.10,
    top_k: int = 10,
) -> list[dict]
```

- **Alur**: `load_data → prepare_product_catalog → build_transaction_matrix →
  mine_leader_follower_bundles → optimize_bundle_price` per kandidat, berhenti
  setelah `top_k` hasil valid.
- **Return**: list hasil optimizer + `support`, `confidence`, `lift`.
- **CLI**: `python -m src.pipeline`

```python
from src.pipeline import run_bundle_clear_pipeline
hasil = run_bundle_clear_pipeline(top_k=10)
```

### `app.py` (FastAPI)

| Method | Endpoint | Fungsi | Keterangan |
|---|---|---|---|
| GET | `/bundle-clear/health` | `health_check()` | Cek layanan |
| POST | `/ml/generate-bundles` | `generate_bundles(payload)` | Body: `{"min_margin_pct": 10}` (persen). Response: `bundles[]` berisi `bundle_name`, `bundle_price`, `total_margin`, `items[]` |

Jalankan: `uvicorn app:app --reload --port 8000`

---

## 5. Notebook eksperimen

`notebooks/bundle_clear_exp.ipynb` sekarang mengimpor konstanta dari
`src.config` pada cell import, sehingga tidak ada angka dobel. Untuk menyegar
output agar sesuai dengan kode terbaru:

```bash
jupyter nbconvert --to notebook --execute --inplace \
  --ExecutePreprocessor.timeout=600 notebooks/bundle_clear_exp.ipynb
```

Jalankan dari folder `bundle-clear` (cell notebook menghitung
`PROJECT_ROOT = Path.cwd().parent`).

Isi eksperimen:
1. Profil data & katalog (49 SKU aktif, 4.237 transaksi unik).
2. Mining kandidat Leader-Follower (`min_support=0.003`).
3. Sensitivitas margin `5% / 10% / 15%` → `5 / 2 / 0` bundle layak.
4. Pipeline final + visualisasi stok dan perbandingan harga (top 5).
5. Benchmark FP-Growth vs Apriori dan perbandingan `min_support`
   `0.01 / 0.003 / 0.0003`.

---

## 6. Tes determinisme

```bash
python -m unittest discover -s tests -v
```

Tes memastikan:
- hasil pipeline identik untuk `PYTHONHASHSEED=1` dan `=2`;
- bundle `SKU006+SKU012+SKU018` selalu memakai lift maksimum `28,3514`;
- default pipeline sama dengan konstanta eksperimen.
