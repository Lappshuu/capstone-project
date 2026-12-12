# Kontrak API — Auto Cuan (Toko Arif Bulak)

**Status:** Draft v1.1 — sudah diselaraskan dengan implementasi FastAPI, **menunggu sign-off tim Full-stack**
**Terakhir diperbarui:** 2026-12-12
**Base URL Express:** `/api/v1`
**Base URL FastAPI:** `http://localhost:8000` (atau nilai `AI_SERVICE_URL` di backend)

> Catatan status: dokumen ini sebelumnya berstatus Draft v1.0 dan belum sepenuhnya cocok dengan kode. Versi v1.1 memperbaiki daftar endpoint, format request/response, autentikasi, dan kode error agar sesuai implementasi di `ai-service/time-forecast`. Item checklist “Menyepakati kontrak API” baru dapat dicentang **TRUE** setelah tim Backend/Frontend menyetujui versi ini (lihat bagian 6).

---

## 1. Konvensi Umum

### 1.1 Format respons

- **FastAPI** mengembalikan JSON langsung (tanpa envelope).
- **Express** boleh membungkus hasilnya menjadi envelope berikut agar konsisten di sisi frontend:

```json
{
  "status": "success",
  "message": "OK",
  "data": {}
}
```

Untuk error di level Express:

```json
{
  "status": "fail",
  "message": "Penjelasan error"
}
```

Envelope Express **tidak** mengubah kontrak internal FastAPI. Backend bertanggung jawab memetakan respons FastAPI ke envelope tersebut.

### 1.2 Autentikasi

- Header: `X-API-Key: <API_KEY>`
- Jika `API_KEY` di-set pada layanan FastAPI, semua endpoint **kecuali** `/health` dan `/ready` mewajibkan header tersebut.
- Jika `REQUIRE_API_KEY=1`, layanan menolak start bila `API_KEY` kosong.
- Tanpa `API_KEY`, endpoint data tidak terproteksi (hanya untuk pengembangan lokal).

### 1.3 Kode error FastAPI

| Kode | Arti | Contoh bentuk respons |
|---:|---|---|
| 400 | Input bisnis tidak valid (SKU tidak dikenal, tanggal di luar horizon, `incoming_stock` salah) | `{"detail": {"message": "...", "errors": ["..."]}}` atau `{"detail": "..."}` |
| 401 | API key salah atau tidak ada | `{"detail": "Invalid or missing API key"}` |
| 422 | Validasi Pydantic gagal (tipe/rentang nilai) | `{"detail": [{"type": "...", "loc": [...], "msg": "..."}]}` |
| 429 | Kuota Gemini habis / rate limit | `{"detail": {"message": "...", "error_code": "..."}}` |
| 502 | Gemini gagal (selain timeout/kuota) | `{"detail": {"message": "Gemini request failed", "error_code": "..."}}` |
| 503 | Layanan belum siap, artefak tidak ada, atau `GEMINI_API_KEY` kosong | `{"detail": "..."}` atau `{"detail": {"message": "...", "error_code": "..."}}` |
| 504 | Gemini timeout | `{"detail": {"message": "Gemini timeout...", "error_code": "..."}}` |

### 1.4 Batas nilai penting

| Parameter | Default | Batas |
|---|---:|---|
| `days` (forecast/chat) | 7 | 1–14 (`MAX_DAYS`) |
| `horizon` / `horizon_days` (restock) | 30 | 1–30 (`RESTOCK_MAX_DAYS`) |
| `k` (safety factor) | 1,5 | > 0 dan ≤ 10 |
| `product_id` | — | ≥ 1 |
| `prompt` / `message` | — | 1–4000 karakter |

---

## 2. Endpoint Core Backend (Express → Frontend)

1. **Login / Role:** `POST /api/v1/auth/login`
   - Body: `{ "role": "owner" }` (pilihan: `owner`, `kasir`, `gudang`)
2. **Daftar Produk:** `GET /api/v1/products`
3. **Scan Barcode (Satuan / Bundel):** `GET /api/v1/products/scan/:barcode`
4. **Update Stok Gudang:** `PATCH /api/v1/products/:id/stock`
   - Body: `{ "current_stock": 25 }`
5. **Transaksi Kasir (Potong Stok Otomatis):** `POST /api/v1/transactions`
   - Body:
     ```json
     {
       "cashier_name": "Kasir 1",
       "items": [
         { "type": "product", "id": 1, "quantity": 2 },
         { "type": "bundle", "id": 3, "quantity": 1 }
       ]
     }
     ```
6. **Daftar Menunggu Approval Owner:** `GET /api/v1/approvals/pending`
7. **Approval 1-Klik Owner:** `PATCH /api/v1/approvals/:type/:id` (`:type` = `restock` / `bundle`)
   - Body: `{ "status": "approved" }`

---

## 3. Endpoint Gateway AI (Express → FastAPI)

### 3.1 Prediksi Restock

- **Express:** `POST /api/v1/ai/stock-forecast`
- **FastAPI:** `POST /ml/predict-restock`

**Request:**

```json
{
  "product_id": 1,
  "horizon_days": 7
}
```

