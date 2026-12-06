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

> **Not financial advice.** Signals and impact estimates come from simple rules over price history and headlines. Use them to decide what to look at, not as an instruction to trade.
