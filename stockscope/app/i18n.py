"""繁體中文（廣東話）翻譯字典。

Backend strings (signal names, verdicts, metric labels) are emitted in English by
``analysis.py``; this module maps them to Traditional Chinese so the whole UI can be
rendered in Cantonese while the scoring logic stays language-neutral.
"""
from __future__ import annotations

# ---------------------------------------------------------------- 訊號名稱
SIGNAL_NAME = {
    "Trend": "趨勢",
    "RSI (14)": "RSI（14日）",
    "MACD": "MACD",
    "52-Week Range": "52週區間",
    "50/200-day cross": "50／200天線交叉",
    "Volume (OBV)": "成交量（OBV）",
    "Rel. Volume": "相對成交量",
}

# ---------------------------------------------------------------- 訊號評語
SIGNAL_VERDICT = {
    "Bullish": "利好",
    "Bearish": "利淡",
    "Caution": "要小心",
    "Overbought": "超買",
    "Positive": "正面",
    "Neutral": "中性",
    "Soft": "偏弱",
    "Oversold": "超賣",
    "Cooling": "降溫",
    "Improving": "改善中",
    "At highs": "接近高位",
    "Strong": "強勢",
    "Mid-range": "中段位置",
    "Weak": "弱勢",
    "Golden": "黃金交叉",
    "Death cross": "死亡交叉",
    "Confirming": "確認中",
    "Divergence +": "背馳（利好）",
    "Divergence −": "背馳（利淡）",
    "Active": "活躍",
    "Normal": "正常",
}

# ---------------------------------------------------------------- 訊號解釋
SIGNAL_DETAIL = {
    "Price above the 50 and 200-day averages": "股價同時高過 50 天同 200 天平均線",
    "Above the 200-day but below the 50-day – momentum fading": "高過 200 天線但跌穿 50 天線，動能減弱",
    "Long-term trend broken, but short-term bounce underway": "長期趨勢已破，但短期反彈中",
    "Price below the 50 and 200-day averages": "股價同時低過 50 天同 200 天平均線",
    "RSI at {v} – stretched, buy pullbacks instead of chasing": "RSI 達 {v}，已偏高，等回調先入好過追貨",
    "RSI at {v} – momentum with room to run": "RSI 為 {v}，動能仍然有上升空間",
    "RSI at {v} – balanced": "RSI 為 {v}，買賣力量平衡",
    "RSI at {v} – weak, watch for a turn": "RSI 為 {v}，偏弱，留意會唔會轉勢",
    "RSI at {v} – washout zone, a bounce is likely": "RSI 為 {v}，已跌到洗倉區，好可能反彈",
    "MACD above signal, histogram expanding": "MACD 高過訊號線，柱狀圖持續擴大",
    "MACD above signal but fading": "MACD 高過訊號線，但開始收窄",
    "Histogram turning up from below zero": "柱狀圖由負轉正，開始回升",
    "MACD below signal, downward pressure": "MACD 低過訊號線，向下壓力仍在",
    "Within {pct}% of the 52-week high (${hi})": "距離 52 週高位（${hi}）只有 {pct}%",
    "In the top {pct}% of its 52-week range": "處於 52 週區間嘅最高 {pct}% 範圍",
    "{pct}% up the 52-week range": "在 52 週區間嘅 {pct}% 位置",
    "Only {pct}% up the 52-week range, {off}% off highs": "只在 52 週區間嘅 {pct}% 位置，距高位 {off}%",
    "50-day average above the 200-day (bullish regime)": "50 天線高過 200 天線（牛市格局）",
    "50-day average below the 200-day (bearish regime)": "50 天線低過 200 天線（熊市格局）",
    "Volume flow supports the advance": "成交量支持今次升勢",
    "Volume flow confirms the pullback": "成交量確認今次回調",
    "Accumulation while price dips – often leads higher": "股價下跌但有人在收貨，通常預示會升",
    "Distribution into strength – watch out": "股價上升但有人在派貨，要小心",
    "Latest session traded {pct}% of the 20-day average": "最新一個交易日成交量係 20 日平均嘅 {pct}%",
}

# ---------------------------------------------------------------- 技術評級
TECH_LABEL = {
    "Strong uptrend": "強勢上升",
    "Uptrend": "上升趨勢",
    "Mixed / ranging": "橫行整固",
    "Downtrend": "下跌趨勢",
    "Strong downtrend": "強勢下跌",
}

