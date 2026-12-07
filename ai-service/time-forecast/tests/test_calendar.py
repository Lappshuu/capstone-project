import unittest

import pandas as pd

from src.pipeline.calendar import ensure_future_calendar, load_holidays


class TestCalendar(unittest.TestCase):
    def test_future_calendar_basic_rules(self):
        kal = pd.DataFrame(columns=["tanggal", "hari", "akhir_pekan", "awal_bulan", "libur_nasional"])
        f = ensure_future_calendar(kal, "2026-12-01", 7)
        self.assertEqual(len(f), 7)
        self.assertEqual(sorted(f.loc[f["awal_bulan"] == 1, "tanggal"].dt.day.tolist()), [1, 2, 3, 4, 5])
        self.assertEqual(int(f.loc[f["tanggal"] == pd.Timestamp("2026-12-05"), "akhir_pekan"].iloc[0]), 1)

    def test_future_calendar_keeps_known_holidays(self):
        kal = pd.DataFrame({
            "tanggal": pd.to_datetime(["2026-12-01"]),
            "hari": [1], "akhir_pekan": [0], "awal_bulan": [1], "libur_nasional": [1]
        })
        f = ensure_future_calendar(kal, "2026-12-01", 2)
        self.assertEqual(int(f.loc[f["tanggal"] == pd.Timestamp("2026-12-01"), "libur_nasional"].iloc[0]), 1)

    def test_future_calendar_uses_holiday_csv(self):
        kal = pd.DataFrame(columns=["tanggal", "hari", "akhir_pekan", "awal_bulan", "libur_nasional"])
        import tempfile, os
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "holidays.csv")
            pd.DataFrame({"tanggal": ["2026-12-25"], "keterangan": ["Libur"]}).to_csv(p, index=False)
            f = ensure_future_calendar(kal, "2026-12-24", 2, holidays_file=p)
        row = f.loc[f["tanggal"] == pd.Timestamp("2026-12-25")]
        self.assertEqual(len(row), 1)
        self.assertEqual(int(row["libur_nasional"].iloc[0]), 1)

    def test_load_holidays_missing_file(self):
        self.assertEqual(load_holidays("data/does_not_exist.csv"), set())


if __name__ == "__main__":
    unittest.main()
