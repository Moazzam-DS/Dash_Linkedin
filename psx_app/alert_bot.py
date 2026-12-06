"""PSX Pulse Telegram alert bot.

Runs every few minutes on GitHub Actions (or any computer) and sends Telegram messages for:
  * high-impact Pakistan market news (with the impact forecast)
  * new BUY calls, when a stock enters its buying range
  * SELL calls, when a stock looks overstretched, or hits its target or stop-loss
  * a short summary before the market opens and after it closes

It also answers simple commands sent to the bot in Telegram:
  /list  /add OGDC  /remove OGDC  /status  /help

Settings come from environment variables:
  TELEGRAM_TOKEN    the token @BotFather gave you            (required)
  TELEGRAM_CHAT_ID  your chat id (run with --mode chatid to find it)

Usage:  python alert_bot.py --mode check|test|chatid
"""

import argparse
import hashlib
import html
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import data  # noqa: E402
import news as newsmod  # noqa: E402
import signals as sig  # noqa: E402
from config import DEFAULT_WATCHLIST, INDEX_SYMBOL, STOCKS  # noqa: E402

PKT = timezone(timedelta(hours=5))
STATE_FILE = os.environ.get("PSX_STATE_FILE", os.path.join(HERE, ".state", "alert_state.json"))
TOKEN = os.environ.get("TELEGRAM_TOKEN", "").strip()
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
NEWS_MAX_AGE_HOURS = 6
MAX_NEWS_PER_RUN = 5


# ------------------------------------------------------------------ telegram
def tg(method, **params):
    if not TOKEN:
        raise SystemExit("TELEGRAM_TOKEN is not set. Add it as a repository secret.")
    r = requests.post(f"https://api.telegram.org/bot{TOKEN}/{method}", json=params, timeout=20)
    body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if not body.get("ok"):
        print(f"Telegram {method} failed: {r.status_code} {body.get('description', r.text[:200])}")
    return body


def send(text, chat_id=None):
    tg("sendMessage", chat_id=chat_id or CHAT_ID, text=text[:4000], parse_mode="HTML",
       disable_web_page_preview=True)
    time.sleep(0.4)  # stay well inside Telegram's rate limits


def esc(s):
    return html.escape(str(s), quote=False)


# ------------------------------------------------------------------ state
def load_state():
    try:
        with open(STATE_FILE) as f:
            st = json.load(f)
    except Exception:
        st = {}
    st.setdefault("sent", {})          # alert key -> unix time sent
    st.setdefault("signals", {})       # symbol -> last signal label
    st.setdefault("positions", {})     # symbol -> {entry, target, stop, date} after a BUY call
    st.setdefault("summary", {})       # "open"/"close" -> date sent
    st.setdefault("watchlist", list(DEFAULT_WATCHLIST))
    st.setdefault("update_offset", 0)
    return st


def save_state(st):
    cutoff = time.time() - 14 * 86400
    st["sent"] = {k: v for k, v in st["sent"].items() if v > cutoff}
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    with open(STATE_FILE, "w") as f:
        json.dump(st, f, indent=1)


def once(st, key):
    """True the first time a key is seen; remembers it."""
    if key in st["sent"]:
        return False
    st["sent"][key] = time.time()
    return True


# ------------------------------------------------------------------ market data (live only)
def market_open(now):
    """PSX regular session, approx. Mon–Thu 09:30–15:30, Fri 09:15–16:30 (with a prayer break)."""
    if now.weekday() >= 5:
        return False
    t = now.hour * 60 + now.minute
    if now.weekday() == 4:
        return 9 * 60 + 15 <= t <= 16 * 60 + 35
    return 9 * 60 + 25 <= t <= 15 * 60 + 35


def live_prices(symbols):
    """Fetch real prices only. Never uses demo data. Returns ({sym: df}, [failed])."""
    out, failed = {}, []
    for s in symbols:
        try:
            out[s] = data._fetch_live(s)
        except Exception as e:
            failed.append(s)
            print(f"price fetch failed for {s}: {e}")
    return out, failed


def live_news():
    stories, live = newsmod.get_news(demo=False)
    return (stories if live else []), live


