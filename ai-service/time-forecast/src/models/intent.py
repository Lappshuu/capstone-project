from __future__ import annotations

import hashlib
import json
import math
import re
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.pipeline import FeatureUnion, Pipeline

from src.config import BASE_DIR, MODELS_DIR

INTENT_DATA_PATH = BASE_DIR / "data" / "intent_training.csv"
INTENT_MODEL_PATH = MODELS_DIR / "intent_classifier.joblib"
INTENT_METADATA_PATH = MODELS_DIR / "intent_metadata.json"
INTENT_MODEL_VERSION = "tfidf-word-char__logreg-v2"

OUT_OF_CONTEXT = "di_luar_konteks"
TANYA_UMUM = "tanya_umum"
INTENT_LABELS = [
    "tanya_produk",
    "tanya_stok_restock",
    "tanya_rekomendasi",
    "tanya_laporan_penjualan",
    "tanya_produk_promo",
    "keluhan",
    "tanya_umum",
    OUT_OF_CONTEXT,
]

_MODEL_LOCK = threading.Lock()
_CACHED_MODEL: Pipeline | None = None
_CACHED_MODEL_MTIME: float | None = None

_STRONG_OUT_OF_CONTEXT_PATTERNS = (
    # Politik/berita
    r"\bpresiden\b",
    r"\bpolitik\b",
    r"\bpemilu\b",
    r"\bmenteri\b",
    r"\bpartai\b",
    # Memasak/resep
    r"\bresep\b",
    r"\bmasak\b",
    r"\brendang\b",
    r"\bsoto\b",
    r"\bnasi goreng\b",
    # Sains/teori
    r"\brelativitas\b",
    r"\bgravitasi\b",
    r"\bfisika\b",
    r"\bkimia\b",
    r"\bbiologi\b",
    # Tulisan kreatif
    r"\bpuisi\b",
    r"\bcerpen\b",
    r"\bnovel\b",
    r"\besai\b",
    # Matematika
    r"\bdikali\b",
    r"\bdibagi\b",
    r"\bakar kuadrat\b",
    # Pemrograman/teknologi umum
    r"\bpython\b",
    r"\bjavascript\b",
    r"\bnode\.js\b",
    r"\bkode program\b",
    r"\bcoding\b",
    r"\bmachine learning\b",
    r"\bdeep learning\b",
    r"\bblockchain\b",
    # Olahraga
    r"\bpertandingan\b",
    r"\bliga\b",
    r"\bpiala dunia\b",
    # Hiburan
    r"\banime\b",
    r"\baktor\b",
    r"\bpenyanyi\b",
    r"\bdrakor\b",
    # Geografi
    r"\bibu kota\b",
    r"\bgunung everest\b",
    # Keuangan/terjemahan
    r"\bterjemahkan\b",
    r"\bsaham\b",
    r"\bcrypto\b",
    r"\bbitcoin\b",
)

# Kata kunci lemah hanya menolak jika tidak ada konteks bisnis yang kuat.
# Contoh: "produk kesehatan" dan "install aplikasi kasir" tetap boleh.
_WEAK_OUT_OF_CONTEXT_PATTERNS = (
    r"\bfilm\b",
    r"\blagu\b",
    r"\bbola\b",
    r"\bbasket\b",
    r"\binstall\b",
    r"\bkesehatan\b",
    r"\bolahraga\b",
    r"\bdiet\b",
    r"\bteori\b",
    r"\bberita\b",
    r"\bcuaca\b",
    r"\bprakiraan cuaca\b",
    r"\bsejarah\b",
)

_BUSINESS_CONTEXT_PATTERNS = (
    r"\btoko\b",
    r"\bwarung\b",
    r"\busaha\b",
    r"\bbisnis\b",
    r"\bpelanggan\b",
    r"\bkasir\b",
    r"\bgudang\b",
    r"\bsupplier\b",
    r"\bstok\b",
    r"\brestock\b",
    r"\brestok\b",
    r"\bproduk\b",
    r"\bbarang\b",
    r"\bsku\b",
    r"\bpenjualan\b",
    r"\bomzet\b",
    r"\blaba\b",
    r"\buntung\b",
    r"\brugi\b",
    r"\btransaksi\b",
    r"\bpromo\b",
    r"\bdiskon\b",
    r"\bharga\b",
    r"\bkatalog\b",
    r"\bkategori\b",
    r"\blead time\b",
    r"\bsafety stock\b",
    r"\bincoming\b",
)

