"""Default universe: 455 tickers (stocks, leveraged ETFs and one crypto pair)."""

DEFAULT_UNIVERSE: list[str] = [
    "HOOD",    "META",    "PLTR",    "TQQQ",    "SQQQ",    "MSFT",    "CSCO",    "RCL",
    "ACWI",    "USO",    "CRWD",    "LULU",    "GBTC",    "CCL",    "RKLB",    "SOFI",
    "MSTR",    "UPST",    "AMZN",    "SNAP",    "ZM",    "DDOG",    "HD",    "NVDA",
    "TSLA",    "T",    "GRAB",    "RVLV",    "NET",    "SDOW",    "BTC-USD",    "BBAI",
    "KVYO",    "APPS",    "APP",    "RBRK",    "FTNT",    "PANW",    "ASAN",    "TEAM",
    "GTLB",    "HUBS",    "AI",    "SAP",    "PATH",    "IOT",    "ESTC",    "FRSH",
    "INTU",    "INOD",    "DOCS",    "TEM",    "LIF",    "PINS",    "SBUX",    "APLD",
    "NBIS",    "MRVL",    "AVGO",    "HPE",    "RL",    "DELL",    "NTAP",    "IBM",
    "PM",    "DLTR",    "NVTS",    "UBER",    "GLD",    "CRVW",    "CRCL",    "GWRE",
    "BA",    "ADP",    "DJT",    "QUBT",    "ACGL",    "AXON",    "IBKR",    "CME",
    "EQIX",    "MARA",    "SOUN",    "ABNB",    "AMD",    "DEO",    "AFRM",    "ASML",
    "NRIX",    "MDB",    "WFC",    "LMT",    "NCLH",    "UL",    "ACN",    "RACE",
    "SHOP",    "OILU",    "AAPL",    "LVMUY",    "COKE",    "ARM",    "RTX",    "INDA",
    "MBGAF",    "AAL",    "GPRO",    "LLY",    "MRK",    "RDDT",    "SNOW",    "ORCL",
    "DTEGF",    "DB",    "DBJP",    "HEWJ",    "EMXC",    "ENPH",    "TTD",    "AMAT",
    "MA",    "ADDYY",    "MRNA",    "MANU",    "TSM",    "HESAY",    "LVMHF",    "OTLY",
    "WDAY",    "MATX",    "RIVN",    "MU",    "FVRR",    "AMC",    "COIN",    "RBLX",
    "YELP",    "DASH",    "BEKE",    "Z",    "FUTU",    "BB",    "LOGI",    "DKNG",
    "BIDU",    "AVAV",    "SPCE",    "PACB",    "PSNL",    "SE",    "QS",    "VIXY",
    "DBX",    "U",    "ACB",    "ISRG",    "CGC",    "TDOC",    "DOCU",    "UPWK",
    "BILI",    "TWLO",    "FDX",    "NFLX",    "MTCH",    "NOC",    "LOW",    "XPEV",
    "LI",    "JPM",    "IQ",    "MTLS",    "CRSP",    "ARKF",    "ARKG",    "ARKQ",
    "KODK",    "INTC",    "ROKU",    "TAL",    "VZ",    "MCD",    "KO",    "PFE",
    "ETSY",    "ARKK",    "XYZ",    "ILMN",    "GDDY",    "QCOM",    "AXP",    "WMT",
    "DIS",    "JNJ",    "PYPL",    "GD",    "MMM",    "CRM",    "WAT",    "EL",
    "GS",    "DIA",    "MCO",    "COST",    "ADBE",    "BLK",    "MAR",    "BYND",
    "NTES",    "UNH",    "GOOG",    "ABT",    "BKNG",    "EXPE",    "NIO",    "PDD",
    "BABA",    "GOOGL",    "NVAX",    "NKE",    "V",    "JD",    "OKLO",    "BLSH",
    "TLT",    "IONQ",    "RGTI",    "QBTS",    "SMCI",    "VRT",    "RIOT",    "CLSK",
    "CORZ",    "GME",    "CVNA",    "JOBY",    "ACHR",    "LUNR",    "ASTS",    "CAVA",
    "IBIT",    "KULR",    "BKKT",    "WULF",    "OKTA",    "SOXL",    "TZA",    "EZGO",
    "GLE",    "GDC",    "RXT",    "ASBP",    "BMNU",    "BITO",    "NOK",    "TSLL",
    "SCO",    "NVD",    "PLUG",    "DVLT",    "ATRA",    "BTG",    "SOBR",    "TSLG",
    "PLTD",    "UVIX",    "XLE",    "IREN",    "AUR",    "FSLY",    "BBD",    "FLNC",
    "SPY",    "HYG",    "ONDS",    "POET",    "QQQ",    "SPDN",    "IOVA",    "ITUB",
    "PTON",    "KEEL",    "NU",    "DRIP",    "CRWV",    "ABEV",    "OPEN",    "BMNR",
    "CDE",    "GPUS",    "XLF",    "EEM",    "F",    "DNN",    "VTRS",    "SLV",
    "SMR",    "MSTU",    "RMSG",    "HBAN",    "FXI",    "RDW",    "CPNG",    "IAUX",
    "AMPX",    "ADMA",    "IGV",    "TSDD",    "RIG",    "IWM",    "NOW",    "MP",
    "FCX",    "TECK",    "ALM",    "AA",    "CRS",    "MTRN",    "HXL",    "ATI",
    "GLW",    "PKE",    "ADI",    "STM",    "IFNNY",    "MCHP",    "QRVO",    "MRCY",
    "TTMI",    "COHR",    "LITE",    "LIN",    "APD",    "AIQUY",    "NEU",    "TDY",
    "APH",    "KRMN",    "RBC",    "APTV",    "HON",    "PH",    "AME",    "GHM",
    "KTOS",    "FLY",    "VOYG",    "MDA",    "YSS",    "GILT",    "VSAT",    "GSAT",
    "PL",    "BKSY",    "SPIR",    "IRDM",    "TSAT",    "SOXS",    "BRTX",    "AIM",
    "SNGX",    "HOTH",    "ASTC",    "WOK",    "ALP",    "OTLK",    "QTEX",    "GMM",
    "NTCL",    "TE",    "VRRM",    "MREO",    "UZX",    "SIDU",    "RCT",    "RKLZ",
    "BSX",    "HIVE",    "VSEE",    "DRAM",    "MNTS",    "LGHL",    "RR",    "BAC",
    "SRXH",    "JBLU",    "FGL",    "CLF",    "ORBS",    "NCPL",    "SNDQ",    "NNVC",
    "RGTZ",    "NOWL",    "RXRX",    "HPQ",    "SLNH",    "DOCN",    "AAOI",    "AXTI",
    "SNDK",    "STX",    "OPTX",    "ICHR",    "AEHR",    "WDC",    "BE",    "GEV",
    "PWR",    "VICR",    "VST",    "BWXT",    "CEG",    "UEC",    "CCJ",    "SPCX",
    "HCWC",    "YYAI",    "HTZ",    "CPOP",    "RCON",    "SLGB",    "QNME",    "SNXX",
    "WWR",    "VIVS",    "SPCH",    "CELZ",    "DAMD",    "SXTC",    "ZENA",    "ONFO",
    "YJ",    "CIFR",    "NAMI",    "DV",    "RKT",    "UWMC",    "HL",    "MUU",
    "OWL",    "GDX",    "OKLL",    "EQX",    "CONL",    "STLA",    "KORU",    "CELH",
    "PBR",    "HUIZ",    "FIG",    "WFF",    "SES",    "ETHA",    "SKHY",
]

CRYPTO = ['BTC-USD']

ETF = ['ACWI', 'ARKF', 'ARKG', 'ARKK', 'ARKQ', 'BITO', 'CONL', 'DBJP', 'DIA', 'DRIP', 'EEM', 'EMXC', 'ETHA', 'FXI', 'GBTC', 'GDX', 'GLD', 'HEWJ', 'HYG', 'IBIT', 'IGV', 'IWM', 'KORU', 'MSTU', 'MUU', 'QQQ', 'SCO', 'SDOW', 'SLV', 'SOXL', 'SOXS', 'SPDN', 'SPY', 'SQQQ', 'TLT', 'TQQQ', 'TSDD', 'TSLL', 'TZA', 'USO', 'UVIX', 'VIXY', 'XLE', 'XLF']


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