def analyse_all(prices, stories):
    res = {}
    for s, df in prices.items():
        if s == INDEX_SYMBOL:
            continue
        mood, n = newsmod.stock_mood(stories, s)
        try:
            res[s] = sig.analyse(s, df, mood, n)
        except Exception as e:
            print(f"analysis failed for {s}: {e}")
    return res


# ------------------------------------------------------------------ message builders
def news_msg(s):
    d = s["direction"]
    icon = {"Positive": "🟢▲", "Negative": "🔴▼"}.get(d, "⚪")
    if d == "Neutral":
        move = "Little price impact expected"
    else:
        sign = "+" if d == "Positive" else "−"
        move = f"Expected move: {sign}{s['impact_low']}% to {sign}{s['impact_high']}%"
    who = ", ".join(s["tickers"]) if s["tickers"] else s["scope"]
    secs = "  ".join(f"{esc(k)} {v}" for k, v in s["sectors"].items())
    lines = [
        f"📰 <b>{esc(s['importance'].upper())} IMPACT NEWS</b> {icon}",
        f"<b>{esc(s['title'])}</b>",
        f"{icon} {d} · {move}",
        f"Affects: {esc(who)}",
    ]
    if secs:
        lines.append(f"Sectors: {secs}")
    src = esc(s["source"])
    lines.append(f'<a href="{esc(s["link"])}">{src}</a>' if s["link"] else src)
    return "\n".join(lines)


def buy_msg(r):
    return "\n".join([
        f"🟢 <b>{r['signal']}: {r['symbol']}</b> @ Rs {r['price']:,.2f}",
        f"{esc(STOCKS.get(r['symbol'], ('', 'Other'))[1])} · RSI {r['rsi']:.0f} · day {r['change_pct']:+.2f}%",
        f"🎯 Target Rs {r['target']:,.2f} ({r['upside_pct']:+.1f}%)",
        f"🛑 Stop-loss Rs {r['stop']:,.2f}",
        "Why: " + "; ".join(esc(x) for x in r["reasons"][:4]),
    ])


def sell_msg(r, why=None):
    head = why or f"{r['signal']}: {r['symbol']}"
    return "\n".join([
        f"🔻 <b>{esc(head)}</b> @ Rs {r['price']:,.2f}",
        f"RSI {r['rsi']:.0f} · day {r['change_pct']:+.2f}%",
        "Why: " + "; ".join(esc(x) for x in r["reasons"][:4]),
        "Consider selling or booking some profit.",
    ])


def summary_msg(kind, results, index_df, stories):
    title = "🌅 <b>Pre-market brief</b>" if kind == "open" else "🌇 <b>Market close summary</b>"
    lines = [title]
    if index_df is not None and len(index_df) > 1:
        c, p = index_df["close"].iloc[-1], index_df["close"].iloc[-2]
        lines.append(f"KSE-100: {c:,.0f} ({(c / p - 1) * 100:+.2f}%)")
    buys = [r for r in sorted(results.values(), key=lambda r: -r["score"]) if "BUY" in r["signal"]][:5]
    sells = [r for r in sorted(results.values(), key=lambda r: r["score"]) if "SELL" in r["signal"]][:5]
    lines.append("\n🟢 <b>Buying range:</b> " + (", ".join(f"{r['symbol']} ({r['price']:,.1f})" for r in buys) or "none"))
    lines.append("🔻 <b>Consider selling:</b> " + (", ".join(f"{r['symbol']} ({r['price']:,.1f})" for r in sells) or "none"))
    movers = sorted(results.values(), key=lambda r: -abs(r["change_pct"]))[:3]
    if kind == "close" and movers:
        lines.append("📊 Big movers: " + ", ".join(f"{r['symbol']} {r['change_pct']:+.1f}%" for r in movers))
    top = [s for s in stories if s["importance"] in ("High", "Medium")][:3]
    if top:
        lines.append("\n📰 <b>Key news:</b>")
        for s in top:
            arrow = {"Positive": "▲", "Negative": "▼"}.get(s["direction"], "▬")
            lines.append(f"{arrow} {esc(s['title'])}")
    lines.append("\n<i>Automatic signals, not financial advice.</i>")
    return "\n".join(lines)


