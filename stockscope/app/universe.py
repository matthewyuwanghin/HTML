"""Default universe: 441 tickers (stocks, leveraged ETFs and one crypto pair)."""

DEFAULT_UNIVERSE: list[str] = [
    "HOOD",    "META",    "PLTR",    "TQQQ",    "SQQQ",    "MSFT",    "CSCO",    "RCL",
    "ANT",
    "ACWI",    "USO",    "CRWD",    "LULU",    "GBTC",    "CCL",    "RKLB",    "SOFI",
    "MSTR",    "UPST",    "AMZN",    "SNAP",    "ZM",    "DDOG",    "HD",    "NVDA",
    "TSLA",    "T",    "GRAB",    "RVLV",    "NET",    "SDOW",    "BTC-USD",    "BBAI",
    "KVYO",    "APPS",    "APP",    "RBRK",    "FTNT",    "PANW",    "ASAN",    "TEAM",
    "GTLB",    "HUBS",    "AI",    "SAP",    "PATH",    "IOT",    "ESTC",    "FRSH",
    "INTU",    "INOD",    "DOCS",    "TEM",    "LIF",    "PINS",    "SBUX",    "APLD",
    "NBIS",    "MRVL",    "AVGO",    "HPE",    "RL",    "DELL",    "NTAP",    "IBM",
    "PM",    "DLTR",    "NVTS",    "UBER",    "GLD",    "CRCL",    "GWRE",    "BA",
    "ADP",    "DJT",    "QUBT",    "ACGL",    "AXON",    "IBKR",    "CME",    "EQIX",
    "MARA",    "SOUN",    "ABNB",    "AMD",    "DEO",    "AFRM",    "ASML",    "NRIX",
    "MDB",    "WFC",    "LMT",    "NCLH",    "UL",    "ACN",    "RACE",    "SHOP",
    "OILU",    "AAPL",    "LVMUY",    "COKE",    "ARM",    "RTX",    "INDA",    "MBGAF",
    "AAL",    "GPRO",    "LLY",    "MRK",    "RDDT",    "SNOW",    "ORCL",    "DTEGF",
    "DB",    "DBJP",    "HEWJ",    "EMXC",    "ENPH",    "TTD",    "AMAT",    "MA",
    "ADDYY",    "MRNA",    "MANU",    "TSM",    "OTLY",    "WDAY",    "MATX",    "RIVN",
    "MU",    "FVRR",    "AMC",    "COIN",    "RBLX",    "YELP",    "DASH",    "BEKE",
    "Z",    "FUTU",    "BB",    "LOGI",    "DKNG",    "BIDU",    "AVAV",    "SPCE",
    "PACB",    "SE",    "QS",    "VIXY",    "DBX",    "U",    "ACB",    "ISRG",
    "CGC",    "TDOC",    "DOCU",    "UPWK",    "BILI",    "TWLO",    "FDX",    "NFLX",
    "MTCH",    "NOC",    "LOW",    "XPEV",    "LI",    "JPM",    "IQ",    "MTLS",
    "CRSP",    "ARKF",    "ARKG",    "ARKQ",    "KODK",    "INTC",    "TAL",    "VZ",
    "MCD",    "KO",    "PFE",    "ETSY",    "ARKK",    "XYZ",    "ILMN",    "GDDY",
    "QCOM",    "AXP",    "WMT",    "DIS",    "JNJ",    "PYPL",    "GD",    "MMM",
    "CRM",    "WAT",    "EL",    "GS",    "DIA",    "MCO",    "COST",    "ADBE",
    "BLK",    "MAR",    "BYND",    "NTES",    "UNH",    "GOOG",    "ABT",    "BKNG",
    "EXPE",    "NIO",    "PDD",    "BABA",    "GOOGL",    "NVAX",    "NKE",    "V",
    "JD",    "OKLO",    "BLSH",    "TLT",    "IONQ",    "RGTI",    "QBTS",    "SMCI",
    "VRT",    "RIOT",    "CLSK",    "CORZ",    "GME",    "CVNA",    "JOBY",    "ACHR",
    "LUNR",    "ASTS",    "CAVA",    "IBIT",    "KULR",    "BKKT",    "WULF",    "OKTA",
    "SOXL",    "TZA",    "EZGO",    "RXT",    "BMNU",    "BITO",    "NOK",    "TSLL",
    "SCO",    "NVD",    "PLUG",    "DVLT",    "BTG",    "TSLG",    "PLTD",    "UVIX",
    "XLE",    "IREN",    "AUR",    "FSLY",    "BBD",    "FLNC",    "SPY",    "HYG",
    "ONDS",    "POET",    "QQQ",    "SPDN",    "IOVA",    "ITUB",    "PTON",    "KEEL",
    "NU",    "DRIP",    "CRWV",    "ABEV",    "OPEN",    "BMNR",    "CDE",    "GPUS",
    "XLF",    "EEM",    "F",    "DNN",    "VTRS",    "SLV",    "SMR",    "MSTU",
    "RMSG",    "HBAN",    "FXI",    "RDW",    "CPNG",    "IAUX",    "AMPX",    "ADMA",
    "IGV",    "TSDD",    "RIG",    "IWM",    "NOW",    "MP",    "FCX",    "TECK",
    "ALM",    "AA",    "CRS",    "MTRN",    "HXL",    "ATI",    "GLW",    "PKE",
    "ADI",    "STM",    "IFNNY",    "MCHP",    "MRCY",    "TTMI",    "COHR",    "LITE",
    "LIN",    "APD",    "AIQUY",    "NEU",    "TDY",    "APH",    "KRMN",    "RBC",
    "APTV",    "HON",    "PH",    "AME",    "GHM",    "KTOS",    "FLY",    "VOYG",
    "MDA",    "YSS",    "GILT",    "VSAT",    "GSAT",    "PL",    "BKSY",    "SPIR",
    "TSAT",    "SOXS",    "OTLK",    "QTEX",    "GMM",    "TE",    "VRRM",
    "SIDU",    "BSX",    "HIVE",    "DRAM",    "MNTS",    "LGHL",    "RR",    "BAC",
    "JBLU",    "FGL",    "CLF",    "ORBS",    "NCPL",    "SNDQ",    "RGTZ",    "NOWL",
    "RXRX",    "HPQ",    "SLNH",    "DOCN",    "AAOI",    "AXTI",    "SNDK",    "STX",
    "OPTX",    "ICHR",    "AEHR",    "WDC",    "BE",    "GEV",    "PWR",    "VICR",
    "VST",    "BWXT",    "CEG",    "UEC",    "CCJ",    "SPCX",    "HTZ",    "RCON",
    "SLGB",    "QNME",    "SNXX",    "VIVS",    "SPCH",    "DAMD",    "SXTC",    "ZENA",
    "ONFO",    "CIFR",    "RKT",    "UWMC",    "HL",    "MUU",    "OWL",    "GDX",
    "OKLL",    "EQX",    "CONL",    "STLA",    "KORU",    "CELH",    "PBR",    "FIG",
    "WFF",    "SES",    "ETHA",    "SKHY",    "VALE",    "AGNC",    "LAES",    "YSXT",
    "CABO",    "SOXX",    "SGOV",    "LQD",    "KRE",    "XLU",    "SCHD",    "NVDL",
    "KWEB",    "UNG",    "ERY",    "SNDU",    "IRE",
    # 美銀 2027 年目標股清單（截圖補入；其餘 15 隻本來已經喺 universe 內）
    "SNPS",    "JCI",    "ITT",    "COF",
]

