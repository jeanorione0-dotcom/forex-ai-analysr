
import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from indicators import calculate_indicators
from market_data import completed_daily_bars, normalize_ohlc

st.set_page_config(
    page_title="Forex AI Analyst",
    page_icon="📈",
    layout="wide"
)

PAIRS = {
    "EUR/USD": "EURUSD=X",
    "GBP/USD": "GBPUSD=X",
    "USD/JPY": "JPY=X",
    "USD/CHF": "CHF=X",
    "AUD/USD": "AUDUSD=X",
    "USD/CAD": "CAD=X",
    "NZD/USD": "NZDUSD=X"
}

st.title("📈 Forex AI Analyst")
st.caption("Advanced Forex Market Analysis Dashboard")

@st.cache_data(ttl=300)
def get_data(symbol, period):
    data = yf.download(
        symbol,
        period=period,
        interval="1d",
        auto_adjust=True,
        progress=False
    )

    if data.empty:
        return pd.DataFrame()

    return normalize_ohlc(data)


def _completed_daily_bars(frame):
    """Exclude the still-forming daily candle, shared by analysis and paper trading."""
    return completed_daily_bars(frame)

def market_analysis(df):
    last = df.iloc[-1]

    score = 0

    if last["Close"] > last["EMA20"]:
        score += 1
    else:
        score -= 1

    if last["EMA20"] > last["EMA50"]:
        score += 1
    else:
        score -= 1

    if last["MACD"] > last["Signal"]:
        score += 1
    else:
        score -= 1

    if last["RSI"] > 50:
        score += 1
    elif last["RSI"] < 50:
        score -= 1

    if score >= 3:
        signal = "BUY"
    elif score <= -3:
        signal = "SELL"
    else:
        signal = "NEUTRAL"

    return signal, score

# SIDEBAR
st.sidebar.header("⚙️ Settings")

pair = st.sidebar.selectbox(
    "Forex Pair",
    list(PAIRS.keys())
)

period = st.sidebar.selectbox(
    "Historical Data",
    ["1mo", "3mo", "6mo", "1y", "2y", "5y"],
    index=3
)

risk_multiplier = st.sidebar.slider(
    "ATR Stop Loss Multiplier",
    1.0, 4.0, 2.0, 0.5
)

reward_ratio = st.sidebar.slider(
    "Risk / Reward Ratio",
    1.0, 5.0, 2.0, 0.5
)

if st.sidebar.button("🔄 Refresh data"):
    st.cache_data.clear()

# MAIN ANALYSIS
analyze_clicked = st.button("🚀 ANALYZE MARKET", type="primary")
if analyze_clicked:
    st.session_state["analysis_selection"] = (pair, period)

