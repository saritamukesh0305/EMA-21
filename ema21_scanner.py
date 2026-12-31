"""
Priyank Sharma 21 EMA (First Pullback) - Live NSE F&O Scanner
-----------------------------------------------------------------------------
Scans the full F&O stock list (symbols stored cleanly without .NS / -EQ) on
5-minute candles during live IST hours (09:30 - 14:00 IST max cutoff).
Sends alerts ONLY for newly confirmed ENTRY setups via:
  1. Gmail SMTP (HTML + text)
  2. Telegram Bot (optional - instant free mobile push, recommended)
  3. WhatsApp via CallMeBot (optional - free personal WhatsApp alert)

GitHub Secrets (Environment Variables):
  SENDER_EMAIL        - Your Gmail address
  EMAIL_APP_PASSWORD  - Gmail 16-char App Password
  RECEIVER_EMAIL      - Alert recipient email
  TELEGRAM_BOT_TOKEN  - (Optional) Bot token from @BotFather
  TELEGRAM_CHAT_ID    - (Optional) Your Telegram chat ID
  WHATSAPP_PHONE      - (Optional) Phone with country code, e.g. 9198XXXXXXXX
  WHATSAPP_APIKEY     - (Optional) CallMeBot API key
  SL_BUFFER           - (Optional) Float 3.0 to 5.0 pts (default: 3.0)
  FORCE_RUN           - Set "1" to bypass market-hours check while testing
"""

import json
import os
import smtplib
import sys
import urllib.parse
import urllib.request
from datetime import datetime, time as dtime, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import yfinance as yf

# ─── CONFIG ───────────────────────────────────────────────────────────────────
IST = ZoneInfo("Asia/Kolkata")
EMA_LEN = 21
WINDOW = 3  # opposite candle must be 1st, 2nd or 3rd after the cross candle
SL_BUFFER = min(max(float(os.getenv("SL_BUFFER", "3.0")), 3.0), 5.0)
T1_RR, T2_RR, T3_RR = 1.5, 2.0, 3.0

START_IST = dtime(9, 30)
CUTOFF_IST = dtime(14, 0)   # No entry from 14:00 IST onwards
CUTOFF = CUTOFF_IST
GRACE_IST = dtime(14, 5)    # 5-min grace to catch the final 13:55-14:00 candle
STATE_FILE = Path("ema21_sent_state.json")

