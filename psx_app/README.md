# PSX Pulse – Pakistan Stock Exchange news & signals

A Dash web app that:

- **Collects Pakistan market news** (Business Recorder, Dawn, Express Tribune, Google News) and refreshes every 10 minutes.
- **Forecasts each story's likely impact**: direction (▲/▼), a rough % move, importance (Low/Medium/High), and which sectors or stocks are affected. For example, an SBP rate cut is positive for the market, cement and autos but mixed for banks.
- **Flags buying chances** for stocks trading cheaply: oversold RSI, near their 52-week low, well below their 50-day average, or below the lower Bollinger band. Each one comes with a target and a stop level.
- **Flags times to sell or take profit**: overbought RSI, near the 52-week high, or stretched far above average.
- Combines both: recent news about a stock or its sector raises or lowers its score.
- **Desktop notifications** for new buy/sell signals and high-impact news. Click *Enable alerts* and keep the tab open.
- Chart tab: price with 50/200-day averages, Bollinger band, volume, RSI and past buy/sell markers.

## Run it

```bash
cd psx_app
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:8050.

Prices come from the PSX Data Portal (`dps.psx.com.pk`). If a feed can't be reached, the app shows demo data for that stock and says so in the yellow status line. Tick **Demo data** to try the app offline.

## Telegram alerts (free, no server needed)

`alert_bot.py` and `.github/workflows/psx-alerts.yml` run on GitHub Actions every 5 minutes. They send high-impact news, buy calls, sell calls and daily summaries to your Telegram.
Setup takes about 10 minutes from a phone: see **[TELEGRAM_SETUP.md](TELEGRAM_SETUP.md)**.

## Put it on your iPhone

An iPhone can't run Python, so the app runs on a server and your iPhone opens it in Safari.
Once you add it to your Home Screen, it works like a normal app: its own icon, full screen, no browser bar.

**Option A – host it online (works anywhere, free):**
1. Push this repo to GitHub.
2. Sign up at [render.com](https://render.com), choose **New → Blueprint**, and pick this repo. Render reads `render.yaml` and deploys `psx_app` automatically.
3. Open the `https://psx-pulse-….onrender.com` link in **Safari** on your iPhone.
4. Tap **Share** (the square with an up arrow), then **Add to Home Screen**, then **Add**.
5. Open **PSX Pulse** from your Home Screen and tap **Enable alerts**. You need iOS 16.4 or newer.

Render's free plan sleeps after about 15 minutes with no visitors, so the first open after a break takes about 30–60 seconds.

**Option B – run it on your computer and open it on the same Wi-Fi:**
```bash
cd psx_app
HOST=0.0.0.0 python app.py        # Windows PowerShell: $env:HOST="0.0.0.0"; python app.py
```
Then open `http://<your-computer's-IP>:8050` in Safari on your iPhone and add it to your Home Screen as above.
This only works while your computer is on and connected to the same network.

**About alerts on iPhone:** alerts only work in the Home Screen app, not in a normal Safari tab, and only while the app is open or recently used.
iPhone can't wake a web app in the background unless a server sends real push messages, and this app doesn't do that yet.

## Customise

- **Watchlist**: edit it in the Signals tab (saved in your browser), or change `DEFAULT_WATCHLIST` in `config.py`.
- **News sources, keywords and the phrases that move the market**: `config.py` (`NEWS_FEEDS`, `MACRO_PHRASES`, `SECTOR_KEYWORDS`).
- **Signal rules**: `signals.py`. Scores of 3 or more = STRONG BUY, 1.5 or more = BUY, −1.5 or less = SELL, −3 or less = STRONG SELL.

## Files

| File | What it does |
|------|--------------|
| `app.py` | Layout, callbacks, charts, notifications |
| `data.py` | Downloads and caches PSX prices; demo fallback |
| `news.py` | Reads RSS feeds; sentiment and impact forecast |
| `signals.py` | RSI, moving averages, 52-week range, Bollinger bands → buy/sell score |
| `config.py` | Watchlist, sector map, news feeds, keyword weights |
| `alert_bot.py` | Telegram alert bot (news, buy/sell calls, summaries, commands) |

> **Not financial advice.** Signals and impact estimates come from simple rules over price history and headlines. Use them to decide what to look at, not as an instruction to trade.
