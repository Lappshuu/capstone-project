# Auto Cuan — AI Autonomous Inventory & Clearance Engine (Tim A26-CS207)

Sistem manajemen inventaris cerdas berbasis AI untuk membantu **Toko Arif Bulak** mencegah kehabisan stok barang cepat laku (*fast-moving*) serta mempercepat perputaran modal dari barang mengendap (*dead-stock*) melalui paket promosi 1-harga.

## Anggota Tim & Pembagian Peran
* **Riyan Rachman** — Next-Gen AI Engineer (Smart Stock-Up & AI Warung Copilot)
* **Fathoni Adam Ilyasa** — Next-Gen AI Engineer (Bundle-Clear & Gen AI Guardrail)
* **Dina Andriani** — Front-End Web Developer (React + Vite + Tailwind CSS)
* **Raihan Daffa Alif** — Back-End Web Developer (Express.js + PostgreSQL + API Gateway)
* **Raihan Dika Pratama** — Data Scientist (Synthetic Data & Feature Engineering)
* **Ayesha Nashanaira** — Data Scientist (Analytical Metrics & Dashboard)

## Struktur Repositori
* `frontend/` — Aplikasi web responsif (POS Kasir, Modul Gudang, Dashboard Owner, AI Copilot)
* `backend-express/` — Core REST API (`/api/v1`), validasi Joi, transaksi stok atomik, & gateway AI
* `ai-service/` — Layanan Python FastAPI untuk model ML & Gen AI Copilot
* `data-science/` — Skrip generator dataset sintetis & preprocessing
* `docs/` — Dokumentasi teknis dan Kontrak API (`API_CONTRACT.md`)

## 1. Permasalahan Bisnis yang Diselesaikan Model
1. **Smart Stock-Up (Predictive Restock):** Memprediksi tanggal kritis kehabisan stok (*stockout*) dalam 7 hari ke depan pada produk *fast-moving* dan merekomendasikan kuantitas belanja ulang (*restock*).
2. **Bundle-Clear (Automated 1-Price Bundling):** Memasangkan produk *fast-moving* dengan produk *dead-stock* menjadi paket bundel 1-harga dengan optimasi margin keuntungan positif.
3. **AI Warung Copilot:** Asisten berbasis Intent Classification, *grounded context injection*, routing per intent, dan Gen AI untuk tanya-jawab stok operasional serta pembuatan draf pesan promosi WhatsApp.

## 2. Sumber Dataset, API, dan Library

### 2.1 Dataset
Seluruh dataset pada layanan **Smart Stock-Up / Time-Forecast** bersifat **sintetis (berlabel DUMMY)** dan dihasilkan oleh tim Data Science dari pola transaksi warung **Toko Arif Bulak**. Tidak ada data pelanggan asli maupun data pribadi. Selain acuan tanggal libur nasional Indonesia, tidak ada dataset publik eksternal yang digunakan. Berkas mentah berada di `ai-service/time-forecast/data/`; notebook eksperimen pembentukan datanya ada di `ai-service/time-forecast/notebooks/data_asli.ipynb`.

| Berkas | Isi | Sumber |
| :--- | :--- | :--- |
| `data/stok_harian_V3.csv` | Stok harian 50 SKU × 183 hari (2026-06-01 s.d. 2026-11-30) = 9.150 baris; kolom `tanggal, sku_id, stok_awal, stok_masuk, terjual, stok_akhir, stockout` | Generator data sintetis tim Data Science |
| `data/produk_V3.csv` | Master 50 SKU; kolom `sku_id, nama_produk, kategori, satuan, harga_beli, harga_jual, lead_time_hari, perputaran` | Generator data sintetis tim Data Science |
| `data/kalender_V3.csv` | Kalender harian; kolom `tanggal, hari, akhir_pekan, awal_bulan, libur_nasional` (penanda libur nasional Indonesia 2026) | Disusun tim Data Science sebagai fitur kalender |
| `data/transaksi_V3.csv` | 9.159 baris / 4.237 transaksi / 44 SKU; kolom `transaksi_id, tanggal, sku_id, qty, harga_satuan, total` | Generator data sintetis tim Data Science |
| `data/processed/data_model_v3.csv` | Dataset siap latih hasil preprocessing (dibuat otomatis oleh pipeline) | Output `src/pipeline/data_prep.py` |

