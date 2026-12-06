"""PSX Pulse: Pakistan Stock Exchange news, buy/sell signals and alerts.

Run:  python app.py   then open http://127.0.0.1:8050
"""

import os
from datetime import datetime, timezone

import dash
from dash import Dash, html, dcc, Input, Output, State, ctx, clientside_callback
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from config import DEFAULT_WATCHLIST, INDEX_SYMBOL, STOCKS, AUTO_REFRESH_MINUTES
import data
import news as newsmod
import signals as sig

app = Dash(
    __name__, title="PSX Pulse", suppress_callback_exceptions=True,
    meta_tags=[
        {"name": "viewport", "content": "width=device-width, initial-scale=1, viewport-fit=cover"},
        {"name": "theme-color", "content": "#0b1220"},
        # Lets iPhone run it full-screen from the Home Screen, like a normal app.
        {"name": "apple-mobile-web-app-capable", "content": "yes"},
        {"name": "mobile-web-app-capable", "content": "yes"},
        {"name": "apple-mobile-web-app-title", "content": "PSX Pulse"},
        {"name": "apple-mobile-web-app-status-bar-style", "content": "black-translucent"},
    ],
)
app.index_string = app.index_string.replace(
    "{%favicon%}",
    '<link rel="manifest" href="/manifest.webmanifest">'
    '<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">'
    '<link rel="icon" type="image/png" href="/assets/icon-192.png">',
)
server = app.server  # for gunicorn

HERE = os.path.dirname(os.path.abspath(__file__))


@server.route("/manifest.webmanifest")
def manifest():
    from flask import send_from_directory
    return send_from_directory(os.path.join(HERE, "pwa"), "manifest.webmanifest",
                               mimetype="application/manifest+json")


@server.route("/sw.js")
def service_worker():
    # Served from the site root so it covers the whole app (needed for iPhone alerts).
    from flask import send_from_directory
    resp = send_from_directory(os.path.join(HERE, "pwa"), "sw.js", mimetype="application/javascript")
    resp.headers["Cache-Control"] = "no-cache"
    return resp

SIGNAL_CLASS = {"STRONG BUY": "sb", "BUY": "b", "HOLD": "h", "SELL": "s", "STRONG SELL": "ss"}


# ---------------------------------------------------------------- layout
app.layout = html.Div(className="page", children=[
    dcc.Store(id="watchlist", storage_type="local", data=DEFAULT_WATCHLIST),
    dcc.Store(id="notified", storage_type="local", data=[]),
    dcc.Store(id="snapshot"),
    dcc.Store(id="notify-dummy"),
    dcc.Interval(id="tick", interval=AUTO_REFRESH_MINUTES * 60 * 1000),

    html.Header(className="top", children=[
        html.Div([
            html.H1(["PSX ", html.Span("Pulse")]),
            html.P("Pakistan Stock Exchange news, buying chances and sell alerts", className="sub"),
        ]),
        html.Div(id="index-box", className="index-box"),
        html.Div(className="controls", children=[
            dcc.Checklist(id="demo", options=[{"label": " Demo data", "value": "demo"}], value=[],
                          className="demo-toggle"),
            html.Button("↻ Refresh", id="refresh", className="btn"),
            html.Button("🔔 Enable alerts", id="enable-notify", className="btn btn-accent"),
        ]),
    ]),
    html.Div(id="install-tip", className="install-tip"),
    html.Div(id="status", className="status"),
    html.Div(id="alerts", className="alerts"),

    dcc.Tabs(id="tabs", value="signals", className="tabs", mobile_breakpoint=0, children=[
        dcc.Tab(label="Buy & Sell Signals", value="signals", className="tab", selected_className="tab-on"),
        dcc.Tab(label="News & Impact Forecast", value="news", className="tab", selected_className="tab-on"),
        dcc.Tab(label="Stock Chart", value="chart", className="tab", selected_className="tab-on"),
    ]),
    dcc.Loading(html.Div(id="tab-body", className="tab-body"), type="dot", color="#22c55e"),

    html.Footer(
        "Signals and impact forecasts are automatic estimates from price patterns and headlines. "
        "They are not financial advice – always do your own research before trading.",
        className="foot"),
])