# Clean NSE F&O symbols (without .NS or -EQ)
FALLBACK_FNO_SYMBOLS = [
    "DIXON", "RELIANCE", "NBCC", "INOXWIND", "IEX", "AMBER", "DELHIVERY",
    "NAM-INDIA", "TATASTEEL", "UJJIVANSFB", "GAIL", "VMM", "JSWSTEEL",
    "COALINDIA", "SHRIRAMFIN", "ENRIN", "COCHINSHIP", "MUTHOOTFIN",
    "NATIONALUM", "JIOFIN", "ONGC", "GODREJPROP", "SUZLON", "PETRONET",
    "GVT&D", "HYUNDAI", "JINDALSTEL", "GLENMARK", "RVNL", "IDEA", "AMBUJACEM",
    "IOC", "VEDL", "SOLARINDS", "MANAPPURAM", "ADANIPOWER", "UNOMINDA", "SRF",
    "PIIND", "TATAPOWER", "POWERINDIA", "IRFC", "ULTRACEMCO", "SIEMENS",
    "HDFCAMC", "PHOENIXLTD", "ASHOKLEY", "HINDALCO", "AUBANK", "ADANIGREEN",
    "ABB", "LTF", "PAGEIND", "MAXHEALTH", "BPCL", "TIINDIA", "YESBANK",
    "BANKBARODA", "ANGELONE", "IREDA", "SAIL", "COFORGE", "360ONE", "TMPV",
    "SBIN", "SHREECEM", "COROMANDEL", "GRASIM", "KAYNES", "CHOLAFIN",
    "MARUTI", "HINDZINC", "ABCAPITAL", "NESTLEIND", "MOTILALOFS", "DABUR",
    "KEI", "IDFCFIRSTB", "BDL", "HINDPETRO", "SUPREMEIND", "BAJFINANCE",
    "NTPC", "ADANIENSOL", "CGPOWER", "GMRAIRPORT", "BHARATFORG", "BOSCHLTD",
    "BHEL", "MCX", "MAZDOCK", "HINDUNILVR", "FORCEMOT", "PIDILITIND",
    "CUMMINSIND", "PRESTIGE", "CROMPTON", "CAMS", "BEL", "LT", "OIL",
    "SONACOMS", "POLYCAB", "DIVISLAB", "MOTHERSON", "NMDC", "SAGILITY", "PFC",
    "MPHASIS", "SBICARD", "LICI", "KALYANKJIL", "HAVELLS", "BAJAJFINSV",
    "ADANIENT", "DLF", "CANBK", "INDHOTEL", "NHPC", "VBL", "INDUSTOWER",
    "NYKAA", "BANKINDIA", "PATANJALI", "ANANDRATHI", "ATHERENERG",
    "ASIANPAINT", "DATAPATTNS", "HDFCBANK", "JSWENERGY", "ASTRAL",
    "POWERGRID", "M&M", "CONCOR", "DMART", "PAYTM", "TRENT", "UNITDSPR",
    "JUBLFOOD", "TITAN", "WAAREEENER", "INDIGO", "VOLTAS", "BIOCON",
    "BHARTIARTL", "ALKEM", "PREMIERENE", "SWIGGY", "BANDHANBNK", "GODFRYPHLP",
    "CIPLA", "PGEL", "UPL", "HEROMOTOCO", "RECLTD", "GODREJCP", "TVSMOTOR",
    "HCLTECH", "RBLBANK", "RADICO", "LICHSGFIN", "KPITTECH", "ITC",
    "TATACONSUM", "NAUKRI", "ADANIPORTS", "PNB", "KFINTECH", "AUROPHARMA",
    "APOLLOHOSP", "SBILIFE", "ETERNAL", "INDUSINDBK", "PERSISTENT",
    "PNBHOUSING", "HAL", "LTM", "UNIONBANK", "INDIANB", "TCS", "APLAPOLLO",
    "EICHERMOT", "BAJAJ-AUTO", "BRITANNIA", "TATAELXSI", "MARICO", "TECHM",
    "TORNTPHARM", "ZYDUSLIFE", "SUNPHARMA", "MANKIND", "HDFCLIFE",
    "OBEROIRLTY", "BSE", "FEDERALBNK", "AXISBANK", "KOTAKBANK", "LUPIN",
    "ICICILIFE", "DRREDDY", "ICICIBANK", "FORTIS", "CDSL", "WIPRO", "COLPAL",
    "ICICIGI", "CUB", "MFSL", "INFY", "BLUESTARCO", "LAURUSLABS", "OFSS",
    "MAHABANK", "NAVINFLUOR", "KARURVYSYA", "LODHA", "POLICYBZR", "SYRMA",
]


def load_sent_keys(today_str: str) -> set[str]:
    if not STATE_FILE.exists():
        return set()
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        if data.get("date") != today_str:
            return set()
        return set(data.get("keys", []))
    except Exception:
        return set()


def save_sent_keys(today_str: str, keys: set[str]) -> None:
    payload = {"date": today_str, "keys": sorted(keys)}
    STATE_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def analyze_symbol(symbol: str, raw_df: pd.DataFrame, today_date, now=None) -> list[dict]:
    df = raw_df.copy()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    if not {"Open", "High", "Low", "Close"} <= set(df.columns):
        return []
    df = df[["Open", "High", "Low", "Close"]].dropna()
    if len(df) < 30:
        return []
    df.index = (df.index.tz_localize("UTC") if df.index.tz is None else df.index).tz_convert(IST)
    df["ema"] = df["Close"].ewm(span=EMA_LEN, adjust=False).mean()
    df["pc"] = df["Close"].shift(1)
    df["pe"] = df["ema"].shift(1)
    today = df[df.index.date == today_date]
    now = now or datetime.now(IST)

    side, count, level, stop, setup_ts = 0, 0, None, None, None  # pending setup
    pos, ep, sl, t1, t2, t3, stage = 0, 0, 0, 0, 0, 0, 0          # open trade
    signals = []
    recent = max(0, len(today) - 3)  # forming candle + 2 completed

    for i, (ts, r) in enumerate(today.iterrows()):
        o, h, l, c, ema = (float(r[k]) for k in ("Open", "High", "Low", "Close", "ema"))

        # 1) entry: break of the locked candle
        if level is not None and (h >= level if side == 1 else l <= level):
            if pos == 0 and ts.time() < CUTOFF:
                pos, sl, stage = side, stop, 0
                ep = max(o, level) if side == 1 else min(o, level)  # gap open
                risk = abs(ep - sl)
                t1, t2, t3 = (ep + side * risk * x for x in (T1_RR, T2_RR, T3_RR))
                if i >= recent:
                    name = "BUY" if side == 1 else "SELL"
                    signals.append({
                        "symbol": symbol, "side": name,
                        "entry": round(ep, 2), "sl": round(sl, 2),
                        "t1": round(t1, 2), "t2": round(t2, 2), "t3": round(t3, 2),
                        "risk": round(risk, 2),
                        "setup_time": setup_ts.strftime("%H:%M"),
                        "entry_time": ts.strftime("%H:%M"),
                        "key": f"{symbol}|{name}|{ts:%Y-%m-%d_%H:%M}",
                    })
            side, level = 0, None

        # 2) trade management (SL first, then targets)
        if pos:
            if (l <= sl) if pos == 1 else (h >= sl):
                pos = 0
            else:
                best = h if pos == 1 else l
                if stage < 1 and pos * (best - t1) >= 0:
                    stage, sl = 1, ep
                if stage < 2 and pos * (best - t2) >= 0:
                    stage, sl = 2, t1
                if pos * (best - t3) >= 0:
                    pos = 0

        # 3) setup: only on completed candles
        if ts + timedelta(minutes=5) > now or pd.isna(r["pc"]):
            continue
        if (side == 1 and c < ema) or (side == -1 and c > ema):
            side, level = 0, None
        cross_up = c > ema and r["pc"] <= r["pe"] and c > o
        cross_dn = c < ema and r["pc"] >= r["pe"] and c < o
        if cross_up or cross_dn:
            side, count, level = (1 if cross_up else -1), 0, None
        elif side and level is None:
            count += 1
            if count <= WINDOW and (c < o if side == 1 else c > o):
                level = h if side == 1 else l
                stop = l - SL_BUFFER if side == 1 else h + SL_BUFFER
                setup_ts = ts
            elif count >= WINDOW:
                side = 0

    return signals