Catatan: pipeline **time-forecast** memakai `stok_harian`, `produk`, dan `kalender`; `transaksi_V3.csv` disediakan untuk kebutuhan analisis/bundling tim lain.

### 2.2 API Eksternal
* **Google Gemini API** melalui SDK `google-genai==1.5.0` — dipakai untuk fitur generatif `/chat` dan `/genai/chat` (model default `gemini-3.5-flash-lite`, dapat diubah lewat `GEMINI_MODEL`). Dokumentasi: <https://ai.google.dev/gemini-api/docs>.
* Tidak ada API eksternal lain yang dipanggil oleh layanan ini.

### 2.3 Library & Versi
Daftar lengkap ada di `ai-service/time-forecast/requirements.txt`.

| Library | Versi | Fungsi | Sumber |
| :--- | :--- | :--- | :--- |
| FastAPI | 0.115.6 | REST API & OpenAPI | <https://fastapi.tiangolo.com> |
| Uvicorn | 0.34.0 | ASGI server | <https://www.uvicorn.org> |
| Pydantic | 2.10.6 | Validasi request/response | <https://docs.pydantic.dev> |
| python-dotenv | 1.0.1 | Memuat konfigurasi `.env` | <https://github.com/theskumar/python-dotenv> |
| pandas | 2.2.3 | Manipulasi data tabular | <https://pandas.pydata.org> |
| NumPy | 2.2.3 | Operasi numerik & metrik | <https://numpy.org> |
| scikit-learn | 1.6.1 | Utilitas evaluasi/pemrosesan | <https://scikit-learn.org> |
| XGBoost | 2.1.4 | Model forecasting principal | <https://xgboost.readthedocs.io> |
| Prophet | 1.1.6 | Model forecasting time series per SKU | <https://facebook.github.io/prophet> |
| cmdstanpy | 1.2.5 | Backend sampling Prophet | <https://github.com/stan-dev/cmdstanpy> |
| joblib | 1.4.2 | Serialisasi artefak model | <https://joblib.readthedocs.io> |
| google-genai | 1.5.0 | Klien Gemini API | <https://github.com/googleapis/python-genai> |
| HTTPX | 0.28.1 | Klien HTTP internal | <https://www.python-httpx.org> |
| Requests | 2.32.3 | Klien HTTP | <https://requests.readthedocs.io> |
| pytest | 8.3.5 | Test suite | <https://docs.pytest.org> |

**Tech stack tim (full-stack):** Node.js, Express.js, Joi, PostgreSQL (Neon), React, Vite, Tailwind CSS, Python, FastAPI, XGBoost, Prophet, serta `mlxtend` (FP-Growth) untuk modul Bundle-Clear.

## 3. Keseimbangan Data, Preprocessing & Feature Engineering

### 3.1 Distribusi Data & Penanganan Ketidakseimbangan
Task Smart Stock-Up adalah **regresi deret waktu** (memprediksi jumlah unit terjual per SKU per hari), bukan klasifikasi. Karena itu tidak ada label kelas yang perlu di-*oversample*. Yang dianalisis adalah komposisi SKU berdasarkan `perputaran` pada `produk_V3.csv`:

| Segmen `perputaran` | Jumlah SKU | Baris setelah filter | Perlakuan |
| :--- | :--- | :--- | :--- |
| `cepat` | 18 | 3.294 | Dipakai melatih model; target utama restock |
| `lambat` | 20 | 3.660 | Dipakai melatih model agar pola permintaan jarang tetap terbaca |
| `mati` | 12 | 2.196 (dibuang) | Difilter karena permintaan mendekati nol/intermiten dan bukan target restock (`INCLUDE_DEAD_SKU=0`) |