analysis_selection = st.session_state.get("analysis_selection")
if analysis_selection == (pair, period):

    with st.spinner("Analyzing Forex market..."):

        try:
            raw = _completed_daily_bars(get_data(PAIRS[pair], period))

            if raw.empty or len(raw) < 16:
                st.error(
                    "Dati insufficienti: servono almeno 16 candele giornaliere "
                    "completate per calcolare e confrontare gli indicatori."
                )
                st.stop()

            df = calculate_indicators(raw)
            df = df.dropna(
                subset=[
                    "Open", "High", "Low", "Close",
                    "EMA20", "EMA50",
                    "RSI", "MACD", "Signal", "ATR",
                ]
            )

            if len(df) < 2:
                st.error("Not enough data for analysis.")
                st.stop()

            last = df.iloc[-1]
            previous = df.iloc[-2]

            signal, score = market_analysis(df)

            price = float(last["Close"])
            atr = float(last["ATR"])
            rsi = float(last["RSI"])

            if not np.isfinite(atr) or atr <= 0:
                st.error("Invalid ATR data.")
                st.stop()

            if signal == "BUY":
                stop_loss = price - atr * risk_multiplier
                take_profit = price + (
                    atr * risk_multiplier * reward_ratio
                )

            elif signal == "SELL":
                stop_loss = price + atr * risk_multiplier
                take_profit = price - (
                    atr * risk_multiplier * reward_ratio
                )

            else:
                stop_loss = np.nan
                take_profit = np.nan

            change = (
                (price - float(previous["Close"]))
                / float(previous["Close"])
            ) * 100

            # HEADER METRICS
            st.subheader(f"Market Overview: {pair}")

            c1, c2, c3, c4 = st.columns(4)

            c1.metric(
                "Latest Price",
                f"{price:.5f}",
                f"{change:+.3f}%"
            )

            c2.metric("RSI", f"{rsi:.2f}")

            c3.metric(
                "MACD",
                f"{float(last['MACD']):.5f}"
            )

            c4.metric(
                "ATR",
                f"{atr:.5f}"
            )

            st.divider()

            # SIGNAL
            st.subheader("🤖 Technical Market Signal")

            if signal == "BUY":
                st.success(
                    f"BUY SIGNAL — Technical score: {score}/4"
                )
            elif signal == "SELL":
                st.error(
                    f"SELL SIGNAL — Technical score: {score}/4"
                )
            else:
                st.info(
                    f"NEUTRAL — Technical score: {score}/4"
                )

            if signal != "NEUTRAL":
                a, b = st.columns(2)

                a.metric("Suggested Stop Loss", f"{stop_loss:.5f}")
                b.metric("Suggested Take Profit", f"{take_profit:.5f}")

            else:
                st.caption(
                    "No directional setup. Wait for stronger confirmation."
                )

            st.divider()

            # CANDLESTICK CHART
            st.subheader("📊 Professional Candlestick Chart")

            fig = go.Figure()

            fig.add_trace(go.Candlestick(
                x=df.index,
                open=df["Open"],
                high=df["High"],
                low=df["Low"],
                close=df["Close"],
                name="Price"
            ))

            if df["EMA200"].notna().any():
                st.caption("La EMA 200 viene mostrata quando sono disponibili almeno 200 candele giornaliere.")
            else:
                st.caption(
                    "La EMA 200 non è ancora disponibile per il periodo selezionato: "
                    "servono almeno 200 candele giornaliere completate."
                )

            for column, name in [
                ("EMA20", "EMA 20"),
                ("EMA50", "EMA 50"),
                ("EMA200", "EMA 200")
            ]:
                fig.add_trace(go.Scatter(
                    x=df.index,
                    y=df[column],
                    name=name,
                    mode="lines"
                ))

            fig.update_layout(
                height=600,
                xaxis_rangeslider_visible=False,
                template="plotly_dark",
                legend_title="Indicators"
            )

            st.plotly_chart(fig, use_container_width=True)

            # RSI CHART
            st.subheader("RSI Indicator")

            rsi_fig = go.Figure()

            rsi_fig.add_trace(go.Scatter(
                x=df.index,
                y=df["RSI"],
                name="RSI"
            ))

            rsi_fig.add_hline(y=70, line_dash="dash")
            rsi_fig.add_hline(y=30, line_dash="dash")
            rsi_fig.add_hline(y=50, line_dash="dot")

            rsi_fig.update_layout(
                height=250,
                template="plotly_dark",
                yaxis_range=[0, 100]
            )

            st.plotly_chart(
                rsi_fig,
                use_container_width=True
            )

            # MACD CHART
            st.subheader("MACD Indicator")

            macd_fig = go.Figure()

            macd_fig.add_trace(go.Scatter(
                x=df.index,
                y=df["MACD"],
                name="MACD"
            ))

            macd_fig.add_trace(go.Scatter(
                x=df.index,
                y=df["Signal"],
                name="Signal"
            ))

            macd_fig.update_layout(
                height=300,
                template="plotly_dark"
            )

            st.plotly_chart(
                macd_fig,
                use_container_width=True
            )

            # DATA TABLE
            st.subheader("Latest Market Data")

            st.dataframe(
                df.tail(15).sort_index(ascending=False),
                use_container_width=True
            )

            st.caption(
                "Data supplied by Yahoo Finance. "
                "Prices and indicators may be delayed or incomplete. "
                "Signals are educational rule-based analysis, "
                "not financial advice or guaranteed predictions."
            )

        except Exception as error:
            st.error(f"Analysis error: {error}")

else:
    st.info(
        "Select a Forex pair and click ANALYZE MARKET "
        "to start or refresh your analysis."
    )
    if analysis_selection is not None:
        st.caption(
            "Le impostazioni della coppia o del periodo sono cambiate: "
            "avvia una nuova analisi per aggiornare i risultati."
        )
    else:
        st.write(
            "Your professional Forex analysis dashboard is ready."
        )






