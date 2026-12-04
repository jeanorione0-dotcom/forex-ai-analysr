"""USD-based position sizing and open-risk controls for Forex paper trading.

Conversion prices are expressed as units of quote currency per 1 USD
(e.g. USD/JPY = 150 means 1 JPY = 1/150 USD).
"""
from __future__ import annotations

from decimal import Decimal, ROUND_FLOOR
from math import isfinite
from typing import Any, Mapping


def _positive(value: float, field: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{field} must be a finite positive number") from error
    if not isfinite(number) or number <= 0:
        raise ValueError(f"{field} must be a finite positive number")
    return number


def _quote_conversion_price(
    pair: str,
    usd_conversion_prices: Mapping[str, float],
) -> float:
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
    return _positive(usd_conversion_prices[conversion_pair], conversion_pair)


def quote_currency_to_usd_rate(
    pair: str,
    usd_conversion_prices: Mapping[str, float],
) -> float:
    """Return USD value of one quote-currency unit for a BASE/QUOTE pair."""
    return 1.0 / _quote_conversion_price(pair, usd_conversion_prices)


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

    Decimal arithmetic avoids losing whole units to binary floating-point
    noise at exact unit boundaries. Units are always rounded down to step.
    """
    entry = _positive(entry_price, "entry_price")
    stop = _positive(stop_loss, "stop_loss")
    budget = _positive(risk_budget_usd, "risk_budget_usd")
    step = _positive(lot_step, "lot_step")
    if entry == stop:
        raise ValueError("entry_price and stop_loss must be different")

    conversion_price = _quote_conversion_price(pair, usd_conversion_prices)
    entry_decimal = Decimal(str(entry))
    stop_decimal = Decimal(str(stop))
    budget_decimal = Decimal(str(budget))
    step_decimal = Decimal(str(step))
    conversion_decimal = Decimal(str(conversion_price))

    distance_decimal = abs(entry_decimal - stop_decimal)
    # Multiply by the USD/QUOTE price before dividing: this avoids an
    # intermediate repeating decimal for pairs such as USD/JPY.
    raw_units = budget_decimal * conversion_decimal / distance_decimal
    whole_steps = (raw_units / step_decimal).to_integral_value(
        rounding=ROUND_FLOOR
    )
    units_decimal = whole_steps * step_decimal
    if units_decimal < step_decimal:
        raise ValueError("risk budget is too small for the minimum unit step")

    actual_risk = units_decimal * distance_decimal / conversion_decimal
    quote_to_usd = Decimal("1") / conversion_decimal
    return {
        "units": float(units_decimal),
        "risk_usd": float(actual_risk),
        "risk_budget_usd": float(budget_decimal),
        "quote_to_usd_rate": float(quote_to_usd),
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