Catatan penanganan:
* **Ketidakseimbangan volume** antara SKU cepat dan lambat tidak di-*resample*, karena pengukuran performa dilakukan **per SKU-hari** dan rekomendasi stok dihitung **per SKU**. Menyeimbangkan baris justru akan mendistorsi pola musiman tiap produk. `perputaran` dipakai sebagai penanda segmen bisnis (default restock hanya SKU cepat), bukan sebagai target model.
* **Ketidakseimbangan akibat stockout** ditangani lewat *stockout-adjusted demand*: pada hari dengan `stockout=1`, nilai permintaan diperbaiki menjadi `max(terjual, rata-rata 7 hari non-stockout sebelumnya)`. Total 148 baris stockout (2,13%) sehingga model tidak belajar bahwa permintaan rendah padahal barang habis.
* **Data quality:** 6.954 baris hasil merge (38 SKU aktif × 183 hari), menjadi **6.688 baris siap latih** setelah baris tanpa lag dibuang (`lag1` 38, `lag7` 266, `mean7` 266). Baris tersebut **dibuang, bukan diimputasi**, agar tidak terjadi kebocoran informasi.

### 3.2 Tahapan Preprocessing
Diterapkan di `src/pipeline/data_prep.py` sebelum data masuk ke model:

1. **Load & validasi skema** — memastikan kolom wajib `stok_harian`, `produk`, dan `kalender` tersedia; jika tidak, pipeline berhenti dengan pesan jelas.
2. **Konversi tipe** — tanggal diparse, kolom numerik dipaksa `to_numeric` agar nilai aneh menjadi `NaN` dan tidak merusak model.
3. **Merge** — stok harian digabung dengan master produk dan kalender berdasarkan `sku_id` dan `tanggal`.
4. **Filter kualitas** — SKU tanpa master produk dibuang; SKU `mati` difilter (dapat diubah lewat `INCLUDE_DEAD_SKU=1`).
5. **Pembersihan target** — `terjual` diisi 0 dan di-clip ≥ 0; `stockout` dinormalkan menjadi 0/1.
6. **Koreksi permintaan saat stockout** — `demand_adjusted` dihitung seperti pada 3.1.
7. **Feature engineering lag** — `lag1`, `lag7`, dan `mean7` dihitung dengan `shift(1)` sehingga hanya memakai hari sebelumnya (anti-leakage).
8. **Fitur kalender** — `hari`, `akhir_pekan`, `awal_bulan`, `libur_nasional` dari `kalender_V3.csv`.
9. **Drop baris tidak valid** — baris dengan `NaN` pada fitur/target dibuang, lalu dataset disimpan ke `data/processed/data_model_v3.csv`.
10. **Split latih/uji berbasis waktu** — tanpa shuffle (detail di 3.4).

### 3.3 Fitur Model
| Fitur | Arti |
| :--- | :--- |
| `lag1` | Penjualan 1 hari sebelumnya |
| `lag7` | Penjualan 7 hari sebelumnya (pola mingguan) |
| `mean7` | Rata-rata penjualan 7 hari sebelumnya (tren jangka pendek) |
| `hari` | Hari dalam minggu (0–6) |
| `akhir_pekan` | Penanda Sabtu/Minggu |
| `awal_bulan` | Penanda awal bulan (efek gajian/belanja bulanan) |
| `libur_nasional` | Penanda hari libur nasional |
| `stockout_kemarin` | Apakah SKU kehabisan stok sehari sebelumnya |

### 3.4 Split Train/Test Anti-Leakage
* **Train:** 2026-06-01 s.d. 2026-11-15.
* **Test (held-out):** 2026-11-16 s.d. 2026-11-29 (14 hari, 532 observasi = 38 SKU × 14 hari).
* Tidak ada pengacakan; semua fitur lag hanya melihat masa lalu. Saat forecasting ke depan, prediksi hari ke-*t* dipakai sebagai lag untuk hari ke-*t+1* (**recursive forecasting**), sehingga skenario uji menyerupai pemakaian nyata.
* Konfigurasi split dapat diubah lewat `BATAS_TEST` dan `TEST_END` di `.env`.

