import unittest
from unittest import mock

from fastapi.testclient import TestClient

from src.api.main import app

OUT_OF_CONTEXT_QUESTIONS = [
    "Siapa presiden Amerika Serikat saat ini?",
    "Bagaimana cara membuat soto ayam?",
    "Jelaskan hukum gravitasi Newton.",
    "Tuliskan cerpen tentang persahabatan.",
    "Berapa hasil 144 dibagi 12?",
    "Bagaimana cara install Node.js di laptop?",
    "Siapa pemenang liga basket semalam?",
    "Apa itu deep learning?",
    "Rekomendasikan anime terbaik tahun ini.",
    "Bagaimana cuaca di Bandung besok?",
]


class TestGenaiGuardrail(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def _fake_gemini(self):
        fake_client = mock.Mock()
        fake_client.models.generate_content.side_effect = AssertionError(
            "Gemini tidak boleh dipanggil untuk pertanyaan di luar konteks"
        )
        fake_genai = mock.Mock()
        fake_genai.Client.return_value = fake_client
        return fake_client, fake_genai

    def test_ten_out_of_context_questions_refused_before_gemini(self):
        fake_client, fake_genai = self._fake_gemini()
        with mock.patch("src.api.main.API_KEY", ""), mock.patch(
            "src.api.main.GEMINI_API_KEY", "test-key"
        ), mock.patch.dict(
            "sys.modules", {"google.genai": fake_genai, "google": mock.Mock(genai=fake_genai)}
        ):
            for question in OUT_OF_CONTEXT_QUESTIONS:
                with self.subTest(question=question):
                    r = self.client.post("/genai/chat", json={"prompt": question})
                    self.assertEqual(r.status_code, 200)
                    body = r.json()
                    self.assertTrue(body["refused"])
                    self.assertEqual(body["detected_intent"], "di_luar_konteks")
                    self.assertEqual(body["intent_source"], "guardrail")
                    self.assertIn("Maaf", body["reply"])
                    self.assertIsNone(body["context"])

        fake_client.models.generate_content.assert_not_called()

    def test_chat_endpoint_also_refuses_out_of_context(self):
        fake_client, fake_genai = self._fake_gemini()
        with mock.patch("src.api.main.API_KEY", ""), mock.patch(
            "src.api.main.GEMINI_API_KEY", "test-key"
        ), mock.patch.dict(
            "sys.modules", {"google.genai": fake_genai, "google": mock.Mock(genai=fake_genai)}
        ):
            r = self.client.post("/chat", json={"message": "Bagaimana cara membuat rendang?"})
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertTrue(body["refused"])
        self.assertEqual(body["detected_intent"], "di_luar_konteks")
        self.assertIn("Maaf", body["answer"])
        fake_client.models.generate_content.assert_not_called()


if __name__ == "__main__":
    unittest.main()
