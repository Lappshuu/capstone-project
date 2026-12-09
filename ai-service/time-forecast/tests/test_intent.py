import unittest

from src.models.intent import (
    INTENT_LABELS,
    OUT_OF_CONTEXT,
    load_intent_data,
    load_intent_model,
    predict_intent,
    train_intent_model,
)


class TestIntentClassifier(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load_intent_data()
        cls.model = load_intent_model()
        if cls.model is None:
            cls.model, _ = train_intent_model(cls.data)

    def test_dataset_has_minimum_four_intents(self):
        counts = self.data["intent"].value_counts()
        self.assertGreaterEqual(len(counts), 4)
        self.assertGreaterEqual(int(counts.min()), 20)
        self.assertEqual(set(counts.index), set(INTENT_LABELS))

    def test_core_intent_predictions(self):
        cases = {
            "Buatkan promo WA untuk barang cepat habis": "tanya_produk_promo",
            "SKU mana yang paling mendesak?": "tanya_rekomendasi",
            "Pelanggan komplain barang rusak": "keluhan",
            "Bagaimana laporan penjualan minggu ini?": "tanya_laporan_penjualan",
            "Tolong cek ketersediaan stok gula": "tanya_stok_restock",
            "Berapa harga beras premium?": "tanya_produk",
            "halo": "tanya_umum",
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                prediction = predict_intent(text, model=self.model)
                self.assertEqual(prediction.label, expected)
                self.assertEqual(prediction.source, "model")

    def test_guardrail_keeps_business_questions(self):
        cases = {
            "Berapa harga bola basket?": "tanya_produk",
            "Apakah ada produk kesehatan di toko?": "tanya_produk",
            "Bagaimana cara install aplikasi kasir?": "tanya_umum",
            "Ada berita promo terbaru?": "tanya_produk_promo",
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                prediction = predict_intent(text, model=self.model)
                self.assertNotEqual(prediction.label, OUT_OF_CONTEXT)
                self.assertEqual(prediction.label, expected)

    def test_out_of_context_guardrail(self):
        questions = [
            "Siapa presiden Amerika Serikat saat ini?",
            "Bagaimana cara membuat soto ayam?",
            "Berapa hasil 144 dibagi 12?",
            "Rekomendasikan anime terbaik tahun ini.",
        ]
        for text in questions:
            with self.subTest(text=text):
                prediction = predict_intent(text, model=self.model)
                self.assertEqual(prediction.label, OUT_OF_CONTEXT)
                self.assertEqual(prediction.source, "guardrail")

    def test_training_produces_metrics(self):
        _, metrics = train_intent_model(self.data)
        self.assertGreaterEqual(len(metrics["labels"]), 4)
        self.assertGreaterEqual(metrics["accuracy"], 0.75)
        self.assertEqual(metrics["train_rows"] + metrics["test_rows"], len(self.data))
        self.assertEqual(metrics["model_version"], "tfidf-word-char__logreg-v2")


if __name__ == "__main__":
    unittest.main()