**Response 200:**

```json
{
  "product_id": 1,
  "sku_id": "SKU001",
  "predicted_stockout_date": "2026-12-03",
  "recommended_qty": 24,
  "basis": "tanggal_habis_risiko_or_prediksi",
  "model_version": "20261207T103657Z"
}
```

**Catatan:**
- `product_id` dipetakan ke `sku_id` melalui suffix numerik SKU (contoh: `1` → `SKU001`).
- `predicted_stockout_date` diambil dari `tanggal_habis_risiko`; jika kosong, memakai `tanggal_habis_prediksi`.
- `recommended_qty` berasal dari `draf_qty_restock`.
- Error: `400` jika `product_id` tidak ditemukan; `422` jika validasi gagal; `503` jika model/data belum siap.

### 3.2 AI Warung Copilot

- **Express:** `POST /api/v1/ai/copilot`
- **FastAPI:** `POST /genai/chat`

**Request:**

```json
{
  "user_role": "owner",
  "prompt": "SKU mana yang paling mendesak?",
  "days": 7,
  "k": 1.5,
  "sku_ids": null
}
```

**Response 200 (jawaban normal):**

```json
{
  "detected_intent": "tanya_rekomendasi",
  "intent_confidence": 0.87,
  "intent_source": "model",
  "refused": false,
  "reply": "SKU paling mendesak adalah ...",
  "model": "gemini-3.5-flash-lite",
  "context": {
    "start_date": "2026-12-01",
    "days": 7,
    "k": 1.5,
    "sku_count": 38,
    "restock_summary": {}
  }
}
```

**Response 200 (pertanyaan di luar konteks):**

```json
{
  "detected_intent": "di_luar_konteks",
  "intent_confidence": 1.0,
  "intent_source": "guardrail",
  "refused": true,
  "reply": "Maaf, saya hanya bisa membantu pertanyaan seputar operasional Toko Arif Bulak, ...",
  "answer": "Maaf, saya hanya bisa membantu pertanyaan seputar operasional Toko Arif Bulak, ...",
  "model": "gemini-3.5-flash-lite",
  "context": null
}
```

**Catatan:**
- Jika `GEMINI_API_KEY` kosong: `503`.
- Jika Gemini timeout: `504`; kuota habis: `429`; kegagalan lain: `502`.
- Guardrail menolak pertanyaan di luar konteks **sebelum** Gemini dipanggil.

### 3.3 Rekomendasi Bundel 1-Harga

Endpoint ini **belum tersedia** di layanan `time-forecast`. Modul Bundle-Clear berada di luar cakupan layanan ini dan akan disediakan oleh modul terpisah. Jangan memetakan endpoint ini ke FastAPI sampai implementasinya benar-benar ada.

---

## 4. Endpoint Native FastAPI

Semua endpoint di bawah ini berada di base URL FastAPI.

| Method | Endpoint | Auth | Fungsi |
|---|---|---|---|
| GET | `/health` | Publik | Cek proses hidup; tidak memuat model |
| GET | `/ready` | Publik | Cek model & data sudah termuat; tidak memicu load |
| GET | `/metadata` | API key | Versi model, daftar SKU, metrik, konfigurasi runtime |
| GET | `/data-quality` | API key | Ringkasan kualitas data |
| POST | `/reload` | API key | Muat ulang artefak model & data dari disk |
| POST | `/recommend` | API key | Forecast + rekomendasi stok 1–14 hari |
| POST | `/restock` | API key | Rencana restock berbasis stok, lead time, dan incoming |
| POST | `/ml/predict-restock` | API key | Prediksi ringkas untuk backend |
| POST | `/chat` | API key | Chatbot dengan klasifikasi intent |
| POST | `/genai/chat` | API key | Chatbot dengan intent + role |

### 4.1 `GET /health`

```json
{
  "status": "ok",
  "ready": true,
  "loaded_at": "2026-12-12T10:00:00+00:00",
  "error_code": null
}
```

`status` bernilai `ok` atau `degraded`. Detail error internal tidak ditampilkan.

### 4.2 `GET /ready`

```json
{
  "ready": true,
  "loaded_at": "2026-12-12T10:00:00+00:00",
  "error_code": null
}
```

Mengembalikan `503` bila model/data belum dimuat.

### 4.3 `GET /metadata`

Mengembalikan metadata model (versi, metrik, daftar SKU, konfigurasi restock) ditambah:

```json
{
  "runtime": {
    "loaded_at": "2026-12-12T10:00:00+00:00",
    "max_days": 14,
    "api_auth_enabled": true
  }
}
```

### 4.4 `GET /data-quality`

Mengembalikan ringkasan seperti `rows_raw_merged`, `rows_model`, `skus`, `date_min`, `date_max`, `stockout_rows`, `stockout_rate`, `missing_by_col`, dan `perputaran_counts`.

### 4.5 `POST /reload`

```json
{
  "status": "reloaded",
  "loaded_at": "2026-12-12T10:00:00+00:00",
  "model_version": "20261207T103657Z"
}
```

### 4.6 `POST /recommend`

