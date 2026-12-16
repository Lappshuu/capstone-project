import unittest

import numpy as np
import pandas as pd

from src.config import FITUR
from src.models.train import XGB_DEFAULT_PARAMS, train_xgboost
from src.tune_forecast import TUNING_CONFIGS, resolved_params


def _toy_train(rows: int = 60):
    rng = np.random.default_rng(42)
    data = {name: rng.normal(size=rows).clip(min=0) for name in FITUR}
    data["terjual"] = data["lag1"]
    data["demand_adjusted"] = data["terjual"]
    return pd.DataFrame(data)


class TestTuning(unittest.TestCase):
    def test_at_least_two_configs_are_compared(self):
        self.assertGreaterEqual(len(TUNING_CONFIGS), 2)
        self.assertIn("baseline_v1", TUNING_CONFIGS)

    def test_resolved_params_keep_required_keys(self):
        for name, overrides in TUNING_CONFIGS.items():
            with self.subTest(config=name):
                params = resolved_params(overrides)
                self.assertIn("objective", params)
                self.assertIn("n_estimators", params)
                self.assertIn("random_state", params)
                self.assertEqual(params["objective"], XGB_DEFAULT_PARAMS["objective"])

    def test_train_xgboost_accepts_override(self):
        model = train_xgboost(_toy_train(), params={"n_estimators": 25, "max_depth": 2, "n_jobs": 1})
        self.assertEqual(model.n_estimators, 25)
        self.assertEqual(model.max_depth, 2)
        preds = model.predict(_toy_train()[FITUR])
        self.assertEqual(len(preds), 60)
        self.assertTrue(np.isfinite(preds).all())


if __name__ == "__main__":
    unittest.main()
