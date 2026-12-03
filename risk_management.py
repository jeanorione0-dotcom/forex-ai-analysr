"""USD-based position sizing and open-risk controls for Forex paper trading.

Conversion prices are expressed as units of quote currency per 1 USD
(e.g. USD/JPY = 150 means 1 JPY = 1/150 USD).
"""
from __future__ import annotations

from math import floor, isfinite, nextafter, inf
from typing import Any, Mapping


def _positive(value: float, field: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{field} must be a finite positive number") from error
    if not isfinite(number) or number <= 0:
        raise ValueError(f"{field} must be a finite positive number")
    return number


def quote_currency_to_usd_rate(
    pair: str,
    usd_conversion_prices: Mapping[str, float],
) -> float:
    """Return USD value of one quote-currency unit for a BASE/QUOTE pair."""
    if not isinstance(pair, str) or pair.count("/") != 1:
        raise ValueError("pair must use BASE/QUOTE format")
    base, quote = (part.strip().upper() for part in pair.split("/"))
    if not base or not quote:
        raise ValueError("pair must contain both currencies")
    if quote == "USD":
        return 1.0

    conversion_pair = f"USD/{quote}"
    if conversion_pair not in usd_conversion_prices:
        raise ValueError(f"missing conversion price for {conversion_pair}")
    usd_per_one_quote = 1.0 / _positive(
        usd_conversion_prices[conversion_pair], conversion_pair
    )
    return usd_per_one_quote


def position_risk_usd(
    position: Mapping[str, Any],
    usd_conversion_prices: Mapping[str, float],
) -> float:
    """Estimate loss at the current stop in USD, before trading costs."""
    if position.get("status", "OPEN") != "OPEN":
        return 0.0
    units = _positive(position.get("units"), "units")
    entry = _positive(position.get("entry_price"), "entry_price")
    stop = _positive(position.get("stop_loss"), "stop_loss")
    if entry == stop:
        raise ValueError("entry_price and stop_loss must be different")
    conversion = quote_currency_to_usd_rate(
        str(position.get("pair", "")), usd_conversion_prices
    )
    risk = units * abs(entry - stop) * conversion
    if not isfinite(risk) or risk <= 0:
        raise ValueError("calculated USD risk is invalid")
    return risk


def calculate_position_size(
    pair: str,
    entry_price: float,
    stop_loss: float,
    risk_budget_usd: float,
    usd_conversion_prices: Mapping[str, float],
    lot_step: float = 1.0,
) -> dict[str, float]:
    """Size a position so the entry-to-stop loss does not exceed the budget.

    Units are rounded down to the requested step, never rounded up.
    """
    entry = _positive(entry_price, "entry_price")
    stop = _positive(stop_loss, "stop_loss")
    budget = _positive(risk_budget_usd, "risk_budget_usd")
    step = _positive(lot_step, "lot_step")
    if entry == stop:
        raise ValueError("entry_price and stop_loss must be different")

    conversion = quote_currency_to_usd_rate(pair, usd_conversion_prices)
    risk_per_unit_usd = abs(entry - stop) * conversion
    raw_units = budget / risk_per_unit_usd
    # nextafter compensates for a one-ULP downward representation error (for\n    # example, 100 / 0.01 becoming 9999.999999999998) without rounding a\n    # genuinely smaller budget up to the next unit step.\n    units = floor(nextafter(raw_units / step, inf)) * step
    if units < step:
        raise ValueError("risk budget is too small for the minimum unit step")

    actual_risk = units * risk_per_unit_usd
    return {
        "units": float(units),
        "risk_usd": float(actual_risk),
        "risk_budget_usd": float(budget),
        "quote_to_usd_rate": float(conversion),
    }


def total_open_risk_usd(
    positions: list[Mapping[str, Any]],
    usd_conversion_prices: Mapping[str, float],
) -> float:
    """Sum current stop risk for OPEN positions using current USD rates."""
    total = sum(
        position_risk_usd(position, usd_conversion_prices)
        for position in positions
        if position.get("status") == "OPEN"
    )
    if not isfinite(total):
        raise ValueError("total open risk is invalid")
    return float(total)


def risk_limit_usd(capital_usd: float, max_risk_pct: float) -> float:
    """Convert a maximum aggregate risk percentage into a USD limit."""
    capital = _positive(capital_usd, "capital_usd")
    percentage = _positive(max_risk_pct, "max_risk_pct")
    if percentage > 100:
        raise ValueError("max_risk_pct cannot exceed 100")
    return capital * percentage / 100.0