**Request:**

```json
{
  "days": 7,
  "k": 1.5,
  "sku_ids": ["SKU001", "SKU002"]
}
```

`sku_ids` opsional. Jika diisi, hanya SKU tersebut yang dihitung.

**Response 200:**

```json
{
  "start_date": "2026-12-01",
  "days": 7,
  "k": 1.5,
  "model_version": "20261207T103657Z",
  "items": [
    {
      "sku_id": "SKU001",
      "pred_7d": 41.2345,
      "safety_stock": 9.6321,
      "rekomendasi_stok": 51
    }
  ]
}
```

> Nama kolom `pred_7d` dipertahankan untuk kompatibilitas, tetapi nilainya adalah total prediksi sepanjang `days`.

### 4.7 `POST /restock`

**Request:**

```json
{
  "horizon": 30,
  "k": 1.5,
  "sku_ids": null,
  "only_fast_moving": true,
  "as_of_date": "2026-11-30",
  "incoming_stock": {
    "SKU001": {
      "2026-12-02": 20
    }
  }
}
```

**Aturan `incoming_stock`:**
- Berupa object `SKU -> { "YYYY-MM-DD": qty }`.
- Tanggal harus ISO `YYYY-MM-DD` dan berada dalam horizon `as_of_date+1 .. as_of_date+horizon`.
- Qty harus angka finite > 0.
- Ada batas `MAX_INCOMING_SKUS`, `MAX_INCOMING_DATES_PER_SKU`, dan `MAX_INCOMING_ENTRIES`.

**Response 200:**

```json
{
  "summary": {
    "sku_count": 18,
    "as_of_date": "2026-11-30",
    "start_date": "2026-12-01",
    "horizon": 30,
    "k": 1.5,
    "urgent_count": 2,
    "already_out_count": 0,
    "safe_count": 11,
    "at_risk_count": 7,
    "total_draft_qty": 240,
    "earliest_stockout_date": "2026-12-03",
    "earliest_risk_date": "2026-12-02",
    "incoming_assumed_zero": false
  },
  "items": [
    {
      "sku_id": "SKU001",
      "stok_akhir": 8.0,
      "tanggal_habis_prediksi": "2026-12-03",
      "tanggal_habis_risiko": "2026-12-02",
      "hari_menuju_habis": 3,
      "hari_menuju_habis_risiko": 2,
      "tanggal_pesanan_terakhir": "2026-12-01",
      "lead_time_hari": 2,
      "demand_lead_time": 12.5,
      "safety_stock": 5.3,
      "draf_qty_restock": 10,
      "aman_dalam_horizon": false,
      "urgent": true,
      "status": "urgent",
      "risk_factor_used": 1.4,
      "risk_buffer_used": 0.0
    }
  ],
  "model_version": "20261207T103657Z"
}
```

Status yang mungkin: `aman`, `sudah_habis`, `urgent`, `rencanakan`, `pantau`.

### 4.8 `POST /chat`

Sama seperti `/genai/chat`, tetapi field pertanyaan bernama `message` dan respons jawaban memakai field `answer`:

**Request:**

```json
{
  "message": "Apa rekomendasi hari ini?",
  "days": 7,
  "k": 1.5,
  "sku_ids": null
}
```

**Response 200:**

```json
{
  "answer": "...",
  "detected_intent": "tanya_rekomendasi",
  "intent_confidence": 0.87,
  "intent_source": "model",
  "refused": false,
  "model": "gemini-3.5-flash-lite",
  "context": {}
}
```

### 4.9 `POST /genai/chat`

Lihat bagian 3.2. Field pertanyaan bernama `prompt`, jawaban memakai `reply`, dan mendukung `user_role`.

---

## 5. Ringkasan Perbedaan v1.0 → v1.1

1. Menambahkan autentikasi `X-API-Key` dan endpoint publik `/health`, `/ready`.
2. Menyelaraskan daftar endpoint FastAPI dengan implementasi nyata.
3. Menghapus pemetaan `POST /ml/generate-bundles` dari layanan `time-forecast` karena belum diimplementasikan; Bundle-Clear berada di modul terpisah.
4. Menambahkan kode error `401`, `422`, `429`, `502`, `503`, `504`.
5. Menambahkan contoh request/response untuk endpoint utama.
6. Menjelaskan bahwa FastAPI mengembalikan JSON langsung, sedangkan envelope `{status, message, data}` adalah konvensi Express.
7. Menambahkan aturan validasi `incoming_stock` dan batas nilai parameter.

---

## 6. Sign-off

Kontrak ini belum final sampai seluruh pihak menyetujui. Setelah sign-off, status dokumen dapat diubah menjadi **Final v1.1** dan item checklist “Menyepakati kontrak API” dapat dicentang **TRUE**.

| Komponen | Penanggung jawab | Status |
|---|---|---|
| Layanan AI / FastAPI | Tim AI | Siap direview |
| Gateway Express | Tim Backend | Menunggu |
| Konsumsi Frontend | Tim Frontend | Menunggu |
| Data & metrik | Tim Data Science | Menunggu (opsional) |
