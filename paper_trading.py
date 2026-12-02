"""Paper-trading primitives for Forex AI Analyst.

This module is deliberately broker-free: it records virtual positions only.
P&L is returned in the quote currency of each pair (for example USD for
EUR/USD, JPY for USD/JPY). It does not combine unlike quote currencies into
a single account balance.
"""
from __future__ import annotations

from datetime import datetime, timezone
from math import isfinite
from typing import Any
from uuid import uuid4


VALID_SIDES = {"BUY", "SELL"}


def _positive_number(value: float, field: str) -> float:
    number = float(value)
    if not isfinite(number) or number <= 0:
        raise ValueError(f"{field} must be a finite number greater than zero")
    return number


def open_position(
    positions: list[dict[str, Any]],
    pair: str,
    side: str,
    units: float,
    entry_price: float,
    stop_loss: float,
    take_profit: float,
) -> dict[str, Any]:
    """Open a virtual Forex position and append it to the supplied ledger."""
    normalized_side = side.upper()
    if normalized_side not in VALID_SIDES:
        raise ValueError("side must be BUY or SELL")
    if not pair or "/" not in pair:
        raise ValueError("pair must use BASE/QUOTE format")

    size = _positive_number(units, "units")
    entry = _positive_number(entry_price, "entry_price")
    stop = _positive_number(stop_loss, "stop_loss")
    target = _positive_number(take_profit, "take_profit")

    if normalized_side == "BUY" and not stop < entry < target:
        raise ValueError("BUY requires stop_loss < entry_price < take_profit")
    if normalized_side == "SELL" and not target < entry < stop:
        raise ValueError("SELL requires take_profit < entry_price < stop_loss")

    position = {
        "id": str(uuid4()),
        "pair": pair,
        "side": normalized_side,
        "units": size,
        "entry_price": entry,
        "stop_loss": stop,
        "take_profit": target,
        "status": "OPEN",
        "opened_at": datetime.now(timezone.utc).isoformat(),
        "exit_price": None,
        "closed_at": None,
        "close_reason": None,
        "realized_pnl": None,
        "pnl_currency": pair.split("/")[1],
    }
    positions.append(position)
    return position


def calculate_pnl(position: dict[str, Any], exit_price: float) -> float:
    """Calculate gross P&L in the pair's quote currency, excluding costs."""
    exit_value = _positive_number(exit_price, "exit_price")
    direction = 1.0 if position["side"] == "BUY" else -1.0
    return (exit_value - float(position["entry_price"])) * float(position["units"]) * direction


def close_position(
    positions: list[dict[str, Any]],
    position_id: str,
    exit_price: float,
    reason: str = "MANUAL",
) -> dict[str, Any]:
    """Close one open virtual position."""
    for position in positions:
        if position["id"] == position_id:
            if position["status"] != "OPEN":
                raise ValueError("position is already closed")
            price = _positive_number(exit_price, "exit_price")
            position.update(
                status="CLOSED",
                exit_price=price,
                closed_at=datetime.now(timezone.utc).isoformat(),
                close_reason=reason,
                realized_pnl=calculate_pnl(position, price),
            )
            return position
    raise KeyError(f"unknown position_id: {position_id}")


def process_price(
    positions: list[dict[str, Any]],
    pair: str,
    current_price: float,
) -> list[dict[str, Any]]:
    """Apply a quote to open positions and close those hitting SL or TP.

    For this first simulator version, fills occur at the configured SL/TP
    level. Gap risk, spread, commissions, swaps and slippage are not modelled.
    """
    price = _positive_number(current_price, "current_price")
    for position in positions:
        if position["pair"] != pair or position["status"] != "OPEN":
            continue

        if position["side"] == "BUY":
            if price <= position["stop_loss"]:
                close_position(positions, position["id"], position["stop_loss"], "STOP_LOSS")
            elif price >= position["take_profit"]:
                close_position(positions, position["id"], position["take_profit"], "TAKE_PROFIT")
        else:
            if price >= position["stop_loss"]:
                close_position(positions, position["id"], position["stop_loss"], "STOP_LOSS")
            elif price <= position["take_profit"]:
                close_position(positions, position["id"], position["take_profit"], "TAKE_PROFIT")

    return positions


def unrealized_pnl(position: dict[str, Any], current_price: float) -> float:
    """Return open-position P&L in quote currency."""
    if position["status"] != "OPEN":
        return 0.0
    return calculate_pnl(position, current_price)