CRYPTO = ['BTC-USD']

ETF = ['ACWI', 'ARKF', 'ARKG', 'ARKK', 'ARKQ', 'BITO', 'BMNU', 'CONL', 'DAMD', 'DBJP', 'DIA', 'DRAM', 'DRIP', 'EEM', 'EMXC', 'ETHA', 'FXI', 'GBTC', 'GDX', 'GLD', 'HEWJ', 'HYG', 'IBIT', 'IGV', 'INDA', 'IWM', 'KORU', 'MSTU', 'MUU', 'NOWL', 'NVD', 'OILU', 'OKLL', 'PLTD', 'QQQ', 'RGTZ', 'SCO', 'SDOW', 'SLV', 'SNDQ', 'SNXX', 'SOXL', 'SOXS', 'SPCH', 'SPDN', 'SPY', 'SQQQ', 'TLT', 'TQQQ', 'TSDD', 'TSLG', 'TSLL', 'TZA', 'USO', 'UVIX', 'VIXY', 'XLE', 'XLF', 'SOXX', 'SGOV', 'LQD', 'KRE', 'XLU', 'SCHD', 'NVDL', 'KWEB', 'UNG', 'ERY', 'SNDU', 'IRE']


def asset_type(ticker: str) -> str:
    t = ticker.upper()
    if t in CRYPTO:
        return "crypto"
    if t in ETF:
        return "etf"
    return "stock"


def canonical(ticker: str) -> str:
    """Normalise user input: trim, upper-case, accept 'BTCUSD' style for crypto."""
    t = ticker.strip().upper()
    if not t:
        return ""
    if t in ("BTCUSD", "BTC"):
        return "BTC-USD"
    return t
