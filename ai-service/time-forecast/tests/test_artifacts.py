import unittest

import pandas as pd

from src.models.predict import load_artifacts, predict_daily_ensemble, recommend_stock
from src.pipeline.calendar import ensure_future_calendar
from src.pipeline.data_prep import build_dataset, load_raw, split_train_test


def _next_day(df):
    return str((pd.Timestamp(df["tanggal"].max()) + pd.Timedelta(days=1)).date())


class TestArtifacts(unittest.TestCase):
    def test_load_artifacts_and_metadata(self):
        xgb, prophet, meta = load_artifacts()
        df, df_model = build_dataset()
        train, test = split_train_test(df_model)
        self.assertIsNotNone(xgb)
        for k in ["safety_k", "train_rows", "test_rows", "skus", "metrics", "restock_config"]:
            self.assertIn(k, meta)
        for k in ["risk_factor", "risk_q", "risk_buffer", "alert_window_days", "tuning_sha256"]:
            self.assertIn(k, meta["restock_config"])
        self.assertGreaterEqual(len(prophet), len(meta["skus"]))
        self.assertEqual(meta["train_rows"], len(train))
        self.assertEqual(meta["test_rows"], len(test))
        self.assertEqual(len(meta["skus"]), df_model["sku_id"].nunique())
        self.assertEqual(len(df), len(df[df["sku_id"].isin(meta["skus"])]))

    def test_recommend_stock_output(self):
        xgb, prophet, meta = load_artifacts()
        df, _ = build_dataset()
        _, _, kal, _ = load_raw()
        fut = ensure_future_calendar(kal, _next_day(df), 7)
        future_df = pd.concat([fut.assign(sku_id=s) for s in meta["skus"]], ignore_index=True)
        agg, detail = recommend_stock(df, xgb, prophet, future_df, k=1.5)
        self.assertEqual(len(agg), len(meta["skus"]))
        for col in ["sku_id", "pred_7d", "safety_stock", "rekomendasi_stok"]:
            self.assertIn(col, agg.columns)
        self.assertTrue((agg["pred_7d"] >= 0).all())
        self.assertTrue((agg["safety_stock"] >= 0).all())
        self.assertTrue((agg["rekomendasi_stok"] >= 0).all())
        self.assertFalse(detail.empty)

    def test_daily_ensemble_horizon_30_and_recommend_compat(self):
        xgb, prophet, meta = load_artifacts()
        df, _ = build_dataset()
        _, _, kal, _ = load_raw()
        fut7 = ensure_future_calendar(kal, _next_day(df), 7)
        future7 = pd.concat([fut7.assign(sku_id=s) for s in meta["skus"]], ignore_index=True)
        daily7 = predict_daily_ensemble(df, xgb, prophet, future7)
        agg, detail = recommend_stock(df, xgb, prophet, future7, k=1.5)
        self.assertEqual(len(detail), len(daily7))
        self.assertAlmostEqual(float(agg["pred_7d"].sum()), float(daily7["pred_ens"].sum()), places=6)
        fut30 = ensure_future_calendar(kal, _next_day(df), 30)
        future30 = pd.concat([fut30.assign(sku_id=s) for s in meta["skus"]], ignore_index=True)
        daily30 = predict_daily_ensemble(df, xgb, prophet, future30)
        self.assertEqual(len(daily30), len(meta["skus"]) * 30)
        for col in ["tanggal", "sku_id", "pred_xgb", "pred_prophet", "pred_ens"]:
            self.assertIn(col, daily30.columns)
        self.assertTrue((daily30["pred_ens"] >= 0).all())
        self.assertEqual(daily30["tanggal"].nunique(), 30)


if __name__ == "__main__":
    unittest.main()
