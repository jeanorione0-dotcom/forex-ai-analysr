import unittest

from risk_management import (
    calculate_position_size,
    position_risk_usd,
    quote_currency_to_usd_rate,
    risk_limit_usd,
    total_open_risk_usd,
)


class RiskManagementTests(unittest.TestCase):
    def test_usd_quote_currency_needs_no_conversion(self):
        self.assertEqual(quote_currency_to_usd_rate("EUR/USD", {}), 1.0)

    def test_jpy_quote_currency_is_converted_using_usd_jpy(self):
        self.assertAlmostEqual(
            quote_currency_to_usd_rate("USD/JPY", {"USD/JPY": 150.0}),
            1.0 / 150.0,
        )

    def test_position_size_for_eur_usd(self):
        result = calculate_position_size(
            "EUR/USD", 1.10, 1.09, 100.0, {}
        )
        self.assertEqual(result["units"], 10000.0)
        self.assertAlmostEqual(result["risk_usd"], 100.0)

    def test_position_size_for_usd_jpy(self):
        result = calculate_position_size(
            "USD/JPY", 150.0, 149.0, 100.0, {"USD/JPY": 150.0}
        )
        self.assertEqual(result["units"], 15000.0)
        self.assertAlmostEqual(result["risk_usd"], 100.0)

    def test_units_are_rounded_down_to_step(self):
        result = calculate_position_size(
            "EUR/USD", 1.10, 1.09, 105.0, {}, lot_step=1000.0
        )
        self.assertEqual(result["units"], 10000.0)
        self.assertLessEqual(result["risk_usd"], 105.0)

    def test_position_risk_uses_current_conversion_rate(self):
        position = {
            "pair": "USD/JPY", "side": "BUY", "units": 15000,
            "entry_price": 150.0, "stop_loss": 149.0, "status": "OPEN",
        }
        self.assertAlmostEqual(
            position_risk_usd(position, {"USD/JPY": 150.0}), 100.0
        )

    def test_total_open_risk_ignores_closed_positions(self):
        positions = [
            {"pair": "EUR/USD", "units": 1000, "entry_price": 1.10,
             "stop_loss": 1.09, "status": "OPEN"},
            {"pair": "EUR/USD", "units": 1000, "entry_price": 1.10,
             "stop_loss": 1.08, "status": "CLOSED"},
        ]
        self.assertAlmostEqual(total_open_risk_usd(positions, {}), 10.0)

    def test_missing_conversion_rate_is_rejected(self):
        with self.assertRaises(ValueError):
            quote_currency_to_usd_rate("USD/JPY", {})

    def test_invalid_conversion_price_is_rejected(self):
        with self.assertRaises(ValueError):
            quote_currency_to_usd_rate("USD/JPY", {"USD/JPY": 0})

    def test_position_size_rejects_equal_entry_and_stop(self):
        with self.assertRaises(ValueError):
            calculate_position_size("EUR/USD", 1.1, 1.1, 100, {})

    def test_too_small_budget_is_rejected(self):
        with self.assertRaises(ValueError):
            calculate_position_size("EUR/USD", 1.1, 1.09, 0.001, {})

    def test_aggregate_risk_limit(self):
        self.assertEqual(risk_limit_usd(10000, 3), 300)
        with self.assertRaises(ValueError):
            risk_limit_usd(10000, 101)


if __name__ == "__main__":
    unittest.main()
