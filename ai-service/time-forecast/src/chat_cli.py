"""Chat CLI untuk AI Warung Copilot di terminal.

Dua mode:
  * HTTP (default)  -> memanggil server FastAPI yang sedang berjalan.
  * --local         -> memanggil pipeline langsung tanpa server.

Contoh:
    python -m src.chat_cli
    python -m src.chat_cli --local
    python -m src.chat_cli --role owner --api-key rahasia
"""

from __future__ import annotations

import argparse
import sys
from typing import Any

BANNER = """
==========================================
  AI Warung Copilot - Toko Arif Bulak
  Ketik pertanyaan, lalu Enter.
  Perintah: /exit untuk keluar, /role <owner|admin|kasir|staf>
==========================================
"""


def _print_meta(payload: dict[str, Any]) -> None:
    intent = payload.get("detected_intent")
    route = payload.get("route")
    label = payload.get("route_label")
    escalation = payload.get("escalation") or {}
    parts = [f"intent={intent}", f"route={route}"]
    if label:
        parts.append(f"({label})")
    if escalation.get("ticket_id"):
        parts.append(f"tiket={escalation['ticket_id']}")
    print(f"  [{' | '.join(parts)}]")


def _send_http(url: str, prompt: str, role: str | None, api_key: str | None) -> dict[str, Any]:
    import requests

    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["X-API-Key"] = api_key
    body: dict[str, Any] = {"prompt": prompt}
    if role:
        body["user_role"] = role
    response = requests.post(f"{url.rstrip('/')}/genai/chat", json=body, headers=headers, timeout=120)
    if not response.ok:
        try:
            detail = response.json().get("detail")
        except Exception:  # noqa: BLE001
            detail = response.text
        raise RuntimeError(f"HTTP {response.status_code}: {detail}")
    return response.json()


def _send_local(prompt: str, role: str | None) -> dict[str, Any]:
    from src.api.main import _run_chat

    return _run_chat(prompt, user_role=role)


def main() -> None:
    parser = argparse.ArgumentParser(description="Chat CLI AI Warung Copilot")
    parser.add_argument("--local", action="store_true", help="Jalankan tanpa server (in-process)")
    parser.add_argument("--url", default="http://127.0.0.1:8000", help="Base URL FastAPI")
    parser.add_argument("--role", default=None, help="Peran pengguna: owner/admin/kasir/staf")
    parser.add_argument("--api-key", default=None, help="Nilai header X-API-Key bila endpoint diproteksi")
    args = parser.parse_args()

    print(BANNER)
    role = args.role
    if role:
        print(f"Peran aktif: {role}")
    mode = "local (tanpa server)" if args.local else f"HTTP -> {args.url}"
    print(f"Mode: {mode}\n")

    while True:
        try:
            text = input("Anda> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nSampai jumpa.")
            return

        if not text:
            continue
        if text.lower() in {"/exit", "exit", "quit", "/quit"}:
            print("Sampai jumpa.")
            return
        if text.lower().startswith("/role "):
            role = text.split(maxsplit=1)[1].strip() or None
            print(f"Peran aktif: {role or 'tidak disebutkan'}")
            continue

        try:
            payload = _send_local(text, role) if args.local else _send_http(args.url, text, role, args.api_key)
        except Exception as exc:  # noqa: BLE001
            print(f"  [error] {exc}\n")
            continue

        answer = payload.get("reply") or payload.get("answer") or "(tidak ada jawaban)"
        print(f"\nCopilot> {answer}")
        _print_meta(payload)
        print()


if __name__ == "__main__":
    sys.exit(main())