# ---------------------------------------------------------------------------
# PAPER TRADING (virtual only; SQLite persistence; no broker connection)
# ---------------------------------------------------------------------------
from paper_trading import open_position, close_position, process_bar, unrealized_pnl
from database import (
    initialize_database,
    save_position,
    get_positions,
    get_trade_events,
    update_closed_position,
    update_position_checkpoint,
    get_account_settings,
    save_account_settings,
)
from risk_management import (
    calculate_position_size,
    total_open_risk_usd,
    risk_limit_usd,
)

st.divider()
st.header("🧪 Paper Trading — conto virtuale")
st.caption(
    "Solo simulazione: nessun broker e nessun ordine reale. I controlli "
    "sugli Stop/Target usano candele giornaliere Yahoo Finance e richiedono "
    "l'aggiornamento manuale. Spread, commissioni, swap, slippage e margine "
    "non sono ancora inclusi. Il P&L resta nella valuta quotata della coppia; "
    "la conversione USD viene usata solo per stimare il rischio. "
    "Registro e impostazioni condivisi per questa installazione: non esporre a più utenti "
    "finché non implementiamo account e separazione dei portafogli."
)

try:
    initialize_database()
    paper_db_ready = True
except Exception as db_error:
    paper_db_ready = False
    st.error(
        "Database Paper Trading non disponibile. Le posizioni non verranno "
        f"aperte finché il database non sarà accessibile. Dettaglio: {db_error}"
    )

