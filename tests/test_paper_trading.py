import unittest

from paper_trading import (
    close_position,
    open_position,
    process_bar,
    process_price,
    unrealized_pnl,
)


class PaperTradingTests(unittest.TestCase):
    """Test suite for the broker-free Forex paper-trading engine."""

    PAIR = "EUR/USD"
    UNITS = 1000
    ENTRY = 1.10
    BUY_STOP = 1.09
    BUY_TARGET = 1.12
    SELL_STOP = 1.12
    SELL_TARGET = 1.08

    def setUp(self):
        self.positions = []

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def open_buy(self, **overrides):
        params = {
            "pair": self.PAIR,
            "side": "BUY",
            "units": self.UNITS,
            "entry_price": self.ENTRY,
            "stop_loss": self.BUY_STOP,
            "take_profit": self.BUY_TARGET,
        }
        params.update(overrides)
        return open_position(self.positions, **params)

    def open_sell(self, **overrides):
        params = {
            "pair": self.PAIR,
            "side": "SELL",
            "units": self.UNITS,
            "entry_price": self.ENTRY,
            "stop_loss": self.SELL_STOP,
            "take_profit": self.SELL_TARGET,
        }
        params.update(overrides)
        return open_position(self.positions, **params)

    def assert_closed(self, position, reason, pnl):
        self.assertEqual(position["status"], "CLOSED")
        self.assertEqual(position["close_reason"], reason)
        self.assertAlmostEqual(position["realized_pnl"], pnl)

    # ------------------------------------------------------------------
    # Unrealized P&L
    # ------------------------------------------------------------------

    def test_buy_unrealized_profit(self):
        position = self.open_buy()
        self.assertAlmostEqual(unrealized_pnl(position, 1.11), 10.0)

    def test_sell_unrealized_profit(self):
        position = self.open_sell()
        self.assertAlmostEqual(unrealized_pnl(position, 1.09), 10.0)

    def test_closed_position_has_no_unrealized_pnl(self):
        position = self.open_buy()
        close_position(self.positions, position["id"], 1.105)
        self.assertEqual(unrealized_pnl(position, 1.11), 0.0)

    # ------------------------------------------------------------------
    # Quote processing: fills occur at the configured SL / TP level
    # ------------------------------------------------------------------

    def test_buy_take_profit(self):
        position = self.open_buy()
        process_price(self.positions, self.PAIR, 1.125)
        self.assert_closed(position, "TAKE_PROFIT", 20.0)

    def test_buy_stop_loss(self):
        position = self.open_buy()
        process_price(self.positions, self.PAIR, 1.075)
        self.assert_closed(position, "STOP_LOSS", -10.0)

    def test_sell_take_profit(self):
        position = self.open_sell()
        process_price(self.positions, self.PAIR, 1.075)
        self.assert_closed(position, "TAKE_PROFIT", 20.0)

    def test_sell_stop_loss(self):
        position = self.open_sell()
        process_price(self.positions, self.PAIR, 1.125)
        self.assert_closed(position, "STOP_LOSS", -20.0)

    def test_unrelated_pair_quote_does_not_close_position(self):
        position = self.open_buy()
        process_price(self.positions, "GBP/USD", 1.125)
        self.assertEqual(position["status"], "OPEN")

    def test_quote_between_stop_and_target_keeps_position_open(self):
        position = self.open_buy()
        process_price(self.positions, self.PAIR, 1.105)
        self.assertEqual(position["status"], "OPEN")

    # ------------------------------------------------------------------
    # Manual close
    # ------------------------------------------------------------------

    def test_manual_close(self):
        position = self.open_buy()
        close_position(self.positions, position["id"], 1.105)
        self.assert_closed(position, "MANUAL", 5.0)

    def test_unknown_position_id_raises_key_error(self):
        with self.assertRaises(KeyError):
            close_position(self.positions, "missing-id", 1.10)

    def test_position_cannot_be_closed_twice(self):
        position = self.open_buy()
        close_position(self.positions, position["id"], 1.105)
        with self.assertRaises(ValueError):
            close_position(self.positions, position["id"], 1.11)

    # ------------------------------------------------------------------
    # Input validation
    # ------------------------------------------------------------------

    def test_invalid_side_is_rejected(self):
        with self.assertRaises(ValueError):
            self.open_buy(side="HOLD")

    def test_pair_without_separator_is_rejected(self):
        with self.assertRaises(ValueError):
            self.open_buy(pair="EURUSD")

    def test_invalid_buy_levels_are_rejected(self):
        with self.assertRaises(ValueError):
            self.open_buy(stop_loss=1.11)

    def test_invalid_sell_levels_are_rejected(self):
        with self.assertRaises(ValueError):
            self.open_sell(stop_loss=1.09)

    def test_non_finite_units_are_rejected(self):
        for value in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(units=value):
                with self.assertRaises(ValueError):
                    self.open_buy(units=value)

    def test_non_finite_entry_stop_and_target_are_rejected(self):
        invalid_values = (float("nan"), float("inf"), float("-inf"))
        for field in ("entry_price", "stop_loss", "take_profit"):
            for value in invalid_values:
                with self.subTest(field=field, value=value):
                    with self.assertRaises(ValueError):
                        self.open_buy(**{field: value})

    def test_non_finite_exit_price_is_rejected_without_closing(self):
        position = self.open_buy()
        with self.assertRaises(ValueError):
            close_position(self.positions, position["id"], float("nan"))
        self.assertEqual(position["status"], "OPEN")

    def test_non_finite_quote_is_rejected(self):
        position = self.open_buy()
        with self.assertRaises(ValueError):
            process_price(self.positions, self.PAIR, float("inf"))
        self.assertEqual(position["status"], "OPEN")

    # ------------------------------------------------------------------
    # OHLC candle processing
    # ------------------------------------------------------------------

    def test_same_candle_hits_stop_and_target_stop_wins(self):
        position = self.open_buy()
        process_bar(
            self.positions,
            self.PAIR,
            1.10,   # Open
            1.125,  # High
            1.085,  # Low
            1.11,   # Close
        )
        self.assert_closed(position, "STOP_LOSS", -10.0)

    def test_buy_stop_gap_fills_at_bar_open(self):
        position = self.open_buy()
        process_bar(self.positions, self.PAIR, 1.075, 1.08, 1.07, 1.078)
        self.assert_closed(position, "STOP_LOSS_GAP", -25.0)
        self.assertAlmostEqual(position["exit_price"], 1.075)

    def test_buy_take_profit_gap_fills_at_bar_open(self):
        position = self.open_buy()
        process_bar(self.positions, self.PAIR, 1.125, 1.13, 1.12, 1.126)
        self.assert_closed(position, "TAKE_PROFIT_GAP", 25.0)
        self.assertAlmostEqual(position["exit_price"], 1.125)

    def test_sell_stop_gap_fills_at_bar_open(self):
        position = self.open_sell()
        process_bar(self.positions, self.PAIR, 1.13, 1.14, 1.125, 1.13)
        self.assert_closed(position, "STOP_LOSS_GAP", -30.0)
        self.assertAlmostEqual(position["exit_price"], 1.13)

    def test_sell_take_profit_gap_fills_at_bar_open(self):
        position = self.open_sell()
        process_bar(self.positions, self.PAIR, 1.075, 1.08, 1.07, 1.074)
        self.assert_closed(position, "TAKE_PROFIT_GAP", 25.0)
        self.assertAlmostEqual(position["exit_price"], 1.075)

    def test_buy_stop_loss_hit_inside_candle(self):
        position = self.open_buy()
        process_bar(self.positions, self.PAIR, 1.10, 1.115, 1.085, 1.095)
        self.assert_closed(position, "STOP_LOSS", -10.0)

    def test_buy_take_profit_hit_inside_candle(self):
        position = self.open_buy()
        process_bar(self.positions, self.PAIR, 1.10, 1.125, 1.095, 1.12)
        self.assert_closed(position, "TAKE_PROFIT", 20.0)

    def test_sell_stop_loss_hit_inside_candle(self):
        position = self.open_sell()
        process_bar(self.positions, self.PAIR, 1.10, 1.125, 1.095, 1.12)
        self.assert_closed(position, "STOP_LOSS", -20.0)

    def test_sell_take_profit_hit_inside_candle(self):
        position = self.open_sell()
        process_bar(self.positions, self.PAIR, 1.10, 1.105, 1.075, 1.09)
        self.assert_closed(position, "TAKE_PROFIT", 20.0)

    def test_candle_without_stop_or_target_hit_keeps_position_open(self):
        position = self.open_buy()
        process_bar(self.positions, self.PAIR, 1.10, 1.115, 1.095, 1.105)
        self.assertEqual(position["status"], "OPEN")

    def test_unrelated_pair_candle_does_not_close_position(self):
        position = self.open_buy()
        process_bar(self.positions, "GBP/USD", 1.10, 1.13, 1.07, 1.11)
        self.assertEqual(position["status"], "OPEN")

    def test_invalid_ohlc_ranges_are_rejected(self):
        invalid_bars = (
            (1.10, 1.09, 1.11, 1.10),  # low > high
            (1.12, 1.13, 1.09, 1.10),  # open > high
            (1.10, 1.13, 1.09, 1.14),  # close > high
        )
        for bar in invalid_bars:
            with self.subTest(bar=bar):
                position = self.open_buy()
                with self.assertRaises(ValueError):
                    process_bar(self.positions, self.PAIR, *bar)
                self.assertEqual(position["status"], "OPEN")
                self.positions.clear()

    def test_non_finite_ohlc_value_is_rejected(self):
        position = self.open_buy()
        with self.assertRaises(ValueError):
            process_bar(
                self.positions,
                self.PAIR,
                1.10,
                1.13,
                float("nan"),
                1.11,
            )
        self.assertEqual(position["status"], "OPEN")


if __name__ == "__main__":
    unittest.main(verbosity=2)
