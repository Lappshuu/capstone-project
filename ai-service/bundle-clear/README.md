# Bundle-Clear ML Service

Modul *Machine Learning* dan optimasi untuk merekomendasikan **paket bundling 1-harga** pada ritel UMKM menggunakan strategi **Leader-Follower**: produk cepat laku (*leader*) dipasangkan dengan produk lambat/mati (*follower*) agar stok mengendap (*dead-stock*) ikut terserap tanpa mengorbankan margin keuntungan.

Pipeline mengombinasikan **FP-Growth Association Rule Mining** (`mlxtend`) untuk mencari pola belanja pelanggan dan **Linear Programming** (`PuLP`, dengan *fallback* `scipy.optimize.linprog`) untuk menentukan harga paket paling optimal. Seluruh konstanta utama terpusat di [`src/config.py`](src/config.py) sehingga *notebook*, *pipeline*, dan layanan API memakai parameter yang seragam.

---

## 1. Struktur Proyek

```text
bundle-clear/
├── app.py                         # Layanan FastAPI (/bundle-clear/health, /ml/generate-bundles)
├── Dockerfile                     # Konfigurasi kontainer layanan
├── requirements.txt               # Daftar dependensi Python
├── src/
│   ├── __init__.py                # Dokumentasi paket
│   ├── config.py                  # Konstanta tunggal (support, lift, diskon, margin, bobot)
│   ├── preprocessing.py           # Pembersihan katalog produk & matriks keranjang transaksi
│   ├── miner.py                   # Ekstraksi kandidat Leader-Follower (FP-Growth deterministik)
│   ├── optimizer.py               # Optimasi harga paket tunggal (Linear Programming)
│   └── pipeline.py                # Orkestrasi alur kerja end-to-end
├── notebooks/
│   └── bundle_clear_exp.ipynb     # Eksperimen, visualisasi, & benchmark model
├── tests/
│   └── test_determinism.py        # Pengujian konsistensi (determinisme) hasil pipeline
└── data/raw/                      # Dataset (transaksi_V3, produk_V3, stok_harian_V3, kalender_V3)
```

---

## 2. Instalasi & Cara Menjalankan

### Instalasi Dependensi
Pastikan menggunakan **Python 3.11+**, lalu instal seluruh paket yang dibutuhkan:

```bash
pip install -r requirements.txt
```

> **Versi utama yang digunakan:** `pandas==3.1.2`, `mlxtend==0.25.0`, `PuLP==4.3.1`, `scipy==1.18.1`, `fastapi==0.165.0`, `pydantic==2.14.4`.

### Menjalankan Layanan API
Jalankan server pengembangan FastAPI pada port `8001`:

```bash
uvicorn app:app --reload --port 8001
```

Dokumentasi interaktif Swagger UI dapat diakses melalui `http://localhost:8001/docs`.

### Menjalankan Pipeline via CLI
Untuk menjalankan *pipeline* secara langsung tanpa server HTTP:

```bash
python -m src.pipeline
```

---

## 3. Dokumentasi API (`app.py`)

| Method | Endpoint | Deskripsi |
| :--- | :--- | :--- |
| `GET` | `/bundle-clear/health` | Mengecek status kesehatan layanan (`{"status": "ok", "service": "bundle-clear"}`). |
| `POST` | `/ml/generate-bundles` | Menghasilkan daftar rekomendasi paket *bundling* berdasarkan batas margin minimal. |

### Contoh Request (`POST /ml/generate-bundles`)

```json
{
  "min_margin_pct": 10.0
}
```

> **Catatan:** Nilai `min_margin_pct` dibaca dalam satuan persen (misal `10.0` = `10%`). Nilai `< 1` otomatis dikonversi sebagai rasio untuk kompatibilitas.

### Contoh Response

```json
{
  "bundles": [
    {
      "bundle_code": "BND-20261216-01",
      "bundle_name": "Paket Hemat #1: Mi Instan Goreng + Sabun Mandi Batang + Wafer Cokelat",
      "bundle_price": 9000,
      "total_margin": 1000,
      "items": [
        { "product_id": "SKU006", "quantity": 1 },
        { "product_id": "SKU012", "quantity": 1 },
        { "product_id": "SKU018", "quantity": 1 }
      ]
    }
  ]
}
```