_MATH_PATTERN = re.compile(r"\d+\s*[\+\-\*x×/]\s*\d+", re.IGNORECASE)


def _matches_any(patterns: tuple[str, ...], text: str) -> bool:
    return any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in patterns)


@dataclass(frozen=True)
class IntentPrediction:
    label: str
    confidence: float
    source: str


def normalize_text(text: str) -> str:
    text = str(text or "").lower().strip()
    return re.sub(r"\s+", " ", text)


def is_out_of_context(text: str) -> bool:
    normalized = normalize_text(text)
    if not normalized:
        return False
    if bool(_MATH_PATTERN.search(normalized)):
        return True
    if _matches_any(_STRONG_OUT_OF_CONTEXT_PATTERNS, normalized):
        return True
    if _matches_any(_WEAK_OUT_OF_CONTEXT_PATTERNS, normalized):
        # Jangan menolak jika pertanyaan masih punya konteks bisnis yang jelas.
        return not _matches_any(_BUSINESS_CONTEXT_PATTERNS, normalized)
    return False


def rule_based_intent(text: str) -> str:
    """Fallback sederhana bila artefak model belum tersedia."""
    p = f" {normalize_text(text)} "
    rules = [
        ("keluhan", ["komplain", "keluhan", "rusak", "salah kirim", "kecewa", "marah", "refund", "retur"]),
        (
            "tanya_produk_promo",
            [
                "promo",
                "diskon",
                "iklan",
                "whatsapp",
                " wa ",
                "wa ",
                " wa",
                "broadcast",
                "promosi",
                "kampanye",
                "poster",
                "caption",
            ],
        ),
        ("tanya_laporan_penjualan", ["laporan", "penjualan", "omzet", "untung", "laba", "rugi", "transaksi"]),
        ("tanya_rekomendasi", ["rekomendasi", "sarankan", "prioritas", "paling mendesak", "mana dulu"]),
        (
            "tanya_stok_restock",
            [
                "stok",
                "habis",
                "restock",
                "restok",
                "kulakan",
                "pesan barang",
                "supplier",
                "kapan pesan",
                "berapa pesan",
            ],
        ),
        ("tanya_produk", ["produk", "harga", "katalog", "satuan", "merek", "merk", "ukuran", "kategori"]),
    ]
    for intent, keys in rules:
        if any(key in p for key in keys):
            return intent
    return TANYA_UMUM


def load_intent_data(path: str | Path | None = None) -> pd.DataFrame:
    data_path = Path(path) if path else INTENT_DATA_PATH
    if not data_path.exists():
        raise FileNotFoundError(f"Dataset intent tidak ditemukan: {data_path}")
    df = pd.read_csv(data_path)
    missing = {"text", "intent"} - set(df.columns)
    if missing:
        raise ValueError(f"Dataset intent kehilangan kolom: {sorted(missing)}")
    df = df.dropna(subset=["text", "intent"]).copy()
    df["text"] = df["text"].astype(str).map(normalize_text)
    df["intent"] = df["intent"].astype(str).str.strip()
    df = df[df["text"] != ""].drop_duplicates(subset=["text", "intent"]).reset_index(drop=True)
    return df


def _dataset_fingerprint(data: pd.DataFrame) -> str:
    records = sorted(f"{text}\t{intent}" for text, intent in zip(data["text"], data["intent"]))
    return hashlib.sha256("\n".join(records).encode("utf-8")).hexdigest()


def _build_pipeline() -> Pipeline:
    """TF-IDF kata + karakter, lalu Logistic Regression yang menghasilkan probabilitas."""
    features = FeatureUnion(
        [
            (
                "word",
                TfidfVectorizer(
                    lowercase=True,
                    ngram_range=(1, 2),
                    min_df=1,
                    sublinear_tf=True,
                ),
            ),
            (
                "char",
                TfidfVectorizer(
                    analyzer="char_wb",
                    lowercase=True,
                    ngram_range=(3, 6),
                    min_df=1,
                    sublinear_tf=True,
                ),
            ),
        ]
    )
    return Pipeline(
        [
            ("features", features),
            (
                "clf",
                LogisticRegression(
                    max_iter=4000,
                    class_weight="balanced",
                    C=3.0,
                    solver="liblinear",
                    random_state=42,
                ),
            ),
        ]
    )


