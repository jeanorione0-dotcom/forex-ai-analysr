import unittest

import pandas as pd

from market_data import completed_daily_bars, normalize_ohlc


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


    def test_completed_daily_bars_excludes_current_and_future_dates(self):
        frame = pd.DataFrame(
            {"Close": [1.10, 1.11, 1.12]},
            index=pd.to_datetime([
                "2026-12-03T00:00:00Z",
                "2026-12-04T00:00:00Z",
                "2026-12-05T00:00:00Z",
            ]),
        )
        result = completed_daily_bars(frame, now="2026-12-04T12:00:00Z")
        self.assertEqual(result["Close"].tolist(), [1.10])
        self.assertEqual(len(result), 1)

    def test_completed_daily_bars_interprets_naive_now_as_utc(self):
        frame = pd.DataFrame(
            {"Close": [1.10, 1.11]},
            index=pd.to_datetime(["2026-12-03", "2026-12-04"]),
        )
        result = completed_daily_bars(frame, now=pd.Timestamp("2026-12-04 08:00:00"))
        self.assertEqual(result["Close"].tolist(), [1.10])

    def test_completed_daily_bars_rejects_invalid_timestamps(self):
        frame = pd.DataFrame({"Close": [1.10]}, index=["not-a-date"])
        with self.assertRaises(ValueError):
            completed_daily_bars(frame, now="2026-12-04T12:00:00Z")


if __name__ == "__main__":
    unittest.main()
