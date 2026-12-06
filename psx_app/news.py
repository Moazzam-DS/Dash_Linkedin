"""Pakistan market news from free RSS feeds, scored for likely stock impact.

The impact forecast is rule based: it looks for phrases that have moved the
PSX before (rate cuts, IMF news, results, political trouble...) and turns them
into a direction, a rough % move and the sectors/stocks most likely affected.
It is a guide for reading the news quickly, not a promise of what prices do.
"""

import re
import time
import html
import math
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from concurrent.futures import ThreadPoolExecutor
import xml.etree.ElementTree as ET

import requests

from config import (NEWS_FEEDS, STOCKS, SECTOR_KEYWORDS, MACRO_PHRASES,
                    POSITIVE_WORDS, NEGATIVE_WORDS, RELEVANCE_WORDS, NEWS_CACHE_SECONDS)

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; PSXPulse/1.0; RSS reader)"}

# Some news helps one sector and hurts another. (phrase, {sector: tilt})
SECTOR_TILTS = [
    (("rate cut", "cuts policy rate", "cuts interest rate", "eases monetary"),
     {"Banks": -1.0, "Cement": 1.0, "Autos": 1.0, "Power": 0.5}),
    (("rate hike", "raises policy rate", "hikes interest"),
     {"Banks": 1.0, "Cement": -1.0, "Autos": -1.0}),
    (("rupee depreciates", "rupee falls", "rupee weakens"),
     {"Technology": 1.0, "Oil & Gas E&P": 0.5}),
    (("oil prices rise", "crude rises", "brent rises", "oil prices jump", "oil surges"),
     {"Oil & Gas E&P": 1.5, "Oil Marketing": 0.5}),
    (("oil prices fall", "crude falls", "brent falls", "oil prices drop"),
     {"Oil & Gas E&P": -1.5}),
    (("circular debt",), {"Oil & Gas E&P": -1.0, "Power": -1.0, "Oil Marketing": -1.0}),
    (("urea price", "fertilizer price"), {"Fertilizer": 1.0}),
    (("cement despatches", "cement dispatches", "cement sales"), {"Cement": 0.5}),
]

_cache = {}


def _word_re(words):
    return re.compile(r"\b(" + "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True)) + r")\b", re.I)


_POS_RE = _word_re(POSITIVE_WORDS)
_NEG_RE = _word_re(NEGATIVE_WORDS)
_RELEVANT_RE = _word_re(RELEVANCE_WORDS)
_TICKER_RES = {t: _word_re(kws + [t.lower()]) for t, (kws, _) in STOCKS.items()}
_SECTOR_RES = {s: _word_re(kws) for s, kws in SECTOR_KEYWORDS.items()}
_TAG_RE = re.compile(r"<[^>]+>")


def _clean(text):
    return re.sub(r"\s+", " ", html.unescape(_TAG_RE.sub(" ", text or ""))).strip()


def _fetch_feed(source, url):
    try:
        r = requests.get(url, headers=HEADERS, timeout=12)
        r.raise_for_status()
        root = ET.fromstring(r.content)
    except Exception:
        return []
    items = []
    for it in root.iter("item"):
        title = _clean(it.findtext("title"))
        link = (it.findtext("link") or "").strip()
        desc = _clean(it.findtext("description"))
        pub = it.findtext("pubDate")
        try:
            when = parsedate_to_datetime(pub) if pub else None
            if when and when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
        except Exception:
            when = None
        src = source
        if source == "Google News" and " - " in title:
            title, src = title.rsplit(" - ", 1)
            desc = ""  # Google's description just repeats the title
        if title:
            items.append({"title": title, "link": link, "summary": desc[:300],
                          "source": src, "published": when})
    return items