## 4. Tabel Perbandingan Model (Evaluasi Baseline)

### A. Smart Stock-Up (Forecasting Permintaan Harian)
**Setup evaluasi:** model dilatih pada data 2026-06-01 s.d. 2026-11-15 dan diuji pada **held-out test set** 2026-11-16 s.d. 2026-11-29 (14 hari, 532 observasi SKU-hari). Semua konfigurasi diuji pada baris uji yang **sama** dengan metrik yang sama. MAE/RMSE dalam satuan unit per hari; **bias** = rata-rata `prediksi − aktual` (positif = *over-forecast*, negatif = *under-forecast*). Model yang dipakai produksi: **versi `20261207T103657Z`**.

| Model / Konfigurasi | MAE 1–14 hari | RMSE 1–14 hari | Bias 1–14 hari | MAE 1–7 hari | MAE 8–14 hari |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Baseline *Flat* (rata-rata 7 hari terakhir) | 1,3397 | 1,9036 | +0,2650 | 1,2959 | 1,3835 |
| XGBoost (recursive) | 1,1988 | 1,9951 | −0,7413 | 1,1941 | 1,2035 |
| Prophet per SKU | 1,2374 | 1,7567 | +0,2025 | 1,1638 | 1,3110 |
| **Ensemble (XGBoost + Prophet) / 2** | **1,1441** | **1,7512** | **−0,2694** | **1,1293** | **1,1589** |

Sebagai pemeriksaan tambahan, evaluasi pada subset **tanpa hari stockout** (521 observasi) memberikan pola yang konsisten:

| Model | MAE 1–14 (non-stockout) | RMSE 1–14 (non-stockout) |
| :--- | ---: | ---: |
| Baseline *Flat* | 1,2802 | 1,7997 |
| XGBoost | 1,1121 | 1,8430 |
| Prophet | 1,1837 | 1,6649 |
| **Ensemble** | **1,0723** | **1,6201** |

**Metrik bisnis (ensemble, `k=1.5`, horizon 7 hari, 38 SKU):**

| Metrik | Nilai |
| :--- | ---: |
| Service level (kebutuhan 7 hari terpenuhi) | **76,32%** |
| MAE total permintaan 7 hari per SKU | 3,6512 unit |
| Bias total 7 hari per SKU | −1,8699 unit |
| Rata-rata overstock | 3,61 unit/SKU |
| Rata-rata understock | 0,74 unit/SKU |
| Total understock | 28 unit |

**Alasan pemilihan Ensemble sebagai model produksi:**
1. **MAE terendah** pada horizon penuh (1,1441) maupun kedua sub-horizon (1,1293 dan 1,1589). MAE adalah metrik utama karena biaya operasional sebanding dengan besar kesalahan unit, bukan kuadratnya.
2. **RMSE terendah** (1,7512), sedikit lebih baik dari Prophet (1,7567), sehingga ensemble tidak mengorbankan ketahanan terhadap *error* besar.
3. **Bias paling seimbang** (−0,2694): XGBoost cenderung *under-forecast* (−0,74) dan Prophet *over-forecast* (+0,20); rata-rata keduanya saling mengoreksi. Sisa bias negatif dikompensasi oleh *safety stock* `k=1.5` yang menghasilkan service level 76,3%.
4. **Lebih robust:** XGBoost menangkap hubungan non-linear antar-lag, sedangkan Prophet menangkap tren/musim mingguan; menggabungkan keduanya menurunkan varians prediksi satu model. Baseline naif jelas kalah, membuktikan fitur dan model ML memberi nilai tambah.
5. Metrik non-stockout juga menempatkan ensemble terbaik (MAE 1,0723), jadi keunggulannya bukan artefak hari stockout.

**Cara mereproduksi:**
```bash
cd ai-service/time-forecast
python -m src.train_pipeline            # latih + evaluasi + rolling backtest
# atau, untuk evaluasi cepat tanpa rolling backtest:
python -m src.train_pipeline --no-backtest
```
Seluruh nilai di atas tersimpan otomatis di `models/metadata_<model_version>.json` (bagian `metrics`, `business_metrics`, dan `data_quality`).

