import os
import sqlite3
import tempfile
import unittest

from database import (
    get_account_settings,
    get_positions,
    get_trade_events,
    initialize_database,
    save_account_settings,
    save_position,
    update_closed_position,
    update_position_checkpoint,
)
from paper_trading import close_position, open_position, process_bar


class PaperTradingDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "paper.sqlite3")
        initialize_database(self.db_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def make_position(self):
        return open_position(
            [], "EUR/USD", "BUY", 1000, 1.10, 1.09, 1.12,
            last_checked_at="2026-12-01T00:00:00+00:00",
        )

    def test_position_survives_database_reopen(self):
        position = self.make_position()
        save_position(position, self.db_path)

        loaded = get_positions("OPEN", self.db_path)
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0]["id"], position["id"])
        self.assertEqual(loaded[0]["last_checked_at"], "2026-12-01T00:00:00+00:00")

    def test_checkpoint_is_persisted(self):
        position = self.make_position()
        save_position(position, self.db_path)
        checkpoint = "2026-12-02T00:00:00+00:00"

        update_position_checkpoint(position["id"], checkpoint, self.db_path)

        loaded = get_positions("OPEN", self.db_path)[0]
        self.assertEqual(loaded["last_checked_at"], checkpoint)

    def test_close_is_persisted_and_audited(self):
        position = self.make_position()
        save_position(position, self.db_path)
        close_position([position], position["id"], 1.105, "MANUAL")
        update_closed_position(position, self.db_path)

        loaded = get_positions("CLOSED", self.db_path)
        self.assertEqual(len(loaded), 1)
        self.assertAlmostEqual(loaded[0]["realized_pnl"], 5.0)

        events = get_trade_events(db_path=self.db_path)
        self.assertEqual([event["event_type"] for event in events], ["CLOSED", "OPENED"])

    def test_cannot_close_a_database_position_twice(self):
        position = self.make_position()
        save_position(position, self.db_path)
        close_position([position], position["id"], 1.105, "MANUAL")
        update_closed_position(position, self.db_path)

        with self.assertRaises(ValueError):
            update_closed_position(position, self.db_path)

        self.assertEqual(len(get_trade_events(db_path=self.db_path)), 2)

    def test_duplicate_position_id_is_rejected(self):
        position = self.make_position()
        save_position(position, self.db_path)

        with self.assertRaises(sqlite3.IntegrityError):
            save_position(position, self.db_path)

        self.assertEqual(len(get_trade_events(db_path=self.db_path)), 1)


    def test_existing_database_is_migrated_with_candle_checkpoint(self):
        old_db_path = os.path.join(self.temp_dir.name, "old.sqlite3")
        with sqlite3.connect(old_db_path) as connection:
            connection.execute(
                """
                CREATE TABLE paper_positions (
                    id TEXT PRIMARY KEY,
                    pair TEXT NOT NULL,
                    side TEXT NOT NULL,
                    units REAL NOT NULL,
                    entry_price REAL NOT NULL,
                    stop_loss REAL NOT NULL,
                    take_profit REAL NOT NULL,
                    status TEXT NOT NULL,
                    opened_at TEXT NOT NULL,
                    exit_price REAL,
                    closed_at TEXT,
                    close_reason TEXT,
                    realized_pnl REAL,
                    pnl_currency TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                INSERT INTO paper_positions (
                    id, pair, side, units, entry_price, stop_loss, take_profit,
                    status, opened_at, pnl_currency
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "legacy-position", "EUR/USD", "BUY", 1000, 1.10, 1.09,
                    1.12, "OPEN", "2026-11-30T00:00:00+00:00", "USD"
                ),
            )

        initialize_database(old_db_path)

        with sqlite3.connect(old_db_path) as connection:
            column_names = {
                row[1] for row in connection.execute(
                    "PRAGMA table_info(paper_positions)"
                ).fetchall()
            }
            preserved_rows = connection.execute(
                "SELECT COUNT(*) FROM paper_positions"
            ).fetchone()[0]
            migrated_checkpoint = connection.execute(
                "SELECT last_checked_at FROM paper_positions WHERE id = ?",
                ("legacy-position",),
            ).fetchone()[0]
        self.assertIn("last_checked_at", column_names)
        self.assertEqual(preserved_rows, 1)
        self.assertEqual(migrated_checkpoint, "2026-11-30T00:00:00+00:00")


    def test_paper_position_closes_and_persists_after_candle_processing(self):
        position = open_position(
            [], "EUR/USD", "BUY", 1000, 1.10, 1.09, 1.12,
            last_checked_at="2026-12-01T00:00:00+00:00",
        )
        save_position(position, self.db_path)

        loaded = get_positions("OPEN", self.db_path)[0]
        process_bar(
            [loaded], "EUR/USD",
            1.10, 1.11, 1.095, 1.105,
        )
        loaded["last_checked_at"] = "2026-12-02T00:00:00+00:00"
        update_position_checkpoint(
            loaded["id"], loaded["last_checked_at"], self.db_path
        )

        process_bar(
            [loaded], "EUR/USD",
            1.105, 1.125, 1.095, 1.12,
        )
        self.assertEqual(loaded["status"], "CLOSED")
        self.assertEqual(loaded["close_reason"], "TAKE_PROFIT")
        update_closed_position(loaded, self.db_path)

        closed = get_positions("CLOSED", self.db_path)
        self.assertEqual(len(closed), 1)
        self.assertAlmostEqual(closed[0]["realized_pnl"], 20.0)
        events = get_trade_events(db_path=self.db_path)
        self.assertEqual(
            [event["event_type"] for event in events],
            ["CLOSED", "OPENED"],
        )


    def test_account_settings_defaults_and_persist(self):
        defaults = get_account_settings(self.db_path)
        self.assertEqual(defaults["capital_usd"], 10000.0)
        self.assertEqual(defaults["risk_per_trade_pct"], 1.0)
        self.assertEqual(defaults["max_total_risk_pct"], 3.0)

        save_account_settings(25000, 0.75, 2.5, self.db_path)
        saved = get_account_settings(self.db_path)
        self.assertEqual(saved["capital_usd"], 25000.0)
        self.assertEqual(saved["risk_per_trade_pct"], 0.75)
        self.assertEqual(saved["max_total_risk_pct"], 2.5)

    def test_invalid_account_risk_settings_are_rejected(self):
        with self.assertRaises(ValueError):
            save_account_settings(10000, 2.0, 1.0, self.db_path)
        with self.assertRaises(ValueError):
            save_account_settings(10000, float("nan"), 3.0, self.db_path)


if __name__ == "__main__":
    unittest.main()