# ------------------------------------------------------------------ commands from Telegram
HELP = ("🤖 <b>PSX Pulse bot</b>\n"
        "/list – show your watchlist\n"
        "/add OGDC LUCK – add stocks\n"
        "/remove OGDC – remove a stock\n"
        "/reset – go back to the default watchlist\n"
        "/status – current buy/sell view of your watchlist\n"
        "Replies can take a few minutes: the bot checks messages each time it runs.")


def handle_commands(st, results_fn):
    upd = tg("getUpdates", offset=st["update_offset"], timeout=0, allowed_updates=["message"])
    for u in upd.get("result", []):
        st["update_offset"] = u["update_id"] + 1
        msg = u.get("message") or {}
        if str(msg.get("chat", {}).get("id")) != CHAT_ID:
            continue  # ignore anyone else who finds the bot
        text = (msg.get("text") or "").strip()
        if not text.startswith("/"):
            continue
        cmd, *args = text.split()
        cmd = cmd.split("@")[0].lower()
        syms = [a.upper().strip(",") for a in args if a.strip(",").isalnum()]
        wl = st["watchlist"]
        if cmd in ("/start", "/help"):
            send(HELP)
        elif cmd == "/list":
            send("👀 Watchlist (" + str(len(wl)) + "): " + ", ".join(wl))
        elif cmd == "/add" and syms:
            st["watchlist"] = list(dict.fromkeys(wl + syms))
            send("✅ Added " + ", ".join(syms) + ". Now watching " + str(len(st["watchlist"])) + " stocks.")
        elif cmd == "/remove" and syms:
            st["watchlist"] = [s for s in wl if s not in syms]
            send("🗑 Removed " + ", ".join(syms) + ".")
        elif cmd == "/reset":
            st["watchlist"] = list(DEFAULT_WATCHLIST)
            send("↩️ Watchlist reset to the default " + str(len(DEFAULT_WATCHLIST)) + " stocks.")
        elif cmd == "/status":
            results = results_fn()
            if not results:
                send("⚠️ Couldn't load live prices right now. Try again later.")
                continue
            rows = sorted(results.values(), key=lambda r: -r["score"])
            send("📋 <b>Watchlist view</b>\n" + "\n".join(
                f"{'🟢' if 'BUY' in r['signal'] else '🔻' if 'SELL' in r['signal'] else '⚪'} "
                f"{r['symbol']} Rs {r['price']:,.2f} ({r['change_pct']:+.1f}%) – {r['signal']}" for r in rows))
        else:
            send(HELP)


# ------------------------------------------------------------------ main jobs
def run_check(st, now):
    first_run = not st["sent"] and not st["signals"]
    stories, news_live = live_news()

    # 1) News alerts
    cutoff = now - timedelta(hours=NEWS_MAX_AGE_HOURS)
    wl = set(st["watchlist"])
    sent_news = 0
    for s in stories:
        when = s["published"]
        if when and when < cutoff:
            continue
        important = s["importance"] == "High" or (s["importance"] == "Medium" and wl & set(s["tickers"]))
        if not important:
            continue
        key = "news|" + hashlib.md5(s["title"].lower().encode()).hexdigest()[:16]
        if once(st, key) and not first_run and sent_news < MAX_NEWS_PER_RUN:
            send(news_msg(s))
            sent_news += 1

    # 2) Price signals – only while the market is open (plus summary times)
    today = now.strftime("%Y-%m-%d")
    t = now.hour * 60 + now.minute
    weekday = now.weekday() < 5
    want_open = weekday and 8 * 60 + 45 <= t < 9 * 60 + 30 and st["summary"].get("open") != today
    close_at = 16 * 60 + 40 if now.weekday() == 4 else 15 * 60 + 40
    want_close = weekday and close_at <= t < close_at + 90 and st["summary"].get("close") != today
    if not (market_open(now) or want_open or want_close or first_run):
        print("Market closed – news checked only.")
        return

    prices, failed = live_prices([INDEX_SYMBOL] + st["watchlist"])
    results = analyse_all(prices, stories)
    if not results:
        print("No live prices – skipping signals.")
        return

    if market_open(now):
        for s, r in results.items():
            prev = st["signals"].get(s, "HOLD")
            cur = r["signal"]
            pos = st["positions"].get(s)
            # Target / stop-loss on an earlier buy call
            if pos:
                if r["price"] >= pos["target"] and once(st, f"tgt|{s}|{pos['date']}"):
                    send(sell_msg(r, f"🎯 Target reached: {s} (bought ~Rs {pos['entry']:,.2f})"))
                    st["positions"].pop(s, None)
                elif r["price"] <= pos["stop"] and once(st, f"stop|{s}|{pos['date']}"):
                    send(sell_msg(r, f"🛑 Stop-loss hit: {s} (bought ~Rs {pos['entry']:,.2f})"))
                    st["positions"].pop(s, None)
            # New buy / sell calls (only when the view changes, max once a day each)
            if "BUY" in cur and "BUY" not in prev and not first_run:
                if once(st, f"buy|{s}|{today}"):
                    send(buy_msg(r))
                    st["positions"][s] = {"entry": r["price"], "target": r["target"],
                                          "stop": r["stop"], "date": today}
            elif "SELL" in cur and "SELL" not in prev and not first_run:
                if once(st, f"sell|{s}|{today}"):
                    send(sell_msg(r))
            st["signals"][s] = cur

    if first_run:
        for s, r in results.items():
            st["signals"][s] = r["signal"]

    if want_open or want_close:
        kind = "open" if want_open else "close"
        send(summary_msg(kind, results, prices.get(INDEX_SYMBOL), stories))
        st["summary"][kind] = today

    if failed:
        print("Prices unavailable for:", ", ".join(failed))