def build_short_text(signals: list[dict], ts_label: str) -> str:
    lines = [f"EMA 21 Alerts ({len(signals)}) | {ts_label}", ""]
    for s in signals:
        lines.append(
            f"{s['symbol']} {s['side']} @ {s['entry']} | "
            f"SL: {s['sl']} | T1: {s['t1']} | T2: {s['t2']} | T3: {s['t3']} "
            f"({s['setup_time']}->{s['entry_time']})"
        )
    return "\n".join(lines)


def send_email(signals: list[dict], now_ist: datetime) -> None:
    sender = os.getenv("SENDER_EMAIL", "").strip()
    password = os.getenv("EMAIL_APP_PASSWORD", "").strip()
    receiver = os.getenv("RECEIVER_EMAIL", "").strip()

    if not (sender and password and receiver):
        print("Gmail secrets not configured - skipping email.")
        return

    ts_label = now_ist.strftime("%d %b | %H:%M IST")
    subject = f"EMA 21 Entry Alert ({len(signals)}) [{ts_label}]"
    plain_text = build_short_text(signals, ts_label)

    rows_html = []
    for s in signals:
        side_color = "#1B5E20" if s["side"] == "BUY" else "#B71C1C"
        rows_html.append(f"""
        <tr>
          <td style="padding:8px;border:1px solid #ddd;font-weight:bold;">{s['symbol']}</td>
          <td style="padding:8px;border:1px solid #ddd;font-weight:bold;color:{side_color};">{s['side']}</td>
          <td style="padding:8px;border:1px solid #ddd;">{s['entry']}</td>
          <td style="padding:8px;border:1px solid #ddd;">{s['sl']}</td>
          <td style="padding:8px;border:1px solid #ddd;">{s['t1']}</td>
          <td style="padding:8px;border:1px solid #ddd;">{s['t2']}</td>
          <td style="padding:8px;border:1px solid #ddd;">{s['t3']}</td>
          <td style="padding:8px;border:1px solid #ddd;">{s['setup_time']} &rarr; {s['entry_time']}</td>
        </tr>""")

    html = f"""
    <html>
      <body style="font-family:Arial,sans-serif;font-size:13px;color:#111;">
        <h3 style="margin-bottom:6px;">EMA 21 Confirmed Entries &mdash; {ts_label}</h3>
        <p style="margin-top:0;color:#555;">SL Buffer: {SL_BUFFER} pts | T1=1.5R (SL&rarr;Entry) | T2=2R (SL&rarr;T1) | T3=3R</p>
        <table style="border-collapse:collapse;width:100%;max-width:760px;">
          <thead>
            <tr style="background:#f2f4f8;">
              <th style="padding:8px;border:1px solid #ddd;text-align:left;">Symbol</th>
              <th style="padding:8px;border:1px solid #ddd;text-align:left;">Side</th>
              <th style="padding:8px;border:1px solid #ddd;text-align:left;">Entry</th>
              <th style="padding:8px;border:1px solid #ddd;text-align:left;">SL</th>
              <th style="padding:8px;border:1px solid #ddd;text-align:left;">T1 (1.5R)</th>
              <th style="padding:8px;border:1px solid #ddd;text-align:left;">T2 (2R)</th>
              <th style="padding:8px;border:1px solid #ddd;text-align:left;">T3 (3R)</th>
              <th style="padding:8px;border:1px solid #ddd;text-align:left;">Setup &rarr; Entry</th>
            </tr>
          </thead>
          <tbody>
            {''.join(rows_html)}
          </tbody>
        </table>
      </body>
    </html>
    """

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = receiver
    msg.attach(MIMEText(plain_text, "plain"))
    msg.attach(MIMEText(html, "html"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(sender, password)
        server.sendmail(sender, receiver, msg.as_string())
    print(f"Email sent for {len(signals)} signal(s).")


def send_telegram(signals: list[dict], now_ist: datetime) -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not (token and chat_id):
        return

    ts_label = now_ist.strftime("%d %b | %H:%M IST")
    text = build_short_text(signals, ts_label)
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    data = urllib.parse.urlencode({"chat_id": chat_id, "text": text}).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            if resp.status == 200:
                print(f"Telegram alert sent for {len(signals)} signal(s).")
    except Exception as exc:
        print(f"Telegram error: {exc}", file=sys.stderr)


def send_whatsapp_callmebot(signals: list[dict], now_ist: datetime) -> None:
    phone = os.getenv("WHATSAPP_PHONE", "").strip()
    apikey = os.getenv("WHATSAPP_APIKEY", "").strip()
    if not (phone and apikey):
        return

    ts_label = now_ist.strftime("%d %b | %H:%M IST")
    text = build_short_text(signals, ts_label)
    params = urllib.parse.urlencode({"phone": phone, "text": text, "apikey": apikey})
    url = f"https://api.callmebot.com/whatsapp.php?{params}"
    try:
        with urllib.request.urlopen(url, timeout=20) as resp:
            if resp.status == 200:
                print(f"WhatsApp alert sent for {len(signals)} signal(s).")
    except Exception as exc:
        print(f"WhatsApp error: {exc}", file=sys.stderr)


def main() -> None:
    now_ist = datetime.now(IST)
    force_run = os.getenv("FORCE_RUN", "0") == "1"

    if not force_run:
        if now_ist.weekday() >= 5:
            print(f"[{now_ist:%H:%M IST}] Weekend - skipping scan.")
            return
        if not (START_IST <= now_ist.time() <= GRACE_IST):
            print(f"[{now_ist:%H:%M IST}] Outside live scan window (09:30-14:00 IST) - skipping.")
            return

    today_date = now_ist.date()
    today_str = today_date.isoformat()
    sent_keys = load_sent_keys(today_str)

    # Deduplicate cleanly and append .NS only for Yahoo Finance download
    clean_symbols = list(dict.fromkeys(FALLBACK_FNO_SYMBOLS))
    yf_tickers = [f"{s}.NS" for s in clean_symbols]

    print(f"[{now_ist:%H:%M IST}] Downloading 5m data for {len(clean_symbols)} F&O symbols...")
    batch = yf.download(
        tickers=yf_tickers,
        period="5d",
        interval="5m",
        group_by="ticker",
        threads=True,
        progress=False,
        auto_adjust=False,
    )

    if batch is None or batch.empty:
        print("No market data returned from yfinance.")
        return

    new_signals = []
    for clean_sym, yf_sym in zip(clean_symbols, yf_tickers):
        try:
            if isinstance(batch.columns, pd.MultiIndex):
                if yf_sym not in batch.columns.get_level_values(0):
                    continue
                sym_df = batch[yf_sym].copy()
            else:
                sym_df = batch.copy()

            sigs = analyze_symbol(clean_sym, sym_df, today_date)
            for s in sigs:
                if s["key"] not in sent_keys:
                    new_signals.append(s)
        except Exception as exc:
            print(f"Skip {clean_sym}: {exc}", file=sys.stderr)

    if not new_signals:
        print(f"[{now_ist:%H:%M IST}] No new confirmed EMA 21 entries.")
        return

    send_email(new_signals, now_ist)
    send_telegram(new_signals, now_ist)
    send_whatsapp_callmebot(new_signals, now_ist)

    for s in new_signals:
        sent_keys.add(s["key"])
    save_sent_keys(today_str, sent_keys)


if __name__ == "__main__":
    main()
