"""SQLite persistence for the Forex AI Analyst paper-trading ledger.

SQLite keeps virtual positions, the audit log and single-installation paper
account settings across Streamlit reruns and local app restarts.
"""
from __future__ import annotations

import math
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "data" / "forex_ai.sqlite3"
DEFAULT_ACCOUNT_SETTINGS = {
    "capital_usd": 10000.0,
    "risk_per_trade_pct": 1.0,
    "max_total_risk_pct": 3.0,
}


def _database_path(db_path: str | os.PathLike[str] | None = None) -> str:
    configured = db_path or os.environ.get("FOREX_AI_DB_PATH") or DEFAULT_DB_PATH
    path = str(configured)
    if path == ":memory:":
        return path
    resolved = Path(path).expanduser().resolve()
    resolved.parent.mkdir(parents=True, exist_ok=True)
    return str(resolved)


@contextmanager
def _connection(
    db_path: str | os.PathLike[str] | None = None,
) -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(_database_path(db_path), timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database(db_path: str | os.PathLike[str] | None = None) -> None:
    """Create the paper-trading tables and indexes if they are missing."""
    with _connection(db_path) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS paper_positions (
                id TEXT PRIMARY KEY,
                pair TEXT NOT NULL,
                side TEXT NOT NULL CHECK (side IN ('BUY', 'SELL')),
                units REAL NOT NULL CHECK (units > 0),
                entry_price REAL NOT NULL CHECK (entry_price > 0),
                stop_loss REAL NOT NULL CHECK (stop_loss > 0),
                take_profit REAL NOT NULL CHECK (take_profit > 0),
                status TEXT NOT NULL CHECK (status IN ('OPEN', 'CLOSED')),
                opened_at TEXT NOT NULL,
                exit_price REAL,
                closed_at TEXT,
                close_reason TEXT,
                realized_pnl REAL,
                pnl_currency TEXT NOT NULL,
                last_checked_at TEXT,
                CHECK (
                    (side = 'BUY' AND stop_loss < entry_price AND entry_price < take_profit)
                    OR
                    (side = 'SELL' AND take_profit < entry_price AND entry_price < stop_loss)
                )
            )
            """
        )
        columns = {
            row["name"] for row in
            connection.execute("PRAGMA table_info(paper_positions)").fetchall()
        }
        if "last_checked_at" not in columns:
            connection.execute(
                "ALTER TABLE paper_positions ADD COLUMN last_checked_at TEXT"
            )

        # Legacy open positions must not be evaluated against candles from
        # before their recorded entry date after a schema upgrade.
        connection.execute(
            """
            UPDATE paper_positions
            SET last_checked_at = opened_at
            WHERE last_checked_at IS NULL
            """
        )

        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_paper_positions_status_opened
            ON paper_positions(status, opened_at DESC)
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS paper_trade_events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                position_id TEXT NOT NULL REFERENCES paper_positions(id),
                event_type TEXT NOT NULL CHECK (event_type IN ('OPENED', 'CLOSED')),
                event_time TEXT NOT NULL,
                price REAL NOT NULL CHECK (price > 0),
                pnl REAL,
                pnl_currency TEXT NOT NULL,
                reason TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_paper_trade_events_time
            ON paper_trade_events(event_id DESC)
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS paper_account_settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                capital_usd REAL NOT NULL CHECK (capital_usd > 0),
                risk_per_trade_pct REAL NOT NULL
                    CHECK (risk_per_trade_pct > 0 AND risk_per_trade_pct <= 100),
                max_total_risk_pct REAL NOT NULL
                    CHECK (max_total_risk_pct > 0 AND max_total_risk_pct <= 100)
            )
            """
        )
        connection.execute(
            """
            INSERT OR IGNORE INTO paper_account_settings (
                id, capital_usd, risk_per_trade_pct, max_total_risk_pct
            ) VALUES (1, ?, ?, ?)
            """,
            (
                DEFAULT_ACCOUNT_SETTINGS["capital_usd"],
                DEFAULT_ACCOUNT_SETTINGS["risk_per_trade_pct"],
                DEFAULT_ACCOUNT_SETTINGS["max_total_risk_pct"],
            ),
        )


def get_account_settings(
    db_path: str | os.PathLike[str] | None = None,
) -> dict[str, float]:
    """Read the persistent risk-sizing settings for this local installation."""
    with _connection(db_path) as connection:
        row = connection.execute(
            """
            SELECT capital_usd, risk_per_trade_pct, max_total_risk_pct
            FROM paper_account_settings WHERE id = 1
            """
        ).fetchone()
    if row is None:
        raise RuntimeError("paper account settings are missing; initialize the database")
    return {
        "capital_usd": float(row["capital_usd"]),
        "risk_per_trade_pct": float(row["risk_per_trade_pct"]),
        "max_total_risk_pct": float(row["max_total_risk_pct"]),
    }