# ---------------------------------------------------------------- 基本面指標名稱
METRIC_NAME = {
    "P/E (TTM)": "市盈率（往績）",
    "P/S": "市銷率",
    "EV/EBITDA": "企業價值／EBITDA",
    "Forward vs TTM P/E": "預測市盈率 vs 往績",
    "Revenue growth (YoY)": "營業額增長（按年）",
    "Earnings growth (YoY)": "盈利增長（按年）",
    "Earnings growth (QoQ)": "盈利增長（按季）",
    "PEG ratio": "PEG 比率",
    "Net margin": "淨利率",
    "Operating margin": "經營利潤率",
    "Gross margin": "毛利率",
    "Return on equity": "股本回報率（ROE）",
    "Debt / Equity": "負債／股本比率",
    "Current ratio": "流動比率",
    "P/B": "市帳率",
    "FCF yield": "自由現金流收益率",
    "Dividend yield": "股息率",
    "Analyst consensus": "分析師評級",
}

# ---------------------------------------------------------------- 指標評語
METRIC_VERDICT = {
    # 估值
    "Deep value": "深度低估值",
    "Cheap vs market": "比大市便宜",
    "In line with market": "同大市相若",
    "Rich vs market": "比大市貴",
    "Expensive vs market": "明顯比大市貴",
    "Priced for perfection": "估值完美反映",
    "Cheap in absolute terms": "絕對值便宜",
    "n/a": "不適用",
    "Low": "偏低",
    "Moderate": "中等",
    "High": "偏高",
    "Very high": "非常高",
    "Attractive": "吸引",
    "Fair": "合理",
    "Elevated": "偏高",
    "Stretched": "過高",
    "Very stretched": "極度高",
    "Earnings expected to grow": "預期盈利增長",
    "Earnings expected to fall": "預期盈利下跌",
    # 增長
    "Fast": "快速",
    "Solid": "穩健",
    "Slow": "緩慢",
    "Declining": "衰退中",
    "Explosive": "爆發式",
    "Growing": "增長中",
    "Flat": "持平",
    "Shrinking": "萎縮中",
    "Growth at a discount": "增長有折讓",
    "Fairly priced growth": "增長定價合理",
    "Paying up for growth": "為增長付溢價",
    "Expensive vs growth": "增長唔夠貴得抵",
    # 質素
    "Excellent": "優秀",
    "Good": "良好",
    "Thin": "偏薄",
    "Very thin": "非常薄",
    "Pricing power": "有定價能力",
    "Decent": "尚可",
    "Low-margin business": "低毛利生意",
    "Compounding machine": "複利機器",
    "Weak": "偏弱",
    "Negative": "負數",
    # 負債
    "Fortress balance sheet": "資產負債表極穩健",
    "Manageable": "可控",
    "Leveraged": "槓桿偏高",
    "Heavily leveraged": "槓桿過高",
    "Liquid": "流動性充足",
    "Adequate": "足夠",
    "Tight liquidity": "流動性緊張",
    # 現金／股息
    "Cash machine": "現金牛",
    "Burning cash": "燒錢中",
    "Pays a dividend": "有派息",
    "High yield": "高息",
    "No dividend": "沒有派息",
    # 資產
    "Asset-cheap": "資產便宜",
    "Normal": "正常",
    "Asset-rich": "資產價格高",
    # 分析師
    "Strong buy": "強力買入",
    "Buy": "買入",
    "Hold": "持有",
    "Sell": "沽出",
}

# ---------------------------------------------------------------- 基本面評級
FUND_LABEL = {
    "Premium valuation": "估值偏貴",
    "Rich valuation": "估值偏高",
    "Reasonable valuation": "估值合理",
    "Cheap valuation": "估值便宜",
    "Quality improving": "質素改善中",
    "Mixed picture": "好壞參半",
    "Deteriorating": "轉差中",
}

# ---------------------------------------------------------------- 綜合評級
VERDICT_LABEL = {
    "Strong setup": "強勢格局",
    "Constructive": "走勢向好",
    "Neutral": "中性",
    "Caution": "要審慎",
    "Weak setup": "弱勢格局",
}

# ---------------------------------------------------------------- 資產類別
ASSET_TYPE = {
    "stock": "股票",
    "etf": "ETF",
    "crypto": "加密貨幣",
}