# ---------------------------------------------------------------- data refresh
@app.callback(
    Output("snapshot", "data"),
    Input("tick", "n_intervals"), Input("refresh", "n_clicks"),
    Input("watchlist", "data"), Input("demo", "value"),
)
def refresh(_n, _clicks, watchlist, demo_value):
    demo = "demo" in (demo_value or [])
    watchlist = watchlist or DEFAULT_WATCHLIST
    if ctx.triggered_id == "refresh":
        data._cache.clear()
        newsmod._cache.clear()

    stories, news_live = newsmod.get_news(demo=demo)
    prices, live_count = data.get_many([INDEX_SYMBOL] + list(watchlist), demo=demo)

    idx = prices.pop(INDEX_SYMBOL)
    index_info = {
        "value": float(idx["close"].iloc[-1]),
        "change": float(idx["close"].iloc[-1] - idx["close"].iloc[-2]),
        "change_pct": float((idx["close"].iloc[-1] / idx["close"].iloc[-2] - 1) * 100),
        "as_of": idx.index[-1].strftime("%d %b %Y"),
    }

    results = []
    for sym, df in prices.items():
        mood, count = newsmod.stock_mood(stories, sym)
        try:
            r = sig.analyse(sym, df, mood, count)
        except Exception:
            continue
        r["sector"] = STOCKS.get(sym, (None, "Other"))[1]
        results.append(r)
    results.sort(key=lambda r: r["score"], reverse=True)

    for s in stories:
        p = s["published"]
        s["published"] = p.isoformat() if p else None

    return {
        "signals": results,
        "news": stories,
        "index": index_info,
        "prices_live": live_count,
        "prices_total": len(watchlist) + 1,
        "news_live": news_live,
        "demo": demo,
        "updated": datetime.now().strftime("%d %b %Y, %I:%M %p"),
    }


@app.callback(Output("index-box", "children"), Output("status", "children"), Input("snapshot", "data"))
def header(snap):
    if not snap:
        return "", "Loading market data…"
    i = snap["index"]
    up = i["change"] >= 0
    box = [
        html.Div("KSE-100", className="lbl"),
        html.Div(f"{i['value']:,.0f}", className="val"),
        html.Div(f"{'▲' if up else '▼'} {abs(i['change']):,.0f} ({i['change_pct']:+.2f}%)",
                 className="up" if up else "down"),
    ]
    parts = [f"Updated {snap['updated']}"]
    warn = False
    if snap["demo"]:
        parts.append("DEMO MODE – prices and news are made up for testing")
        warn = True
    else:
        if snap["prices_live"] < snap["prices_total"]:
            missing = snap["prices_total"] - snap["prices_live"]
            parts.append(f"⚠ {missing} of {snap['prices_total']} price feeds unreachable – showing demo prices for those")
            warn = True
        else:
            parts.append("Live prices: PSX Data Portal")
        if snap["news_live"]:
            parts.append(f"{len(snap['news'])} live stories")
        else:
            parts.append("⚠ News feeds unreachable – showing sample headlines")
            warn = True
    return box, html.Span(" · ".join(parts), className="warn" if warn else "")


@app.callback(Output("alerts", "children"), Input("snapshot", "data"))
def alerts_bar(snap):
    if not snap:
        return ""
    buys = [r for r in snap["signals"] if "BUY" in r["signal"]][:6]
    sells = [r for r in sorted(snap["signals"], key=lambda r: r["score"]) if "SELL" in r["signal"]][:6]
    hot = [n for n in snap["news"] if n["importance"] == "High"][:1]

    def chip(r, kind):
        return html.Span([html.B(r["symbol"]), f" Rs {r['price']:,.2f} ",
                          html.Small(r["signal"])], className=f"chip {kind}", title="; ".join(r["reasons"]))

    rows = [
        html.Div([html.Span("Good time to buy", className="al-lbl buy")] +
                 ([chip(r, "buy") for r in buys] or [html.Span("No strong buy setups right now", className="muted")]),
                 className="al-row"),
        html.Div([html.Span("Consider selling", className="al-lbl sell")] +
                 ([chip(r, "sell") for r in sells] or [html.Span("Nothing looks overstretched", className="muted")]),
                 className="al-row"),
    ]
    if hot:
        n = hot[0]
        rows.append(html.Div([html.Span("Market-moving news", className="al-lbl news"),
                              html.A(n["title"], href=n["link"] or None, target="_blank", className="hot")],
                             className="al-row"))
    return rows


# ---------------------------------------------------------------- tabs
@app.callback(Output("tab-body", "children"), Input("tabs", "value"), Input("snapshot", "data"),
              State("watchlist", "data"))
def render_tab(tab, snap, watchlist):
    if not snap:
        return html.Div("Loading…", className="muted pad")
    if tab == "signals":
        return signals_view(snap, watchlist)
    if tab == "news":
        return news_view()
    return chart_view(watchlist, snap)


