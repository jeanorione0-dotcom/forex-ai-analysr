import unittest

import pandas as pd

from market_data import normalize_ohlc


class MarketDataNormalizationTests(unittest.TestCase):
    def make_values(self):
        return {
            "Open": [1.10, 1.11],
            "High": [1.12, 1.13],
            "Low": [1.09, 1.10],
            "Close": [1.11, 1.12],
        }

    def test_flat_ohlc_columns_are_preserved(self):
        frame = pd.DataFrame(self.make_values())
        result = normalize_ohlc(frame)
        self.assertEqual(list(result.columns), list(frame.columns))
        self.assertEqual(len(result), 2)

    def test_price_first_multiindex_is_normalized(self):
        values = self.make_values()
        frame = pd.DataFrame({
            (column, "EURUSD=X"): series
            for column, series in values.items()
        })
        result = normalize_ohlc(frame)
        self.assertEqual(list(result.columns), ["Open", "High", "Low", "Close"])

    def test_ticker_first_multiindex_is_normalized(self):
        values = self.make_values()
        frame = pd.DataFrame({
            ("EURUSD=X", column): series
            for column, series in values.items()
        })
        result = normalize_ohlc(frame)
        self.assertEqual(list(result.columns), ["Open", "High", "Low", "Close"])

    def test_rows_missing_ohlc_are_removed(self):
        values = self.make_values()
        values["Close"] = [1.11, float("nan")]
        values["Volume"] = [float("nan"), float("nan")]
        result = normalize_ohlc(pd.DataFrame(values))
        self.assertEqual(len(result), 1)
        self.assertIn("Volume", result.columns)

    def test_missing_ohlc_column_is_rejected(self):
        frame = pd.DataFrame({"Open": [1.0], "High": [1.1], "Close": [1.05]})
        with self.assertRaises(ValueError):
            normalize_ohlc(frame)

    def test_empty_frame_is_allowed(self):
        frame = pd.DataFrame(columns=["Open", "High", "Low", "Close"])
        self.assertTrue(normalize_ohlc(frame).empty)


if __name__ == "__main__":
    unittest.main()
