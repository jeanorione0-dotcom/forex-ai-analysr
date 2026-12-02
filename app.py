
import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go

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

    if isinstance(data.columns, pd.MultiIndex):
        data.columns = data.columns.get_level_values(0)

    return data.dropna()

def calculate_indicators(data):
    df = data.copy()

    close = df["Close"]
    high = df["High"]
    low = df["Low"]

    df["EMA20"] = close.ewm(span=20, adjust=False).mean()
    df["EMA50"] = close.ewm(span=50, adjust=False).mean()
    df["EMA200"] = close.ewm(span=200, adjust=False).mean()

    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(
        alpha=1/14, min_periods=14, adjust=False
    ).mean()

    avg_loss = loss.ewm(
        alpha=1/14, min_periods=14, adjust=False
    ).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    df["RSI"] = 100 - (100 / (1 + rs))

    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()

    df["MACD"] = ema12 - ema26
    df["Signal"] = df["MACD"].ewm(
        span=9, adjust=False
    ).mean()

    previous_close = close.shift(1)

    true_range = pd.concat(
        [
            high - low,
            (high - previous_close).abs(),
            (low - previous_close).abs()
        ],
        axis=1
    ).max(axis=1)

    df["ATR"] = true_range.ewm(
        alpha=1/14, adjust=False
    ).mean()

    return df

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
if st.button("🚀 ANALYZE MARKET", type="primary"):

    with st.spinner("Analyzing Forex market..."):

        try:
            raw = get_data(PAIRS[pair], period)

            if raw.empty or len(raw) < 30:
                st.error("Insufficient market data.")
                st.stop()

            df = calculate_indicators(raw)
            df = df.dropna()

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
        "to start your analysis."
    )

    st.write(
        "Your professional Forex analysis dashboard is ready."
    )


# ---------------------------------------------------------------------------
# PAPER TRADING (virtual only; no broker connection and no real orders)
# ---------------------------------------------------------------------------
from paper_trading import open_position, close_position, process_price, unrealized_pnl

if "paper_positions" not in st.session_state:
    st.session_state.paper_positions = []

st.divider()
st.header("🧪 Paper Trading — conto virtuale")
st.caption(
    "Solo simulazione. I prezzi provengono da Yahoo Finance e possono essere "
    "ritardati. P&L lordo nella valuta quotata della coppia; spread, swap, "
    "commissioni e slippage non sono ancora inclusi."
)

paper_pair = st.selectbox(
    "Coppia per la simulazione",
    list(PAIRS.keys()),
    key="paper_pair"
)

paper_left, paper_right = st.columns(2)

with paper_left:
    st.subheader("Apri posizione virtuale")
    with st.form("paper_open_form"):
        paper_side = st.selectbox("Direzione", ["BUY", "SELL"])
        paper_units = st.number_input(
            "Unità della valuta base", min_value=1.0, value=1000.0, step=1000.0
        )
        submit_open = st.form_submit_button("Apri posizione virtuale")

    if submit_open:
        try:
            latest = get_data(PAIRS[paper_pair], "1y")
            if latest.empty:
                st.error("Non sono disponibili dati per questa coppia.")
            else:
                enriched = calculate_indicators(latest).dropna()
                if enriched.empty:
                    st.error("Dati insufficienti per calcolare ATR.")
                else:
                    market_price = float(enriched.iloc[-1]["Close"])
                    market_atr = float(enriched.iloc[-1]["ATR"])
                    if not np.isfinite(market_atr) or market_atr <= 0:
                        st.error("ATR non valido: posizione non aperta.")
                    else:
                        distance = market_atr * risk_multiplier
                        if paper_side == "BUY":
                            sl = market_price - distance
                            tp = market_price + distance * reward_ratio
                        else:
                            sl = market_price + distance
                            tp = market_price - distance * reward_ratio

                        position = open_position(
                            st.session_state.paper_positions,
                            paper_pair,
                            paper_side,
                            paper_units,
                            market_price,
                            sl,
                            tp,
                        )
                        st.success(
                            f"Posizione virtuale aperta: {paper_side} {paper_pair} "
                            f"a {market_price:.5f}. ID: {position['id'][:8]}"
                        )
        except Exception as error:
            st.error(f"Impossibile aprire la posizione simulata: {error}")

with paper_right:
    st.subheader("Aggiorna e gestisci")
    if st.button("Aggiorna prezzo e controlla Stop/Target", key="paper_refresh"):
        try:
            active_pairs = sorted({
                p["pair"] for p in st.session_state.paper_positions
                if p["status"] == "OPEN"
            })
            if not active_pairs:
                st.info("Non ci sono posizioni aperte.")
            else:
                for active_pair in active_pairs:
                    latest = get_data(PAIRS[active_pair], "1mo")
                    if not latest.empty:
                        current = float(latest["Close"].dropna().iloc[-1])
                        process_price(
                            st.session_state.paper_positions, active_pair, current
                        )
                st.success("Prezzi controllati. Verifica lo stato delle posizioni qui sotto.")
        except Exception as error:
            st.error(f"Errore durante l'aggiornamento: {error}")

    open_positions = [
        p for p in st.session_state.paper_positions if p["status"] == "OPEN"
    ]
    if open_positions:
        selected_id = st.selectbox(
            "Posizione da chiudere manualmente",
            [p["id"] for p in open_positions],
            format_func=lambda value: next(
                f"{p['pair']} {p['side']} — {p['id'][:8]}"
                for p in open_positions if p["id"] == value
            ),
        )
        if st.button("Chiudi posizione selezionata", key="paper_close"):
            try:
                selected = next(p for p in open_positions if p["id"] == selected_id)
                latest = get_data(PAIRS[selected["pair"]], "1mo")
                if latest.empty:
                    st.error("Prezzo non disponibile: posizione lasciata aperta.")
                else:
                    current = float(latest["Close"].dropna().iloc[-1])
                    close_position(
                        st.session_state.paper_positions, selected_id, current,
                        "MANUAL"
                    )
                    st.success(f"Posizione chiusa al prezzo {current:.5f}.")
            except Exception as error:
                st.error(f"Impossibile chiudere la posizione: {error}")
    else:
        st.info("Nessuna posizione virtuale aperta.")

st.subheader("Registro delle posizioni")
if st.session_state.paper_positions:
    view_rows = []
    for position in st.session_state.paper_positions:
        row = dict(position)
        if position["status"] == "OPEN":
            latest = get_data(PAIRS[position["pair"]], "1mo")
            if not latest.empty:
                current = float(latest["Close"].dropna().iloc[-1])
                row["current_price"] = current
                row["unrealized_pnl"] = unrealized_pnl(position, current)
            else:
                row["current_price"] = np.nan
                row["unrealized_pnl"] = np.nan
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
