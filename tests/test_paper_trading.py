import unittest

from paper_trading import (
    close_position,
    open_position,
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


if __name__ == "__main__":
    unittest.main()
