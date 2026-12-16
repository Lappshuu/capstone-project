from dotenv import load_dotenv
import os
from google import genai

load_dotenv(".env")
api_key = os.getenv("GEMINI_API_KEY", "").strip()
model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
if not api_key:
    raise SystemExit("GEMINI_API_KEY belum diisi di .env")

client = genai.Client(api_key=api_key)
print(f"Gemini CLI aktif ({model}). Ketik 'exit' untuk keluar.")

while True:
    try:
        prompt = input("\nKamu: ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\nKeluar.")
        break
    if not prompt:
        continue
    if prompt.lower() in {"exit", "quit", "keluar"}:
        print("Keluar.")
        break

    try:
        print("\nGemini: ", end="", flush=True)
        for chunk in client.models.generate_content_stream(model=model, contents=prompt):
            text = chunk.text or ""
            if not text:
                continue
            print(text, end="", flush=True)
        print()
    except Exception as e:
        print(f"\nError: {e}")