def analyse_text(title, summary=""):
    """Score one story. Returns sentiment (-1..1), impact range and who it affects."""
    text = f"{title}. {summary}".lower()
    raw, strength, hits = 0.0, 1, []
    for phrase, weight, power in MACRO_PHRASES:
        if phrase in text:
            raw += weight * (1.5 if phrase in title.lower() else 1.0)
            strength = max(strength, power)
            hits.append(phrase)
            text = text.replace(phrase, " ")  # don't double count its words
    pos = len(_POS_RE.findall(text))
    neg = len(_NEG_RE.findall(text))
    raw += 0.6 * (pos - neg)

    full = f"{title}. {summary}"
    tickers = [t for t, rx in _TICKER_RES.items() if rx.search(full)]
    sectors = {s for s, rx in _SECTOR_RES.items() if rx.search(full)}
    sectors |= {STOCKS[t][1] for t in tickers}

    tilts = {}
    low = full.lower()
    for phrases, tilt in SECTOR_TILTS:
        if any(p in low for p in phrases):
            for sec, v in tilt.items():
                tilts[sec] = tilts.get(sec, 0) + v
                sectors.add(sec)

    if tilts and not hits:  # e.g. "oil prices rise": a sector story
        raw += 1.5 * sum(tilts.values()) / len(tilts)
    sentiment = math.tanh(raw / 3)

    if tickers:
        scope = "Stock specific"
    elif hits and strength >= 2:
        scope = "Whole market"
    elif sectors:
        scope = "Sector"
    elif re.search(r"\b(psx|kse|bourse|stocks?|shares|index)\b", low):
        scope = "Whole market"
        strength = max(strength, 2)
    else:
        scope = "Indirect"

    # Rough size of the move people usually see after news like this.
    base = {1: 0.6, 2: 1.4, 3: 2.8}[strength]
    if scope == "Indirect":
        base *= 0.4
    mag = base * (0.4 + abs(sentiment))
    if abs(sentiment) < 0.15:
        direction, lo, hi = "Neutral", 0.0, round(mag * 0.4, 1)
    else:
        direction = "Positive" if sentiment > 0 else "Negative"
        lo, hi = round(mag * 0.5, 1), round(mag * 1.2, 1)

    sector_view = {}
    for sec in sectors:
        v = sentiment + tilts.get(sec, 0)
        sector_view[sec] = "▲" if v > 0.15 else "▼" if v < -0.15 else "▬"

    level = "High" if strength == 3 and abs(sentiment) > 0.4 else "Medium" if strength >= 2 or abs(sentiment) > 0.5 else "Low"
    return {
        "sentiment": round(sentiment, 2),
        "direction": direction,
        "impact_low": lo,
        "impact_high": hi,
        "importance": level,
        "scope": scope,
        "tickers": tickers,
        "sectors": sector_view,
        "drivers": hits,
    }


def _sample_news():
    now = datetime.now(timezone.utc)
    samples = [
        ("SBP cuts policy rate by 100bps, signals further easing as inflation eases", "State Bank"),
        ("KSE-100 hits record high as foreign buying continues", "Sample"),
        ("OGDC announces new gas discovery in Sindh", "Sample"),
        ("Cement despatches rise 12pc year-on-year in November", "Sample"),
        ("Circular debt in power sector climbs again, IPPs face payment delays", "Sample"),
        ("IMF approves next tranche after staff-level agreement", "Sample"),
        ("Systems Limited profit jumps 30pc on strong IT exports", "Sample"),
        ("Political uncertainty weighs on bourse; index sheds 900 points", "Sample"),
        ("Fauji Fertilizer announces Rs 10 dividend per share", "Sample"),
        ("Rupee depreciates against dollar in interbank market", "Sample"),
    ]
    return [{"title": t, "link": "", "summary": "", "source": f"{s} (demo)",
             "published": now - timedelta(hours=3 * i)} for i, (t, s) in enumerate(samples)]


def get_news(demo=False, days=7):
    """Return (list of scored stories, is_live)."""
    key = ("news", demo)
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < NEWS_CACHE_SECONDS:
        return hit[1]

    items = []
    if not demo:
        with ThreadPoolExecutor(max_workers=6) as pool:
            for batch in pool.map(lambda f: _fetch_feed(*f), NEWS_FEEDS):
                items.extend(batch)
    live = bool(items)
    if not live:
        items = _sample_news()

    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    seen, stories = set(), []
    for it in items:
        if it["published"] and it["published"] < cutoff:
            continue
        key_title = re.sub(r"[^a-z0-9]", "", it["title"].lower())[:70]
        if key_title in seen:
            continue
        if live and not _RELEVANT_RE.search(f"{it['title']} {it['summary']}"):
            continue
        seen.add(key_title)
        it.update(analyse_text(it["title"], it["summary"]))
        stories.append(it)

    oldest = datetime(1970, 1, 1, tzinfo=timezone.utc)
    stories.sort(key=lambda s: s["published"] or oldest, reverse=True)
    result = (stories[:80], live)
    if live:
        _cache[key] = (time.time(), result)
    return result


def stock_mood(stories, symbol, days=5):
    """Average news sentiment for a stock (direct mentions count double vs. sector news)."""
    sector = STOCKS.get(symbol, (None, None))[1]
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    total, weight, count = 0.0, 0.0, 0
    for s in stories:
        if s["published"] and s["published"] < cutoff:
            continue
        if symbol in s["tickers"]:
            w = 2.0
        elif sector and sector in s["sectors"]:
            w = 1.0
        elif s["scope"] == "Whole market":
            w = 0.5
        else:
            continue
        v = s["sentiment"]
        arrow = s["sectors"].get(sector)
        if arrow == "▲":
            v = max(v, 0.3)
        elif arrow == "▼":
            v = min(v, -0.3)
        total += w * v
        weight += w
        count += 1
    return (total / weight if weight else 0.0), count