def range_bar(r):
    pct = max(0, min(100, r["pos52"] * 100))
    return html.Div([
        html.Div(className="rb-track", children=html.Div(className="rb-dot", style={"left": f"{pct}%"})),
        html.Div([html.Span(f"{r['low52']:,.0f}"), html.Span(f"{r['high52']:,.0f}")], className="rb-lbl"),
    ], className="rb", title=f"{pct:.0f}% of the way from the 52-week low to the 52-week high")


def signals_view(snap, watchlist):
    rows = []
    for r in snap["signals"]:
        cls = SIGNAL_CLASS[r["signal"]]
        rows.append(html.Tr(className=f"row-{cls}", children=[
            html.Td([html.B(r["symbol"]), html.Div(r["sector"], className="muted small")], className="c-stock"),
            html.Td(f"{r['price']:,.2f}", className="c-price", **{"data-label": "Price (Rs)"}),
            html.Td(f"{r['change_pct']:+.2f}%", className="c-day " + ("up" if r["change_pct"] >= 0 else "down"),
                    **{"data-label": "Day"}),
            html.Td(f"{r['rsi']:.0f}", className="c-rsi", **{"data-label": "RSI"}),
            html.Td(range_bar(r), className="c-range", **{"data-label": "52-week"}),
            html.Td(html.Span(r["signal"], className=f"badge {cls}"), className="c-signal"),
            html.Td([html.Div(f"Target {r['target']:,.2f} ({r['upside_pct']:+.1f}%)"),
                     html.Div(f"Stop {r['stop']:,.2f}", className="muted small")] if "BUY" in r["signal"]
                    else html.Span("—", className="muted"), className="c-plan", **{"data-label": "Plan"}),
            html.Td(className="c-why", children=html.Ul([html.Li(x) for x in r["reasons"]] or [html.Li("No strong pattern")],
                            className="reasons")),
        ]))
    return html.Div([
        html.Div(className="wl", children=[
            html.Label("Your watchlist (comma separated PSX symbols):"),
            dcc.Input(id="wl-input", value=", ".join(watchlist or DEFAULT_WATCHLIST), debounce=True,
                      className="wl-input"),
            html.Button("Save", id="wl-save", className="btn"),
            html.Button("Reset", id="wl-reset", className="btn ghost"),
        ]),
        html.Table(className="sig-table", children=[
            html.Thead(html.Tr([html.Th(h) for h in
                                ["Stock", "Price (Rs)", "Day", "RSI", "52-week range", "Signal",
                                 "Plan", "Why"]])),
            html.Tbody(rows),
        ]),
        html.Div(className="legend", children=[
            html.B("How to read this: "),
            "RSI under 30 = oversold (often bounces), over 70 = overbought (often pulls back). "
            "The 52-week bar shows where today's price sits between the year's low (left) and high (right). "
            "Signals add up these clues plus the last 5 days of news about the stock and its sector.",
        ]),
    ])


def news_view():
    return html.Div([
        html.Div(className="news-filters", children=[
            dcc.RadioItems(id="news-filter", value="all", inline=True, persistence=True, className="radio", options=[
                {"label": "All", "value": "all"},
                {"label": "High impact", "value": "high"},
                {"label": "Positive", "value": "pos"},
                {"label": "Negative", "value": "neg"},
                {"label": "My watchlist", "value": "mine"},
            ]),
        ]),
        html.Div(id="sector-outlook"),
        html.Div(id="news-list"),
    ])


@app.callback(Output("news-list", "children"), Output("sector-outlook", "children"),
              Input("news-filter", "value"), State("snapshot", "data"), State("watchlist", "data"))
def news_list(flt, snap, watchlist):
    stories = snap["news"] if snap else []

    # Sector outlook from the week's news
    totals = {}
    for s in stories:
        for sec, arrow in s["sectors"].items():
            totals[sec] = totals.get(sec, 0) + {"▲": 1, "▼": -1}.get(arrow, 0)
    outlook = html.Div(className="outlook", children=[html.Span("Sector mood this week:", className="al-lbl")] + [
        html.Span(f"{sec} {'▲' if v > 0 else '▼' if v < 0 else '▬'} {v:+d}",
                  className=f"chip {'buy' if v > 0 else 'sell' if v < 0 else ''}")
        for sec, v in sorted(totals.items(), key=lambda kv: -kv[1])
    ]) if totals else ""

    wl = set(watchlist or [])
    if flt == "high":
        stories = [s for s in stories if s["importance"] == "High"]
    elif flt == "pos":
        stories = [s for s in stories if s["direction"] == "Positive"]
    elif flt == "neg":
        stories = [s for s in stories if s["direction"] == "Negative"]
    elif flt == "mine":
        wl_sectors = {STOCKS[t][1] for t in wl if t in STOCKS}
        stories = [s for s in stories if wl & set(s["tickers"]) or wl_sectors & set(s["sectors"])]
    if not stories:
        return html.Div("No stories match this filter.", className="muted pad"), outlook
    return [news_card(s) for s in stories], outlook


