import math
import unittest
from datetime import date

import pandas as pd

from src.config import BATAS_TEST
from src.evaluate_restock import evaluate_rows, run_backtest
from src.models.predict import load_artifacts
from src.models.restock import OUTPUT_COLUMNS, build_restock_plan, plan_from_predictions
from src.pipeline.calendar import ensure_future_calendar
from src.pipeline.data_prep import build_dataset, load_raw


def _history(stok=2.0, lead=1):
    return pd.DataFrame(
        [{"sku_id": "S1", "tanggal": "2026-11-30", "stok_akhir": stok, "lead_time_hari": lead}]
    )


def _prediction(values):
    return pd.DataFrame(
        {
            "sku_id": ["S1"] * len(values),
            "tanggal": pd.date_range("2026-12-01", periods=len(values), freq="D"),
            "pred_ens": values,
        }
    )


class TestRestock(unittest.TestCase):
    def test_stockout_date_draft_and_urgent(self):
        out = plan_from_predictions(_history(stok=2.0), _prediction([5.0, 5.0, 5.0]), k=1.5)
        row = out.iloc[0]
        self.assertEqual(row["tanggal_habis_prediksi"], date(2026, 12, 1))
        self.assertEqual(row["tanggal_habis_risiko"], date(2026, 12, 1))
        self.assertEqual(row["hari_menuju_habis"], 1)
        self.assertEqual(row["hari_menuju_habis_risiko"], 1)
        self.assertEqual(row["tanggal_pesanan_terakhir"], date(2026, 11, 30))
        self.assertTrue(row["urgent"])
        self.assertFalse(row["aman_dalam_horizon"])
        self.assertEqual(row["demand_lead_time"], 5.0)
        self.assertAlmostEqual(row["safety_stock"], 1.5 * math.sqrt(5.0), places=4)
        self.assertEqual(row["draf_qty_restock"], 7)

    def test_aman_dalam_horizon(self):
        out = plan_from_predictions(_history(stok=100.0), _prediction([1.0, 1.0, 1.0]), k=1.5)
        row = out.iloc[0]
        self.assertTrue(row["aman_dalam_horizon"])
        self.assertIsNone(row["tanggal_habis_prediksi"])
        self.assertIsNone(row["tanggal_habis_risiko"])
        self.assertIsNone(row["hari_menuju_habis"])
        self.assertIsNone(row["hari_menuju_habis_risiko"])
        self.assertEqual(row["draf_qty_restock"], 0)
        self.assertEqual(row["status"], "aman")

    def test_incoming_stock_menunda_habis(self):
        incoming = {"S1": {"2026-12-02": 20.0}}
        out = plan_from_predictions(
            _history(stok=5.0), _prediction([3.0, 3.0, 3.0]), k=1.5, incoming_stock=incoming
        )
        row = out.iloc[0]
        self.assertTrue(row["aman_dalam_horizon"])
        self.assertEqual(row["draf_qty_restock"], 1)
        self.assertEqual(row["demand_lead_time"], 3.0)

    def test_sudah_habis_pada_as_of(self):
        out = plan_from_predictions(_history(stok=0.0), _prediction([5.0, 5.0]), k=1.5)
        row = out.iloc[0]
        self.assertEqual(row["tanggal_habis_prediksi"], date(2026, 11, 30))
        self.assertEqual(row["hari_menuju_habis"], 0)
        self.assertEqual(row["status"], "sudah_habis")

    def test_multiple_sku_dihitung_terpisah(self):
        hist = pd.DataFrame(
            [
                {"sku_id": "S1", "tanggal": "2026-11-30", "stok_akhir": 2.0, "lead_time_hari": 1},
                {"sku_id": "S2", "tanggal": "2026-11-30", "stok_akhir": 100.0, "lead_time_hari": 1},
            ]
        )
        pred = pd.DataFrame(
            {
                "sku_id": ["S1"] * 3 + ["S2"] * 3,
                "tanggal": list(pd.date_range("2026-12-01", periods=3)) * 2,
                "pred_ens": [5.0, 5.0, 5.0, 1.0, 1.0, 1.0],
            }
        )
        out = plan_from_predictions(hist, pred, k=1.5)
        s1 = out[out["sku_id"] == "S1"].iloc[0]
        s2 = out[out["sku_id"] == "S2"].iloc[0]
        self.assertEqual(s1["tanggal_habis_prediksi"], date(2026, 12, 1))
        self.assertEqual(s1["status"], "urgent")
        self.assertTrue(s2["aman_dalam_horizon"])
        self.assertEqual(s2["draf_qty_restock"], 0)

    def test_incoming_stock_bentuk_dataframe(self):
        incoming = pd.DataFrame(
            [{"sku_id": "S1", "tanggal": "2026-12-02", "qty": 20.0}]
        )
        out = plan_from_predictions(
            _history(stok=5.0), _prediction([3.0, 3.0, 3.0]), k=1.5, incoming_stock=incoming
        )
        self.assertTrue(out.iloc[0]["aman_dalam_horizon"])

    def test_build_restock_plan_fast_skus_30_days(self):
        xgb, prophet, _ = load_artifacts()
        df, _ = build_dataset()
        _, _, kal, _ = load_raw()
        skus = sorted(df.loc[df["perputaran"] == "cepat", "sku_id"].unique().tolist())
        as_of = pd.Timestamp(df["tanggal"].max()).date()
        start = as_of + pd.Timedelta(days=1)
        end = start + pd.Timedelta(days=29)
        fut = ensure_future_calendar(kal, str(start), 30)
        future_df = pd.concat([fut.assign(sku_id=s) for s in skus], ignore_index=True)
        out = build_restock_plan(df, future_df, xgb, prophet)
        self.assertEqual(len(out), len(skus))
        for col in OUTPUT_COLUMNS:
            self.assertIn(col, out.columns)
        self.assertTrue((out["draf_qty_restock"] >= 0).all())
        self.assertTrue(
            out["tanggal_habis_prediksi"]
            .dropna()
            .apply(lambda d: as_of <= d <= end)
            .all()
        )

    def test_lead_time_mengubah_demand_dan_tanggal_pesan(self):
        pred = _prediction([3.0, 3.0, 3.0, 3.0])
        cepat = plan_from_predictions(_history(stok=5.0, lead=1), pred, k=1.5)
        lambat = plan_from_predictions(_history(stok=5.0, lead=2), pred, k=1.5)
        self.assertEqual(cepat.iloc[0]["demand_lead_time"], 3.0)
        self.assertEqual(lambat.iloc[0]["demand_lead_time"], 6.0)
        self.assertEqual(cepat.iloc[0]["tanggal_pesanan_terakhir"], date(2026, 12, 1))
        self.assertEqual(lambat.iloc[0]["tanggal_pesanan_terakhir"], date(2026, 11, 30))

    def test_risk_date_can_trigger_alert_before_expected(self):
        pred = pd.DataFrame(
            {
                "sku_id": ["S1", "S1", "S1"],
                "tanggal": pd.date_range("2026-12-01", periods=3, freq="D"),
                "pred_xgb": [5.0, 1.0, 0.0],
                "pred_prophet": [1.0, 1.0, 0.0],
                "pred_ens": [3.0, 1.0, 0.0],
            }
        )
        out = plan_from_predictions(_history(stok=4.0, lead=1), pred, k=1.5)
        row = out.iloc[0]
        self.assertEqual(row["tanggal_habis_prediksi"], date(2026, 12, 2))
        self.assertEqual(row["tanggal_habis_risiko"], date(2026, 12, 1))
        self.assertFalse(row["aman_dalam_horizon"])
        self.assertEqual(row["status"], "urgent")

    def test_risk_factor_mempercepat_tanggal_risiko(self):
        pred = _prediction([3.0, 3.0, 3.0])
        low = plan_from_predictions(_history(stok=5.0), pred, risk_factor=1.0)
        high = plan_from_predictions(_history(stok=5.0), pred, risk_factor=2.0)
        self.assertEqual(low.iloc[0]["risk_factor_used"], 1.0)
        self.assertEqual(high.iloc[0]["risk_factor_used"], 2.0)
        self.assertLess(high.iloc[0]["tanggal_habis_risiko"], low.iloc[0]["tanggal_habis_risiko"])

    def test_alert_deadline_diukur_dari_as_of(self):
        rows = [
            {
                "window": "2026-12-01",
                "tanggal_habis_prediksi": "2026-12-03",
                "tanggal_habis_risiko": "2026-12-02",
                "tanggal_kehabisan_aktual": None,
                "aman_dalam_horizon": False,
                "draf_qty_restock": 0,
                "actual_demand_lt": 0,
                "alert_window_days": 1,
            }
        ]
        result = evaluate_rows(rows)
        self.assertEqual(result["summary"]["false_alarm_rate"], 0.0)
        self.assertEqual(result["detail"][0]["as_of"], date(2026, 11, 30))

    def test_evaluate_rows_kpi(self):
        rows = [
            {
                "tanggal_habis_prediksi": date(2026, 12, 2),
                "tanggal_habis_risiko": date(2026, 12, 2),
                "tanggal_kehabisan_aktual": date(2026, 12, 1),
                "aman_dalam_horizon": False,
                "draf_qty_restock": 10,
                "actual_demand_lt": 8,
            },
            {
                "tanggal_habis_prediksi": None,
                "tanggal_habis_risiko": None,
                "tanggal_kehabisan_aktual": None,
                "aman_dalam_horizon": True,
                "draf_qty_restock": 0,
                "actual_demand_lt": 0,
            },
        ]
        result = evaluate_rows(rows)
        s = result["summary"]
        self.assertEqual(s["rows"], 2)
        self.assertEqual(s["coverage_rate"], 1.0)
        self.assertEqual(s["date_mae_days"], 1.0)
        self.assertEqual(s["within_3_days_rate"], 1.0)
        self.assertEqual(s["false_alarm_rate"], 0.0)
        self.assertEqual(s["miss_rate"], 0.0)
        self.assertEqual(s["draft_adequacy_rate"], 1.0)
        self.assertTrue(s["passed"])

    def test_evaluate_rows_kecukupan_didasarakan_net_requirement(self):
        rows = [
            {
                "tanggal_habis_prediksi": date(2026, 12, 2),
                "tanggal_kehabisan_aktual": date(2026, 12, 1),
                "aman_dalam_horizon": False,
                "draf_qty_restock": 1,
                "actual_demand_lt": 5,
                "actual_net_demand_lt": 1,
            },
            {
                "tanggal_habis_prediksi": None,
                "tanggal_kehabisan_aktual": None,
                "aman_dalam_horizon": True,
                "draf_qty_restock": 0,
                "actual_demand_lt": 0,
                "actual_net_demand_lt": 0,
            },
        ]
        result = evaluate_rows(rows)
        self.assertEqual(result["summary"]["draft_adequacy_rate"], 1.0)
        self.assertEqual(result["summary"]["avg_overstock_ratio"], 0.0)
        self.assertEqual(result["detail"][0]["actual_net_demand_lt"], 1.0)
        self.assertTrue(result["detail"][0]["adequate"])

    def test_backtest_memakai_stok_masuk_aktual(self):
        result = run_backtest(windows=[BATAS_TEST], use_artifacts=True)
        self.assertEqual(result["incoming_source"], "actual_holdout_stok_masuk")
        self.assertEqual(result["adequacy_basis"], "actual_net_demand_lt")
        self.assertTrue(any(d["actual_incoming_lt"] > 0 for d in result["detail"]))

    def test_evaluate_rows_false_alarm_dan_miss(self):
        rows = [
            {
                "window": "2026-12-01",
                "tanggal_habis_prediksi": date(2026, 12, 2),
                "tanggal_habis_risiko": date(2026, 12, 2),
                "tanggal_kehabisan_aktual": None,
                "aman_dalam_horizon": False,
                "draf_qty_restock": 0,
                "actual_demand_lt": 0,
            },
            {
                "window": "2026-12-01",
                "tanggal_habis_prediksi": None,
                "tanggal_habis_risiko": None,
                "tanggal_kehabisan_aktual": date(2026, 12, 2),
                "aman_dalam_horizon": False,
                "draf_qty_restock": 2,
                "actual_demand_lt": 5,
            },
        ]
        s = evaluate_rows(rows, alert_window_days=7)["summary"]
        self.assertEqual(s["false_alarm_rate"], 1.0)
        self.assertEqual(s["miss_rate"], 1.0)
        self.assertEqual(s["coverage_rate"], 0.5)
        self.assertEqual(s["draft_adequacy_rate"], 0.5)
        self.assertFalse(s["passed"])
        self.assertEqual(s["thresholds"]["miss_rate_max"], 0.2)


if __name__ == "__main__":
    unittest.main()
