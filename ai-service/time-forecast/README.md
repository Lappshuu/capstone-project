# Time-Forecast (AI Service Workspace)

Workspace untuk fitur **Smart Stock-Up / Time-Forecast**: forecasting permintaan harian
dan rekomendasi restock per SKU, di-*serve* lewat FastAPI.

Dokumentasi lengkap (sumber data/library, preprocessing, perbandingan model, dan
hasil evaluasi) ada di [`README.md` root](../../README.md) bagian 2–8.

## Cara menjalankan

Jalankan semua perintah dari folder ini:

```bash
cd ai-service/time-forecast
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# latih + evaluasi (tambahkan --no-backtest untuk evaluasi cepat)
python -m src.train_pipeline --no-backtest

# latih classifier intent untuk AI Warung Copilot
python -m src.train_intent

# jalankan REST API
python -m uvicorn src.api.main:app --reload --port 8000
```

Dokumentasi API interaktif: <http://localhost:8000/docs> (Swagger) dan
<http://localhost:8000/redoc>. Jalankan test dengan `pytest`.

## Model & evaluasi

* Model: XGBoost (recursive) + Prophet per SKU, digabung sebagai **ensemble** (rata-rata).
* Split anti-leakage: train 2026-06-01 s.d. 2026-11-15, test 2026-11-16 s.d. 2026-11-29.
* Hasil test set (1–14 hari): ensemble MAE **1,1441**, RMSE **1,7512**, bias **−0,2694**;
  service level 7 hari **76,32%** (`k=1.5`, 38 SKU).
* Artefak model dan metadata tersimpan di `models/` (di-*gitignore*). Detail tabel
  perbandingan dan alasan pemilihan ada di README root bagian 4.

## Penyetelan hyperparameter

```bash
python -m src.tune_forecast
```

Membandingkan 6 konfigurasi XGBoost pada train/test set yang sama, lalu menulis
`models/forecast_tuning.json`. Konfigurasi terbaik (`wide_slow`) menurunkan MAE
ensemble dari 1,1441 → **1,1392** dan RMSE 1,7512 → **1,7443**, sehingga
dijadikan default training berikutnya. Tabel lengkap dan *trade-off* service
level ada di README root bagian 4A.1. Artefak produksi lama tetap memakai
`baseline_v1` sampai pipeline dilatih ulang.

## AI Copilot (side quest)

* **Intent classifier terlatih:** TF-IDF kata (1–2 gram) + TF-IDF karakter (3–6 gram) +
  Logistic Regression, dataset `data/intent_training.csv` (273 contoh sintetis internal,
  34–35 per label; bukan pengganti dataset forecasting tim Data Science), artefak
  `models/intent_classifier.joblib`, evaluasi `models/intent_metadata.json`.
  Label: `tanya_produk`, `tanya_stok_restock`, `tanya_rekomendasi`,
  `tanya_laporan_penjualan`, `tanya_produk_promo`, `keluhan`, `tanya_umum`,
  `di_luar_konteks`. Akurasi hold-out 25%: **0,8406** (69 baris uji).
  Latih ulang dengan `python -m src.train_intent`.
* **Routing per intent:** `src/api/routing.py` mengarahkan tiap intent ke alur/konteks
  berbeda (katalog, restock, laporan penjualan, promo, eskalasi keluhan, umum).
  Keluhan dicatat sebagai tiket dan diteruskan ke `pemilik_toko` **tanpa memanggil
  Gemini**; route yang tidak butuh forecast/restock juga tidak menghitung ulang
  keduanya. Uji dengan `pytest tests/test_routing.py -q`.
* **Prompt terstruktur:** `src/api/prompts.py` berisi template sistem, panduan peran,
  instruksi + format jawaban per intent, dan 2 contoh few-shot per intent.
* **Guardrail:** pertanyaan di luar konteks ditolak sopan sebelum Gemini dipanggil.
  Uji dengan `pytest tests/test_genai_guardrail.py tests/test_intent.py -q`;
  hasil 10 pertanyaan ada di README root bagian 5.

## Konfigurasi

Salin `.env.example` menjadi `.env` lalu sesuaikan bila perlu. Parameter penting:
`SAFETY_K`, `MAX_DAYS`, `RESTOCK_MAX_DAYS`, `BATAS_TEST`, `TEST_END`,
`INCLUDE_DEAD_SKU`, `REQUIRE_API_KEY`, `API_KEY`, `GEMINI_API_KEY`, `GEMINI_MODEL`.
Jangan commit file `.env` berisi kredensial.