def save_account_settings(
    capital_usd: float,
    risk_per_trade_pct: float,
    max_total_risk_pct: float,
    db_path: str | os.PathLike[str] | None = None,
) -> None:
    """Persist validated paper-account capital and risk limits."""
    try:
        capital = float(capital_usd)
        per_trade = float(risk_per_trade_pct)
        total = float(max_total_risk_pct)
    except (TypeError, ValueError) as error:
        raise ValueError("account settings must be numeric") from error

    if not all(math.isfinite(value) for value in (capital, per_trade, total)):
        raise ValueError("account settings must be finite numbers")
    if capital <= 0:
        raise ValueError("capital_usd must be greater than zero")
    if not 0 < per_trade <= 100:
        raise ValueError("risk_per_trade_pct must be between 0 and 100")
    if not 0 < total <= 100:
        raise ValueError("max_total_risk_pct must be between 0 and 100")
    if total < per_trade:
        raise ValueError("max_total_risk_pct cannot be lower than risk_per_trade_pct")

    with _connection(db_path) as connection:
        cursor = connection.execute(
            """
            UPDATE paper_account_settings
            SET capital_usd = ?, risk_per_trade_pct = ?, max_total_risk_pct = ?
            WHERE id = 1
            """,
            (capital, per_trade, total),
        )
        if cursor.rowcount == 0:
            connection.execute(
                """
                INSERT INTO paper_account_settings (
                    id, capital_usd, risk_per_trade_pct, max_total_risk_pct
                ) VALUES (1, ?, ?, ?)
                """,
                (capital, per_trade, total),
            )


def save_position(
    position: dict[str, Any],
    db_path: str | os.PathLike[str] | None = None,
) -> None:
    """Save a new OPEN position and its audit event in one transaction."""
    required = (
        "id", "pair", "side", "units", "entry_price", "stop_loss",
        "take_profit", "status", "opened_at", "pnl_currency",
    )
    if any(position.get(key) is None for key in required):
        raise ValueError("position is missing required fields")
    if position["status"] != "OPEN":
        raise ValueError("only an OPEN position can be inserted")
    checkpoint = position.get("last_checked_at") or position["opened_at"]

    with _connection(db_path) as connection:
        connection.execute(
            """
            INSERT INTO paper_positions (
                id, pair, side, units, entry_price, stop_loss, take_profit,
                status, opened_at, pnl_currency, last_checked_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            tuple(position[key] for key in required) + (checkpoint,),
        )
        connection.execute(
            """
            INSERT INTO paper_trade_events (
                position_id, event_type, event_time, price, pnl_currency, reason
            ) VALUES (?, 'OPENED', ?, ?, ?, 'PAPER_TRADE')
            """,
            (
                position["id"], position["opened_at"],
                float(position["entry_price"]), position["pnl_currency"],
            ),
        )


def update_position_checkpoint(
    position_id: str,
    checkpoint: str,
    db_path: str | os.PathLike[str] | None = None,
) -> None:
    """Remember the latest OHLC candle evaluated for an open position."""
    with _connection(db_path) as connection:
        cursor = connection.execute(
            """
            UPDATE paper_positions SET last_checked_at = ?
            WHERE id = ? AND status = 'OPEN'
            """,
            (checkpoint, position_id),
        )
        if cursor.rowcount != 1:
            raise ValueError("open position not found while updating checkpoint")


def update_closed_position(
    position: dict[str, Any],
    db_path: str | os.PathLike[str] | None = None,
) -> None:
    """Close a stored position exactly once and append its audit event."""
    required = ("id", "exit_price", "closed_at", "close_reason", "realized_pnl", "pnl_currency")
    if position.get("status") != "CLOSED" or any(position.get(key) is None for key in required):
        raise ValueError("closed position is missing required closure fields")

    with _connection(db_path) as connection:
        cursor = connection.execute(
            """
            UPDATE paper_positions
            SET status = 'CLOSED', exit_price = ?, closed_at = ?,
                close_reason = ?, realized_pnl = ?, last_checked_at = ?
            WHERE id = ? AND status = 'OPEN'
            """,
            (
                float(position["exit_price"]), position["closed_at"],
                position["close_reason"], float(position["realized_pnl"]),
                position.get("last_checked_at") or position["closed_at"],
                position["id"],
            ),
        )
        if cursor.rowcount != 1:
            raise ValueError("position not found or already closed in database")

        connection.execute(
            """
            INSERT INTO paper_trade_events (
                position_id, event_type, event_time, price, pnl,
                pnl_currency, reason
            ) VALUES (?, 'CLOSED', ?, ?, ?, ?, ?)
            """,
            (
                position["id"], position["closed_at"],
                float(position["exit_price"]), float(position["realized_pnl"]),
                position["pnl_currency"], position["close_reason"],
            ),
        )


def get_positions(
    status: str | None = None,
    db_path: str | os.PathLike[str] | None = None,
) -> list[dict[str, Any]]:
    """Read positions, newest first; status can be OPEN, CLOSED or None."""
    if status not in (None, "OPEN", "CLOSED"):
        raise ValueError("status must be OPEN, CLOSED or None")
    with _connection(db_path) as connection:
        if status is None:
            rows = connection.execute(
                "SELECT * FROM paper_positions ORDER BY opened_at DESC"
            ).fetchall()
        else:
            rows = connection.execute(
                "SELECT * FROM paper_positions WHERE status = ? ORDER BY opened_at DESC",
                (status,),
            ).fetchall()
    return [dict(row) for row in rows]


def get_trade_events(
    limit: int = 200,
    db_path: str | os.PathLike[str] | None = None,
) -> list[dict[str, Any]]:
    """Read the most recent append-only paper-trading audit events."""
    if not isinstance(limit, int) or limit < 1:
        raise ValueError("limit must be a positive integer")
    with _connection(db_path) as connection:
        rows = connection.execute(
            """
            SELECT e.event_id, e.position_id, p.pair, p.side,
                   e.event_type, e.event_time, e.price, e.pnl,
                   e.pnl_currency, e.reason
            FROM paper_trade_events AS e
            JOIN paper_positions AS p ON p.id = e.position_id
            ORDER BY e.event_id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]
