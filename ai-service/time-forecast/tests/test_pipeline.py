import unittest

import pandas as pd

from src.config import BATAS_TEST, FITUR, INCLUDE_DEAD_SKU, RAW_FILES, TARGET, TEST_END
from src.models.evaluate import evaluate_predictions
from src.pipeline.data_prep import adjust_demand, build_dataset, data_quality_report, split_train_test


class TestPipeline(unittest.TestCase):
    def test_build_dataset_has_features(self):
        df, df_model = build_dataset()
        self.assertFalse(df_model.empty)
        for c in FITUR:
            self.assertIn(c, df_model.columns)
        produk = pd.read_csv(RAW_FILES["produk"])
        expected = (
            produk["sku_id"].nunique()
            if INCLUDE_DEAD_SKU
            else produk.loc[produk["perputaran"] != "mati", "sku_id"].nunique()
        )
        self.assertEqual(df_model["sku_id"].nunique(), expected)
        self.assertIn("demand_adjusted", df.columns)

    def test_split_train_test(self):
        _, df_model = build_dataset()
        train, test = split_train_test(df_model)
        batas = pd.Timestamp(BATAS_TEST)
        end = pd.Timestamp(TEST_END)
        self.assertGreater(len(train), 0)
        self.assertGreater(len(test), 0)
        self.assertLess(train["tanggal"].max(), batas)
        self.assertGreaterEqual(test["tanggal"].min(), batas)
        self.assertLessEqual(test["tanggal"].max(), end)

    def test_evaluate_predictions_supports_adjusted_target_and_bias(self):
        sample = pd.DataFrame({TARGET: [10.0, 20.0], "demand_adjusted": [12.0, 22.0], "pred": [11.0, 19.0]})
        out = evaluate_predictions(sample, "pred", "adj", target_col="demand_adjusted")
        self.assertEqual(out["target_col"], "demand_adjusted")
        self.assertAlmostEqual(out["mae"], 2.0)
        self.assertAlmostEqual(out["bias"], -2.0)

    def test_adjust_demand_uses_recent_non_stockout_baseline(self):
        raw = pd.DataFrame({
            "sku_id": ["S1"] * 4,
            "tanggal": pd.date_range("2026-11-27", periods=4),
            TARGET: [10.0, 12.0, 11.0, 2.0],
            "stockout": [0, 0, 0, 1],
        })
        out = adjust_demand(raw)
        self.assertEqual(float(out.loc[3, "demand_adjusted"]), 11.0)
        self.assertEqual(float(out.loc[3, "demand_observed"]), 2.0)
        self.assertGreater(float(out.loc[3, "demand_adjusted"]), float(out.loc[3, "demand_observed"]))

    def test_adjust_demand_observed_method_is_noop(self):
        raw = pd.DataFrame({
            "sku_id": ["S1"] * 4,
            "tanggal": pd.date_range("2026-11-27", periods=4),
            TARGET: [10.0, 12.0, 11.0, 2.0],
            "stockout": [0, 0, 0, 1],
        })
        out = adjust_demand(raw, method="observed")
        self.assertEqual(float(out.loc[3, "demand_adjusted"]), 2.0)

    def test_data_quality_report(self):
        df, df_model = build_dataset()
        rep = data_quality_report(df, df_model)
        self.assertIn("rows_model", rep)
        self.assertGreater(rep["rows_model"], 0)



if __name__ == "__main__":
    unittest.main()
