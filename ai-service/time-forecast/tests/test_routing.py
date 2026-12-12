import unittest
from unittest import mock

import pandas as pd
from fastapi.testclient import TestClient

from src.api.main import app
from src.api.routing import (
    GENERAL,
    OWNER_ESCALATION,
    PRODUCT_CATALOG,
    PROMO_GENERATOR,
    RESTOCK_PRIORITY,
    SALES_REPORT,
    build_escalation_context,
    build_product_context,
    build_promo_context,
    build_sales_report_context,
    clear_escalations,
    list_escalations,
    record_escalation,
    route_for_intent,
)

VALID_API_KEY = "test-key"


def _tiny_df():
    return pd.DataFrame(
        [
            {
                "tanggal": pd.Timestamp("2026-12-01"),
                "sku_id": "SKU001",
                "nama_produk": "Beras Premium 5kg",
                "kategori": "sembako",
                "satuan": "pak",
                "harga_jual": 66000,
                "terjual": 10,
                "stockout": 0,
                "perputaran": "cepat",
            },
            {
                "tanggal": pd.Timestamp("2026-12-02"),
                "sku_id": "SKU001",
                "nama_produk": "Beras Premium 5kg",
                "kategori": "sembako",
                "satuan": "pak",
                "harga_jual": 66000,
                "terjual": 6,
                "stockout": 1,
                "perputaran": "cepat",
            },
            {
                "tanggal": pd.Timestamp("2026-12-02"),
                "sku_id": "SKU002",
                "nama_produk": "Kopi Saset",
                "kategori": "minuman",
                "satuan": "sachet",
                "harga_jual": 1500,
                "terjual": 20,
                "stockout": 0,
                "perputaran": "cepat",
            },
        ]
    )


class TestRoutingHelpers(unittest.TestCase):
    def test_route_mapping_covers_all_intents(self):
        self.assertEqual(route_for_intent("tanya_produk"), PRODUCT_CATALOG)
        self.assertEqual(route_for_intent("tanya_stok_restock"), RESTOCK_PRIORITY)
        self.assertEqual(route_for_intent("tanya_rekomendasi"), RESTOCK_PRIORITY)
        self.assertEqual(route_for_intent("tanya_laporan_penjualan"), SALES_REPORT)
        self.assertEqual(route_for_intent("tanya_produk_promo"), PROMO_GENERATOR)
        self.assertEqual(route_for_intent("keluhan"), OWNER_ESCALATION)
        self.assertEqual(route_for_intent("tanya_umum"), GENERAL)
        self.assertEqual(route_for_intent("intent_tidak_dikenal"), GENERAL)
        self.assertEqual(route_for_intent(None), GENERAL)

    def test_product_context_contains_catalog_and_price(self):
        context = build_product_context(_tiny_df())
        self.assertIn("katalog_produk", context)
        self.assertIn("SKU001", context)
        self.assertIn("Beras Premium 5kg", context)
        self.assertIn("Rp66.000", context)

    def test_sales_report_context_contains_units_and_revenue(self):
        context = build_sales_report_context(_tiny_df())
        self.assertIn("laporan_penjualan", context)
        self.assertIn("total_terjual_semua=36 unit", context)
        self.assertIn("estimasi_omzet_semua", context)
        self.assertIn("top_sku_7h", context)

    def test_promo_context_contains_top_seller_and_price(self):
        context = build_promo_context(_tiny_df())
        self.assertIn("promo_basis", context)
        self.assertIn("produk_terlaris", context)
        self.assertIn("Kopi Saset", context)

    def test_escalation_record_and_context(self):
        clear_escalations()
        record = record_escalation("Pelanggan komplain barang rusak", user_role="kasir")
        self.assertEqual(record["ticket_id"], "KEL-0001")
        self.assertEqual(record["assigned_to"], "pemilik_toko")
        self.assertEqual(record["status"], "open")
        context = build_escalation_context(record)
        self.assertIn("eskalasi_pemilik", context)
        self.assertIn("diteruskan_ke=pemilik_toko", context)
        self.assertEqual(len(list_escalations()), 1)
        clear_escalations()


class TestChatRoutingAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.auth_patcher = mock.patch("src.api.main.API_KEY", VALID_API_KEY)
        cls.auth_patcher.start()

    @classmethod
    def tearDownClass(cls):
        cls.auth_patcher.stop()

    def setUp(self):
        clear_escalations()

    def tearDown(self):
        clear_escalations()

    def _headers(self):
        return {"X-API-Key": VALID_API_KEY}

    def _fake_gemini(self):
        fake_resp = mock.Mock(text="Jawaban berbasis konteks.")
        fake_client = mock.Mock()
        fake_client.models.generate_content.return_value = fake_resp
        fake_genai = mock.Mock()
        fake_genai.Client.return_value = fake_client
        return fake_client, fake_genai

    def _post_with_gemini(self, prompt):
        fake_client, fake_genai = self._fake_gemini()
        with mock.patch("src.api.main.GEMINI_API_KEY", "test-key"), mock.patch.dict(
            "sys.modules", {"google.genai": fake_genai, "google": mock.Mock(genai=fake_genai)}
        ):
            response = self.client.post("/genai/chat", json={"prompt": prompt}, headers=self._headers())
        return response, fake_client

    def test_product_question_routes_to_catalog(self):
        response, _ = self._post_with_gemini("Berapa harga beras premium?")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["detected_intent"], "tanya_produk")
        self.assertEqual(body["route"], PRODUCT_CATALOG)
        self.assertEqual(body["context"]["restock_summary"], {})

    def test_report_question_routes_to_sales_report(self):
        response, _ = self._post_with_gemini("Bagaimana laporan penjualan minggu ini?")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["detected_intent"], "tanya_laporan_penjualan")
        self.assertEqual(body["route"], SALES_REPORT)

    def test_promo_question_routes_to_promo_generator(self):
        response, _ = self._post_with_gemini("Buatkan promo WA untuk barang cepat habis")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["detected_intent"], "tanya_produk_promo")
        self.assertEqual(body["route"], PROMO_GENERATOR)

    def test_restock_question_routes_to_restock_priority(self):
        response, _ = self._post_with_gemini("SKU mana yang paling mendesak?")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["route"], RESTOCK_PRIORITY)
        self.assertGreater(body["context"]["restock_summary"]["sku_count"], 0)

    def test_complaint_is_escalated_without_gemini(self):
        fake_client, fake_genai = self._fake_gemini()
        with mock.patch("src.api.main.GEMINI_API_KEY", ""), mock.patch.dict(
            "sys.modules", {"google.genai": fake_genai, "google": mock.Mock(genai=fake_genai)}
        ):
            response = self.client.post(
                "/genai/chat",
                json={"user_role": "kasir", "prompt": "Pelanggan komplain barang rusak"},
                headers=self._headers(),
            )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["route"], OWNER_ESCALATION)
        self.assertTrue(body["escalated_to_owner"])
        self.assertEqual(body["escalation"]["assigned_to"], "pemilik_toko")
        self.assertIn(body["escalation"]["ticket_id"], body["reply"])
        fake_client.models.generate_content.assert_not_called()
        self.assertEqual(len(list_escalations()), 1)

        listing = self.client.get("/escalations", headers=self._headers())
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.json()["count"], 1)
        self.assertEqual(listing.json()["items"][0]["ticket_id"], body["escalation"]["ticket_id"])

    def test_escalations_require_api_key(self):
        self.assertEqual(self.client.get("/escalations").status_code, 401)


if __name__ == "__main__":
    unittest.main()
