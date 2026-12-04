"""Normalization helpers for Yahoo Finance OHLC data."""
from __future__ import annotations

import pandas as pd

REQUIRED_OHLC_COLUMNS = ("Open", "High", "Low", "Close")


def normalize_ohlc(data: pd.DataFrame) -> pd.DataFrame:
    """Normalize flat or MultiIndex yfinance columns to OHLC field names.

    yfinance can return either (Price, Ticker) or (Ticker, Price) column
    layouts. The function detects the level containing the OHLC field names,
    rejects ambiguous duplicate columns, and removes rows missing OHLC data.
    """
    if not isinstance(data, pd.DataFrame):
        raise TypeError("market data must be a pandas DataFrame")
    if data.empty:
        return data.copy()

    frame = data.copy()
    if isinstance(frame.columns, pd.MultiIndex):
        matched = False
        for level in range(frame.columns.nlevels):
            values = frame.columns.get_level_values(level)
            if set(REQUIRED_OHLC_COLUMNS).issubset(set(values)):
                frame.columns = values
                matched = True
                break
        if not matched:
            raise ValueError(
                "could not identify the OHLC column level in yfinance data"
            )

    if frame.columns.duplicated().any():
        duplicate_names = frame.columns[frame.columns.duplicated()].tolist()
        raise ValueError(f"duplicate market-data columns: {duplicate_names}")

    missing = [
        column for column in REQUIRED_OHLC_COLUMNS
        if column not in frame.columns
    ]
    if missing:
        raise ValueError(
            f"market data is missing required columns: {', '.join(missing)}"
        )

    frame = frame.dropna(subset=list(REQUIRED_OHLC_COLUMNS))
    return frame


def completed_daily_bars(
    data: pd.DataFrame,
    now: object | None = None,
) -> pd.DataFrame:
    """Return only daily bars whose UTC calendar date has fully elapsed.

    Yahoo Finance can include the current, still-forming daily candle. Keeping
    only prior UTC dates makes technical analysis consistent with the paper
    trader, which evaluates completed OHLC bars only. Naive timestamps are
    interpreted as UTC.
    """
    if not isinstance(data, pd.DataFrame):
        raise TypeError("daily market data must be a pandas DataFrame")
    if data.empty:
        return data.copy()

    timestamps = pd.to_datetime(data.index, utc=True, errors="coerce")
    if timestamps.isna().any():
        raise ValueError("market-data index contains invalid timestamps")

    reference_time = (
        pd.Timestamp.now(tz="UTC") if now is None else pd.Timestamp(now)
    )
    if reference_time.tzinfo is None:
        reference_time = reference_time.tz_localize("UTC")
    else:
        reference_time = reference_time.tz_convert("UTC")

    completed_mask = timestamps.date < reference_time.date()
    return data.loc[completed_mask].copy()
