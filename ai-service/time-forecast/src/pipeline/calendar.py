from pathlib import Path

import pandas as pd

from src.config import HOLIDAYS_FILE


def load_holidays(path=None):
    p = Path(path) if path else HOLIDAYS_FILE
    if not p.exists():
        return set()
    df = pd.read_csv(p)
    if df.empty:
        return set()
    col = "tanggal" if "tanggal" in df.columns else df.columns[0]
    return set(pd.to_datetime(df[col], errors="coerce").dropna().dt.normalize().dt.date)


def build_calendar(start, periods, awal_bulan_days=None, holidays=None):
    awal_bulan_days = set(awal_bulan_days or [1, 2, 3, 4, 5])
    if holidays is None:
        holidays = set()
    elif not isinstance(holidays, set):
        holidays = set(pd.to_datetime(list(holidays)).dt.normalize().date)
    dates = pd.date_range(start=pd.Timestamp(start).normalize(), periods=periods, freq="D")
    rows = []
    for d in dates:
        day_of_week = int(d.day_of_week) if hasattr(d, "day_of_week") else int(d.weekday())
        rows.append(
            {
                "tanggal": d,
                "hari": day_of_week,  # Monday=0
                "akhir_pekan": int(day_of_week >= 5),
                "awal_bulan": int(d.day in awal_bulan_days),
                "libur_nasional": int(d.date() in holidays),
            }
        )
    return pd.DataFrame(rows)


def ensure_future_calendar(kal_df, start, periods, holidays_file=None):
    start = pd.Timestamp(start).normalize()
    future_dates = pd.date_range(start=start, periods=periods, freq="D")
    kal = kal_df.copy()
    kal["tanggal"] = pd.to_datetime(kal["tanggal"], errors="coerce").dt.normalize()
    existing = kal[kal["tanggal"].isin(future_dates)].copy()

    holidays = load_holidays(holidays_file)
    if "libur_nasional" in kal.columns:
        holidays |= set(kal.loc[kal["libur_nasional"] == 1, "tanggal"].dropna().dt.date)

    missing = [d for d in future_dates if d not in set(existing["tanggal"].dropna())]
    if missing:
        gen = build_calendar(start, periods, holidays=holidays)
        # keep existing rows where present; fill missing from generated
        merged = gen.merge(existing, on="tanggal", how="left", suffixes=("", "_existing"))
        for col in ["hari", "akhir_pekan", "awal_bulan", "libur_nasional"]:
            ex = f"{col}_existing"
            if ex in merged.columns:
                merged[col] = merged[ex].where(merged[ex].notna(), merged[col])
                merged = merged.drop(columns=[ex])
        return merged.sort_values("tanggal").reset_index(drop=True)

    for col, default in [("hari", 0), ("akhir_pekan", 0), ("awal_bulan", 0), ("libur_nasional", 0)]:
        if col not in existing.columns:
            existing[col] = default
    existing["libur_nasional"] = existing.apply(
        lambda r: int(r["libur_nasional"] == 1 or pd.Timestamp(r["tanggal"]).date() in holidays), axis=1
    )
    return existing.sort_values("tanggal").reset_index(drop=True)
