from __future__ import annotations

from functools import lru_cache
from typing import Iterable

import pandas as pd

from src.config import BAKU_TIMEZONE

try:
    import holidays  # type: ignore
except ImportError:  # pragma: no cover - optional dependency fallback
    holidays = None


AZ_FALLBACK_HOLIDAYS = {
    (1, 1),
    (1, 2),
    (1, 20),
    (3, 20),
    (3, 21),
    (3, 22),
    (3, 23),
    (3, 24),
    (5, 9),
    (5, 28),
    (6, 15),
    (6, 26),
    (11, 8),
    (11, 9),
    (12, 31),
}


def prepare_timestamp_series(values: pd.Series | Iterable[object]) -> pd.Series:
    timestamps = pd.to_datetime(pd.Series(values), errors="coerce")
    if getattr(timestamps.dt, "tz", None) is not None:
        timestamps = timestamps.dt.tz_convert(BAKU_TIMEZONE).dt.tz_localize(None)
    return timestamps


@lru_cache(maxsize=8)
def _holiday_calendar(years_key: tuple[int, ...]):
    if holidays is None:
        return None
    return holidays.country_holidays("AZ", years=list(years_key))


def holiday_flag_series(timestamps: pd.Series) -> pd.Series:
    ts = prepare_timestamp_series(timestamps)
    valid_years = tuple(sorted({int(year) for year in ts.dropna().dt.year.unique().tolist()}))
    holiday_calendar = _holiday_calendar(valid_years) if valid_years else None

    if holiday_calendar is not None:
        flags = ts.dt.date.astype("object").map(lambda value: int(value in holiday_calendar) if pd.notna(value) else 0)
        return pd.Series(flags, index=ts.index, dtype="int64")

    flags = ts.map(lambda value: int((value.month, value.day) in AZ_FALLBACK_HOLIDAYS) if pd.notna(value) else 0)
    return pd.Series(flags, index=ts.index, dtype="int64")


def local_now_floor_hour() -> pd.Timestamp:
    return pd.Timestamp.now(tz=BAKU_TIMEZONE).floor("h").tz_localize(None)


def future_hour_range(last_timestamp: pd.Timestamp, periods: int) -> pd.DatetimeIndex:
    start_timestamp = pd.Timestamp(last_timestamp) + pd.Timedelta(hours=1)
    return pd.date_range(start=start_timestamp, periods=periods, freq="h")


def format_timestamp(value: pd.Timestamp | str | None) -> str:
    if value is None:
        return "N/A"
    timestamp = pd.Timestamp(value)
    return timestamp.strftime("%Y-%m-%d %H:%M")