def train_intent_model(
    df: pd.DataFrame | None = None,
    test_size: float = 0.25,
    random_state: int = 42,
) -> tuple[Pipeline, dict[str, Any]]:
    data = load_intent_data() if df is None else df.copy()
    data["text"] = data["text"].astype(str).map(normalize_text)
    data["intent"] = data["intent"].astype(str).str.strip()
    data = data[(data["text"] != "") & (data["intent"] != "")].reset_index(drop=True)

    label_counts = data["intent"].value_counts()
    if len(label_counts) < 4:
        raise ValueError(f"Minimal 4 intent diperlukan, ditemukan {len(label_counts)}")
    if int(label_counts.min()) < 2:
        raise ValueError("Setiap intent harus punya minimal 2 contoh untuk split evaluasi")

    x_train, x_test, y_train, y_test = train_test_split(
        data["text"],
        data["intent"],
        test_size=test_size,
        random_state=random_state,
        stratify=data["intent"],
    )
    eval_model = _build_pipeline()
    eval_model.fit(x_train, y_train)
    y_pred = eval_model.predict(x_test)

    report = classification_report(y_test, y_pred, output_dict=True, zero_division=0)
    matrix = confusion_matrix(y_test, y_pred, labels=sorted(data["intent"].unique())).tolist()
    metrics: dict[str, Any] = {
        "model_version": INTENT_MODEL_VERSION,
        "dataset_fingerprint": _dataset_fingerprint(data),
        "dataset_rows": int(len(data)),
        "accuracy": float(accuracy_score(y_test, y_pred)),
        "train_rows": int(len(x_train)),
        "test_rows": int(len(x_test)),
        "labels": sorted(data["intent"].unique().tolist()),
        "label_counts": {str(k): int(v) for k, v in label_counts.items()},
        "classification_report": report,
        "confusion_matrix": matrix,
        "confusion_matrix_labels": sorted(data["intent"].unique().tolist()),
    }

    final_model = _build_pipeline()
    final_model.fit(data["text"], data["intent"])
    return final_model, metrics


def save_intent_model(model: Pipeline, metrics: dict[str, Any] | None = None, path: str | Path | None = None) -> Path:
    model_path = Path(path) if path else INTENT_MODEL_PATH
    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, model_path)
    if metrics is not None:
        INTENT_METADATA_PATH.write_text(
            json.dumps(metrics, indent=2, default=str),
            encoding="utf-8",
        )
    return model_path


def load_intent_model(path: str | Path | None = None) -> Pipeline | None:
    global _CACHED_MODEL, _CACHED_MODEL_MTIME

    model_path = Path(path) if path else INTENT_MODEL_PATH
    if not model_path.exists():
        return None

    mtime = model_path.stat().st_mtime
    with _MODEL_LOCK:
        if _CACHED_MODEL is not None and _CACHED_MODEL_MTIME == mtime:
            return _CACHED_MODEL
        try:
            model = joblib.load(model_path)
        except Exception:
            return None
        _CACHED_MODEL = model
        _CACHED_MODEL_MTIME = mtime
        return model


def predict_intent(text: str, model: Pipeline | None = None) -> IntentPrediction:
    normalized = normalize_text(text)
    if not normalized:
        return IntentPrediction(TANYA_UMUM, 0.0, "empty")

    # Guardrail eksplisit untuk topik yang jelas di luar operasional warung.
    if is_out_of_context(normalized):
        return IntentPrediction(OUT_OF_CONTEXT, 1.0, "guardrail")

    selected_model = model or load_intent_model()
    if selected_model is None:
        return IntentPrediction(rule_based_intent(normalized), 0.0, "rule")

    try:
        probabilities = selected_model.predict_proba([normalized])[0]
        classes = list(selected_model.classes_)
        idx = int(probabilities.argmax())
        confidence = float(probabilities[idx])
        if not math.isfinite(confidence):
            confidence = 0.0
        return IntentPrediction(str(classes[idx]), confidence, "model")
    except Exception:
        return IntentPrediction(rule_based_intent(normalized), 0.0, "rule")
