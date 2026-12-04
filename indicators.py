"""Technical indicators used by the Forex AI Analyst dashboard and models."""
from __future__ import annotations

import numpy as np
import pandas as pd


REQUIRED_OHLC_COLUMNS = ("High", "Low", "Close")


def calculate_indicators(data: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of OHLC data enriched with EMA, RSI, MACD and ATR.

    RSI edge cases are explicit: persistent gains yield 100 and a completely
    flat series yields 50 once the 14-period warm-up is complete.
    """
    if not isinstance(data, pd.DataFrame):
        raise TypeError("data must be a pandas DataFrame")
    missing = [column for column in REQUIRED_OHLC_COLUMNS if column not in data.columns]
    if missing:
        raise ValueError(f"missing required OHLC columns: {', '.join(missing)}")
    if data.empty:
        return data.copy()

    df = data.copy()
    close = pd.to_numeric(df["Close"], errors="coerce")
    high = pd.to_numeric(df["High"], errors="coerce")
    low = pd.to_numeric(df["Low"], errors="coerce")

    df["EMA20"] = close.ewm(span=20, adjust=False).mean()
    df["EMA50"] = close.ewm(span=50, adjust=False).mean()
    # Do not display a misleading short-history EMA200 before 200 observations.
    df["EMA200"] = close.ewm(span=200, min_periods=200, adjust=False).mean()

    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    rsi = rsi.mask((avg_loss == 0) & (avg_gain > 0), 100.0)
    rsi = rsi.mask((avg_loss == 0) & (avg_gain == 0), 50.0)
    df["RSI"] = rsi

    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    df["MACD"] = ema12 - ema26
    df["Signal"] = df["MACD"].ewm(span=9, adjust=False).mean()

    previous_close = close.shift(1)
    true_range = pd.concat(
        [
            high - low,
            (high - previous_close).abs(),
            (low - previous_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    df["ATR"] = true_range.ewm(alpha=1 / 14, adjust=False).mean()

    return df