---

## 4. Konfigurasi Parameter (`src/config.py`)

| Konstanta | Nilai Default | Keterangan |
| :--- | :---: | :--- |
| `DEFAULT_MIN_SUPPORT` | `0.0003` | Ambang *support* minimum FP-Growth (~2 transaksi dari 4.237 transaksi). |
| `DEFAULT_MIN_LIFT` | `1.0` | Nilai *lift* minimum aturan asosiasi. |
| `DEFAULT_MAX_LEN` | `3` | Jumlah maksimal SKU dalam satu paket *bundle*. |
| `DEFAULT_FOLLOWER_LABELS` | `("lambat", "mati")` | Kategori perputaran produk yang diprioritaskan menjadi *follower*. |
| `DEFAULT_MIN_DISCOUNT_PCT` | `0.05` | Persentase diskon minimum (5%). |
| `DEFAULT_MAX_DISCOUNT_PCT` | `0.30` | Persentase diskon maksimum (30%). |
| `DEFAULT_MIN_MARGIN_PCT` | `0.10` | Margin keuntungan bersih minimum di atas harga beli/HPP (10%). |
| `DEFAULT_TOP_K` | `10` | Jumlah paket rekomendasi teratas yang dikembalikan. |
| `DEFAULT_ROUND_TO` | `500` | Kelipatan pembulatan harga jual paket (Rp500). |
| `TURNOVER_WEIGHTS` | `{"cepat": 0, "lambat": 1, "mati": 2}` | Bobot prioritas urgensi likuidasi *dead-stock*. |

---

## 5. Arsitektur Modul (`src/`)

1. **`src/preprocessing.py`**
   - `load_data(...)`: Memuat dataset `transaksi_V3.csv`, `produk_V3.csv`, dan `stok_harian_V3.csv` menggunakan *path* relatif terhadap *root* proyek.
   - `prepare_product_catalog(df_prod, df_stok, min_stock=1)`: Mengambil posisi stok akhir terbaru, melakukan *left-join* ke master produk, menormalisasi label perputaran, menambahkan `bobot_prioritas`, serta menyaring produk dengan `stok_akhir < min_stock` (menghasilkan 49 SKU aktif: 17 `cepat`, 20 `lambat`, 12 `mati`).
   - `build_transaction_matrix(df_trx, valid_skus)`: Membentuk matriks transaksi biner `(4.237 transaksi × 49 SKU)` menggunakan `TransactionEncoder` dengan menghapus duplikasi SKU dalam satu struk.

2. **`src/miner.py`**
   - `mine_leader_follower_bundles(...)`: Menjalankan FP-Growth dan menyaring aturan asosiasi berpola *Leader-Follower*.
   - **Seleksi Rule Deterministik:** Aturan dikelompokkan berdasarkan himpunan item (`antecedents ∪ consequents`), lalu dipilih aturan dengan nilai **`lift` tertinggi** (dengan *tie-breaker*: `confidence`, `support`, `antecedent`, `consequent`). Hal ini mengatasi sifat non-deterministik iterasi `frozenset` Python sehingga skor `skor_akhir = skor_urgensi × lift` selalu konsisten di setiap lingkungan eksekusi.

3. **`src/optimizer.py`**
   - `optimize_bundle_price(...)`: Menyelesaikan model *Linear Programming* untuk mencari harga paket tunggal `p` seminimal mungkin yang tetap memenuhi batas kendala:
     - `lower_bound = max(harga_beli × (1 + min_margin), harga_normal × (1 - max_discount))`
     - `upper_bound = harga_normal × (1 - min_discount)`
   - Harga dibulatkan ke kelipatan Rp500 (`round(p / 500) * 500`) dan dijaga agar tetap berada di dalam rentang `[lower_bound, upper_bound]`. Mengembalikan `None` jika kombinasi produk tidak layak secara finansial (*infeasible*).

