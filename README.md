# EMA-21 Live NSE F&O Scanner

Automated 5-minute intraday scanner for **218 NSE F&O stocks** based on the **21 EMA (3-Candle, First Pullback Lock)** breakout-confirmation strategy. Powered by **GitHub Actions**, it scans live Indian market hours and sends instant confirmed **ENTRY** alerts via **Gmail**, **Telegram**, and optionally **WhatsApp (CallMeBot)**.

---

## Strategy Rules

- **Timeframe:** `5m` candles (EMA 21 calculated on a 5-day rolling window to match TradingView / Pine Script `ta.ema`).
- **3-Candle Confirmation:** The candle that closes across **EMA 21** counts as **Candle #1**.
- **First Pullback Candle Lock:**
  - **BUY Setup:** On or after **Candle #3** above EMA 21, locks the **first red pullback candle** (never overwritten by later red candles). Entry triggers when a subsequent candle breaks above its **high**.
  - **SELL Setup:** On or after **Candle #3** below EMA 21, locks the **first green pullback candle** (never overwritten by later green candles). Entry triggers when a subsequent candle breaks below its **low**.
- **Invalidation:** Setup resets if price closes back across EMA 21 before entry triggers, or on a new IST trading day.
- **Stop Loss (SL):** Placed **2–5 points** behind the locked setup candle (default `SL_BUFFER = 3.0` pts).
  - Buy SL = `Setup Red Low - SL_BUFFER`
  - Sell SL = `Setup Green High + SL_BUFFER`
- **Risk-Reward Targets (`1R = |Entry - SL|`):**
  - **T1:** `1.5R` *(SL shifts to Entry / Breakeven once T1 hits)*
  - **T2:** `2.0R`
  - **T3:** `3.0R`

---

## Scan Schedule & Filtering

- **Live Window:** Runs automatically every **5 minutes**, Monday–Friday, **09:30 AM – 02:05 PM IST** (`04:00–08:35 UTC`).
- **Strict Cutoff:** No new entry alerts are generated after **02:00 PM IST**.
- **Confirmed Entries Only:** Alerts are sent **only** when a setup actually triggers an entry (no empty emails or watchlist spam).
- **Duplicate Protection:** Tracks sent alerts per day in `ema21_sent_state.json`.
- **Clean Email Subjects:** Includes unique timestamps (`EMA 21 Entry Alert (N) [DD Mon | HH:MM IST]`) to prevent Gmail threading clutter.

---

## Repository Structure

```text
EMA-21/
├── ema21_scanner.py                  # Core 5m scanner & alert engine
├── ema21_sent_state.json             # Auto-updated daily dedup state
└── .github/
    └── workflows/
        └── ema21_scanner.yml         # GitHub Actions 5-min cron schedule