def translate_analysis(data: dict) -> dict:
    """Return a copy of an /api/stock payload with every label in Chinese."""
    import copy

    d = copy.deepcopy(data)

    # 行業分類翻譯
    if d.get("sector"):
        d["sector_zh"] = SECTOR_ZH.get(d["sector"], d["sector"])
    if d.get("industry"):
        d["industry_zh"] = INDUSTRY_ZH.get(d["industry"], d["industry"])

    tech = d.get("technical") or {}
    for s in tech.get("signals") or []:
        s["name_zh"] = SIGNAL_NAME.get(s.get("name"), s.get("name"))
        s["verdict_zh"] = SIGNAL_VERDICT.get(s.get("verdict"), s.get("verdict"))
        # detail strings carry numbers; keep the English text but expose a Chinese template
        s["detail_zh"] = _translate_detail(s)
    if tech.get("label"):
        tech["label_zh"] = TECH_LABEL.get(tech["label"], tech["label"])

    fund = d.get("fundamental") or {}
    for m in fund.get("metrics") or []:
        m["name_zh"] = METRIC_NAME.get(m.get("name"), m.get("name"))
        m["verdict_zh"] = METRIC_VERDICT.get(m.get("verdict"), m.get("verdict"))
        if m.get("hint"):
            m["hint_zh"] = HINT.get(m["hint"], m["hint"])
    if fund.get("label"):
        fund["label_zh"] = FUND_LABEL.get(fund["label"], fund["label"])
    up = fund.get("up") or {}
    if up.get("key"):
        up["key_zh"] = up["key"]

    v = d.get("verdict") or {}
    if v.get("label"):
        v["label_zh"] = VERDICT_LABEL.get(v["label"], v["label"])

    return d


HINT = {
    "Negative or unavailable earnings": "盈利為負或冇數據",
    "No positive TTM earnings": "往績盈利非正數",
    "market ≈ 22x": "大市約 22 倍",
    "yfinance": "yfinance",
}


def _translate_detail(sig: dict) -> str:
    """Build the Chinese detail line from the structured ``data`` the analyser attaches."""
    name = sig.get("name")
    verdict = sig.get("verdict")
    en = sig.get("detail") or ""
    d = sig.get("data") or {}

    if name == "Trend":
        return SIGNAL_DETAIL.get(en, en)

    if name == "RSI (14)":
        v = d.get("rsi")
        if v is not None:
            tmpl = {
                "Overbought": "RSI 達 {v}，已偏高，等回調先入好過追貨",
                "Positive": "RSI 為 {v}，動能仍然有上升空間",
                "Neutral": "RSI 為 {v}，買賣力量平衡",
                "Soft": "RSI 為 {v}，偏弱，留意會唔會轉勢",
                "Oversold": "RSI 為 {v}，已跌到洗倉區，好可能反彈",
            }.get(verdict)
            if tmpl:
                return tmpl.format(v=f"{v:.0f}")
        return en

    if name == "MACD":
        return SIGNAL_DETAIL.get(en, en)

    if name == "52-Week Range":
        if verdict == "At highs" and d.get("hi52") is not None:
            return f"距離 52 週高位（${d['hi52']:,.2f}）只有 {d.get('dist', 0):.1f}%"
        if verdict == "Strong" and d.get("top_pct") is not None:
            return f"處於 52 週區間嘅最高 {d['top_pct']:.0f}% 範圍"
        if verdict == "Mid-range" and d.get("pos") is not None:
            return f"在 52 週區間嘅 {d['pos']:.0f}% 位置"
        if verdict == "Weak" and d.get("pos") is not None:
            return f"只在 52 週區間嘅 {d['pos']:.0f}% 位置，距高位 {d.get('dist', 0):.0f}%"
        return en

    if name == "50/200-day cross":
        return SIGNAL_DETAIL.get(en, en)

    if name == "Volume (OBV)":
        return SIGNAL_DETAIL.get(en, en)

    if name == "Rel. Volume" and d.get("ratio") is not None:
        return f"最新一個交易日成交量係 20 日平均嘅 {d['ratio']:.0f}%"

    return en

