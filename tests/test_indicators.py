import unittest

import numpy as np
import pandas as pd

from indicators import calculate_indicators


class IndicatorTests(unittest.TestCase):
    def make_prices(self, close):
        values = pd.Series(close, dtype=float)
        return pd.DataFrame({
            "Open": values,
            "High": values + 0.01,
            "Low": values - 0.01,
            "Close": values,
        })

    def test_persistent_rise_produces_rsi_100(self):
        frame = self.make_prices(np.linspace(1.0, 1.4, 40))
        result = calculate_indicators(frame)
        self.assertAlmostEqual(result["RSI"].dropna().iloc[-1], 100.0)

    def test_flat_market_produces_rsi_50(self):
        frame = self.make_prices(np.full(40, 1.2))
        result = calculate_indicators(frame)
        self.assertAlmostEqual(result["RSI"].dropna().iloc[-1], 50.0)

    def test_persistent_fall_produces_rsi_zero(self):
        frame = self.make_prices(np.linspace(1.4, 1.0, 40))
        result = calculate_indicators(frame)
        self.assertAlmostEqual(result["RSI"].dropna().iloc[-1], 0.0)

    def test_missing_ohlc_columns_are_rejected(self):
        with self.assertRaises(ValueError):
            calculate_indicators(pd.DataFrame({"Close": [1.0, 1.1]}))

    def test_empty_ohlc_frame_is_returned_empty(self):
        frame = pd.DataFrame(columns=["Open", "High", "Low", "Close"])
        result = calculate_indicators(frame)
        self.assertTrue(result.empty)


    def test_ema200_is_hidden_until_200_daily_observations(self):
        short_frame = self.make_prices(np.linspace(1.0, 1.2, 199))
        short_result = calculate_indicators(short_frame)
        self.assertTrue(short_result["EMA200"].isna().all())

        full_frame = self.make_prices(np.linspace(1.0, 1.2, 200))
        full_result = calculate_indicators(full_frame)
        self.assertTrue(pd.notna(full_result["EMA200"].iloc[-1]))



if __name__ == "__main__":
    unittest.main()