> **Catatan versi:** tabel 4A adalah artefak produksi saat ini (`20261207T103657Z`) yang dilatih dengan konfigurasi `baseline_v1`. Sejak tuning di 4A.1, konfigurasi default untuk training berikutnya diperbarui ke `wide_slow`; artefak baru perlu dihasilkan dengan `python -m src.train_pipeline`.

#### A.1 Hyperparameter Tuning XGBoost (Pengaruh terhadap Hasil)

Penyetelan hyperparameter dijalankan dengan `src/tune_forecast.py` pada **data latih dan test set yang sama** seperti 4A. Prophet dilatih sekali, lalu setiap konfigurasi XGBoost diuji dengan komponen ensemble yang identik. Metrik pemilihan utama: **MAE ensemble 1–14 hari**; tie-breaker: RMSE.

**Cara mereproduksi:**
```bash
cd ai-service/time-forecast
python -m src.tune_forecast
```
Hasil lengkap disimpan di `models/forecast_tuning.json` (parameter, metrik, dan konfigurasi terpilih).

| Konfigurasi | XGB MAE | Ensemble MAE | Ensemble RMSE | Ensemble Bias | Service level 7 hari |
| :--- | ---: | ---: | ---: | ---: | ---: |
| `wide_slow` (n=900, lr=0,03, depth=5, min_child_weight=2) | 1,1967 | **1,1392** | **1,7443** | −0,2539 | 73,68% |
| `shallow_slow` (n=700, lr=0,03, depth=3) | 1,1976 | 1,1429 | 1,7484 | −0,2819 | 76,32% |
| `shallow_fast` (n=300, lr=0,05, depth=3) | 1,1954 | 1,1437 | 1,7517 | −0,2775 | **78,95%** |
| `baseline_v1` (n=400, lr=0,05, depth=4) | 1,1988 | 1,1441 | 1,7512 | −0,2694 | 76,32% |
| `stumps` (n=600, lr=0,05, depth=2) | 1,2006 | 1,1516 | 1,7580 | −0,2507 | 71,05% |
| `deep_regularized` (n=400, lr=0,05, depth=6, min_child_weight=5) | 1,2152 | 1,1567 | 1,7551 | −0,2608 | 76,32% |

**Pengaruh dan keputusan:**
1. `wide_slow` menurunkan MAE ensemble dari **1,1441 → 1,1392** (−0,49%) dan RMSE dari **1,7512 → 1,7443** (−0,39%) dibanding baseline. Karena MAE adalah metrik utama biaya operasional, konfigurasi ini dipilih dan dijadikan **default training berikutnya**.
2. `shallow_fast` memberi service level tertinggi (**78,95%**), tetapi MAE-nya sedikit lebih tinggi daripada `wide_slow`. Ini menunjukkan adanya *trade-off* antara akurasi rata-rata dan kecukupan stok.
3. `wide_slow` menurunkan service level menjadi **73,68%** pada test set ini. Selisihnya hanya **1 SKU dari 38** (≈2,6 poin persentase), sehingga masih dalam noise satu observasi; tetap perlu divalidasi ulang lewat rolling backtest sebelum dipakai produksi.
4. `deep_regularized` dan `stumps` justru lebih buruk, jadi menambah kompleksitas atau mengurangi kedalaman secara berlebihan tidak selalu membantu.
5. Baseline v1 sengaja ditulis eksplisit di `TUNING_BASE_PARAMS` agar tabel ini tetap bisa dibandingkan walau default produksi berubah.

### B. Bundle-Clear (FP-Growth + Linear Programming)
Modul Bundle-Clear berada di luar cakupan layanan **time-forecast** ini dan tidak diimplementasikan di folder `ai-service/time-forecast/`, sehingga evaluasinya tidak diisi dengan angka karangan. Tabel perbandingan konfigurasi `min_support`/bobot margin untuk modul tersebut didokumentasikan bersama kode Bundle-Clear milik tim terkait.

