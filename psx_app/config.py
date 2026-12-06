"""Settings for PSX Pulse: watchlist, sectors, news sources and scoring words."""

# Stocks shown by default. You can change the watchlist from inside the app too.
DEFAULT_WATCHLIST = [
    "OGDC", "PPL", "MARI", "POL", "PSO", "HUBC",
    "LUCK", "DGKC", "MLCF", "FCCL",
    "ENGRO", "FFC", "EFERT",
    "HBL", "MCB", "UBL", "MEBL", "BAHL", "NBP",
    "SYS", "TRG",
]

INDEX_SYMBOL = "KSE100"

# Ticker -> (company name keywords, sector)
STOCKS = {
    "OGDC": (["ogdc", "oil and gas development", "ogdcl"], "Oil & Gas E&P"),
    "PPL": (["pakistan petroleum", "ppl"], "Oil & Gas E&P"),
    "MARI": (["mari petroleum", "mari energies", "mari"], "Oil & Gas E&P"),
    "POL": (["pakistan oilfields", "pol"], "Oil & Gas E&P"),
    "PSO": (["pakistan state oil", "pso"], "Oil Marketing"),
    "ATRL": (["attock refinery", "atrl"], "Refinery"),
    "NRL": (["national refinery", "nrl"], "Refinery"),
    "HUBC": (["hub power", "hubco", "hubc"], "Power"),
    "KEL": (["k-electric", "kel"], "Power"),
    "LUCK": (["lucky cement", "luck"], "Cement"),
    "DGKC": (["dg khan cement", "d.g. khan", "dgkc"], "Cement"),
    "MLCF": (["maple leaf", "mlcf"], "Cement"),
    "FCCL": (["fauji cement", "fccl"], "Cement"),
    "ENGRO": (["engro corp", "engro holdings", "engro"], "Fertilizer"),
    "FFC": (["fauji fertilizer", "ffc"], "Fertilizer"),
    "EFERT": (["engro fertilizer", "efert"], "Fertilizer"),
    "HBL": (["habib bank", "hbl"], "Banks"),
    "MCB": (["mcb bank", "mcb"], "Banks"),
    "UBL": (["united bank", "ubl"], "Banks"),
    "MEBL": (["meezan bank", "meezan", "mebl"], "Banks"),
    "BAHL": (["bank al habib", "bahl"], "Banks"),
    "NBP": (["national bank of pakistan", "nbp"], "Banks"),
    "BAFL": (["bank alfalah", "bafl"], "Banks"),
    "SYS": (["systems limited", "systems ltd", "sys"], "Technology"),
    "TRG": (["trg pakistan", "trg"], "Technology"),
    "SNGP": (["sui northern", "sngp", "sngpl"], "Gas Utilities"),
    "SSGC": (["sui southern", "ssgc"], "Gas Utilities"),
    "SEARL": (["searle", "searl"], "Pharma"),
    "MTL": (["millat tractors", "mtl"], "Autos"),
    "INDU": (["indus motor", "toyota", "indu"], "Autos"),
}

# Sector -> words in a headline that point to that sector
SECTOR_KEYWORDS = {
    "Oil & Gas E&P": ["oil", "gas discovery", "exploration", "crude", "brent", "e&p", "well", "hydrocarbon"],
    "Oil Marketing": ["petrol", "petroleum prices", "fuel", "omc", "diesel", "hsd", "motor spirit"],
    "Refinery": ["refinery", "refining"],
    "Power": ["power", "electricity", "ipp", "tariff", "circular debt", "nepra", "load shedding"],
    "Cement": ["cement", "construction", "housing", "despatches", "dispatches", "infrastructure", "psdp"],
    "Fertilizer": ["fertilizer", "fertiliser", "urea", "dap", "agri", "kissan", "crop"],
    "Banks": ["bank", "banking", "policy rate", "interest rate", "sbp", "monetary policy", "deposit", "advances", "kibor"],
    "Technology": ["it exports", "tech", "software", "it sector", "digital", "it companies"],
    "Gas Utilities": ["gas utility", "sui", "lng", "gas price", "ogra"],
    "Pharma": ["pharma", "drug prices", "medicine", "drap"],
    "Autos": ["car", "auto", "vehicle", "tractor", "motor"],
}