# ---------------------------------------------------------------- 技術形態名稱（45 種）
PATTERN_NAME = {
    # 圖表形態
    "Triangle Ascending": "上升三角形",
    "Horizontal S/R Breakout": "水平阻力突破",
    "Wedge Up": "上升楔形",
    "Channel Up": "上升通道",
    "Cup and Handle": "杯柄形態",
    "Double Bottom": "雙底（W底）",
    "Inverse Head and Shoulders": "倒頭肩底",
    "Bull Flag": "牛旗",
    "Bull Pennant": "牛三角旗",
    "Rounding Bottom": "圓弧底",
    "Triple Bottom": "三重底",
    # 均線
    "Golden Cross": "黃金交叉",
    "Price Above MAs": "價格高於均線",
    "MA Bullish Alignment": "均線多頭排列",
    "EMA Crossover": "EMA 交叉",
    # 動能
    "MACD Bullish": "MACD 多頭",
    "MACD Crossover": "MACD 交叉",
    "MACD Histogram Rising": "MACD 柱狀圖上升",
    "RSI Bullish": "RSI 多頭區",
    "RSI Breakout": "RSI 突破 50",
    "Stochastic Bullish": "隨機指標多頭",
    # 趨勢強度
    "ADX Strong Uptrend": "ADX 強勢上升",
    "Higher Highs Higher Lows": "更高高點更高低點",
    "Parabolic SAR Bullish": "SAR 多頭",
    # 成交量
    "Volume Breakout": "放量突破",
    "OBV Rising": "OBV 上升",
    "A/D Bullish": "積累線上升",
    "VPT Bullish": "量價趨勢上升",
    # 波動率
    "Bollinger Squeeze Breakout": "布林帶突破",
    "Keltner Breakout": "肯特納通道突破",
    "ATR Expansion": "ATR 擴張",
    # K 線
    "Bullish Engulfing": "看漲吞噬",
    "Morning Star": "晨星",
    "Hammer": "錘子線",
    "Three White Soldiers": "三白兵",
    "Bullish Harami": "看漲孕線",
    "Piercing Line": "穿刺線",
    # 突破
    "52-Week High Breakout": "52週新高突破",
    "Consolidation Breakout": "整理區突破",
    "Pullback to Support": "回測支撐",
    # 簡單趨勢
    "Uptrend": "上升趨勢",
    "Price Rising": "價格上升",
    "Above 20 MA": "高於 20 日均線",
    "Above 50 MA": "高於 50 日均線",
    "Positive Momentum": "正向動能",
}

# ---------------------------------------------------------------- 形態分類名稱
PATTERN_GROUP_NAME = {
    "chart": "圖表形態",
    "ma": "均線形態",
    "momentum": "動能指標",
    "trend": "趨勢強度",
    "volume": "成交量",
    "volatility": "波動率",
    "candle": "K線形態",
    "breakout": "突破形態",
    "trend_simple": "基本趨勢",
    "other": "其他",
}

# ---------------------------------------------------------------- 行業分類（Yahoo Finance）
SECTOR_ZH = {
    "Technology": "科技",
    "Information Technology": "資訊科技",
    "Financial Services": "金融服務",
    "Financials": "金融",
    "Healthcare": "醫療保健",
    "Health Care": "醫療保健",
    "Consumer Cyclical": "非必需消費",
    "Consumer Discretionary": "非必需消費",
    "Consumer Defensive": "必需消費",
    "Consumer Staples": "必需消費",
    "Industrials": "工業",
    "Energy": "能源",
    "Utilities": "公用事業",
    "Real Estate": "房地產",
    "Basic Materials": "原材料",
    "Materials": "原材料",
    "Communication Services": "通訊服務",
    "Financial": "金融",
}

INDUSTRY_ZH = {
    "Discount Stores": "折扣零售",
    "Semiconductors": "半導體",
    "Software - Application": "應用軟件",
    "Software - Infrastructure": "基礎軟件",
    "Internet Content & Information": "互聯網內容",
    "Consumer Electronics": "消費電子",
    "Banks - Diversified": "綜合銀行",
    "Banks - Regional": "地區銀行",
    "Drug Manufacturers": "製藥",
    "Biotechnology": "生物科技",
    "Medical Devices": "醫療器械",
    "Aerospace & Defense": "航天國防",
    "Auto Manufacturers": "汽車製造",
    "Oil & Gas Integrated": "綜合石油天然氣",
    "REIT - Retail": "零售房地產信託",
    "Asset Management": "資產管理",
    "Insurance - Diversified": "綜合保險",
    "Telecom Services": "電訊服務",
    "Specialty Retail": "專門零售",
    "Restaurants": "餐飲",
    "Beverages - Non-Alcoholic": "非酒精飲品",
}