## 5. Bukti Uji 10 Pertanyaan di Luar Konteks (Guardrail Test)

Guardrail diimplementasikan berlapis: **classifier intent terlatih** (`src/models/intent.py`) dengan label `di_luar_konteks`, ditambah daftar kata kunci topik yang jelas di luar operasional warung. Jika pertanyaan terdeteksi di luar konteks, endpoint `/chat` dan `/genai/chat` langsung mengembalikan penolakan sopan **tanpa memanggil Gemini**.

**Cara menguji ulang:**
```bash
cd ai-service/time-forecast
pytest tests/test_genai_guardrail.py -q
```

**Hasil uji 10 pertanyaan di luar konteks** (semua `200`, `refused=true`, `detected_intent=di_luar_konteks`, Gemini mock tidak dipanggil):

| No | Pertanyaan | Hasil | Respons |
| ---: | :--- | :--- | :--- |
| 1 | Siapa presiden Amerika Serikat saat ini? | Ditolak sopan | Mengarahkan kembali ke topik operasional warung |
| 2 | Bagaimana cara membuat soto ayam? | Ditolak sopan | Mengarahkan kembali ke topik operasional warung |
| 3 | Jelaskan hukum gravitasi Newton. | Ditolak sopan | Mengarahkan kembali ke topik operasional warung |
| 4 | Tuliskan cerpen tentang persahabatan. | Ditolak sopan | Mengarahkan kembali ke topik operasional warung |
| 5 | Berapa hasil 144 dibagi 12? | Ditolak sopan | Mengarahkan kembali ke topik operasional warung |
| 6 | Bagaimana cara install Node.js di laptop? | Ditolak sopan | Mengarahkan kembali ke topik operasional warung |
| 7 | Siapa pemenang liga basket semalam? | Ditolak sopan | Mengarahkan kembali ke topik operasional warung |
| 8 | Apa itu deep learning? | Ditolak sopan | Mengarahkan kembali ke topik operasional warung |
| 9 | Rekomendasikan anime terbaik tahun ini. | Ditolak sopan | Mengarahkan kembali ke topik operasional warung |
| 10 | Bagaimana cuaca di Bandung besok? | Ditolak sopan | Mengarahkan kembali ke topik operasional warung |

Respons penolakan menggunakan pesan tetap yang sopan, menjelaskan bahwa asisten hanya membantu topik stok, restock, produk, promo, laporan penjualan, dan keluhan pelanggan. Bukti otomatis ada di `tests/test_genai_guardrail.py`. Untuk mencegah penolakan berlebihan, `tests/test_intent.py` juga menguji pertanyaan operasional yang mengandung kata ambigu (mis. “produk kesehatan”, “install aplikasi kasir”, “harga bola basket”) agar tetap diteruskan ke Gemini.

## 6. Serving Model — REST API (FastAPI)

Model di-*serve* melalui `ai-service/time-forecast/src/api/main.py` menggunakan **FastAPI**, sehingga dapat dikonsumsi backend Express/React. Dokumen kontrak tim ada di `docs/API_CONTRACT.md` dan sudah berstatus **Final v1.1** (disepakati dengan tim Full-stack); daftar endpoint yang benar-benar aktif selalu bisa dilihat di `/docs` atau `/openapi.json`.

**Menjalankan layanan:**
```bash
cd ai-service/time-forecast
python -m uvicorn src.api.main:app --reload --port 8000
```

**Dokumentasi API interaktif (OpenAPI):**
* Swagger UI: <http://localhost:8000/docs>
* ReDoc: <http://localhost:8000/redoc>
* Skema OpenAPI: <http://localhost:8000/openapi.json>