# Phrases that usually move the whole market. Weight: + is good for stocks, - is bad.
# "strength" is how big the effect usually is (1 = small, 3 = large).
MACRO_PHRASES = [
    # (phrase, weight, strength)
    ("rate cut", 2.5, 3), ("cuts policy rate", 2.5, 3), ("cuts interest rate", 2.5, 3),
    ("slashes", 1.5, 2), ("eases monetary", 2.0, 3),
    ("rate hike", -2.5, 3), ("raises policy rate", -2.5, 3), ("hikes interest", -2.5, 3),
    ("imf approves", 2.5, 3), ("imf approval", 2.0, 3), ("imf tranche", 1.5, 3), ("staff-level agreement", 2.0, 3),
    ("imf deal", 1.5, 3), ("bailout", 1.0, 2), ("imf talks stall", -2.0, 3), ("imf delay", -1.5, 2),
    ("rating upgrade", 2.0, 3), ("upgrades pakistan", 2.0, 3), ("downgrade", -2.0, 3),
    ("default", -2.5, 3), ("sovereign", 0.0, 2),
    ("reserves rise", 1.5, 2), ("reserves increase", 1.5, 2), ("reserves fall", -1.5, 2), ("reserves decline", -1.5, 2),
    ("inflation eases", 1.5, 2), ("inflation slows", 1.5, 2), ("inflation falls", 1.5, 2), ("cpi eases", 1.5, 2),
    ("inflation rises", -1.5, 2), ("inflation jumps", -1.5, 2), ("inflation surges", -2.0, 2),
    ("current account surplus", 1.5, 2), ("current account deficit widens", -1.5, 2),
    ("remittances rise", 1.0, 2), ("record remittances", 1.5, 2), ("remittances fall", -1.0, 2),
    ("rupee gains", 1.0, 2), ("rupee appreciates", 1.0, 2), ("rupee falls", -1.0, 2), ("rupee depreciates", -1.0, 2),
    ("political uncertainty", -2.0, 3), ("political unrest", -2.0, 3), ("protest", -1.0, 2), ("martial law", -3.0, 3),
    ("terror", -1.5, 2), ("attack", -1.0, 2), ("border tension", -2.0, 3), ("ceasefire", 1.5, 2),
    ("budget", 0.0, 2), ("tax on", -0.8, 2), ("new taxes", -1.2, 2), ("capital gains tax", -1.5, 3), ("tax relief", 1.2, 2),
    ("privatisation", 1.0, 2), ("privatization", 1.0, 2),
    ("foreign investment", 1.0, 2), ("foreign selling", -1.5, 2), ("foreign buying", 1.5, 2),
    ("circular debt", -0.8, 2), ("gas price hike", -0.5, 1),
    ("record high", 1.0, 2), ("all-time high", 1.0, 2), ("crosses", 0.8, 1),
    ("profit-taking", -1.0, 1), ("profit taking", -1.0, 1),
    ("payout", 1.0, 1), ("dividend", 1.0, 1), ("bonus shares", 1.0, 1),
    ("profit rises", 1.5, 2), ("profit jumps", 1.8, 2), ("profit surges", 1.8, 2), ("earnings rise", 1.5, 2),
    ("profit falls", -1.5, 2), ("profit drops", -1.5, 2), ("posts loss", -1.8, 2), ("net loss", -1.5, 2),
    ("oil discovery", 1.5, 2), ("gas discovery", 1.5, 2), ("new discovery", 1.5, 2),
]

POSITIVE_WORDS = [
    "surge", "surges", "gain", "gains", "rally", "rallies", "jump", "jumps", "rise", "rises", "soar", "soars",
    "record", "boost", "boosts", "approve", "approves", "approved", "upgrade", "profit", "growth", "bullish",
    "recovery", "recovers", "rebound", "rebounds", "inflow", "inflows", "positive", "optimism", "strong",
    "climbs", "advances", "higher", "green", "expansion", "agreement", "relief", "improves", "improved",
]
NEGATIVE_WORDS = [
    "fall", "falls", "drop", "drops", "plunge", "plunges", "slump", "slumps", "decline", "declines", "loss",
    "losses", "crash", "crashes", "bearish", "deficit", "outflow", "outflows", "uncertainty", "sell-off",
    "selloff", "slides", "slips", "lower", "red", "tumbles", "sheds", "negative", "pressure", "crisis",
    "concern", "concerns", "fears", "weak", "shortfall", "halt", "suspend", "suspended",
]

# Free RSS feeds. Any that fail are skipped.
NEWS_FEEDS = [
    ("Business Recorder", "https://www.brecorder.com/feeds/markets"),
    ("Business Recorder", "https://www.brecorder.com/feeds/business-finance"),
    ("Dawn", "https://www.dawn.com/feeds/business"),
    ("Express Tribune", "https://tribune.com.pk/feed/business"),
    ("Google News", "https://news.google.com/rss/search?q=%22Pakistan+Stock+Exchange%22+OR+PSX+OR+KSE-100&hl=en-PK&gl=PK&ceid=PK:en"),
    ("Google News", "https://news.google.com/rss/search?q=SBP+policy+rate+OR+IMF+Pakistan+economy&hl=en-PK&gl=PK&ceid=PK:en"),
]

# Only keep headlines that mention at least one of these (keeps the feed on topic).
RELEVANCE_WORDS = [
    "psx", "kse", "stock", "shares", "bourse", "equit", "index", "market", "investor",
    "sbp", "imf", "policy rate", "interest rate", "inflation", "rupee", "reserves", "remittance",
    "budget", "tax", "dividend", "profit", "earnings", "economy", "economic", "exports", "imports",
    "current account", "oil", "gas", "cement", "fertili", "bank", "power", "ipp", "circular debt",
] + [w for kws, _ in STOCKS.values() for w in kws if len(w) > 4]

PRICE_CACHE_SECONDS = 600      # refresh prices at most every 10 minutes
NEWS_CACHE_SECONDS = 600       # refresh news at most every 10 minutes
AUTO_REFRESH_MINUTES = 10      # the page re-checks in the background this often
