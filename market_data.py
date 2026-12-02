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