if paper_db_ready:
    paper_pair = st.selectbox(
        "Coppia per la simulazione",
        list(PAIRS.keys()),
        key="paper_pair"
    )

    # Risk settings are persisted in SQLite for this local installation.
    stored_settings = get_account_settings()
    cfg1, cfg2, cfg3 = st.columns(3)
    with cfg1:
        paper_capital_usd = st.number_input(
            "Capitale di riferimento (USD)",
            min_value=100.0,
            value=float(stored_settings["capital_usd"]),
            step=500.0,
            key="paper_capital_usd",
        )
    with cfg2:
        paper_risk_pct = st.number_input(
            "Rischio per operazione (%)",
            min_value=0.1,
            max_value=5.0,
            value=float(stored_settings["risk_per_trade_pct"]),
            step=0.1,
            key="paper_risk_per_trade_pct",
        )
    with cfg3:
        paper_max_total_risk_pct = st.number_input(
            "Rischio massimo aperto (%)",
            min_value=0.1,
            max_value=10.0,
            value=float(stored_settings["max_total_risk_pct"]),
            step=0.1,
            key="paper_max_total_risk_pct",
        )

    risk_settings_valid = paper_max_total_risk_pct >= paper_risk_pct
    if not risk_settings_valid:
        st.error(
            "Il rischio massimo complessivo deve essere almeno pari al rischio "
            "della singola operazione."
        )
    else:
        if (
            float(paper_capital_usd) != stored_settings["capital_usd"]
            or float(paper_risk_pct) != stored_settings["risk_per_trade_pct"]
            or float(paper_max_total_risk_pct) != stored_settings["max_total_risk_pct"]
        ):
            save_account_settings(
                paper_capital_usd,
                paper_risk_pct,
                paper_max_total_risk_pct,
            )

    st.caption(
        f"Dimensionamento automatico: {paper_risk_pct:.2f}% per operazione, "
        f"massimo {paper_max_total_risk_pct:.2f}% di rischio aperto "
        f"(base di calcolo ${paper_capital_usd:,.2f})."
    )

    paper_left, paper_right = st.columns(2)

    with paper_left:
        st.subheader("Apri posizione virtuale")
        with st.form("paper_open_form"):
            paper_side = st.selectbox("Direzione", ["BUY", "SELL"])
            st.caption(
                "Le unità vengono calcolate automaticamente dal capitale, "
                "dal rischio percentuale e dalla distanza dello Stop Loss."
            )
            submit_open = st.form_submit_button(
                "Apri posizione virtuale",
                disabled=not risk_settings_valid,
            )

        if submit_open:
            try:
                latest = _completed_daily_bars(get_data(PAIRS[paper_pair], "1y"))
                if latest.empty:
                    st.error("Non sono disponibili dati per questa coppia.")
                else:
                    enriched = calculate_indicators(latest).dropna(subset=["Open", "High", "Low", "Close", "ATR"])
                    if enriched.empty:
                        st.error("Dati insufficienti per calcolare ATR.")
                    else:
                        market_row = enriched.iloc[-1]
                        market_price = float(market_row["Close"])
                        market_atr = float(market_row["ATR"])
                        if not np.isfinite(market_price) or market_price <= 0:
                            st.error("Prezzo di ingresso non valido.")
                        elif not np.isfinite(market_atr) or market_atr <= 0:
                            st.error("ATR non valido: posizione non aperta.")
                        else:
                            distance = market_atr * risk_multiplier
                            if paper_side == "BUY":
                                sl = market_price - distance
                                tp = market_price + distance * reward_ratio
                            else:
                                sl = market_price + distance
                                tp = market_price - distance * reward_ratio

                            # Build current USD conversion prices for all open
                            # positions plus the new position. Rates are daily
                            # Yahoo Finance closes, used for sizing only.
                            open_positions = get_positions("OPEN")
                            relevant_positions = open_positions + [{"pair": paper_pair}]
                            conversion_pairs = sorted({
                                f"USD/{item['pair'].split('/')[1]}"
                                for item in relevant_positions
                                if item["pair"].split("/")[1] != "USD"
                            })
                            conversion_prices = {}
                            for conversion_pair in conversion_pairs:
                                if conversion_pair == paper_pair:
                                    conversion_prices[conversion_pair] = market_price
                                    continue
                                if conversion_pair not in PAIRS:
                                    raise ValueError(
                                        f"Conversione USD non supportata: {conversion_pair}"
                                    )
                                conversion_frame = _completed_daily_bars(
                                    get_data(PAIRS[conversion_pair], "1mo")
                                )
                                if conversion_frame.empty:
                                    raise ValueError(
                                        f"Prezzo di conversione non disponibile: {conversion_pair}"
                                    )
                                conversion_prices[conversion_pair] = float(
                                    conversion_frame["Close"].dropna().iloc[-1]
                                )

                            existing_risk_usd = total_open_risk_usd(
                                open_positions, conversion_prices
                            )
                            risk_budget_usd = (
                                float(paper_capital_usd) * float(paper_risk_pct) / 100.0
                            )
                            sizing = calculate_position_size(
                                paper_pair,
                                market_price,
                                sl,
                                risk_budget_usd,
                                conversion_prices,
                            )
                            aggregate_limit_usd = risk_limit_usd(
                                paper_capital_usd, paper_max_total_risk_pct
                            )
                            projected_risk_usd = existing_risk_usd + sizing["risk_usd"]

                            if projected_risk_usd > aggregate_limit_usd + 1e-8:
                                st.error(
                                    "Posizione non aperta: il rischio totale stimato "
                                    f"salirebbe a ${projected_risk_usd:,.2f}, oltre il "
                                    f"limite di ${aggregate_limit_usd:,.2f}. "
                                    f"Rischio già aperto: ${existing_risk_usd:,.2f}."
                                )
                            else:
                                entry_bar_time = pd.Timestamp(enriched.index[-1]).isoformat()
                                position = open_position(
                                    [],
                                    paper_pair,
                                    paper_side,
                                    sizing["units"],
                                    market_price,
                                    sl,
                                    tp,
                                    last_checked_at=entry_bar_time,
                                )
                                save_position(position)
                                st.success(
                                    f"Posizione virtuale salvata: {paper_side} "
                                    f"{paper_pair}, {sizing['units']:,.0f} unità "
                                    f"a {market_price:.5f}. Rischio stimato: "
                                    f"${sizing['risk_usd']:,.2f}. "
                                    f"Rischio totale previsto: ${projected_risk_usd:,.2f}. "
                                    f"ID: {position['id'][:8]}"
                                )
            except Exception as error:
                st.error(f"Impossibile aprire la posizione simulata: {error}")

    with paper_right:
        st.subheader("Aggiorna e gestisci")
        if st.button(
            "Aggiorna prezzi e controlla Stop/Target",
            key="paper_refresh"
        ):
            try:
                active = get_positions("OPEN")
                if not active:
                    st.info("Non ci sono posizioni aperte.")
                else:
                    results = []
                    for active_pair in sorted({p["pair"] for p in active}):
                        market_data = _completed_daily_bars(get_data(PAIRS[active_pair], "5y"))
                        if market_data.empty:
                            results.append(
                                f"{active_pair}: dati non disponibili, posizioni invariate"
                            )
                            continue

                        pair_positions = [
                            p for p in active if p["pair"] == active_pair
                        ]
                        for position in pair_positions:
                            checkpoint_value = position.get("last_checked_at")
                            checkpoint = (
                                pd.Timestamp(checkpoint_value)
                                if checkpoint_value else None
                            )
                            if checkpoint is not None:
                                if checkpoint.tzinfo is None:
                                    checkpoint = checkpoint.tz_localize("UTC")
                                else:
                                    checkpoint = checkpoint.tz_convert("UTC")

                            checked = 0
                            for bar_time, bar in market_data.sort_index().iterrows():
                                candle_time = pd.Timestamp(bar_time)
                                if candle_time.tzinfo is None:
                                    candle_time = candle_time.tz_localize("UTC")
                                else:
                                    candle_time = candle_time.tz_convert("UTC")
                                if checkpoint is not None and candle_time <= checkpoint:
                                    continue

                                process_bar(
                                    [position],
                                    active_pair,
                                    float(bar["Open"]),
                                    float(bar["High"]),
                                    float(bar["Low"]),
                                    float(bar["Close"]),
                                )
                                position["last_checked_at"] = candle_time.isoformat()
                                checked += 1

                                if position["status"] == "CLOSED":
                                    update_closed_position(position)
                                    break
                                update_position_checkpoint(
                                    position["id"], position["last_checked_at"]
                                )
                                checkpoint = candle_time

                            results.append(
                                f"{active_pair} {position['id'][:8]}: "
                                f"{checked} candele controllate, stato {position['status']}"
                            )
                    for result in results:
                        st.write(result)
                    st.success("Controllo delle candele completato.")
            except Exception as error:
                st.error(f"Errore durante l'aggiornamento: {error}")

        open_positions_for_close = get_positions("OPEN")
        if open_positions_for_close:
            selected_id = st.selectbox(
                "Posizione da chiudere manualmente",
                [p["id"] for p in open_positions_for_close],
                format_func=lambda value: next(
                    f"{p['pair']} {p['side']} — {p['id'][:8]}"
                    for p in open_positions_for_close if p["id"] == value
                ),
            )
            if st.button("Chiudi posizione selezionata", key="paper_close"):
                try:
                    selected = next(
                        p for p in open_positions_for_close if p["id"] == selected_id
                    )
                    latest = _completed_daily_bars(get_data(PAIRS[selected["pair"]], "1mo"))
                    if latest.empty:
                        st.error(
                            "Prezzo giornaliero non disponibile: posizione lasciata aperta."
                        )
                    else:
                        current = float(latest["Close"].dropna().iloc[-1])
                        closed = dict(selected)
                        close_position(
                            [closed], selected_id, current, "MANUAL"
                        )
                        update_closed_position(closed)
                        st.success(
                            f"Posizione chiusa virtualmente all'ultimo close "
                            f"giornaliero disponibile: {current:.5f}."
                        )
                except Exception as error:
                    st.error(f"Impossibile chiudere la posizione: {error}")
        else:
            st.info("Nessuna posizione virtuale aperta.")

    st.subheader("Registro persistente delle posizioni")
    all_positions = get_positions()
    if all_positions:
        view_rows = []
        current_prices = {}
        for active_pair in sorted({
            p["pair"] for p in all_positions if p["status"] == "OPEN"
        }):
            quote = get_data(PAIRS[active_pair], "1mo")
            if not quote.empty:
                current_prices[active_pair] = float(
                    quote["Close"].dropna().iloc[-1]
                )

        for position in all_positions:
            row = dict(position)
            if position["status"] == "OPEN":
                current_price = current_prices.get(position["pair"])
                row["current_price"] = (
                    current_price if current_price is not None else np.nan
                )
                row["unrealized_pnl"] = (
                    unrealized_pnl(position, current_price)
                    if current_price is not None else np.nan
                )
            else:
                row["current_price"] = position["exit_price"]
                row["unrealized_pnl"] = 0.0
            view_rows.append(row)

        ledger = pd.DataFrame(view_rows)
        st.dataframe(
            ledger[
                ["pair", "side", "units", "entry_price", "current_price",
                 "stop_loss", "take_profit", "status", "unrealized_pnl",
                 "realized_pnl", "pnl_currency", "close_reason"]
            ],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("Il registro è vuoto. Apri una posizione virtuale per iniziare.")

    st.subheader("Storico eventi")
    events = get_trade_events(limit=100)
    if events:
        st.dataframe(
            pd.DataFrame(events),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.caption("Nessun evento registrato.")
