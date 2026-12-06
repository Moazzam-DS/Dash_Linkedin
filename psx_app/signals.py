"""Buy / sell signals from price history (plus news mood).

Each rule adds or removes points. A high total means the stock looks cheap
and may be a buying chance; a low total means it looks stretched and may be
a good time to sell or take profit.
"""

import numpy as np
import pandas as pd


def rsi(close, period=14):
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / period, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    return (100 - 100 / (1 + rs)).fillna(50)


def add_indicators(df):
    df = df.copy()
    c = df["close"]
    df["sma50"] = c.rolling(50, min_periods=20).mean()
    df["sma200"] = c.rolling(200, min_periods=60).mean()
    df["rsi"] = rsi(c)
    mid = c.rolling(20, min_periods=10).mean()
    sd = c.rolling(20, min_periods=10).std()
    df["bb_upper"] = mid + 2 * sd
    df["bb_lower"] = mid - 2 * sd
    df["low52"] = c.rolling(250, min_periods=30).min()
    df["high52"] = c.rolling(250, min_periods=30).max()
    rng = (df["high52"] - df["low52"]).replace(0, np.nan)
    df["pos52"] = ((c - df["low52"]) / rng).fillna(0.5)
    df["dev50"] = (c / df["sma50"] - 1).fillna(0)
    above = (df["sma50"] > df["sma200"]).astype(float)
    df["cross"] = above.diff().fillna(0)  # +1 golden cross, -1 death cross
    df["chg1"] = c.pct_change()
    return df


def score_frame(df):
    """Vectorised price-only score for every day (used for the chart markers)."""
    s = pd.Series(0.0, index=df.index)
    s += np.where(df["rsi"] < 30, 2, np.where(df["rsi"] < 40, 1, 0))
    s -= np.where(df["rsi"] > 70, 2, np.where(df["rsi"] > 65, 1, 0))
    s += np.where(df["pos52"] < 0.15, 1.5, np.where(df["pos52"] < 0.3, 0.5, 0))
    s -= np.where(df["pos52"] > 0.92, 1.5, np.where(df["pos52"] > 0.8, 0.5, 0))
    s += np.where(df["dev50"] < -0.10, 1, 0)
    s -= np.where(df["dev50"] > 0.15, 1, 0)
    s += np.where(df["close"] < df["bb_lower"], 1, 0)
    s -= np.where(df["close"] > df["bb_upper"], 1, 0)
    trend_up = df["close"] > df["sma200"]
    # Buying a stock that is still in a long slide is risky ("catching a falling knife").
    downtrend = (~trend_up) & (df["sma50"] < df["sma200"])
    s += np.where(df["sma200"].notna(), np.where(trend_up, 0.5, np.where(downtrend, -1.0, -0.5)), 0)
    recent_cross = df["cross"].rolling(5, min_periods=1).sum()
    s += np.where(recent_cross > 0, 1, np.where(recent_cross < 0, -1, 0))
    return s


def label(score):
    if score >= 3:
        return "STRONG BUY"
    if score >= 1.5:
        return "BUY"
    if score <= -3:
        return "STRONG SELL"
    if score <= -1.5:
        return "SELL"
    return "HOLD"


def analyse(symbol, df, news_mood=0.0, news_count=0):
    """Latest signal for one stock, with plain-English reasons."""
    d = add_indicators(df)
    last = d.iloc[-1]
    price = float(last["close"])
    reasons = []

    r = last["rsi"]
    if r < 30:
        reasons.append(f"Oversold – RSI {r:.0f} (sellers look exhausted)")
    elif r < 40:
        reasons.append(f"Weak momentum – RSI {r:.0f}, close to oversold")
    elif r > 70:
        reasons.append(f"Overbought – RSI {r:.0f} (rally may be overdone)")
    elif r > 65:
        reasons.append(f"Strong run – RSI {r:.0f}, close to overbought")

    p = last["pos52"]
    if p < 0.15:
        reasons.append(f"Trading near its 52-week low (Rs {last['low52']:.2f})")
    elif p > 0.92:
        reasons.append(f"Trading near its 52-week high (Rs {last['high52']:.2f})")

    dev = last["dev50"]
    if dev < -0.10:
        reasons.append(f"{abs(dev) * 100:.0f}% below its 50-day average")
    elif dev > 0.15:
        reasons.append(f"{dev * 100:.0f}% above its 50-day average – stretched")

    if price < last["bb_lower"]:
        reasons.append("Closed below the lower Bollinger band")
    elif price > last["bb_upper"]:
        reasons.append("Closed above the upper Bollinger band")

    if pd.notna(last["sma200"]):
        if price > last["sma200"]:
            reasons.append("Long-term uptrend (above 200-day avg)")
        elif last["sma50"] < last["sma200"]:
            reasons.append("Caution: still in a long-term downtrend – consider buying in parts")
        else:
            reasons.append("Below its 200-day avg")
    recent_cross = d["cross"].iloc[-5:].sum()
    if recent_cross > 0:
        reasons.append("Golden cross: 50-day avg just moved above 200-day avg")
    elif recent_cross < 0:
        reasons.append("Death cross: 50-day avg just moved below 200-day avg")

    score = float(score_frame(d).iloc[-1])
    if news_count:
        score += 1.5 * news_mood
        if news_mood > 0.25:
            reasons.append(f"Positive news flow ({news_count} recent stories)")
        elif news_mood < -0.25:
            reasons.append(f"Negative news flow ({news_count} recent stories)")

    sig = label(score)
    recent = d["close"].iloc[-63:]  # about 3 months
    if "BUY" in sig:
        target = max(float(recent.max()), price * 1.05)
        stop = min(float(recent.min()), price) * 0.95
    else:
        target = price * 1.05
        stop = float(d["sma50"].iloc[-1]) * 0.97 if pd.notna(d["sma50"].iloc[-1]) else price * 0.92

    prev = float(d["close"].iloc[-2]) if len(d) > 1 else price
    return {
        "symbol": symbol,
        "price": price,
        "change_pct": (price / prev - 1) * 100,
        "rsi": float(r),
        "pos52": float(p),
        "low52": float(last["low52"]),
        "high52": float(last["high52"]),
        "score": round(score, 2),
        "signal": sig,
        "reasons": reasons,
        "target": target,
        "stop": stop,
        "upside_pct": (target / price - 1) * 100,
        "as_of": d.index[-1].strftime("%d %b %Y"),
    }
