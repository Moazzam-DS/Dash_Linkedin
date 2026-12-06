"""Price data from the PSX Data Portal (dps.psx.com.pk), with a demo fallback."""

import time
import hashlib
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import requests

from config import PRICE_CACHE_SECONDS

PSX_EOD_URL = "https://dps.psx.com.pk/timeseries/eod/{symbol}"
PSX_INTRADAY_URL = "https://dps.psx.com.pk/timeseries/int/{symbol}"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://dps.psx.com.pk/",
}

_cache = {}


def _cached(key, ttl, fn):
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < ttl:
        return hit[1]
    value = fn()
    _cache[key] = (time.time(), value)
    return value


def _parse_series(payload):
    """PSX returns {"status":1,"data":[[unix_ts, close, volume, open?], ...]}."""
    rows = payload.get("data") if isinstance(payload, dict) else payload
    if not rows:
        return None
    records = []
    for row in rows:
        if not isinstance(row, (list, tuple)) or len(row) < 2:
            continue
        ts = row[0]
        ts = ts / 1000 if ts > 1e11 else ts  # ms or s
        records.append({
            "date": pd.to_datetime(ts, unit="s"),
            "close": float(row[1]),
            "volume": float(row[2]) if len(row) > 2 and row[2] is not None else np.nan,
        })
    if not records:
        return None
    df = pd.DataFrame(records).sort_values("date").drop_duplicates("date", keep="last")
    return df.set_index("date")


def _fetch_live(symbol):
    r = requests.get(PSX_EOD_URL.format(symbol=symbol), headers=HEADERS, timeout=15)
    r.raise_for_status()
    df = _parse_series(r.json())
    if df is None or len(df) < 30:
        raise ValueError(f"Not enough history for {symbol}")
    df = df[df.index >= df.index.max() - pd.Timedelta(days=550)]
    # Use today's intraday price if the market is open (best effort).
    try:
        r2 = requests.get(PSX_INTRADAY_URL.format(symbol=symbol), headers=HEADERS, timeout=10)
        intra = _parse_series(r2.json())
        if intra is not None and len(intra):
            last_time = intra.index.max()
            if last_time.normalize() > df.index.max().normalize():
                df.loc[last_time.normalize()] = {
                    "close": intra["close"].iloc[-1],
                    "volume": intra["volume"].sum(skipna=True),
                }
            df = df.sort_index()
    except Exception:
        pass
    return df


# Rough starting prices for demo mode only.
_DEMO_BASE = {
    "KSE100": 150000, "OGDC": 230, "PPL": 180, "MARI": 600, "POL": 620, "PSO": 400, "HUBC": 150,
    "LUCK": 1100, "DGKC": 170, "MLCF": 90, "FCCL": 45, "ENGRO": 300, "FFC": 380, "EFERT": 210,
    "HBL": 250, "MCB": 300, "UBL": 380, "MEBL": 340, "BAHL": 160, "NBP": 110, "SYS": 600, "TRG": 70,
}


def _demo_series(symbol, days=400):
    seed = int(hashlib.md5(symbol.encode()).hexdigest()[:8], 16)
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=days)
    drift = rng.uniform(-0.0004, 0.0012)
    vol = rng.uniform(0.012, 0.025)
    # A slow wave makes some stocks end near highs and others near lows.
    wave = 0.18 * np.sin(np.linspace(0, rng.uniform(2, 7), days) + rng.uniform(0, 6))
    walk = np.cumsum(rng.normal(drift, vol, days))
    price = _DEMO_BASE.get(symbol, 100) * np.exp(walk + wave - wave[0])
    volume = rng.lognormal(13, 0.6, days)
    return pd.DataFrame({"close": price.round(2), "volume": volume.round()}, index=dates.rename("date"))


def get_history(symbol, demo=False):
    """Return (DataFrame[close, volume], is_live)."""
    symbol = symbol.upper().strip()
    if demo:
        return _demo_series(symbol), False

    def load():
        try:
            return _fetch_live(symbol), True
        except Exception:
            return None, False

    df, ok = _cached(("px", symbol), PRICE_CACHE_SECONDS, load)
    if ok:
        return df, True
    _cache.pop(("px", symbol), None)  # retry next time
    return _demo_series(symbol), False


def get_many(symbols, demo=False):
    """Fetch several symbols in parallel. Returns ({symbol: df}, live_count)."""
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda s: get_history(s, demo), symbols))
    out = {s: r[0] for s, r in zip(symbols, results)}
    live = sum(1 for r in results if r[1])
    return out, live