4. **`src/pipeline.py`**
   - `run_bundle_clear_pipeline(...)`: Mengorkestrasi seluruh tahapan mulai dari pemuatan data hingga optimasi harga per kandidat, dan berhenti setelah memperoleh `top_k` paket valid.

---

## 6. Evaluasi & Perbandingan Model

Evaluasi dilakukan menggunakan metrik kekuatan aturan asosiasi (**Lift**, **Confidence**), cakupan likuidasi inventori (**Paket Mengandung SKU Mati** dan **SKU Lambat**), serta **rata-rata waktu eksekusi (`ms`)** dari 30 kali pengujian untuk memastikan responsivitas API.

### Perbandingan Algoritma (FP-Growth vs. Apriori)

Pengujian dijalankan pada matriks keranjang yang sama (3.165 transaksi multi-item, 49 SKU aktif, `min_support = 0.0003`, `min_lift = 1.0`, `max_len = 3`):

| Model | Rata-rata Waktu (ms) | Frequent Itemsets | Total Rules | Rata-rata Lift | Rata-rata Confidence |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **FP-Growth (Terpilih)** | **53.94 ms** | 814 | 1.530 | 2.9834 | 0.1127 |
| **Apriori** | 75.64 ms | 814 | 1.530 | 2.9834 | 0.1127 |

### Perbandingan Konfigurasi Parameter (`min_support`)

Pengujian variasi ambang batas `min_support` (`min_lift = 1.0`, diskon `5%–30%`, margin minimal `10%`, `top_k = 10`):

| Konfigurasi `min_support` | Bundle Lolos LP (Top-K) | Paket Mengandung SKU `mati` | Paket Mengandung SKU `lambat` | Rata-rata Lift | Rata-rata Diskon (%) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `0.0100` (Konservatif) | 1 | 0 | 1 | 4.2907 | 5.10% |
| `0.0030` (Moderat) | 2 | 0 | 2 | 4.8459 | 5.14% |
| `0.0003` (Final Produksi) | **10** | **1** | **9** | **13.0620** | **12.43%** |

### Alasan Pemilihan Model & Konfigurasi Terbaik

1. **Efisiensi Latensi & Skalabilitas:** FP-Growth menghasilkan aturan asosiasi yang identik secara matematis dengan Apriori, namun mengeksekusinya **~28,7% lebih cepat** (`53,94 ms` vs `75,64 ms`) berkat struktur *FP-Tree* tanpa *candidate generation* berulang.
2. **Cakupan Penuh Inventori Bermasalah:** Konfigurasi `min_support = 0.0003` berhasil menjaring produk bertransaksi rendah yang terlewat oleh ambang konservatif, menghasilkan **10 paket layak jual** (1 paket berisi SKU `mati` dan 9 paket berisi SKU `lambat`) dengan rata-rata *Lift* `13,0620` dan diskon rata-rata `12,43%` tanpa melanggar batas margin profit 10%.

---

## 7. Eksperimen & Pengujian Determinisme

### Memperbarui Output Notebook Eksperimen
Notebook `notebooks/bundle_clear_exp.ipynb` mencakup profil data, eksplorasi kandidat, analisis sensitivitas margin (`5% / 10% / 15%`), visualisasi top-5 paket, serta *benchmark* model. Jalankan perintah berikut dari folder `bundle-clear` untuk mengeksekusi ulang seluruh *cell*:

```bash
jupyter nbconvert --to notebook --execute --inplace \
  --ExecutePreprocessor.timeout=600 notebooks/bundle_clear_exp.ipynb
```

### Menjalankan Unit Test

```bash
python -m unittest discover -s tests -v
```

Pengujian memverifikasi bahwa:
- Output *pipeline* identik pada lingkungan dengan `PYTHONHASHSEED=1` maupun `PYTHONHASHSEED=2`.
- Paket `SKU006 + SKU012 + SKU018` selalu memilih aturan dengan nilai *lift* maksimum (`28.3514`).
- Parameter *default* pada *pipeline* sinkron dengan konstanta eksperimen di `src/config.py`.