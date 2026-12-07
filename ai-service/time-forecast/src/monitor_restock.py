import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from src.config import MODELS_DIR, RESTOCK_ALERT_WINDOW_DAYS, RESTOCK_RISK_BUFFER, RESTOCK_RISK_FACTOR, RESTOCK_RISK_Q, SAFETY_K
from src.evaluate_restock import DEFAULT_WINDOWS, run_backtest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--windows", nargs="*", default=DEFAULT_WINDOWS)
    parser.add_argument("--k", type=float, default=SAFETY_K)
    parser.add_argument("--use-artifacts", action="store_true")
    parser.add_argument("--no-tune", action="store_true")
    parser.add_argument("--risk-q", type=float, default=RESTOCK_RISK_Q)
    parser.add_argument("--risk-buffer", type=float, default=RESTOCK_RISK_BUFFER)
    parser.add_argument("--risk-factor", type=float, default=RESTOCK_RISK_FACTOR)
    parser.add_argument("--alert-window-days", type=int, default=RESTOCK_ALERT_WINDOW_DAYS)
    parser.add_argument("--output", default="restock_monitoring.json")
    parser.add_argument("--fail-on-threshold", action="store_true")
    args = parser.parse_args()

    result = run_backtest(
        windows=args.windows,
        k=args.k,
        use_artifacts=args.use_artifacts,
        tune=not args.no_tune,
        risk_q=args.risk_q,
        risk_buffer=args.risk_buffer,
        risk_factor=args.risk_factor,
        alert_window_days=args.alert_window_days,
    )
    overall = result.get("overall", {})
    payload = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "passed": bool(overall.get("passed")),
        "overall": overall,
        "per_window": result.get("per_window"),
        "windows": result.get("windows"),
        "base_config": result.get("base_config"),
        "models_reused": result.get("models_reused"),
    }
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    out = Path(args.output) if Path(args.output).is_absolute() else MODELS_DIR / args.output
    out.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    print(json.dumps({"status": "ok", "output": str(out), "passed": payload["passed"], "overall": overall}, indent=2, default=str))
    if args.fail_on_threshold and not payload["passed"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
