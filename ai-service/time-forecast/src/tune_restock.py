import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from src.config import MODELS_DIR, RESTOCK_ALERT_WINDOW_DAYS, RESTOCK_RISK_BUFFER, RESTOCK_RISK_FACTOR, RESTOCK_RISK_Q, SAFETY_K
from src.evaluate_restock import DEFAULT_WINDOWS, _candidate_configs, run_backtest

TUNING_FILE = "restock_tuning.json"


def _write(path: Path, payload: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--windows", nargs="*", default=DEFAULT_WINDOWS)
    parser.add_argument("--k", type=float, default=SAFETY_K)
    parser.add_argument("--use-artifacts", action="store_true", help="Cepat/diagnostik; bisa leakage karena artefak melihat holdout.")
    parser.add_argument("--confirm-no-leakage", action="store_true", help="Setelah kandidat dipilih, konfirmasi dengan retrain per window tanpa artefak.")
    parser.add_argument("--max-candidates", type=int, default=4)
    parser.add_argument("--risk-q", type=float, default=RESTOCK_RISK_Q)
    parser.add_argument("--risk-buffer", type=float, default=RESTOCK_RISK_BUFFER)
    parser.add_argument("--risk-factor", type=float, default=RESTOCK_RISK_FACTOR)
    parser.add_argument("--alert-window-days", type=int, default=RESTOCK_ALERT_WINDOW_DAYS)
    parser.add_argument("--output", default=TUNING_FILE)
    args = parser.parse_args()

    base = {
        "risk_factor": args.risk_factor,
        "risk_q": args.risk_q,
        "risk_buffer": args.risk_buffer,
        "alert_window_days": args.alert_window_days,
    }
    candidates = [base] + [c for c in _candidate_configs() if c != base]
    candidates = candidates[: max(args.max_candidates, 1)]

    search = run_backtest(
        windows=args.windows,
        k=args.k,
        use_artifacts=args.use_artifacts,
        tune=True,
        candidate_configs=candidates,
        risk_q=args.risk_q,
        risk_buffer=args.risk_buffer,
        risk_factor=args.risk_factor,
        alert_window_days=args.alert_window_days,
    )
    selected = search.get("selected_config") or base
    confirmation = None
    if args.confirm_no_leakage and args.use_artifacts:
        confirmation = run_backtest(
            windows=args.windows,
            k=args.k,
            use_artifacts=False,
            tune=False,
            risk_q=selected["risk_q"],
            risk_buffer=selected["risk_buffer"],
            risk_factor=selected["risk_factor"],
            alert_window_days=selected["alert_window_days"],
        )

    payload = {
        "tuned_at": datetime.now(timezone.utc).isoformat(),
        "search_mode": "artifacts_diagnostic" if args.use_artifacts else "retrain_no_leakage",
        "windows": args.windows,
        "k": args.k,
        "candidate_count": len(candidates),
        "candidates": search.get("candidates", []),
        "selected_config": selected,
        "search_overall": search.get("overall"),
        "search_per_window": search.get("per_window"),
        "confirmation_no_leakage": confirmation.get("overall") if confirmation else None,
        "confirmation_per_window": confirmation.get("per_window") if confirmation else None,
        "passed": bool((confirmation or search).get("overall", {}).get("passed")),
    }
    out = Path(args.output) if Path(args.output).is_absolute() else MODELS_DIR / args.output
    _write(out, payload)
    if payload["passed"] or not args.confirm_no_leakage:
        _write(MODELS_DIR / TUNING_FILE, payload)
    print(json.dumps({"status": "ok", "output": str(out), "selected_config": selected, "passed": payload["passed"], "search_overall": payload["search_overall"], "confirmation_no_leakage": payload["confirmation_no_leakage"]}, indent=2, default=str))


if __name__ == "__main__":
    main()
