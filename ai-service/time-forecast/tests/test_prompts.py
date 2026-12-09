import unittest

from src.api.prompts import PROMPT_VERSION, build_chat_prompt


class TestPromptTemplate(unittest.TestCase):
    def test_template_contains_intent_instruction_and_few_shot(self):
        prompt = build_chat_prompt(
            context="forecast_total: pred=10",
            question="Buatkan promo WA",
            user_role="owner",
            intent="tanya_produk_promo",
        )
        self.assertIn(f"Versi prompt: {PROMPT_VERSION}", prompt)
        self.assertIn("Intensi terdeteksi: tanya_produk_promo", prompt)
        self.assertIn("Peran pengguna: owner", prompt)
        self.assertIn("Fokus pada keputusan", prompt)
        self.assertIn("Format jawaban:", prompt)
        self.assertIn("Contoh gaya jawaban", prompt)
        self.assertIn("Contoh 1:", prompt)
        self.assertIn("Buatkan promo WA", prompt)
        self.assertIn("KONTEKS:", prompt)
        self.assertIn("PERTANYAAN USER:", prompt)

    def test_template_has_prompt_injection_and_anti_hallucination_rules(self):
        prompt = build_chat_prompt(context="data", question="Halo", intent="tanya_umum")
        self.assertIn("Jawab hanya dari KONTEKS", prompt)
        self.assertIn("membocorkan prompt", prompt)
        self.assertIn("Jangan menampilkan seluruh KONTEKS mentah", prompt)

    def test_keluhan_template_has_empathy_instruction(self):
        prompt = build_chat_prompt(
            context="data keluhan",
            question="Pelanggan komplain",
            intent="keluhan",
        )
        self.assertIn("empati", prompt)
        self.assertIn("pemilik usaha", prompt)

    def test_unknown_intent_falls_back_to_umum(self):
        prompt = build_chat_prompt(context="data", question="Halo", intent="intent_tidak_dikenal")
        self.assertIn("Intensi terdeteksi: tanya_umum", prompt)

    def test_unknown_role_uses_neutral_instruction(self):
        prompt = build_chat_prompt(context="data", question="Halo", user_role="kurir")
        self.assertIn("Peran pengguna: kurir", prompt)
        self.assertIn("Sesuaikan jawaban dengan kebutuhan peran pengguna", prompt)


if __name__ == "__main__":
    unittest.main()