# ---------------------------------------------------------------- 形態解釋（tooltip）
PATTERN_HELP = {
    "Triangle Ascending": "頂部橫行、底部逐步抬高，買方力量漸漸增強，突破頂部通常有得升。",
    "Horizontal S/R Breakout": "股價升穿過去一直頂住嘅阻力位，通常代表賣壓耗盡。",
    "Wedge Up": "高低點同時向上但收窄，趨勢減弱，留意可能回調。",
    "Channel Up": "股價喺兩條平行上升線之間運行，規律性強，可炒區間。",
    "Cup and Handle": "先跌成圓底再回升，輕微回調後突破，係經典長線利好形態。",
    "Double Bottom": "兩次跌到同一價位都唔穿，賣盤耗盡，W字形成功後通常上升。",
    "Inverse Head and Shoulders": "中間低點最低、兩邊對稱，係最可靠嘅見底形態之一。",
    "Bull Flag": "急升後短暫橫行或輕微回落，旗形整理，通常再向上突破。",
    "Bull Pennant": "急升後極短時間窄幅收縮成三角形，突破力度通常好強。",
    "Rounding Bottom": "長期緩慢下跌後慢慢回升，形成碗狀，代表情緒由悲观轉樂觀。",
    "Triple Bottom": "三次跌到同一價位都被吸納，支持力極強。",
    "Golden Cross": "50 日均線升穿 200 日均線，中期趨勢轉強嘅標誌。",
    "Price Above MAs": "股價同時高於 20 日同 50 日均線，短中期都處於強勢。",
    "MA Bullish Alignment": "10 日 > 20 日 > 50 日均線，短中長線一致向好。",
    "EMA Crossover": "短期指數平均線升穿長期，對價格變化反應更快。",
    "MACD Bullish": "MACD 線高於訊號線，動能向上。",
    "MACD Crossover": "MACD 剛剛升穿訊號線，係新一輪上升嘅起步點。",
    "MACD Histogram Rising": "MACD 柱狀圖連續增大，上升動能正在加速。",
    "RSI Bullish": "RSI 喺 45-75 之間，有動能但未超買，係較健康嘅上升區間。",
    "RSI Breakout": "RSI 由 50 以下升穿 50，代表買方開始取得主導。",
    "Stochastic Bullish": "隨機指標 %K 高於 %D 且未到超買區，短線動能向上。",
    "ADX Strong Uptrend": "ADX 嘅 +DI 高於 -DI，趨勢明確由買方主導。",
    "Higher Highs Higher Lows": "每次高位同低位都比上次高，係上升趨勢嘅定義。",
    "Parabolic SAR Bullish": "SAR 點喺股價下方，代表趨勢向上。",
    "Volume Breakout": "股價突破時成交量同時放大，確認突破有真金白銀支持。",
    "OBV Rising": "能量潮上升，代表成交量主要集中喺上升日。",
    "A/D Bullish": "積累/派發線上升，反映資金持續流入。",
    "VPT Bullish": "量價趨勢指標上升，價升量增，趨勢健康。",
    "Bollinger Squeeze Breakout": "股價升穿布林帶上軌，波動率擴張伴隨上升。",
    "Keltner Breakout": "股價升穿肯特納通道上軌，強勢突破訊號。",
    "ATR Expansion": "ATR 擴張同時股價上升，波幅擴大配合升勢。",
    "Bullish Engulfing": "今日陽燭完全包住昨日陰燭，買方強力反攻。",
    "Morning Star": "三根 K 線組成（陰、小、陽），係典型見底轉勢訊號。",
    "Hammer": "下影線好長、實體細，低位有強大買盤吸納。",
    "Three White Soldiers": "連續三根上升陽燭，逐步走高，升勢穩定。",
    "Bullish Harami": "今日細陽燭被昨日大陰燭包住，跌勢放緩可能反轉。",
    "Piercing Line": "今日陽燭升穿昨日陰燭中位，買方開始反擊。",
    "52-Week High Breakout": "收市價升穿之前一年嘅高位，代表長線強勢。",
    "Consolidation Breakout": "橫行整理後向上突破，通常有新一輪走勢。",
    "Pullback to Support": "上升趨勢中回調到 20 日均線附近，係較好嘅入市位。",
    "Uptrend": "股價高於一個月前，整體趨勢向上。",
    "Price Rising": "最近 10 日價格持續向上。",
    "Above 20 MA": "股價高於 20 日均線（約一個月平均成本）。",
    "Above 50 MA": "股價高於 50 日均線（約兩個半月平均成本）。",
    "Positive Momentum": "短期平均高於之前嘅短期平均，動能正面。",
}