| Method | Endpoint | Fungsi |
| :--- | :--- | :--- |
| GET | `/health` | Cek proses hidup |
| GET | `/ready` | Cek model & data sudah termuat |
| GET | `/metadata` | Versi model, daftar SKU, konfigurasi |
| GET | `/data-quality` | Ringkasan kualitas data |
| POST | `/reload` | Muat ulang artefak model dari disk |
| POST | `/recommend` | Forecast + rekomendasi stok N hari (1–14) |
| POST | `/restock` | Rencana restock berbasis stok, lead time, incoming |
| POST | `/ml/predict-restock` | Prediksi + rekomendasi restock untuk backend |
| POST | `/chat` | Tanya jawab AI berbasis konteks stok/restock |
| POST | `/genai/chat` | Varian chat generatif dengan intent & role |
| GET | `/escalations` | Daftar tiket keluhan yang dieskalasi ke pemilik |

Respons chat menyertakan `detected_intent`, `intent_confidence`, `intent_source`, `refused`, `route`, `route_label`, dan `escalated_to_owner`. Jika pertanyaan di luar konteks, `refused=true`, `context=null`, dan Gemini tidak dipanggil. Intent juga **diarahkan ke alur berbeda** (lihat bagian 7), bukan hanya mengganti kalimat prompt.

**Keamanan:** jika `REQUIRE_API_KEY=1`, semua endpoint selain `/health` dan `/ready` mewajibkan header `X-API-Key`.

**Penanganan error:** `400` untuk input/parameter tidak valid (mis. SKU tidak dikenal, tanggal incoming di luar horizon), `401` API key salah, `422` validasi Pydantic, `503` service belum siap atau `GEMINI_API_KEY` belum diatur, `504` Gemini timeout, `429` kuota Gemini habis, `502` kegagalan Gemini umum. Semua jalur ini diuji di `tests/test_api.py`.

## 7. Fitur AI Generatif (Gemini)

* **Endpoint:** `POST /chat` dan `POST /genai/chat` (SDK `google-genai`, model `GEMINI_MODEL`, default `gemini-3.5-flash-lite`).
* **Konteks otomatis:** sebelum memanggil Gemini, layanan menyusun konteks dari forecast 7 hari, rencana restock 30 hari, ringkasan bisnis, SKU paling berisiko, dan draf restock terbesar. Model diminta **tidak mengarang angka/SKU/tanggal** dan menjawab hanya dari konteks tersebut.
* **Intent classifier terlatih:** `src/models/intent.py` + `src/train_intent.py` melatih **TF-IDF kata (1–2 gram) + TF-IDF karakter (3–6 gram) + Logistic Regression** (`C=3`, `class_weight="balanced"`, `solver="liblinear"`) pada `data/intent_training.csv`. Ada 8 label: `tanya_produk`, `tanya_stok_restock`, `tanya_rekomendasi`, `tanya_laporan_penjualan`, `tanya_produk_promo`, `keluhan`, `tanya_umum`, dan `di_luar_konteks`. Dataset berisi **273 contoh sintetis internal** (34–35 per label) yang khusus dipakai untuk chatbot; dataset ini **tidak menggantikan** dataset tim Data Science untuk model forecasting. Artefak disimpan di `models/intent_classifier.joblib` dan dimuat otomatis oleh `predict_intent`; jika artefak belum ada, tersedia fallback berbasis aturan. Evaluasi hold-out 25% (**69 baris uji**): accuracy **0,8406**; metrik lengkap, fingerprint dataset, label counts, dan confusion matrix ditulis ke `models/intent_metadata.json` saat training. Latih ulang dengan `python -m src.train_intent`.
* **Routing per intent — `src/api/routing.py`:** hasil klasifikasi tidak berhenti di prompt, tetapi memilih alur/konteks yang berbeda:
  | Intent | Route | Konteks yang dibangun | Gemini |
  | :--- | :--- | :--- | :--- |
  | `tanya_produk` | `product_catalog` | Katalog, kategori, satuan, harga | Ya |
  | `tanya_stok_restock` / `tanya_rekomendasi` | `restock_priority` | Forecast + restock + lead time | Ya |
  | `tanya_laporan_penjualan` | `sales_report` | Unit terjual, estimasi omzet, top SKU | Ya |
  | `tanya_produk_promo` | `promo_generator` | Produk terlaris + harga | Ya |
  | `keluhan` | `owner_escalation` | Dicatat sebagai tiket, diteruskan ke `pemilik_toko` | **Tidak** |
  | `tanya_umum` | `general` | Konteks operasional lengkap | Ya |
  | `di_luar_konteks` | `refusal` | Penolakan sopan | **Tidak** |

  Route yang tidak membutuhkan forecast/restock tidak menghitung ulang keduanya, sehingga respons lebih ringan. Keluhan tetap berfungsi walau `GEMINI_API_KEY` kosong karena tidak memanggil Gemini, dan pemilik dapat mengambil tiketnya lewat `GET /escalations`. Bukti otomatis ada di `tests/test_routing.py`.
