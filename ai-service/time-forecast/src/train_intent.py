from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.models.intent import (
    INTENT_DATA_PATH,
    INTENT_LABELS,
    INTENT_MODEL_PATH,
    load_intent_data,
    save_intent_model,
    train_intent_model,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Latih classifier intent AI Warung Copilot")
    parser.add_argument("--data", default=str(INTENT_DATA_PATH), help="Path dataset CSV (text,intent)")
    parser.add_argument("--output", default=str(INTENT_MODEL_PATH), help="Path artefak model joblib")
    parser.add_argument("--test-size", type=float, default=0.25)
    parser.add_argument("--random-state", type=int, default=42)
    args = parser.parse_args()

    df = load_intent_data(args.data)
    model, metrics = train_intent_model(
        df,
        test_size=args.test_size,
        random_state=args.random_state,
    )
    output = save_intent_model(model, metrics, path=Path(args.output))
    payload = {
        "status": "ok",
        "model_version": metrics["model_version"],
        "data": str(Path(args.data)),
        "dataset_rows": metrics["dataset_rows"],
        "dataset_fingerprint": metrics["dataset_fingerprint"],
        "model_path": str(output),
        "intent_labels": INTENT_LABELS,
        "accuracy": metrics["accuracy"],
        "train_rows": metrics["train_rows"],
        "test_rows": metrics["test_rows"],
        "label_counts": metrics["label_counts"],
    }
    print(json.dumps(payload, indent=2, default=str))


if __name__ == "__main__":
    main()