def _ago(iso):
    if not iso:
        return ""
    mins = (datetime.now(timezone.utc) - datetime.fromisoformat(iso)).total_seconds() / 60
    if mins < 60:
        return f"{max(1, int(mins))} min ago"
    if mins < 1440:
        return f"{int(mins // 60)} h ago"
    return f"{int(mins // 1440)} d ago"


def news_card(s):
    d = s["direction"]
    cls = {"Positive": "pos", "Negative": "neg"}.get(d, "neu")
    if d == "Neutral":
        impact = "Little price impact expected"
    else:
        sign = "+" if d == "Positive" else "−"
        impact = f"Expected move: {sign}{s['impact_low']}% to {sign}{s['impact_high']}%"
    who = ", ".join(s["tickers"]) if s["tickers"] else s["scope"]
    return html.Div(className=f"card {cls}", children=[
        html.Div(className="card-top", children=[
            html.Span(f"{s['source']} · {_ago(s['published'])}", className="muted small"),
            html.Span(f"{s['importance']} impact", className=f"imp imp-{s['importance'].lower()}"),
        ]),
        html.A(s["title"], href=s["link"] or None, target="_blank", className="title"),
        html.P(s["summary"], className="summary") if s["summary"] else None,
        html.Div(className="forecast", children=[
            html.Span(f"{'▲' if d == 'Positive' else '▼' if d == 'Negative' else '▬'} {d}", className=f"dir {cls}"),
            html.Span(impact),
            html.Span(f"Affects: {who}", className="muted"),
        ]),
        html.Div([html.Span(f"{sec} {arrow}", className="tag") for sec, arrow in s["sectors"].items()],
                 className="tags") if s["sectors"] else None,
    ])


def chart_view(watchlist, snap):
    syms = [r["symbol"] for r in snap["signals"]] or (watchlist or DEFAULT_WATCHLIST)
    return html.Div([
        html.Div(className="chart-bar", children=[
            dcc.Dropdown(id="chart-sym", options=[{"label": s, "value": s} for s in [INDEX_SYMBOL] + syms],
                         value=syms[0], clearable=False, className="dd", persistence=True),
            dcc.RadioItems(id="chart-range", value=126, persistence=True, inline=True, className="radio", options=[
                {"label": "3M", "value": 63}, {"label": "6M", "value": 126},
                {"label": "1Y", "value": 250}, {"label": "All", "value": 10000}]),
        ]),
        dcc.Graph(id="chart", className="chart-graph",
                  config={"displaylogo": False, "responsive": True, "displayModeBar": False}),
        html.Div(id="chart-note", className="legend"),
    ])


@app.callback(Output("chart", "figure"), Output("chart-note", "children"),
              Input("chart-sym", "value"), Input("chart-range", "value"), State("demo", "value"))
