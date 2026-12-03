# Forex AI Analyst

A Streamlit Forex analysis dashboard with an experimental, broker-free paper-trading module.

## Current scope

- Seven FX pairs: EUR/USD, GBP/USD, USD/JPY, USD/CHF, AUD/USD, USD/CAD and NZD/USD.
- Daily OHLC data via Yahoo Finance, with normalization for both common MultiIndex column layouts.
- EMA, RSI, MACD and ATR technical indicators in the reusable `indicators.py` module, including defined RSI behaviour for flat and one-directional markets.
- Reusable market-data normalization in `market_data.py`.
- Rule-based BUY / SELL / NEUTRAL analysis.
- Virtual position entry and manual close.
- Automatic position sizing from a USD reference capital and a per-trade risk percentage; quantities are rounded down to whole base-currency units.
- Aggregate open-risk limit, calculated in USD using current daily conversion prices for JPY, CHF and CAD quote currencies.
- Stop-loss and take-profit checks against completed daily OHLC candles.
- SQLite ledger, append-only paper-trading event history and persistent local risk settings.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

The paper-trading database is created at `data/forex_ai.sqlite3` by default. The initial reference capital is USD 10,000, the default risk per trade is 1%, and the maximum aggregate open risk is 3%; these values can be changed in the app and are saved in SQLite.
Set `FOREX_AI_DB_PATH` to a path on persistent storage when running in a
hosted environment. Some application hosts use ephemeral filesystems, where a
local SQLite file may be lost after a restart or redeployment.

The local `data/` directory and SQLite files are excluded by `.gitignore`;
never commit a runtime database to the repository.

## Tests

```bash
python -m unittest discover -s tests -v
python -m py_compile app.py paper_trading.py database.py indicators.py market_data.py risk_management.py tests/test_paper_trading.py tests/test_database.py tests/test_indicators.py tests/test_market_data.py tests/test_risk_management.py
```\n\nGitHub Actions also starts Streamlit in headless mode and checks its health endpoint.

## Important limitations

- Paper trading only. There is no broker integration and no route to send live orders.
- The data feed is Yahoo Finance daily data, not a real-time execution feed.
- Stop/target checks run only when the user presses the update button. They are
  not a continuously running background process.
- If a daily candle touches both stop-loss and take-profit, the simulator
  assumes the stop-loss happened first. Stop gaps are filled at the candle open;
  favourable take-profit gaps are also filled at the opening price. This conservative assumption is used
  because daily OHLC candles do not reveal the intraday sequence.
- P&L is reported in the quote currency of each pair. Realized and unrealized
  P&L values in different currencies are not converted and combined into a
  live USD equity curve.
- USD conversion from daily Yahoo Finance closes is used only for position
  sizing and aggregate stop-risk estimates. It is an estimate, not an execution
  quote; missing or invalid conversion data blocks a new position.
- Spread, commission, swap, slippage, margin requirements, leverage and
  financing costs are not modelled.
- The SQLite ledger is currently a single shared ledger for this installation.
  Do not expose this version as a multi-user service until authentication and
  per-user portfolio isolation have been implemented.
- This is an experimental software project, not a claim of predictive
  performance or profitability.

## Development

The protected baseline is `main`. Paper-trading work is developed on
`feature/paper-trading`; the pre-paper-trading baseline is preserved on
`backup/pre-paper-trading-2026-12-02`.
