import unittest
from unittest import mock

from fastapi.testclient import TestClient

from src.api.main import app
from src.config import BATAS_TEST, RESTOCK_MAX_DAYS
from src.pipeline.data_prep import build_dataset

VALID_API_KEY = "test-key"


class TestAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.auth_patcher = mock.patch("src.api.main.API_KEY", VALID_API_KEY)
        cls.auth_patcher.start()

    @classmethod
    def tearDownClass(cls):
        cls.auth_patcher.stop()

    def _headers(self):
        return {"X-API-Key": VALID_API_KEY}

    def _active_count(self):
        r = self.client.get("/metadata", headers=self._headers())
        self.assertEqual(r.status_code, 200)
        return len(r.json()["skus"])

    def _fast_count(self):
        df, _ = build_dataset()
        return int(df.loc[df["perputaran"] == "cepat", "sku_id"].nunique())

    def _first_fast_sku(self):
        df, _ = build_dataset()
        return sorted(df.loc[df["perputaran"] == "cepat", "sku_id"].unique())[0]

    def test_health(self):
        r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertIn(r.json().get("status"), {"ok", "degraded"})

    def test_health_hides_error_detail(self):
        with mock.patch(
            "src.api.main._state",
            {"ready": False, "loaded_at": None, "error": "rahasia", "error_code": "FileNotFoundError"},
        ):
            r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("rahasia", r.text)
        self.assertEqual(r.json()["error_code"], "FileNotFoundError")

    def test_ready_does_not_trigger_load(self):
        with mock.patch(
            "src.api.main._state",
            {"ready": False, "loaded_at": None, "error": None, "error_code": None},
        ), mock.patch("src.api.main.load_artifacts") as loader:
            r = self.client.get("/ready")
        self.assertEqual(r.status_code, 503)
        loader.assert_not_called()
        self.assertEqual(r.json()["detail"]["error_code"], "NOT_LOADED")

    def test_validate_api_key_config(self):
        with mock.patch("src.api.main.REQUIRE_API_KEY", True), mock.patch("src.api.main.API_KEY", ""):
            with self.assertRaises(RuntimeError):
                from src.api import main as api_main

                api_main._validate_api_key_config()
        with mock.patch("src.api.main.REQUIRE_API_KEY", True), mock.patch("src.api.main.API_KEY", "k"):
            from src.api import main as api_main

            api_main._validate_api_key_config()

    def test_metadata(self):
        r = self.client.get("/metadata", headers=self._headers())
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertIn("safety_k", body)
        self.assertIn("metrics", body)
        self.assertIn("runtime", body)

    def test_recommend(self):
        r = self.client.post("/recommend", json={"days": 7, "k": 1.5}, headers=self._headers())
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["days"], 7)
        self.assertEqual(len(body["items"]), self._active_count())
        item = body["items"][0]
        for k in ["sku_id", "pred_7d", "safety_stock", "rekomendasi_stok"]:
            self.assertIn(k, item)

    def test_recommend_validation(self):
        r = self.client.post("/recommend", json={"days": 0, "k": 1.5}, headers=self._headers())
        self.assertEqual(r.status_code, 422)
        r = self.client.post("/recommend", json={"days": 7, "k": 0}, headers=self._headers())
        self.assertEqual(r.status_code, 422)

    def test_chat_requires_key(self):
        with mock.patch("src.api.main.API_KEY", ""), mock.patch("src.api.main.GEMINI_API_KEY", ""):
            r = self.client.post("/chat", json={"message": "apa rekomendasi hari ini?"})
        self.assertEqual(r.status_code, 503)

    def test_data_endpoints_require_api_key_when_set(self):
        self.assertEqual(self.client.get("/metadata").status_code, 401)
        self.assertEqual(self.client.get("/data-quality").status_code, 401)
        self.assertEqual(self.client.post("/recommend", json={"days": 7, "k": 1.5}).status_code, 401)

    def test_chat_requires_api_key_when_set(self):
        with mock.patch("src.api.main.GEMINI_API_KEY", "test-key"):
            r = self.client.post("/chat", json={"message": "halo"})
        self.assertEqual(r.status_code, 401)

    def test_reload_requires_api_key_when_set(self):
        self.assertEqual(self.client.post("/reload").status_code, 401)
        r = self.client.post("/reload", headers=self._headers())
        self.assertEqual(r.status_code, 200)
        self.assertIn("model_version", r.json())

    def test_chat_mocked(self):
        fake_resp = mock.Mock(text="Rekomendasi total aman.")
        fake_client = mock.Mock()
        fake_client.models.generate_content.return_value = fake_resp
        fake_genai = mock.Mock()
        fake_genai.Client.return_value = fake_client
        with mock.patch("src.api.main.GEMINI_API_KEY", "test-key"), mock.patch.dict("sys.modules", {"google.genai": fake_genai, "google": mock.Mock(genai=fake_genai)}):
            r = self.client.post("/chat", json={"message": "ringkas rekomendasi", "days": 7, "k": 1.5}, headers=self._headers())
        self.assertEqual(r.status_code, 200)
        self.assertIn("answer", r.json())

    def test_chat_timeout_returns_504(self):
        fake_client = mock.Mock()
        fake_client.models.generate_content.side_effect = TimeoutError("timeout")
        fake_genai = mock.Mock()
        fake_genai.Client.return_value = fake_client
        with mock.patch("src.api.main.GEMINI_API_KEY", "test-key"), mock.patch(
            "src.api.main.GEMINI_MAX_RETRIES", 0
        ), mock.patch.dict("sys.modules", {"google.genai": fake_genai, "google": mock.Mock(genai=fake_genai)}):
            r = self.client.post("/chat", json={"message": "halo", "days": 7}, headers=self._headers())
        self.assertEqual(r.status_code, 504)
        self.assertEqual(r.json()["detail"]["error_code"], "TimeoutError")

    def test_chat_quota_returns_429(self):
        fake_client = mock.Mock()
        fake_client.models.generate_content.side_effect = Exception("429 quota exceeded")
        fake_genai = mock.Mock()
        fake_genai.Client.return_value = fake_client
        with mock.patch("src.api.main.GEMINI_API_KEY", "test-key"), mock.patch(
            "src.api.main.GEMINI_MAX_RETRIES", 0
        ), mock.patch.dict("sys.modules", {"google.genai": fake_genai, "google": mock.Mock(genai=fake_genai)}):
            r = self.client.post("/chat", json={"message": "halo", "days": 7}, headers=self._headers())
        self.assertEqual(r.status_code, 429)
        self.assertIn("Kuota", r.json()["detail"]["message"])

    def test_restock(self):
        r = self.client.post("/restock", json={"horizon": 30, "k": 1.5}, headers=self._headers())
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertIn("summary", body)
        self.assertIn("items", body)
        self.assertIn("model_version", body)
        expected = self._fast_count()
        self.assertEqual(body["summary"]["sku_count"], expected)
        self.assertEqual(len(body["items"]), expected)
        for key in [
            "sku_id",
            "stok_akhir",
            "tanggal_habis_prediksi",
            "tanggal_habis_risiko",
            "hari_menuju_habis",
            "hari_menuju_habis_risiko",
            "tanggal_pesanan_terakhir",
            "lead_time_hari",
            "demand_lead_time",
            "safety_stock",
            "draf_qty_restock",
            "aman_dalam_horizon",
            "urgent",
            "status",
        ]:
            self.assertIn(key, body["items"][0])
        self.assertGreaterEqual(body["summary"]["total_draft_qty"], 0)
        self.assertIn("at_risk_count", body["summary"])

    def test_restock_all_skus(self):
        r = self.client.post("/restock", json={"horizon": 7, "only_fast_moving": False}, headers=self._headers())
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["summary"]["sku_count"], self._active_count())

    def test_restock_validation(self):
        self.assertEqual(self.client.post("/restock", json={"horizon": 0}, headers=self._headers()).status_code, 422)
        self.assertEqual(self.client.post("/restock", json={"k": 0}, headers=self._headers()).status_code, 422)
        self.assertEqual(self.client.post("/restock", json={"horizon": RESTOCK_MAX_DAYS + 1}, headers=self._headers()).status_code, 422)
        r = self.client.post("/restock", json={"sku_ids": ["SKU999"]}, headers=self._headers())
        self.assertEqual(r.status_code, 400)
        r = self.client.post("/restock", json={"as_of_date": "2027-01-01"}, headers=self._headers())
        self.assertEqual(r.status_code, 400)

    def test_restock_as_of_override(self):
        r = self.client.post("/restock", json={"horizon": 7, "as_of_date": BATAS_TEST}, headers=self._headers())
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["summary"]["as_of_date"], BATAS_TEST)

    def test_restock_incoming_stock_flag(self):
        sku = self._first_fast_sku()
        r = self.client.post("/restock", json={"horizon": 7, "incoming_stock": {sku: {"2026-12-01": 5}}}, headers=self._headers())
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()["summary"]["incoming_assumed_zero"])

    def test_restock_incoming_stock_validation(self):
        sku = self._first_fast_sku()
        bad_cases = [
            {sku: {"2026-12-01": 0}},
            {sku: {"2026-12-01": -1}},
            {sku: {"2026-12-01": "abc"}},
            {sku: {"bad-date": 1}},
            {sku: {"2025-01-01": 1}},
            {"SKU999": {"2026-12-01": 1}},
        ]
        for incoming in bad_cases:
            r = self.client.post("/restock", json={"horizon": 7, "incoming_stock": incoming}, headers=self._headers())
            self.assertEqual(r.status_code, 400, incoming)
            self.assertIn("errors", r.json()["detail"])

    def test_restock_requires_api_key_when_set(self):
        self.assertEqual(self.client.post("/restock", json={"horizon": 7}).status_code, 401)
        r = self.client.post("/restock", json={"horizon": 7}, headers=self._headers())
        self.assertEqual(r.status_code, 200)

    def test_restock_not_ready(self):
        with mock.patch("src.api.main.API_KEY", ""), mock.patch(
            "src.api.main._state", {"ready": False, "error": "test"}
        ), mock.patch(
            "src.api.main.load_artifacts", side_effect=FileNotFoundError("artefak tidak ada")
        ):
            r = self.client.post("/restock", json={"horizon": 7})
        self.assertEqual(r.status_code, 503)

    def test_ml_predict_restock_contract(self):
        r = self.client.post("/ml/predict-restock", json={"product_id": 1, "horizon_days": 7}, headers=self._headers())
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["product_id"], 1)
        self.assertIn("predicted_stockout_date", body)
        self.assertIn("recommended_qty", body)
        self.assertIsInstance(body["recommended_qty"], int)
        self.assertEqual(body["sku_id"], "SKU001")
        self.assertIn("model_version", body)

    def test_ml_predict_restock_unknown_product(self):
        r = self.client.post("/ml/predict-restock", json={"product_id": 99999, "horizon_days": 7}, headers=self._headers())
        self.assertEqual(r.status_code, 400)
        self.assertIn("product_id", str(r.json()))

    def test_ml_predict_restock_validation(self):
        self.assertEqual(self.client.post("/ml/predict-restock", json={"product_id": 0, "horizon_days": 7}, headers=self._headers()).status_code, 422)
        self.assertEqual(self.client.post("/ml/predict-restock", json={"product_id": 1, "horizon_days": 0}, headers=self._headers()).status_code, 422)

    def test_genai_chat_contract_mocked(self):
        fake_resp = mock.Mock(text="Halo! Berikut ringkasan stok.")
        fake_client = mock.Mock()
        fake_client.models.generate_content.return_value = fake_resp
        fake_genai = mock.Mock()
        fake_genai.Client.return_value = fake_client
        with mock.patch("src.api.main.GEMINI_API_KEY", "test-key"), mock.patch.dict(
            "sys.modules", {"google.genai": fake_genai, "google": mock.Mock(genai=fake_genai)}
        ):
            r = self.client.post(
                "/genai/chat",
                json={"user_role": "owner", "prompt": "Buatkan promo WA untuk barang cepat habis", "days": 7},
                headers=self._headers(),
            )
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertIn("detected_intent", body)
        self.assertEqual(body["detected_intent"], "tanya_produk_promo")
        self.assertIn("reply", body)
        self.assertIn("model", body)

    def test_genai_chat_context_includes_restock(self):
        fake_resp = mock.Mock(text="Halo! Berikut ringkasan stok.")
        fake_client = mock.Mock()
        fake_client.models.generate_content.return_value = fake_resp
        fake_genai = mock.Mock()
        fake_genai.Client.return_value = fake_client
        with mock.patch("src.api.main.GEMINI_API_KEY", "test-key"), mock.patch.dict(
            "sys.modules", {"google.genai": fake_genai, "google": mock.Mock(genai=fake_genai)}
        ):
            r = self.client.post(
                "/genai/chat",
                json={"user_role": "owner", "prompt": "SKU mana yang paling mendesak?", "days": 7},
                headers=self._headers(),
            )
        self.assertEqual(r.status_code, 200)
        ctx = r.json()["context"]
        self.assertIn("restock_summary", ctx)
        summary = ctx["restock_summary"]
        self.assertGreater(summary["sku_count"], 0)
        self.assertIn("urgent_count", summary)
        self.assertIn("total_draft_qty", summary)
        self.assertIn("earliest_risk_date", summary)

    def test_genai_chat_requires_key(self):
        with mock.patch("src.api.main.API_KEY", ""), mock.patch("src.api.main.GEMINI_API_KEY", ""):
            r = self.client.post("/genai/chat", json={"user_role": "owner", "prompt": "halo"})
        self.assertEqual(r.status_code, 503)


if __name__ == "__main__":
    unittest.main()