def run_test(st):
    stories, news_live = live_news()
    prices, failed = live_prices([INDEX_SYMBOL] + st["watchlist"])
    results = analyse_all(prices, stories)
    ok = len(prices)
    total = len(st["watchlist"]) + 1
    lines = ["✅ <b>PSX Pulse bot is connected!</b>",
             f"Prices loaded: {ok}/{total}" + (" ✅" if ok == total else " ⚠️"),
             f"News feeds: {'working ✅ (' + str(len(stories)) + ' stories)' if news_live else 'unreachable ⚠️'}"]
    if failed:
        lines.append("Missing: " + ", ".join(failed[:15]))
    if results:
        buys = [r["symbol"] for r in sorted(results.values(), key=lambda r: -r["score"]) if "BUY" in r["signal"]]
        sells = [r["symbol"] for r in results.values() if "SELL" in r["signal"]]
        lines.append(f"In buying range now: {', '.join(buys) or 'none'}")
        lines.append(f"Consider selling now: {', '.join(sells) or 'none'}")
    lines.append("\nSend /help to see commands.")
    send("\n".join(lines))


def run_chatid():
    upd = tg("getUpdates", timeout=0)
    chats = {}
    for u in upd.get("result", []):
        c = (u.get("message") or {}).get("chat") or {}
        if c.get("id"):
            chats[c["id"]] = c.get("first_name") or c.get("title") or ""
    if not chats:
        print("No messages found. Open your bot in Telegram, send it 'hi', then run this again.")
        return
    for cid, name in chats.items():
        print(f"Chat ID for {name}: {cid}")
        send(f"👋 Hi {esc(name)}! Your chat ID is:\n<code>{cid}</code>\n\n"
             "Add it as the TELEGRAM_CHAT_ID secret in GitHub, then run the bot in test mode.", chat_id=cid)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["check", "test", "chatid"], default="check")
    mode = ap.parse_args().mode
    if mode == "chatid":
        return run_chatid()
    if not CHAT_ID:
        raise SystemExit("TELEGRAM_CHAT_ID is not set. Run the workflow in 'chatid' mode first.")

    st = load_state()
    now = datetime.now(PKT)
    try:
        cache = {}

        def status_results():
            if "r" not in cache:
                stories, _ = live_news()
                prices, _ = live_prices(st["watchlist"])
                cache["r"] = analyse_all(prices, stories)
            return cache["r"]

        handle_commands(st, status_results)
        if mode == "test":
            run_test(st)
        else:
            run_check(st, now)
    finally:
        save_state(st)


if __name__ == "__main__":
    main()