def draw_chart(symbol, span, demo_value):
    df, live = data.get_history(symbol, demo="demo" in (demo_value or []))
    d = sig.add_indicators(df)
    d["score"] = sig.score_frame(d)
    d = d.iloc[-int(span):]

    # Mark the days a new strong signal appeared.
    buy_pts = d[(d["score"] >= 3) & (d["score"].shift(1) < 3)]
    sell_pts = d[(d["score"] <= -3) & (d["score"].shift(1) > -3)]

    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, row_heights=[0.62, 0.18, 0.2], vertical_spacing=0.03)
    fig.add_trace(go.Scatter(x=d.index, y=d["bb_upper"], line=dict(width=0), showlegend=False, hoverinfo="skip"), 1, 1)
    fig.add_trace(go.Scatter(x=d.index, y=d["bb_lower"], line=dict(width=0), fill="tonexty",
                             fillcolor="rgba(148,163,184,0.12)", name="Bollinger band", hoverinfo="skip"), 1, 1)
    fig.add_trace(go.Scatter(x=d.index, y=d["close"], name="Price", line=dict(color="#e2e8f0", width=2)), 1, 1)
    fig.add_trace(go.Scatter(x=d.index, y=d["sma50"], name="50-day avg", line=dict(color="#38bdf8", width=1.4)), 1, 1)
    fig.add_trace(go.Scatter(x=d.index, y=d["sma200"], name="200-day avg", line=dict(color="#f59e0b", width=1.4)), 1, 1)
    fig.add_trace(go.Scatter(x=buy_pts.index, y=buy_pts["close"] * 0.97, mode="markers", name="Buy signal",
                             marker=dict(symbol="triangle-up", size=13, color="#22c55e")), 1, 1)
    fig.add_trace(go.Scatter(x=sell_pts.index, y=sell_pts["close"] * 1.03, mode="markers", name="Sell signal",
                             marker=dict(symbol="triangle-down", size=13, color="#ef4444")), 1, 1)
    colors = ["#22c55e" if c >= 0 else "#ef4444" for c in d["chg1"].fillna(0)]
    fig.add_trace(go.Bar(x=d.index, y=d["volume"], marker_color=colors, name="Volume", showlegend=False), 2, 1)
    fig.add_trace(go.Scatter(x=d.index, y=d["rsi"], name="RSI", line=dict(color="#a78bfa", width=1.5),
                             showlegend=False), 3, 1)
    for lvl, col in ((70, "#ef4444"), (30, "#22c55e")):
        fig.add_hline(y=lvl, line=dict(color=col, dash="dot", width=1), row=3, col=1)

    fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      margin=dict(l=10, r=10, t=60, b=10), hovermode="x unified",
                      title=dict(text=symbol, x=0.01, y=0.985),
                      legend=dict(orientation="h", y=1.02, x=1, xanchor="right", yanchor="bottom", font=dict(size=11)))
    fig.update_yaxes(gridcolor="rgba(148,163,184,0.12)")
    fig.update_xaxes(gridcolor="rgba(148,163,184,0.08)")
    fig.update_yaxes(title_text="Rs", row=1, col=1)
    fig.update_yaxes(title_text="Vol", row=2, col=1)
    fig.update_yaxes(title_text="RSI", range=[0, 100], row=3, col=1)

    note = ("Green triangles = days the model flagged a strong buying chance; red = strong sell. "
            "Price inside the grey band is normal; touching the edges is unusual.")
    if not live:
        note = "⚠ Demo prices (live data unavailable). " + note
    return fig, note


# ---------------------------------------------------------------- watchlist
@app.callback(Output("watchlist", "data"), Input("wl-save", "n_clicks"), Input("wl-reset", "n_clicks"),
              State("wl-input", "value"), prevent_initial_call=True)
def save_watchlist(_s, _r, text):
    if ctx.triggered_id == "wl-reset":
        return DEFAULT_WATCHLIST
    syms = [s.strip().upper() for s in (text or "").replace(";", ",").replace(" ", ",").split(",")]
    syms = list(dict.fromkeys(s for s in syms if s.isalnum() and 1 < len(s) <= 10))
    return syms or dash.no_update


# ---------------------------------------------------------------- browser notifications
clientside_callback(
    """
    function(n) {
        if (!n) return window.dash_clientside.no_update;
        window.psxEnableAlerts();
        return "";
    }
    """,
    Output("notify-dummy", "data"), Input("enable-notify", "n_clicks"), prevent_initial_call=True,
)

clientside_callback(
    """
    function(snap, seen) {
        if (!snap) return window.dash_clientside.no_update;
        seen = seen || [];
        var fresh = [];
        snap.signals.forEach(function(r) {
            if (r.signal === "HOLD") return;
            var key = r.symbol + "|" + r.signal + "|" + r.as_of;
            if (seen.indexOf(key) === -1) fresh.push({key: key,
                title: (r.signal.indexOf("BUY") > -1 ? "Buy chance: " : "Sell alert: ") + r.symbol + " @ Rs " + r.price.toFixed(2),
                body: r.reasons.slice(0, 2).join("; ")});
        });
        snap.news.forEach(function(s) {
            if (s.importance !== "High") return;
            var key = "news|" + s.title;
            if (seen.indexOf(key) === -1) fresh.push({key: key, title: "Market-moving news (" + s.direction + ")",
                body: s.title});
        });
        var canShow = ("Notification" in window) && Notification.permission === "granted" && !snap.demo;
        if (canShow) fresh.slice(0, 5).forEach(function(f) { window.psxNotify(f.title, f.body); });
        if (!canShow) return seen;  // keep them pending until alerts are switched on
        var all = seen.concat(fresh.map(function(f) { return f.key; }));
        return all.slice(-500);
    }
    """,
    Output("notified", "data"), Input("snapshot", "data"), State("notified", "data"),
)


if __name__ == "__main__":
    # HOST=0.0.0.0 lets a phone on the same Wi-Fi open it at http://<this-computer's-IP>:8050
    app.run(debug=False, host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 8050)))