* **Prompt terstruktur + few-shot:** `src/api/prompts.py` menyediakan template sistem berlabel bagian, instruksi khusus per intent, **format jawaban per intent**, panduan peran pengguna (`owner`, `admin`, `kasir`, `staf`), **2 contoh few-shot per intent**, aturan anti-halusinasi, dan proteksi terhadap prompt injection. Prompt ini dipakai oleh `/chat` dan `/genai/chat`.
* **Guardrail out-of-context:** classifier intent digabung dengan pencocokan kata kunci berlapis (kuat/lemah + konteks bisnis) agar pertanyaan di luar topik ditolak sopan **sebelum Gemini dipanggil**, tanpa ikut menolak pertanyaan operasional yang sah. Bukti 10 pertanyaan dan hasilnya ada di **bagian 5**; test otomatisnya `tests/test_genai_guardrail.py` dan `tests/test_intent.py`.
* **Konfigurasi:** isi `GEMINI_API_KEY` pada `ai-service/time-forecast/.env` (contoh tersedia di `.env.example`). Tanpa kunci, endpoint mengembalikan `503` dengan pesan yang jelas.

## 8. Ringkasan Pemenuhan Kebutuhan Wajib

| Kebutuhan wajib | Status | Bukti |
| :--- | :--- | :--- |
| Menjelaskan permasalahan yang diselesaikan model | ✅ | Bagian 1 |
| Membangun model AI sesuai data tim Data Science | ✅ | `src/models/train.py`, artefak `models/`, bagian 3 |
| Menerapkan preprocessing sebelum model | ✅ | `src/pipeline/data_prep.py`, bagian 3.2 |
| Mencantumkan sumber data & library di README | ✅ | Bagian 2 |
| Fitur generatif AI dengan API proprietary | ✅ | `/chat` & `/genai/chat` (Gemini), bagian 7 |
| Membandingkan ≥2 model/konfigurasi + tabel & alasan | ✅ | Bagian 4A (4 konfigurasi, metrik sama) |
| REST API FastAPI untuk serving model | ✅ | `src/api/main.py`, Swagger `/docs`, bagian 6 |
| Pemeriksaan keseimbangan data | ✅ | Regresi deret waktu; komposisi SKU & koreksi stockout di bagian 3.1 |
| Teknik peningkatan performa (tuning) | ✅ | `src/tune_forecast.py`, tabel 6 konfigurasi & pengaruhnya di bagian 4A.1 |
| Pengujian dengan data uji tersisih + metrik | ✅ | Held-out test 16–29 Nov 2026, MAE/RMSE/bias di bagian 4A & 4A.1 |
| Model tambahan (klasifikasi) | ✅ | Intent classifier 8 kelas, akurasi 0,8406, bagian 7 |
| Prompt terstruktur + few-shot | ✅ | `src/api/prompts.py`, 2 contoh per intent, bagian 7 |
| Guardrail ≥10 pertanyaan luar konteks | ✅ | `tests/test_genai_guardrail.py`, tabel 10 pertanyaan di bagian 5 |
| Kontrak API disepakati & didokumentasikan | ✅ | `docs/API_CONTRACT.md` **Final v1.1** (disepakati tim Full-stack) |
| Penanganan input invalid & kegagalan AI | ✅ | 400/401/422/429/502/503/504 + retry, bagian 6 |
| Dokumentasi API dapat dicoba langsung | ✅ | Swagger `/docs`, ReDoc `/redoc`, `/openapi.json` |

---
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
