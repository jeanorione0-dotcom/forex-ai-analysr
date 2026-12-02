import unittest

from paper_trading import (
    close_position,
    open_position,
    process_bar,
    process_price,
    unrealized_pnl,
)


class PaperTradingTests(unittest.TestCase):
    def setUp(self):
        self.positions = []

    def test_buy_position_and_unrealized_profit(self):
        position = open_position(
            self.positions, "EUR/USD", "BUY", 1000, 1.10, 1.09, 1.12
        )
        self.assertAlmostEqual(unrealized_pnl(position, 1.11), 10.0)

    def test_sell_position_and_unrealized_profit(self):
        position = open_position(
            self.positions, "EUR/USD", "SELL", 1000, 1.10, 1.12, 1.08
        )
        self.assertAlmostEqual(unrealized_pnl(position, 1.09), 10.0)

    def test_take_profit_closes_buy(self):
        position = open_position(
            self.positions, "EUR/USD", "BUY", 1000, 1.10, 1.09, 1.12
        )
        process_price(self.positions, "EUR/USD", 1.125)
        self.assertEqual(position["status"], "CLOSED")
        self.assertEqual(position["close_reason"], "TAKE_PROFIT")
        self.assertAlmostEqual(position["realized_pnl"], 20.0)

    def test_stop_loss_closes_sell(self):
        position = open_position(
            self.positions, "EUR/USD", "SELL", 1000, 1.10, 1.12, 1.08
        )
        process_price(self.positions, "EUR/USD", 1.125)
        self.assertEqual(position["status"], "CLOSED")
        self.assertEqual(position["close_reason"], "STOP_LOSS")
        self.assertAlmostEqual(position["realized_pnl"], -20.0)

    def test_manual_close(self):
        position = open_position(
            self.positions, "EUR/USD", "BUY", 1000, 1.10, 1.09, 1.12
        )
        close_position(self.positions, position["id"], 1.105)
        self.assertAlmostEqual(position["realized_pnl"], 5.0)

    def test_invalid_buy_levels_are_rejected(self):
        with self.assertRaises(ValueError):
            open_position(
                self.positions, "EUR/USD", "BUY", 1000, 1.10, 1.11, 1.12
            )


    def test_non_finite_units_are_rejected(self):
        for invalid_units in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(units=invalid_units):
                with self.assertRaises(ValueError):
                    open_position(
                        self.positions, "EUR/USD", "BUY",
                        invalid_units, 1.10, 1.09, 1.12
                    )

    def test_non_finite_prices_are_rejected(self):
        for invalid_price in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(price=invalid_price):
                with self.assertRaises(ValueError):
                    open_position(
                        self.positions, "EUR/USD", "BUY",
                        1000, invalid_price, 1.09, 1.12
                    )


    def test_take_profit_closes_sell(self):
        position = open_position(
            self.positions, "EUR/USD", "SELL", 1000, 1.10, 1.12, 1.08
        )
        process_price(self.positions, "EUR/USD", 1.075)
        self.assertEqual(position["status"], "CLOSED")
        self.assertEqual(position["close_reason"], "TAKE_PROFIT")
        self.assertAlmostEqual(position["realized_pnl"], 20.0)

    def test_stop_loss_closes_buy(self):
        position = open_position(
            self.positions, "EUR/USD", "BUY", 1000, 1.10, 1.09, 1.12
        )
        process_price(self.positions, "EUR/USD", 1.075)
        self.assertEqual(position["status"], "CLOSED")
        self.assertEqual(position["close_reason"], "STOP_LOSS")
        self.assertAlmostEqual(position["realized_pnl"], -10.0)

    def test_unrelated_pair_price_does_not_close_position(self):
        position = open_position(
            self.positions, "EUR/USD", "BUY", 1000, 1.10, 1.09, 1.12
        )
        process_price(self.positions, "GBP/USD", 1.125)
        self.assertEqual(position["status"], "OPEN")

    def test_non_finite_exit_price_is_rejected(self):
        position = open_position(
            self.positions, "EUR/USD", "BUY", 1000, 1.10, 1.09, 1.12
        )
        with self.assertRaises(ValueError):
            close_position(self.positions, position["id"], float("nan"))
        self.assertEqual(position["status"], "OPEN")

    def test_unknown_position_id_is_rejected(self):
        with self.assertRaises(KeyError):
            close_position(self.positions, "missing-id", 1.10)

    def test_already_closed_position_cannot_be_closed_twice(self):
        position = open_position(
            self.positions, "EUR/USD", "BUY", 1000, 1.10, 1.09, 1.12
        )
        close_position(self.positions, position["id"], 1.105)
        with self.assertRaises(ValueError):
            close_position(self.positions, position["id"], 1.11)


    def test_same_candle_hits_stop_and_target_stop_wins(self):
        position = open_position(
            self.positions, "EUR/USD", "BUY", 1000, 1.10, 1.09, 1.12
        )
        process_bar(self.positions, "EUR/USD", 1.10, 1.125, 1.085, 1.11)
        self.assertEqual(position["status"], "CLOSED")
        self.assertEqual(position["close_reason"], "STOP_LOSS")
        self.assertAlmostEqual(position["realized_pnl"], -10.0)

    def test_buy_stop_gap_fills_at_bar_open(self):
        position = open_position(
            self.positions, "EUR/USD", "BUY", 1000, 1.10, 1.09, 1.12
        )
        process_bar(self.positions, "EUR/USD", 1.075, 1.08, 1.07, 1.078)
        self.assertEqual(position["close_reason"], "STOP_LOSS_GAP")
        self.assertAlmostEqual(position["exit_price"], 1.075)
        self.assertAlmostEqual(position["realized_pnl"], -25.0)

    def test_sell_take_profit_from_intraday_low(self):
        position = open_position(
            self.positions, "EUR/USD", "SELL", 1000, 1.10, 1.12, 1.08
        )
        process_bar(self.positions, "EUR/USD", 1.10, 1.105, 1.075, 1.09)
        self.assertEqual(position["close_reason"], "TAKE_PROFIT")
        self.assertAlmostEqual(position["realized_pnl"], 20.0)

    def test_invalid_ohlc_bar_is_rejected(self):
        position = open_position(
            self.positions, "EUR/USD", "BUY", 1000, 1.10, 1.09, 1.12
        )
        with self.assertRaises(ValueError):
            process_bar(self.positions, "EUR/USD", 1.10, 1.09, 1.11, 1.10)
        self.assertEqual(position["status"], "OPEN")


    def test_buy_take_profit_gap_fills_at_bar_open(self):
        position = open_position(
            self.positions, "EUR/USD", "BUY", 1000, 1.10, 1.09, 1.12
        )
        process_bar(self.positions, "EUR/USD", 1.125, 1.13, 1.12, 1.126)
        self.assertEqual(position["close_reason"], "TAKE_PROFIT_GAP")
        self.assertAlmostEqual(position["exit_price"], 1.125)
        self.assertAlmostEqual(position["realized_pnl"], 25.0)

    def test_sell_take_profit_gap_fills_at_bar_open(self):
        position = open_position(
            self.positions, "EUR/USD", "SELL", 1000, 1.10, 1.12, 1.08
        )
        process_bar(self.positions, "EUR/USD", 1.075, 1.08, 1.07, 1.074)
        self.assertEqual(position["close_reason"], "TAKE_PROFIT_GAP")
        self.assertAlmostEqual(position["exit_price"], 1.075)
        self.assertAlmostEqual(position["realized_pnl"], 25.0)


if __name__ == "__main__":
    unittest.main()
