
# --- 舊網域 → 新網域跳轉（見 repo root site_redirect.py）---
import os as _os_r, sys as _sys_r
_here_r = _os_r.path.dirname(_os_r.path.abspath(__file__))
for _p_r in (_here_r, _os_r.path.dirname(_here_r)):
    if _os_r.path.isfile(_os_r.path.join(_p_r, "site_redirect.py")):
        _sys_r.path.insert(0, _p_r)
        break
from site_redirect import apply_redirect as _apply_redirect
# --- end ---

import os
import time
import webbrowser
import yfinance as yf
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
import warnings
import requests
import base64
from io import BytesIO
import subprocess
import shutil

# For candlestick chart generation
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import matplotlib.patches as mpatches
from matplotlib.patches import FancyArrowPatch

warnings.filterwarnings('ignore')

# === CONFIG ===
days = 30
DEBUG = True
MIN_PATTERNS_FOR_HTML = 10

# === GIT CONFIG ===
# Set GIT_ENABLED=false in CI (GitHub Actions) — the workflow handles commit/push itself
GIT_ENABLED = os.environ.get("GIT_ENABLED", "true").lower() in ("1", "true", "yes")
GIT_REPO_PATH = os.path.expanduser("~/Desktop/HTML")
GIT_BRANCH = "main"
GIT_REMOTE_FILENAME = "pattern_scan_report_1.html"
GIT_COMMIT_MESSAGE = "Auto-update Japan stock pattern scan report"

# === Japanese Stock Company Names (Chinese) ===
japan_company_names = {
 '7201.T': '日產汽車',
    '7011.T': '三菱重工',
    '8306.T': '三菱日聯金融集團',
    '6723.T': '瑞薩電子',
    '7267.T': '本田汽車',
    '9501.T': '東京電力',
    '6501.T': '日立製作所',
    '7203.T': '豐田汽車',
    '4755.T': '樂天集團',
    '4689.T': 'Z控股(雅虎日本)',
    '9107.T': '川崎汽船',
    '8604.T': '野村控股',
    '9984.T': '軟銀集團',
    '6857.T': '愛德萬測試',
    '8058.T': '三菱商事',
    '8411.T': '瑞穗金融集團',
    '5020.T': 'ENEOS控股',
    '6525.T': '國際電氣',
    '6752.T': '松下電器',
    '8308.T': '里索納控股',
    '8031.T': '三井物產',
    '8801.T': '三井不動產',
    '9434.T': '軟銀',
    '6503.T': '三菱電機',
    '8316.T': '三井住友金融集團',
    '7182.T': '郵貯銀行',
    '3382.T': '7&I控股(7-11)',
    '6098.T': '瑞可利控股',
    '6981.T': '村田製作所',
    '6902.T': '電裝',
    '6178.T': '日本郵政',
    '8725.T': 'MS&AD保險集團',
    '7269.T': '鈴木汽車',
    '3407.T': '旭化成',
    '6702.T': '富士通',
    '6594.T': '日本電產',
    '6920.T': '雷射科技',
    '8766.T': '東京海上控股',
    '8035.T': '東京威力科創',
    '8002.T': '丸紅',
    '4063.T': '信越化學工業',
    '8601.T': '大和證券集團',
    '1605.T': '國際石油開發帝石',
    '6301.T': '小松製作所',
    '7272.T': '山葉發動機',
    '8802.T': '三菱地所',
    '2413.T': 'M3醫療平台',
    '5019.T': '出光興產',
    '4503.T': '安斯泰來製藥',
    '4901.T': '富士軟片控股',
    '9101.T': '日本郵船',
    '9433.T': 'KDDI',
    '6146.T': '迪斯科',
    '6971.T': '京瓷',
    '3099.T': '三越伊勢丹控股',
    '5401.T': '日本製鐵',
    '7751.T': '佳能',
    '2914.T': '日本煙草產業',
    '7270.T': '速霸陸',
    '9104.T': '商船三井',
    '6758.T': '索尼集團',
    '6954.T': '發那科',
    '4188.T': '三菱化學集團',
    '4661.T': '東方樂園(迪士尼)',
    '4612.T': '日本塗料控股',
    '7733.T': '奧林巴斯',
    '9020.T': 'JR東日本',
    '8593.T': '三菱HC資本',
    '9201.T': '日本航空',
    '8410.T': '7銀行',
    '4502.T': '武田藥品工業',
    '6326.T': '久保田',
    '9503.T': '關西電力',
    '4568.T': '第一三共',
    '2801.T': '龜甲萬',
    '8630.T': 'SOMPO控股',
    '7974.T': '任天堂',
    '6762.T': 'TDK',
    '8053.T': '住友商事',
    '8750.T': '第一生命控股',
    '7202.T': '五十鈴汽車',
    '4911.T': '資生堂',
    '8591.T': '歐力士',
    '8001.T': '伊藤忠商事',
    '5802.T': '住友電氣工業',
    '9021.T': 'JR西日本',
    '8309.T': '三井住友信託控股',
    '4519.T': '中外製藥',
    '9064.T': '大和運輸控股',
    '3659.T': 'Nexon遊戲',
    '8233.T': '高島屋',
    '4307.T': '野村綜合研究所',
    '9143.T': 'SG控股(佐川急便)',
    '6383.T': '大福',
    '9022.T': 'JR東海',
    '2503.T': '麒麟控股',
    '7735.T': 'SCREEN控股',
    '7832.T': '萬代南夢宮控股',
    '1928.T': '積水房屋',
    '8015.T': '豐田通商',
    '9502.T': '中部電力',
    '9202.T': '全日空控股',
    '9697.T': '卡普空',
    '8267.T': '永旺',
    '1925.T': '大和房屋工業',
    '7731.T': '尼康',
    '5108.T': '普利司通',
    '2502.T': '朝日集團控股',
    '9005.T': '東急',
    '7259.T': '愛信精機',
    '8697.T': '日本交易所集團',
    '6869.T': '希森美康',
    '4452.T': '花王',
    '9531.T': '東京瓦斯',
    '6506.T': '安川電機',
    '9983.T': '迅銷(優衣庫)',
    '7532.T': '唐乞德控股',
    '3003.T': 'Hulic',
    '2802.T': '味之素',
    '9007.T': '小田急電鐵',
    '9843.T': '宜得利控股',
    '6701.T': '日本電氣(NEC)',
    '4091.T': '日本酸素控股',
    '6479.T': '美蓓亞三美',
    '4523.T': '衛材',
    '8795.T': 'T&D控股',
    '4578.T': '大塚控股',
    '5332.T': 'TOTO',
    '6504.T': '富士電機',
    '8830.T': '住友不動產',
    '4528.T': '小野藥品工業',
    '7741.T': 'HOYA',
    '2212.T': '山崎麵包',
    '4507.T': '鹽野義製藥',
    '6367.T': '大金工業',
    '8113.T': '尤妮佳',
    '9532.T': '大阪瓦斯',
    '1812.T': '鹿島建設',
    '2269.T': '明治控股',
    '4151.T': '協和麒麟',
    '4324.T': '電通集團',
    '2002.T': '日清製粉集團',
    '9009.T': '京成電鐵',
    '2897.T': '日清食品控股',
    '4684.T': 'Obic',
    '6861.T': '基恩士',
    '4768.T': '大塚商會',
    '6988.T': '日東電工',
    '7912.T': '大日本印刷',
    '2587.T': '三得利飲料國際',
    '9735.T': '西科姆',
    '2229.T': '卡樂比',
    '2501.T': '三寶樂控股',
    '6966.T': '三井高科技',
    '9008.T': '京王電鐵',
    '9766.T': '科樂美集團',
    '7309.T': '禧瑪諾',
    '2264.T': '森永乳業',
    '6273.T': 'SMC',
    '4716.T': '日本甲骨文',
     '9432.T': 'NTT（日本電信電話）',
    '8918.T': 'LAND（音譯：蘭德）',
    '4564.T': '腫瘤治療科學（OncoTherapy Science）',
    '1360.T': '日經平均反向2倍上市投信',
    '7013.T': 'IHI（石川島播磨重工）',
    '6740.T': '日本顯示器（Japan Display）',
    '4597.T': 'Solasia製藥（ソレイジ亞・製藥）',
    '8729.T': '索尼金融集團（Sony Financial Group）',
    '5803.T': '藤倉（Fujikura）',
    '285A.T': '鎧俠控股（Kioxia Holdings）',
    '3436.T': 'SUMCO',
    '8136.T': '三麗鷗（Sanrio）',
    '5016.T': 'JX先端金屬（JX Advanced Metals／JX金屬）',
    '6613.T': 'QD雷射（QD Laser）',
    '3350.T': '梅塔普拉內特（Metaplanet）',
    '6526.T': 'Socionext（索喜科技）',
    '1911.T': '住友林業',
    '7211.T': '三菱汽車工業',
    '4506.T': '住友製藥（Sumitomo Pharma）',
    '3103.T': '尤尼吉可（Unitika）',
    '7012.T': '川崎重工業',
    '1306.T': 'NEXT FUNDS TOPIX連動型上市投信',
    '1579.T': '日經平均正向2倍上市投信',
    '5411.T': 'JFE控股',
    '1570.T': 'NEXT FUNDS日經平均槓桿指數連動型上市投信',
    '5801.T': '古河電氣工業',
    '4062.T': '揖斐電（IBIDEN）',
    '5706.T': '三井金屬礦業',
    '3563.T': 'FOOD & LIFE Companies（壽司郎母公司）',
    '5344.T': '丸和（MARUWA）',
    '3110.T': '日東紡績',
    '4004.T': 'Resonac控股（舊：昭和電工）',
    '485A.T': 'PowerX',
}

# === Pattern Translation ===
pattern_names = {
    'Triangle Ascending': '上升三角形 / 上昇三角形',
    'Horizontal S/R Breakout': '水平支持/阻力突破',
    'Wedge Up': '上升楔形',
    'Channel Up': '上升通道',
    'Cup and Handle': '杯型與把手 / カップウィズハンドル',
    'Double Bottom': '雙底 (W底) / ダブルボトム',
    'Inverse Head and Shoulders': '倒頭肩底 / 逆三尊',
    'Bull Flag': '牛旗形態 / ブルフラッグ',
    'Bull Pennant': '牛三角旗',
    'Rounding Bottom': '圓弧底 / ソーサーボトム',
    'Triple Bottom': '三重底 / トリプルボトム',
    'Golden Cross': '黃金交叉 / ゴールデンクロス',
    'Price Above MAs': '價格高於均線',
    'MA Bullish Alignment': '均線多頭排列',
    'EMA Crossover': 'EMA交叉',
    'MACD Bullish': 'MACD多頭',
    'MACD Crossover': 'MACD交叉 / MACDクロス',
    'MACD Histogram Rising': 'MACD柱狀圖上升',
    'RSI Bullish': 'RSI多頭區',
    'RSI Breakout': 'RSI突破50',
    'Stochastic Bullish': '隨機指標多頭',
    'ADX Strong Uptrend': 'ADX強勢上升',
    'Higher Highs Higher Lows': '更高高點更高低點',
    'Parabolic SAR Bullish': 'SAR多頭',
    'Volume Breakout': '放量突破 / 出来高ブレイク',
    'OBV Rising': 'OBV上升',
    'A/D Bullish': '積累/派發線上升',
    'VPT Bullish': '量價趨勢上升',
    'Bollinger Squeeze Breakout': '布林帶收縮突破 / ボリンジャーブレイク',
    'Keltner Breakout': '肯特納通道突破',
    'ATR Expansion': 'ATR擴張',
    'Bullish Engulfing': '看漲吞噬 / 陽線包み足',
    'Morning Star': '晨星 / 明けの明星',
    'Hammer': '錘子線 / ハンマー',
    'Three White Soldiers': '三白兵 / 赤三兵',
    'Bullish Harami': '看漲孕線 / はらみ足',
    'Piercing Line': '穿刺線',
    '52-Week High Breakout': '52週新高突破 / 年初来高値更新',
    'Consolidation Breakout': '整理區突破',
    'Pullback to Support': '回測支撐 / 押し目',
    'Uptrend': '上升趨勢 / 上昇トレンド',
    'Price Rising': '價格上升',
    'Above 20 MA': '高於20日均線',
    'Above 50 MA': '高於50日均線',
    'Positive Momentum': '正向動能',
}

# === Output and Save Paths ===
# SCAN_OUTPUT_DIR can be overridden (used by GitHub Actions to write into the workspace)
output_dir = os.environ.get("SCAN_OUTPUT_DIR") or os.path.expanduser("~/Desktop/tradingview_scan_japan/")
os.makedirs(output_dir, exist_ok=True)
csv_output_file = os.path.join(output_dir, "japan_pattern_scan_results.csv")
html_output_file = os.path.join(output_dir, "japan_pattern_scan_report.html")


# ============================================================
# GIT FUNCTIONS
# ============================================================

def setup_git_repo():
    if not GIT_ENABLED:
        return False
    try:
        if not os.path.exists(GIT_REPO_PATH):
            print(f"\n📁 Git repo not found at {GIT_REPO_PATH}")
            print("   Cloning repository...")
            parent_dir = os.path.dirname(GIT_REPO_PATH)
            os.makedirs(parent_dir, exist_ok=True)
            clone_url = "https://github.com/matthewyuwanghin/HTML.git"
            result = subprocess.run(
                ["git", "clone", clone_url, GIT_REPO_PATH],
                capture_output=True, text=True
            )
            if result.returncode != 0:
                print(f"   ❌ Clone failed: {result.stderr}")
                return False
            print("   ✅ Repository cloned successfully!")
        git_dir = os.path.join(GIT_REPO_PATH, ".git")
        if not os.path.exists(git_dir):
            print(f"   ❌ {GIT_REPO_PATH} is not a git repository!")
            return False
        return True
    except Exception as e:
        print(f"   ❌ Git setup error: {e}")
        return False


def git_pull():
    try:
        result = subprocess.run(
            ["git", "pull", "origin", GIT_BRANCH],
            cwd=GIT_REPO_PATH, capture_output=True, text=True
        )
        if result.returncode == 0:
            print("   ✅ Git pull successful")
            return True
        else:
            print(f"   ⚠️ Git pull warning: {result.stderr}")
            return True
    except Exception as e:
        print(f"   ❌ Git pull error: {e}")
        return False


def git_push_report(html_file_path):
    if not GIT_ENABLED:
        print("\n⏭️ Git push disabled (GIT_ENABLED = False)")
        return False

    print("\n" + "="*60)
    print("🔄 PUSHING TO GITHUB...")
    print("="*60)

    try:
        if not setup_git_repo():
            return False
        print("\n📥 Pulling latest changes...")
        git_pull()
        dest_file = os.path.join(GIT_REPO_PATH, GIT_REMOTE_FILENAME)
        shutil.copy2(html_file_path, dest_file)
        print(f"\n📄 Copied HTML to: {dest_file}")
        original_dir = os.getcwd()
        os.chdir(GIT_REPO_PATH)
        try:
            print("\n📌 Git add...")
            result = subprocess.run(
                ["git", "add", GIT_REMOTE_FILENAME],
                capture_output=True, text=True
            )
            if result.returncode != 0:
                print(f"   ❌ Git add failed: {result.stderr}")
                return False
            print("   ✅ File staged")
            status_result = subprocess.run(
                ["git", "status", "--porcelain"],
                capture_output=True, text=True
            )
            if not status_result.stdout.strip():
                print("\n📝 No changes to commit (file unchanged)")
                return True
            timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
            commit_msg = f"{GIT_COMMIT_MESSAGE} - {timestamp}"
            print(f"\n📝 Git commit: '{commit_msg}'")
            result = subprocess.run(
                ["git", "commit", "-m", commit_msg],
                capture_output=True, text=True
            )
            if result.returncode != 0:
                print(f"   ❌ Git commit failed: {result.stderr}")
                return False
            print("   ✅ Changes committed")
            print(f"\n📤 Git push to origin/{GIT_BRANCH}...")
            result = subprocess.run(
                ["git", "push", "origin", GIT_BRANCH],
                capture_output=True, text=True
            )
            if result.returncode != 0:
                print(f"   ❌ Git push failed: {result.stderr}")
                return False
            print("   ✅ Push successful!")
            print(f"\n🌐 View online: https://github.com/matthewyuwanghin/HTML/blob/main/{GIT_REMOTE_FILENAME}")
            return True
        finally:
            os.chdir(original_dir)
    except FileNotFoundError:
        print(f"\n❌ Git not found! Please install Git.")
        return False
    except Exception as e:
        print(f"\n❌ Git push error: {e}")
        return False


def git_push_with_token(html_file_path, github_token=None):
    if not GIT_ENABLED:
        return False
    token = github_token or os.environ.get('GITHUB_TOKEN')
    if not token:
        return git_push_report(html_file_path)
    print("\n🔐 Using GitHub token for authentication...")
    try:
        if not os.path.exists(GIT_REPO_PATH):
            os.makedirs(os.path.dirname(GIT_REPO_PATH), exist_ok=True)
            clone_url = f"https://{token}@github.com/matthewyuwanghin/HTML.git"
            subprocess.run(["git", "clone", clone_url, GIT_REPO_PATH], capture_output=True, text=True)
        dest_file = os.path.join(GIT_REPO_PATH, GIT_REMOTE_FILENAME)
        shutil.copy2(html_file_path, dest_file)
        os.chdir(GIT_REPO_PATH)
        remote_url = f"https://{token}@github.com/matthewyuwanghin/HTML.git"
        subprocess.run(["git", "remote", "set-url", "origin", remote_url], capture_output=True)
        subprocess.run(["git", "add", GIT_REMOTE_FILENAME], capture_output=True)
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        subprocess.run(["git", "commit", "-m", f"{GIT_COMMIT_MESSAGE} - {timestamp}"], capture_output=True)
        result = subprocess.run(["git", "push", "origin", GIT_BRANCH], capture_output=True, text=True)
        if result.returncode == 0:
            print("✅ Push with token successful!")
            return True
        else:
            print(f"❌ Push failed: {result.stderr}")
            return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False


# ============================================================
# DATA PROCESSING HELPER
# ============================================================

def process_dataframe(df):
    if df.empty:
        return None
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [col[0] if isinstance(col, tuple) else col for col in df.columns]
    required_cols = ['Open', 'High', 'Low', 'Close', 'Volume']
    for col in required_cols:
        if col not in df.columns:
            return None
    for col in required_cols:
        df[col] = pd.to_numeric(df[col], errors='coerce')
    df.dropna(inplace=True)
    for col in required_cols:
        if hasattr(df[col], 'values'):
            df[col] = df[col].values.flatten() if hasattr(df[col].values, 'flatten') else df[col].values
    return df if len(df) >= 10 else None


def safe_get_values(series):
    if isinstance(series, pd.Series):
        return series.values.flatten() if hasattr(series.values, 'flatten') else np.array(series.values)
    elif isinstance(series, np.ndarray):
        return series.flatten() if hasattr(series, 'flatten') else series
    else:
        return np.array(series).flatten()


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def get_slope(y):
    try:
        y = safe_get_values(y)
        if len(y) < 2:
            return 0
        x = np.arange(len(y)).reshape(-1, 1)
        y = y.reshape(-1, 1) if len(y.shape) == 1 else y
        model = LinearRegression().fit(x, y.flatten())
        return float(model.coef_[0])
    except Exception:
        return 0


def get_slope_normalized(y):
    try:
        y = safe_get_values(y)
        if len(y) < 2 or np.mean(y) == 0:
            return 0
        slope = get_slope(y)
        return slope / np.mean(y) * 100
    except Exception:
        return 0


# ============================================================
# SIMPLE TREND DETECTION
# ============================================================

def is_uptrend(df):
    try:
        close = safe_get_values(df['Close'])
        if len(close) < 20:
            return False
        return float(close[-1]) > float(close[-20]) * 1.02
    except Exception:
        return False


def is_price_rising(df):
    try:
        close = safe_get_values(df['Close'])
        if len(close) < 10:
            return False
        slope = get_slope_normalized(close[-10:])
        return slope > 0.1
    except Exception:
        return False


def is_above_20ma(df):
    try:
        close = safe_get_values(df['Close'])
        if len(close) < 20:
            return False
        ma20 = np.mean(close[-20:])
        return float(close[-1]) > ma20
    except Exception:
        return False


def is_above_50ma(df):
    try:
        close = safe_get_values(df['Close'])
        if len(close) < 50:
            return False
        ma50 = np.mean(close[-50:])
        return float(close[-1]) > ma50
    except Exception:
        return False


def is_positive_momentum(df):
    try:
        close = safe_get_values(df['Close'])
        if len(close) < 14:
            return False
        recent_avg = np.mean(close[-5:])
        older_avg = np.mean(close[-14:-5])
        return recent_avg > older_avg
    except Exception:
        return False


# ============================================================
# ORIGINAL PATTERN DETECTION FUNCTIONS
# ============================================================

def is_ascending_triangle(df):
    try:
        if len(df) < 10:
            return False
        highs = safe_get_values(df['High'])
        lows = safe_get_values(df['Low'])
        resistance = np.median(highs[-10:])
        flat_top = np.abs(highs[-10:] - resistance) / (resistance + 0.0001) < 0.02
        low_slope = get_slope_normalized(lows[-10:])
        return np.mean(flat_top) >= 0.6 and low_slope > 0.05
    except Exception:
        return False


def is_horizontal_breakout(df):
    try:
        if len(df) < 20:
            return False
        highs = safe_get_values(df['High'])
        close = safe_get_values(df['Close'])
        last_close = float(close[-1])
        prev_high = float(np.max(highs[-20:-3]))
        return last_close > prev_high * 1.005
    except Exception:
        return False


def is_wedge_up(df):
    try:
        if len(df) < 10:
            return False
        highs = safe_get_values(df['High'])
        lows = safe_get_values(df['Low'])
        high_slope = get_slope_normalized(highs[-10:])
        low_slope = get_slope_normalized(lows[-10:])
        return high_slope > 0.005 and low_slope > 0.005 and high_slope < low_slope
    except Exception:
        return False


def is_channel_up(df):
    try:
        if len(df) < 15:
            return False
        highs = safe_get_values(df['High'])
        lows = safe_get_values(df['Low'])
        high_slope = get_slope_normalized(highs[-15:])
        low_slope = get_slope_normalized(lows[-15:])
        if max(abs(high_slope), abs(low_slope)) == 0:
            return False
        diff = abs(high_slope - low_slope)
        ratio = diff / max(abs(high_slope), abs(low_slope))
        return high_slope > 0.02 and low_slope > 0.02 and ratio < 0.5
    except Exception:
        return False


def is_cup_and_handle(df):
    try:
        close = safe_get_values(df['Close'])
        if len(close) < 30:
            return False
        lookback = min(50, len(close))
        min_idx = np.argmin(close[-lookback:]) + (len(close) - lookback)
        left_cup = close[:min_idx]
        right_side = close[min_idx:]
        if len(left_cup) < 5 or len(right_side) < 3:
            return False
        cup_lip = float(np.max(left_cup[-15:]))
        cup_bottom = float(close[min_idx])
        current_price = float(close[-1])
        cup_depth = (cup_lip - cup_bottom) / (cup_lip + 0.0001)
        if cup_depth < 0.05:
            return False
        is_recovering = current_price > cup_bottom * 1.03
        near_lip = current_price >= cup_lip * 0.90
        return is_recovering and near_lip
    except Exception:
        return False


# ============================================================
# NEW CHART PATTERNS
# ============================================================

def is_double_bottom(df):
    try:
        if len(df) < 30:
            return False
        close = safe_get_values(df['Close'])
        lows = safe_get_values(df['Low'])
        mid = len(lows) // 2
        first_half = lows[:mid]
        second_half = lows[mid:]
        if len(first_half) < 5 or len(second_half) < 5:
            return False
        first_low = float(np.min(first_half))
        second_low = float(np.min(second_half))
        avg_low = (first_low + second_low) / 2
        similar_lows = abs(first_low - second_low) / (avg_low + 0.0001) < 0.05
        current_above = float(close[-1]) > max(first_low, second_low) * 1.02
        return similar_lows and current_above
    except Exception:
        return False


def is_inverse_head_and_shoulders(df):
    try:
        if len(df) < 40:
            return False
        lows = safe_get_values(df['Low'])
        close = safe_get_values(df['Close'])
        section_len = len(lows) // 5
        if section_len < 2:
            return False
        left_shoulder = float(np.min(lows[:section_len]))
        head = float(np.min(lows[section_len*2:section_len*3]))
        right_shoulder = float(np.min(lows[section_len*3:section_len*4]))
        head_is_lowest = head < left_shoulder * 0.98 and head < right_shoulder * 0.98
        avg_shoulder = (left_shoulder + right_shoulder) / 2
        shoulders_similar = abs(left_shoulder - right_shoulder) / (avg_shoulder + 0.0001) < 0.08
        current_above = float(close[-1]) > avg_shoulder
        return head_is_lowest and shoulders_similar and current_above
    except Exception:
        return False


def is_bull_flag(df):
    try:
        if len(df) < 20:
            return False
        close = safe_get_values(df['Close'])
        mid = len(close) // 2
        pole_section = close[:mid]
        flag_section = close[mid:]
        if len(pole_section) < 5 or len(flag_section) < 5:
            return False
        pole_start = float(pole_section[0])
        pole_end = float(pole_section[-1])
        pole_gain = (pole_end - pole_start) / (pole_start + 0.0001)
        flag_slope = get_slope_normalized(flag_section)
        return pole_gain > 0.05 and abs(flag_slope) < 0.3
    except Exception:
        return False


def is_bull_pennant(df):
    try:
        if len(df) < 15:
            return False
        close = safe_get_values(df['Close'])
        highs = safe_get_values(df['High'])
        lows = safe_get_values(df['Low'])
        mid = len(close) // 2
        pole_section = close[:mid]
        if len(pole_section) < 3:
            return False
        pole_gain = (float(pole_section[-1]) - float(pole_section[0])) / (float(pole_section[0]) + 0.0001)
        pennant_highs = highs[mid:]
        pennant_lows = lows[mid:]
        if len(pennant_highs) < 3:
            return False
        high_slope = get_slope_normalized(pennant_highs)
        low_slope = get_slope_normalized(pennant_lows)
        return pole_gain > 0.05 and high_slope < 0.1 and low_slope > -0.1
    except Exception:
        return False


def is_rounding_bottom(df):
    try:
        if len(df) < 40:
            return False
        close = safe_get_values(df['Close'])
        min_idx = np.argmin(close)
        if min_idx < len(close) * 0.2 or min_idx > len(close) * 0.8:
            return False
        left_section = close[:min_idx]
        right_section = close[min_idx:]
        if len(left_section) < 5 or len(right_section) < 5:
            return False
        left_slope = get_slope_normalized(left_section)
        right_slope = get_slope_normalized(right_section)
        return left_slope < -0.005 and right_slope > 0.005
    except Exception:
        return False


def is_triple_bottom(df):
    try:
        if len(df) < 40:
            return False
        lows = safe_get_values(df['Low'])
        close = safe_get_values(df['Close'])
        section_len = len(lows) // 3
        if section_len < 5:
            return False
        low1 = float(np.min(lows[:section_len]))
        low2 = float(np.min(lows[section_len:section_len*2]))
        low3 = float(np.min(lows[section_len*2:]))
        avg_low = (low1 + low2 + low3) / 3
        similar_lows = (abs(low1 - avg_low) / (avg_low + 0.0001) < 0.05 and
                        abs(low2 - avg_low) / (avg_low + 0.0001) < 0.05 and
                        abs(low3 - avg_low) / (avg_low + 0.0001) < 0.05)
        above_lows = float(close[-1]) > max(low1, low2, low3) * 1.02
        return similar_lows and above_lows
    except Exception:
        return False


# ============================================================
# MOVING AVERAGE PATTERNS
# ============================================================

def is_golden_cross(df):
    try:
        if len(df) < 200:
            return False
        close = safe_get_values(df['Close'])
        ma50 = pd.Series(close).rolling(window=50).mean()
        ma200 = pd.Series(close).rolling(window=200).mean()
        current_golden = float(ma50.iloc[-1]) > float(ma200.iloc[-1])
        recent_values = ma50.iloc[-10:-1].values - ma200.iloc[-10:-1].values
        had_cross = any(v <= 0 for v in recent_values)
        return current_golden and had_cross
    except Exception:
        return False


def is_price_above_moving_averages(df):
    try:
        close = safe_get_values(df['Close'])
        if len(close) < 50:
            return False
        current_price = float(close[-1])
        ma20 = float(np.mean(close[-20:]))
        ma50 = float(np.mean(close[-50:]))
        return current_price > ma20 and current_price > ma50
    except Exception:
        return False


def is_ma_bullish_alignment(df):
    try:
        close = safe_get_values(df['Close'])
        if len(close) < 50:
            return False
        ma10 = float(np.mean(close[-10:]))
        ma20 = float(np.mean(close[-20:]))
        ma50 = float(np.mean(close[-50:]))
        return ma10 > ma20 > ma50
    except Exception:
        return False


def is_ema_crossover(df, short=9, long=21):
    try:
        if len(df) < long + 5:
            return False
        close = safe_get_values(df['Close'])
        close_series = pd.Series(close)
        ema_short = close_series.ewm(span=short, adjust=False).mean()
        ema_long = close_series.ewm(span=long, adjust=False).mean()
        current_bullish = float(ema_short.iloc[-1]) > float(ema_long.iloc[-1])
        recent_diff = ema_short.iloc[-5:-1].values - ema_long.iloc[-5:-1].values
        had_cross = any(d <= 0 for d in recent_diff)
        return current_bullish and had_cross
    except Exception:
        return False


# ============================================================
# MOMENTUM INDICATORS
# ============================================================

def is_macd_bullish(df):
    try:
        if len(df) < 35:
            return False
        close = safe_get_values(df['Close'])
        close_series = pd.Series(close)
        ema12 = close_series.ewm(span=12, adjust=False).mean()
        ema26 = close_series.ewm(span=26, adjust=False).mean()
        macd = ema12 - ema26
        signal = macd.ewm(span=9, adjust=False).mean()
        return float(macd.iloc[-1]) > float(signal.iloc[-1])
    except Exception:
        return False


def is_macd_crossover(df):
    try:
        if len(df) < 35:
            return False
        close = safe_get_values(df['Close'])
        close_series = pd.Series(close)
        ema12 = close_series.ewm(span=12, adjust=False).mean()
        ema26 = close_series.ewm(span=26, adjust=False).mean()
        macd = ema12 - ema26
        signal = macd.ewm(span=9, adjust=False).mean()
        current_bullish = float(macd.iloc[-1]) > float(signal.iloc[-1])
        recent_diff = macd.iloc[-5:-1].values - signal.iloc[-5:-1].values
        had_bearish = any(d <= 0 for d in recent_diff)
        return current_bullish and had_bearish
    except Exception:
        return False


def is_macd_histogram_rising(df):
    try:
        if len(df) < 35:
            return False
        close = safe_get_values(df['Close'])
        close_series = pd.Series(close)
        ema12 = close_series.ewm(span=12, adjust=False).mean()
        ema26 = close_series.ewm(span=26, adjust=False).mean()
        macd = ema12 - ema26
        signal = macd.ewm(span=9, adjust=False).mean()
        histogram = macd - signal
        h = histogram.iloc[-4:].values
        return h[-1] > h[-2] and h[-2] > h[-3]
    except Exception:
        return False


def is_rsi_bullish(df, period=14):
    try:
        if len(df) < period + 5:
            return False
        close = safe_get_values(df['Close'])
        delta = np.diff(close)
        gain = np.where(delta > 0, delta, 0)
        loss = np.where(delta < 0, -delta, 0)
        avg_gain = np.mean(gain[-period:])
        avg_loss = np.mean(loss[-period:])
        if avg_loss == 0:
            rsi = 100
        else:
            rs = avg_gain / avg_loss
            rsi = 100 - (100 / (1 + rs))
        return 45 <= rsi <= 75
    except Exception:
        return False


def is_rsi_breakout(df, period=14):
    try:
        if len(df) < period + 10:
            return False
        close = safe_get_values(df['Close'])
        def calculate_rsi(prices):
            delta = np.diff(prices)
            gain = np.where(delta > 0, delta, 0)
            loss = np.where(delta < 0, -delta, 0)
            avg_gain = np.mean(gain[-period:])
            avg_loss = np.mean(loss[-period:])
            if avg_loss == 0:
                return 100
            rs = avg_gain / avg_loss
            return 100 - (100 / (1 + rs))
        current_rsi = calculate_rsi(close)
        prev_rsi = calculate_rsi(close[:-5])
        return current_rsi > 50 and prev_rsi < 50
    except Exception:
        return False


def is_stochastic_bullish(df, k_period=14, d_period=3):
    try:
        if len(df) < k_period + d_period + 5:
            return False
        high = safe_get_values(df['High'])
        low = safe_get_values(df['Low'])
        close = safe_get_values(df['Close'])
        lowest_low = pd.Series(low).rolling(window=k_period).min()
        highest_high = pd.Series(high).rolling(window=k_period).max()
        k = 100 * (close - lowest_low.values) / (highest_high.values - lowest_low.values + 0.0001)
        d = pd.Series(k).rolling(window=d_period).mean()
        k_val = float(k[-1])
        d_val = float(d.iloc[-1])
        return k_val > d_val and k_val > 20 and k_val < 80
    except Exception:
        return False


# ============================================================
# TREND STRENGTH INDICATORS
# ============================================================

def is_adx_strong_uptrend(df, period=14):
    try:
        if len(df) < period * 2:
            return False
        high = safe_get_values(df['High'])
        low = safe_get_values(df['Low'])
        close = safe_get_values(df['Close'])
        tr1 = high[1:] - low[1:]
        tr2 = np.abs(high[1:] - close[:-1])
        tr3 = np.abs(low[1:] - close[:-1])
        tr = np.maximum(np.maximum(tr1, tr2), tr3)
        up_move = high[1:] - high[:-1]
        down_move = low[:-1] - low[1:]
        plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0)
        minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0)
        atr = pd.Series(tr).rolling(window=period).mean()
        plus_di = 100 * pd.Series(plus_dm).rolling(window=period).mean() / (atr + 0.0001)
        minus_di = 100 * pd.Series(minus_dm).rolling(window=period).mean() / (atr + 0.0001)
        return float(plus_di.iloc[-1]) > float(minus_di.iloc[-1])
    except Exception:
        return False


def is_higher_highs_higher_lows(df, periods=5):
    try:
        if len(df) < periods * 3:
            return False
        highs = safe_get_values(df['High'])
        lows = safe_get_values(df['Low'])
        recent_high_1 = float(np.max(highs[-periods:]))
        recent_high_2 = float(np.max(highs[-periods*2:-periods]))
        recent_low_1 = float(np.min(lows[-periods:]))
        recent_low_2 = float(np.min(lows[-periods*2:-periods]))
        return recent_high_1 >= recent_high_2 * 0.99 and recent_low_1 >= recent_low_2 * 0.99
    except Exception:
        return False


def is_parabolic_sar_bullish(df):
    try:
        if len(df) < 10:
            return False
        close = safe_get_values(df['Close'])
        low = safe_get_values(df['Low'])
        recent_low = float(np.min(low[-5:]))
        current_price = float(close[-1])
        return current_price > recent_low * 1.02
    except Exception:
        return False


# ============================================================
# VOLUME-BASED INDICATORS
# ============================================================

def is_volume_breakout(df):
    try:
        if len(df) < 25:
            return False
        close = safe_get_values(df['Close'])
        volume = safe_get_values(df['Volume'])
        high = safe_get_values(df['High'])
        avg_volume = float(np.mean(volume[-20:-1]))
        current_volume = float(volume[-1])
        prev_high = float(np.max(high[-15:-1]))
        current_close = float(close[-1])
        return current_close > prev_high and current_volume > avg_volume * 1.2
    except Exception:
        return False


def is_obv_rising(df, periods=10):
    try:
        if len(df) < periods + 5:
            return False
        close = safe_get_values(df['Close'])
        volume = safe_get_values(df['Volume'])
        obv = np.zeros(len(close))
        obv[0] = volume[0]
        for i in range(1, len(close)):
            if close[i] > close[i-1]:
                obv[i] = obv[i-1] + volume[i]
            elif close[i] < close[i-1]:
                obv[i] = obv[i-1] - volume[i]
            else:
                obv[i] = obv[i-1]
        return get_slope(obv[-periods:]) > 0
    except Exception:
        return False


def is_accumulation_distribution_bullish(df, periods=10):
    try:
        if len(df) < periods + 5:
            return False
        high = safe_get_values(df['High'])
        low = safe_get_values(df['Low'])
        close = safe_get_values(df['Close'])
        volume = safe_get_values(df['Volume'])
        hl_range = high - low + 0.0001
        mfm = ((close - low) - (high - close)) / hl_range
        mfv = mfm * volume
        ad_line = np.cumsum(mfv)
        return get_slope(ad_line[-periods:]) > 0
    except Exception:
        return False


def is_volume_price_trend_bullish(df, periods=10):
    try:
        if len(df) < periods + 5:
            return False
        close = safe_get_values(df['Close'])
        volume = safe_get_values(df['Volume'])
        vpt = np.zeros(len(close))
        for i in range(1, len(close)):
            if close[i-1] != 0:
                vpt[i] = vpt[i-1] + volume[i] * (close[i] - close[i-1]) / close[i-1]
            else:
                vpt[i] = vpt[i-1]
        return get_slope(vpt[-periods:]) > 0
    except Exception:
        return False


# ============================================================
# VOLATILITY-BASED PATTERNS
# ============================================================

def is_bollinger_squeeze_breakout(df, period=20, std_dev=2):
    try:
        if len(df) < period + 10:
            return False
        close = safe_get_values(df['Close'])
        close_series = pd.Series(close)
        sma = close_series.rolling(window=period).mean()
        std = close_series.rolling(window=period).std()
        upper_band = sma + (std * std_dev)
        return float(close[-1]) > float(upper_band.iloc[-1])
    except Exception:
        return False


def is_keltner_channel_breakout(df, ema_period=20, atr_period=10, multiplier=2):
    try:
        if len(df) < max(ema_period, atr_period) + 5:
            return False
        close = safe_get_values(df['Close'])
        high = safe_get_values(df['High'])
        low = safe_get_values(df['Low'])
        close_series = pd.Series(close)
        ema = close_series.ewm(span=ema_period, adjust=False).mean()
        tr = np.maximum(high[1:] - low[1:],
                        np.maximum(np.abs(high[1:] - close[:-1]),
                                   np.abs(low[1:] - close[:-1])))
        atr = float(np.mean(tr[-atr_period:]))
        upper_kc = float(ema.iloc[-1]) + multiplier * atr
        return float(close[-1]) > upper_kc
    except Exception:
        return False


def is_atr_expansion(df, period=14):
    try:
        if len(df) < period + 10:
            return False
        high = safe_get_values(df['High'])
        low = safe_get_values(df['Low'])
        close = safe_get_values(df['Close'])
        tr = np.maximum(high[1:] - low[1:],
                        np.maximum(np.abs(high[1:] - close[:-1]),
                                   np.abs(low[1:] - close[:-1])))
        current_atr = float(np.mean(tr[-period:]))
        prev_atr = float(np.mean(tr[-period-5:-5]))
        return current_atr > prev_atr and float(close[-1]) > float(close[-5])
    except Exception:
        return False


# ============================================================
# CANDLESTICK PATTERNS
# ============================================================

def is_bullish_engulfing(df):
    try:
        if len(df) < 3:
            return False
        open_p = safe_get_values(df['Open'])
        close_p = safe_get_values(df['Close'])
        prev_bearish = float(close_p[-2]) < float(open_p[-2])
        curr_bullish = float(close_p[-1]) > float(open_p[-1])
        engulfs = float(open_p[-1]) <= float(close_p[-2]) and float(close_p[-1]) >= float(open_p[-2])
        return prev_bearish and curr_bullish and engulfs
    except Exception:
        return False


def is_morning_star(df):
    try:
        if len(df) < 4:
            return False
        open_p = safe_get_values(df['Open'])
        close_p = safe_get_values(df['Close'])
        first_bearish = float(close_p[-3]) < float(open_p[-3])
        first_body = abs(float(close_p[-3]) - float(open_p[-3]))
        second_body = abs(float(close_p[-2]) - float(open_p[-2]))
        small_body = second_body < first_body * 0.5
        third_bullish = float(close_p[-1]) > float(open_p[-1])
        return first_bearish and small_body and third_bullish
    except Exception:
        return False


def is_hammer(df):
    try:
        if len(df) < 5:
            return False
        open_p = safe_get_values(df['Open'])
        close_p = safe_get_values(df['Close'])
        high_p = safe_get_values(df['High'])
        low_p = safe_get_values(df['Low'])
        body = abs(float(close_p[-1]) - float(open_p[-1]))
        candle_range = float(high_p[-1]) - float(low_p[-1])
        if candle_range == 0:
            return False
        lower_shadow = min(float(open_p[-1]), float(close_p[-1])) - float(low_p[-1])
        upper_shadow = float(high_p[-1]) - max(float(open_p[-1]), float(close_p[-1]))
        return body < candle_range * 0.35 and lower_shadow > body * 1.5 and upper_shadow < body
    except Exception:
        return False


def is_three_white_soldiers(df):
    try:
        if len(df) < 4:
            return False
        open_p = safe_get_values(df['Open'])
        close_p = safe_get_values(df['Close'])
        all_bullish = (float(close_p[-3]) > float(open_p[-3]) and
                       float(close_p[-2]) > float(open_p[-2]) and
                       float(close_p[-1]) > float(open_p[-1]))
        ascending = float(close_p[-1]) > float(close_p[-2]) > float(close_p[-3])
        return all_bullish and ascending
    except Exception:
        return False


def is_bullish_harami(df):
    try:
        if len(df) < 3:
            return False
        open_p = safe_get_values(df['Open'])
        close_p = safe_get_values(df['Close'])
        first_bearish = float(close_p[-2]) < float(open_p[-2])
        second_bullish = float(close_p[-1]) > float(open_p[-1])
        contained = (float(open_p[-1]) >= float(close_p[-2]) and
                     float(close_p[-1]) <= float(open_p[-2]))
        return first_bearish and second_bullish and contained
    except Exception:
        return False


def is_piercing_line(df):
    try:
        if len(df) < 3:
            return False
        open_p = safe_get_values(df['Open'])
        close_p = safe_get_values(df['Close'])
        first_bearish = float(close_p[-2]) < float(open_p[-2])
        second_bullish = float(close_p[-1]) > float(open_p[-1])
        gaps_down = float(open_p[-1]) < float(close_p[-2])
        mid_point = (float(open_p[-2]) + float(close_p[-2])) / 2
        closes_above_mid = float(close_p[-1]) > mid_point
        return first_bearish and second_bullish and (gaps_down or closes_above_mid)
    except Exception:
        return False


# ============================================================
# BREAKOUT PATTERNS
# ============================================================

def is_52_week_high_breakout(df):
    try:
        if len(df) < 200:
            return False
        high = safe_get_values(df['High'])
        close = safe_get_values(df['Close'])
        lookback = min(252, len(high))
        prev_high = float(np.max(high[-lookback:-5]))
        # 真突破：收市價高過之前一年高位（唔計最近 5 日），同 StockScope 版一致
        return float(close[-1]) > prev_high
    except Exception:
        return False


def is_consolidation_breakout(df, period=15):
    try:
        if len(df) < period + 5:
            return False
        high = safe_get_values(df['High'])
        close = safe_get_values(df['Close'])
        consol_high = float(np.max(high[-period:-3]))
        return float(close[-1]) > consol_high
    except Exception:
        return False


def is_pullback_to_support(df):
    try:
        if len(df) < 30:
            return False
        close = safe_get_values(df['Close'])
        uptrend = float(close[-1]) > float(close[-30])
        ma20 = float(np.mean(close[-20:]))
        near_support = float(close[-1]) >= ma20 * 0.97 and float(close[-1]) <= ma20 * 1.03
        return uptrend and near_support
    except Exception:
        return False


# ============================================================
# PATTERN SCANNER
# ============================================================

def scan_patterns(symbols):
    matches = {}
    total = len(symbols)
    error_count = 0

    for i, symbol in enumerate(symbols):
        print(f"🔎 Scanning {symbol} ({i+1}/{total})...", end='\r')
        try:
            df = yf.download(symbol, period="1y", interval="1d", progress=False, auto_adjust=True)
            if df.empty:
                if DEBUG:
                    print(f"\n   ⚠️ {symbol}: No data returned")
                continue
            df = process_dataframe(df)
            if df is None:
                if DEBUG:
                    print(f"\n   ⚠️ {symbol}: Data processing failed")
                continue
            if len(df) < 10:
                if DEBUG:
                    print(f"\n   ⚠️ {symbol}: Insufficient data ({len(df)} rows)")
                continue

            detected = []
            if is_uptrend(df): detected.append('Uptrend')
            if is_price_rising(df): detected.append('Price Rising')
            if is_above_20ma(df): detected.append('Above 20 MA')
            if is_above_50ma(df): detected.append('Above 50 MA')
            if is_positive_momentum(df): detected.append('Positive Momentum')
            if is_ascending_triangle(df): detected.append('Triangle Ascending')
            if is_horizontal_breakout(df): detected.append('Horizontal S/R Breakout')
            if is_wedge_up(df): detected.append('Wedge Up')
            if is_channel_up(df): detected.append('Channel Up')
            if is_cup_and_handle(df): detected.append('Cup and Handle')
            if is_double_bottom(df): detected.append('Double Bottom')
            if is_inverse_head_and_shoulders(df): detected.append('Inverse Head and Shoulders')
            if is_bull_flag(df): detected.append('Bull Flag')
            if is_bull_pennant(df): detected.append('Bull Pennant')
            if is_rounding_bottom(df): detected.append('Rounding Bottom')
            if is_triple_bottom(df): detected.append('Triple Bottom')
            if is_golden_cross(df): detected.append('Golden Cross')
            if is_price_above_moving_averages(df): detected.append('Price Above MAs')
            if is_ma_bullish_alignment(df): detected.append('MA Bullish Alignment')
            if is_ema_crossover(df): detected.append('EMA Crossover')
            if is_macd_bullish(df): detected.append('MACD Bullish')
            if is_macd_crossover(df): detected.append('MACD Crossover')
            if is_macd_histogram_rising(df): detected.append('MACD Histogram Rising')
            if is_rsi_bullish(df): detected.append('RSI Bullish')
            if is_rsi_breakout(df): detected.append('RSI Breakout')
            if is_stochastic_bullish(df): detected.append('Stochastic Bullish')
            if is_adx_strong_uptrend(df): detected.append('ADX Strong Uptrend')
            if is_higher_highs_higher_lows(df): detected.append('Higher Highs Higher Lows')
            if is_parabolic_sar_bullish(df): detected.append('Parabolic SAR Bullish')
            if is_volume_breakout(df): detected.append('Volume Breakout')
            if is_obv_rising(df): detected.append('OBV Rising')
            if is_accumulation_distribution_bullish(df): detected.append('A/D Bullish')
            if is_volume_price_trend_bullish(df): detected.append('VPT Bullish')
            if is_bollinger_squeeze_breakout(df): detected.append('Bollinger Squeeze Breakout')
            if is_keltner_channel_breakout(df): detected.append('Keltner Breakout')
            if is_atr_expansion(df): detected.append('ATR Expansion')
            if is_bullish_engulfing(df): detected.append('Bullish Engulfing')
            if is_morning_star(df): detected.append('Morning Star')
            if is_hammer(df): detected.append('Hammer')
            if is_three_white_soldiers(df): detected.append('Three White Soldiers')
            if is_bullish_harami(df): detected.append('Bullish Harami')
            if is_piercing_line(df): detected.append('Piercing Line')
            if is_52_week_high_breakout(df): detected.append('52-Week High Breakout')
            if is_consolidation_breakout(df): detected.append('Consolidation Breakout')
            if is_pullback_to_support(df): detected.append('Pullback to Support')

            if detected:
                matches[symbol] = detected
                if DEBUG:
                    print(f"\n   ✅ {symbol}: Found {len(detected)} patterns")

        except Exception as e:
            error_count += 1
            if DEBUG:
                print(f"\n   ❌ {symbol}: Error - {str(e)[:50]}")
            pass

    print(f"\n✅ Scan complete. Errors: {error_count}                            ")
    return matches


# ============================================================
# CANDLESTICK CHART GENERATION  ← UPDATED
# ============================================================

def generate_candlestick_chart(symbol, period="90d", interval="1d"):
    """
    Generates a professional candlestick price chart with MA overlays
    and a volume bar subplot for Japanese stocks.
    """
    try:
        df = yf.download(symbol, period=period, interval=interval,
                         progress=False, auto_adjust=True)
        if df.empty:
            return None

        df = process_dataframe(df)
        if df is None or 'Close' not in df.columns:
            return None

        # ── Extract arrays ──────────────────────────────────────────
        open_  = safe_get_values(df['Open'])
        high   = safe_get_values(df['High'])
        low    = safe_get_values(df['Low'])
        close  = safe_get_values(df['Close'])
        volume = safe_get_values(df['Volume'])
        n      = len(close)

        if n < 20:
            return None

        # ── Moving averages ─────────────────────────────────────────
        ma20 = pd.Series(close).rolling(20).mean().values
        ma50 = pd.Series(close).rolling(min(50, n)).mean().values

        # ── x positions (integer bar index) ─────────────────────────
        x = np.arange(n)

        # ── Colours ─────────────────────────────────────────────────
        BULL_BODY   = '#26a69a'   # teal  (close > open)
        BEAR_BODY   = '#ef5350'   # red   (close < open)
        BULL_WICK   = '#26a69a'
        BEAR_WICK   = '#ef5350'
        DOJI_COLOR  = '#888888'
        VOL_BULL    = '#26a69a'
        VOL_BEAR    = '#ef5350'
        MA20_COLOR  = '#FF9800'
        MA50_COLOR  = '#42A5F5'
        BG_COLOR    = '#131722'   # dark background (TradingView-style)
        GRID_COLOR  = '#1e2530'
        TEXT_COLOR  = '#d1d4dc'

        # ── Figure: 2 rows (price + volume), shared x ───────────────
        fig, (ax_c, ax_v) = plt.subplots(
            2, 1,
            figsize=(9, 5.5),
            dpi=150,
            gridspec_kw={'height_ratios': [3, 1], 'hspace': 0.04},
            sharex=True
        )

        # ── Dark background ─────────────────────────────────────────
        fig.patch.set_facecolor(BG_COLOR)
        for ax in (ax_c, ax_v):
            ax.set_facecolor(BG_COLOR)
            ax.tick_params(colors=TEXT_COLOR, labelsize=7)
            ax.yaxis.label.set_color(TEXT_COLOR)
            for spine in ax.spines.values():
                spine.set_edgecolor(GRID_COLOR)
            ax.grid(True, color=GRID_COLOR, linewidth=0.5, linestyle='-')

        # ── Candle width ─────────────────────────────────────────────
        candle_w = 0.6          # body width
        wick_lw  = 0.9          # wick line-width

        # ── Draw each candle ─────────────────────────────────────────
        for i in x:
            o, h_, l_, c_ = float(open_[i]), float(high[i]), float(low[i]), float(close[i])

            if c_ > o:
                body_col = BULL_BODY
                wick_col = BULL_WICK
            elif c_ < o:
                body_col = BEAR_BODY
                wick_col = BEAR_WICK
            else:
                body_col = DOJI_COLOR
                wick_col = DOJI_COLOR

            # Wick (high-low line)
            ax_c.plot([i, i], [l_, h_], color=wick_col, linewidth=wick_lw, zorder=2)

            # Body rectangle
            body_bottom = min(o, c_)
            body_height = abs(c_ - o) if abs(c_ - o) > 0 else (h_ - l_) * 0.02
            rect = plt.Rectangle(
                (i - candle_w / 2, body_bottom),
                candle_w,
                body_height,
                color=body_col,
                zorder=3
            )
            ax_c.add_patch(rect)

        # ── MA overlays ──────────────────────────────────────────────
        ax_c.plot(x, ma20, color=MA20_COLOR, linewidth=1.2,
                  linestyle='--', label='MA20', zorder=4)
        if n >= 50:
            ax_c.plot(x, ma50, color=MA50_COLOR, linewidth=1.2,
                      linestyle='--', label='MA50', zorder=4)

        # ── Price chart decorations ───────────────────────────────────
        company_name = japan_company_names.get(symbol, '')
        title = f'{symbol}  {company_name}' if company_name else symbol
        ax_c.set_title(title, color=TEXT_COLOR, fontsize=10,
                       fontweight='bold', pad=6, loc='left')

        ax_c.set_xlim(-1, n)
        ax_c.set_ylabel('Price (JPY)', color=TEXT_COLOR, fontsize=8)
        ax_c.tick_params(axis='x', which='both', labelbottom=False)

        # Legend (top-left, small)
        leg = ax_c.legend(loc='upper left', fontsize=7, frameon=True,
                          facecolor='#1e2530', edgecolor='#333', labelcolor=TEXT_COLOR)

        # ── Volume bars ───────────────────────────────────────────────
        vol_colors = [VOL_BULL if float(close[i]) >= float(open_[i])
                      else VOL_BEAR for i in range(n)]
        ax_v.bar(x, volume, width=candle_w, color=vol_colors, alpha=0.75, zorder=3)
        ax_v.set_ylabel('Volume', color=TEXT_COLOR, fontsize=7)
        ax_v.set_xlim(-1, n)

        # ── X-axis: show a few date labels ───────────────────────────
        if hasattr(df.index, 'strftime'):
            tick_step = max(1, n // 8)
            tick_positions = list(range(0, n, tick_step))
            tick_labels = [df.index[i].strftime('%m/%d') for i in tick_positions]
            ax_v.set_xticks(tick_positions)
            ax_v.set_xticklabels(tick_labels, rotation=30,
                                 ha='right', fontsize=6, color=TEXT_COLOR)

        plt.tight_layout(pad=0.5)

        # ── Encode to base64 ─────────────────────────────────────────
        buf = BytesIO()
        fig.savefig(buf, format='png', facecolor=BG_COLOR)
        plt.close(fig)
        buf.seek(0)
        encoded = base64.b64encode(buf.read()).decode('utf-8')
        return f"data:image/png;base64,{encoded}"

    except Exception as e:
        if DEBUG:
            print(f"\n   └─ ⚠️  Candlestick chart failed for {symbol}: {e}")
        return None


def generate_macd_chart(symbol, period="90d", interval="1d"):
    """Generates a MACD (12, 26, 9) chart matching the dark theme."""
    try:
        df = yf.download(symbol, period=period, interval=interval,
                         progress=False, auto_adjust=True)
        if df.empty:
            return None

        df = process_dataframe(df)
        if df is None or 'Close' not in df.columns:
            return None

        close = safe_get_values(df['Close'])
        if len(close) < 35:
            return None

        close_series  = pd.Series(close)
        ema12          = close_series.ewm(span=12, adjust=False).mean()
        ema26          = close_series.ewm(span=26, adjust=False).mean()
        macd_series    = ema12 - ema26
        signal_series  = macd_series.ewm(span=9, adjust=False).mean()
        hist_series    = (macd_series - signal_series).dropna()

        if len(hist_series) == 0:
            return None

        x           = np.arange(len(hist_series))
        y           = hist_series.values
        macd_vals   = macd_series.iloc[-len(hist_series):].values
        signal_vals = signal_series.iloc[-len(hist_series):].values

        # ── Dark theme colours ───────────────────────────────────────
        BG_COLOR   = '#131722'
        GRID_COLOR = '#1e2530'
        TEXT_COLOR = '#d1d4dc'
        BULL_COLOR = '#26a69a'
        BEAR_COLOR = '#ef5350'
        MACD_COLOR = '#42A5F5'
        SIG_COLOR  = '#FF9800'

        fig, ax = plt.subplots(figsize=(9, 2.5), dpi=150)
        fig.patch.set_facecolor(BG_COLOR)
        ax.set_facecolor(BG_COLOR)
        ax.tick_params(colors=TEXT_COLOR, labelsize=7)
        for spine in ax.spines.values():
            spine.set_edgecolor(GRID_COLOR)
        ax.grid(True, color=GRID_COLOR, linewidth=0.5)

        # Histogram bars
        colors = [BULL_COLOR if v >= 0 else BEAR_COLOR for v in y]
        ax.bar(x, y, color=colors, alpha=0.65, width=0.8, zorder=3)

        # MACD & Signal lines
        ax.plot(x, macd_vals,   color=MACD_COLOR, linewidth=1.4,
                label='MACD',   zorder=4)
        ax.plot(x, signal_vals, color=SIG_COLOR,  linewidth=1.2,
                label='Signal', zorder=4)
        ax.axhline(0, color='#555', linewidth=0.8)

        ax.legend(loc='upper left', fontsize=7, frameon=True,
                  facecolor='#1e2530', edgecolor='#333', labelcolor=TEXT_COLOR)
        ax.set_ylabel('MACD', color=TEXT_COLOR, fontsize=8)
        ax.tick_params(axis='x', which='both', labelbottom=False)

        plt.tight_layout(pad=0.5)
        buf = BytesIO()
        fig.savefig(buf, format='png', facecolor=BG_COLOR)
        plt.close(fig)
        buf.seek(0)
        encoded = base64.b64encode(buf.read()).decode('utf-8')
        return f"data:image/png;base64,{encoded}"

    except Exception as e:
        if DEBUG:
            print(f"\n   └─ ⚠️  MACD chart failed for {symbol}: {e}")
        return None


# ============================================================
# HTML REPORT GENERATOR WITH SEARCH FUNCTIONALITY
# ============================================================

def create_html_report(matches_data, total_scanned, min_patterns):
    """Generates a single HTML file from the scan results."""

    html_template = """
<!DOCTYPE html>
<html lang="ja">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>日本株 技術形態スキャン結果 (Japan Stock Pattern Scan)</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI",
                         "Hiragino Kaku Gothic ProN", "Microsoft JhengHei",
                         Meiryo, sans-serif;
            background-color: #0d1117;
            color: #c9d1d9;
            margin: 0;
            padding: 20px;
        }}
        h1 {{
            text-align: center;
            color: #e6edf3;
            margin-bottom: 4px;
        }}
        h2.subtitle {{
            text-align: center;
            color: #8b949e;
            font-weight: normal;
            margin-top: 4px;
        }}
        p.gen-date {{
            text-align: center;
            color: #8b949e;
            font-size: 0.85em;
        }}

        /* ── Summary box ── */
        .summary {{
            text-align: center;
            margin: 20px auto;
            padding: 15px 20px;
            background-color: #161b22;
            border: 1px solid #30363d;
            border-radius: 8px;
            max-width: 820px;
        }}
        .summary h3 {{ margin: 0 0 10px; color: #e6edf3; }}
        .filter-note {{
            background-color: #1f2937;
            color: #fbbf24;
            padding: 8px 14px;
            border-radius: 5px;
            margin: 10px 0;
            font-size: 0.88em;
        }}
        .pattern-legend {{
            display: flex;
            flex-wrap: wrap;
            justify-content: center;
            gap: 8px;
            margin-top: 10px;
        }}
        .legend-item {{
            background-color: #1f2937;
            padding: 4px 10px;
            border-radius: 15px;
            font-size: 0.78em;
            color: #60a5fa;
            border: 1px solid #374151;
        }}

        /* ── Search ── */
        .search-container {{
            max-width: 620px;
            margin: 20px auto;
            padding: 0 20px;
        }}
        .search-wrapper {{
            position: relative;
            display: flex;
            align-items: center;
        }}
        .search-icon {{
            position: absolute;
            left: 15px;
            color: #8b949e;
            font-size: 17px;
            pointer-events: none;
        }}
        #searchInput {{
            width: 100%;
            padding: 13px 44px;
            font-size: 15px;
            border: 1px solid #30363d;
            border-radius: 25px;
            background-color: #161b22;
            color: #c9d1d9;
            outline: none;
            transition: border-color 0.25s;
            box-shadow: 0 2px 6px rgba(0,0,0,0.4);
        }}
        #searchInput:focus {{ border-color: #58a6ff; }}
        #searchInput::placeholder {{ color: #484f58; }}
        .clear-btn {{
            position: absolute;
            right: 14px;
            background: none;
            border: none;
            color: #8b949e;
            font-size: 17px;
            cursor: pointer;
            display: none;
            padding: 4px;
        }}
        .clear-btn:hover {{ color: #c9d1d9; }}
        .search-results-info {{
            text-align: center;
            margin: 8px 0;
            color: #8b949e;
            font-size: 0.85em;
        }}
        .search-results-info .count {{ font-weight: bold; color: #58a6ff; }}
        .search-hint {{
            text-align: center;
            color: #484f58;
            font-size: 0.77em;
            margin-top: 6px;
        }}
        .search-hint kbd {{
            background-color: #21262d;
            border: 1px solid #30363d;
            border-radius: 3px;
            padding: 1px 5px;
            font-family: monospace;
            font-size: 0.9em;
            color: #c9d1d9;
        }}
        .no-results-message {{
            text-align: center;
            padding: 40px;
            color: #8b949e;
            font-size: 1.05em;
            display: none;
        }}
        .no-results-message.visible {{ display: block; }}

        /* ── Cards ── */
        .container {{
            display: flex;
            flex-wrap: wrap;
            justify-content: center;
            gap: 22px;
        }}
        .card {{
            background-color: #161b22;
            border: 1px solid #30363d;
            border-radius: 10px;
            overflow: hidden;
            width: 700px;
            display: flex;
            flex-direction: column;
            box-shadow: 0 4px 12px rgba(0,0,0,0.5);
            transition: box-shadow 0.2s;
        }}
        .card:hover {{ box-shadow: 0 6px 20px rgba(0,0,0,0.7); }}
        .card.hidden {{ display: none !important; }}

        .card-header {{
            padding: 12px 16px;
            border-bottom: 1px solid #30363d;
            display: flex;
            justify-content: space-between;
            align-items: center;
            background-color: #1c2128;
        }}
        .card-header h2 {{
            margin: 0;
            font-size: 1.15em;
            display: flex;
            align-items: center;
            gap: 10px;
        }}
        .card-header a {{
            text-decoration: none;
            color: #58a6ff;
        }}
        .card-header a:hover {{ text-decoration: underline; }}
        .company-name {{
            font-size: 0.9em;
            color: #c9d1d9;
            font-weight: normal;
            background-color: #1f2937;
            padding: 3px 10px;
            border-radius: 4px;
            border: 1px solid #374151;
        }}
        .pattern-count {{
            background-color: #238636;
            color: #fff;
            padding: 4px 12px;
            border-radius: 15px;
            font-size: 0.82em;
            font-weight: bold;
        }}
        .pattern-count.high      {{ background-color: #1158c7; }}
        .pattern-count.very-high {{ background-color: #6e40c9; }}

        .card-patterns {{
            margin: 0;
            padding: 10px 14px;
            background-color: #0d1117;
            font-size: 0.85em;
            color: #8b949e;
            line-height: 1.9;
            border-bottom: 1px solid #30363d;
        }}
        .pattern-tag {{
            display: inline-block;
            background-color: #1f2937;
            color: #a7f3d0;
            padding: 2px 9px;
            border-radius: 4px;
            margin: 2px;
            font-size: 0.82em;
            border: 1px solid #065f46;
        }}
        .pattern-tag.trend   {{ background-color: #1e3a5f; color: #93c5fd; border-color: #1d4ed8; }}
        .pattern-tag.momentum{{ background-color: #3b2000; color: #fcd34d; border-color: #92400e; }}
        .pattern-tag.volume  {{ background-color: #3b0764; color: #d8b4fe; border-color: #6d28d9; }}
        .pattern-tag.breakout{{ background-color: #3b0000; color: #fca5a5; border-color: #991b1b; }}

        .card-subtitle {{
            margin: 0;
            padding: 7px 14px;
            background-color: #1c2128;
            border-top: 1px solid #30363d;
            font-size: 0.82em;
            color: #8b949e;
            font-weight: 600;
            letter-spacing: 0.03em;
        }}
        .card-chart {{
            flex-grow: 1;
            display: flex;
            align-items: center;
            justify-content: center;
            background-color: #131722;
        }}
        .card-chart img {{
            display: block;
            width: 100%;
            height: auto;
        }}
        .chart-error {{
            width: 100%;
            padding: 18px;
            text-align: center;
            color: #484f58;
            font-size: 0.88em;
        }}
        .chart-error a {{ color: #58a6ff; }}
        .no-results {{
            text-align: center;
            padding: 40px;
            color: #8b949e;
            font-size: 1.1em;
        }}

        @media (max-width: 740px) {{
            .card {{ width: 100%; margin: 0 8px; }}
            .search-container {{ padding: 0 8px; }}
        }}
    </style>
</head>
<body>
    <h1>🇯🇵 日本株 技術形態スキャン結果</h1>
    <div style="background:#fff3cd;color:#856404;border:1px solid #ffeaa7;border-radius:8px;padding:12px 16px;margin:14px auto;max-width:900px;text-align:center;font-size:15px">⚠️ 此頁由舊版掃描程式生成，形態定義同數字可能同 StockScope 有出入，請以 <a href="stockscope-jp/" style="color:#856404;font-weight:700">日股 StockScope</a> 為準。</div>
    <h2 class="subtitle">Japan Stock Technical Pattern Scan Report</h2>
    <p class="gen-date">Generated on: {generation_date}</p>

    <div class="summary">
        <h3>📈 スキャン概要 (Scan Summary)</h3>
        <p>スキャンした銘柄数 / Total stocks scanned: <strong>{total_scanned}</strong></p>
        <div class="filter-note">
            🔍 フィルター / Filter:
            <strong>{min_patterns} 個以上</strong> のパターンを持つ銘柄のみ表示 &nbsp;|&nbsp;
            Only stocks with <strong>{min_patterns}+ patterns</strong>
        </div>
        <p>条件を満たす銘柄数 / Stocks meeting criteria: <strong>{total_matches}</strong></p>
        <div class="pattern-legend">
            <span class="legend-item">📊 チャートパターン</span>
            <span class="legend-item">📈 移動平均 MA</span>
            <span class="legend-item">⚡ モメンタム</span>
            <span class="legend-item">📊 出来高 Volume</span>
            <span class="legend-item">🕯️ ローソク足</span>
            <span class="legend-item">🚀 ブレイクアウト</span>
        </div>
    </div>

    <!-- Search -->
    <div class="search-container">
        <div class="search-wrapper">
            <span class="search-icon">🔍</span>
            <input type="text" id="searchInput"
                   placeholder="搜尋股票代碼或公司名稱 / Search stock code or company..."
                   autocomplete="off">
            <button class="clear-btn" id="clearBtn" onclick="clearSearch()">✕</button>
        </div>
        <div class="search-results-info" id="searchResultsInfo">
            顯示 <span class="count" id="visibleCount">{total_matches}</span>
            / {total_matches} 支股票
        </div>
        <div class="search-hint">
            <kbd>/</kbd> 快速搜尋 &nbsp;|&nbsp; <kbd>Esc</kbd> 清除
        </div>
    </div>

    <div class="no-results-message" id="noResultsMessage">
        😕 找不到符合的股票<br>
        <small>No matching stocks found.</small>
    </div>

    <div class="container" id="cardsContainer">
        {content}
    </div>

    <script>
        const searchInput    = document.getElementById('searchInput');
        const clearBtn       = document.getElementById('clearBtn');
        const cardsContainer = document.getElementById('cardsContainer');
        const visibleCountEl = document.getElementById('visibleCount');
        const noResultsMsg   = document.getElementById('noResultsMessage');

        function debounce(fn, ms) {{
            let t;
            return (...a) => {{ clearTimeout(t); t = setTimeout(() => fn(...a), ms); }};
        }}

        function performSearch() {{
            const q = searchInput.value.toLowerCase().trim();
            clearBtn.style.display = q ? 'block' : 'none';
            let visible = 0;
            cardsContainer.querySelectorAll('.card').forEach(card => {{
                const match =
                    !q ||
                    card.dataset.symbol.toLowerCase().includes(q)  ||
                    card.dataset.company.toLowerCase().includes(q) ||
                    card.dataset.patterns.toLowerCase().includes(q);
                card.classList.toggle('hidden', !match);
                if (match) visible++;
            }});
            visibleCountEl.textContent = visible;
            noResultsMsg.classList.toggle('visible', visible === 0 && q !== '');
        }}

        function clearSearch() {{
            searchInput.value = '';
            performSearch();
            searchInput.focus();
        }}

        searchInput.addEventListener('input', debounce(performSearch, 150));
        document.addEventListener('keydown', e => {{
            if (e.key === '/' && document.activeElement !== searchInput) {{
                e.preventDefault(); searchInput.focus(); searchInput.select();
            }}
            if (e.key === 'Escape' && document.activeElement === searchInput) {{
                searchInput.value ? clearSearch() : searchInput.blur();
            }}
        }});
        searchInput.addEventListener('keydown', e => {{
            if (e.key === 'Enter') e.preventDefault();
        }});
    </script>
</body>
</html>
"""

    card_template = """
    <div class="card"
         data-symbol="{symbol}"
         data-company="{company_name}"
         data-patterns="{patterns_text}">
        <div class="card-header">
            <h2>
                <a href="{url}" target="_blank">{symbol}</a>
                <span class="company-name">{company_name}</span>
            </h2>
            <span class="pattern-count {count_class}">{pattern_count} 個形態</span>
        </div>
        <div class="card-patterns">
            🕯️ <strong>檢測到的形態 (Detected Patterns):</strong><br>
            {pattern_tags}
        </div>
        <p class="card-subtitle">📊 蠟燭圖 Candlestick Chart (90 Days)</p>
        <div class="card-chart">
            {price_chart_html}
        </div>
        <p class="card-subtitle">📉 MACD (12, 26, 9)</p>
        <div class="card-chart">
            {macd_chart_html}
        </div>
    </div>
    """

    trend_patterns   = ['Uptrend','Price Rising','Above 20 MA','Above 50 MA',
                        'Positive Momentum','Golden Cross','Price Above MAs',
                        'MA Bullish Alignment','EMA Crossover',
                        'ADX Strong Uptrend','Higher Highs Higher Lows','Parabolic SAR Bullish']
    momentum_patterns= ['MACD Bullish','MACD Crossover','MACD Histogram Rising',
                        'RSI Bullish','RSI Breakout','Stochastic Bullish']
    volume_patterns  = ['Volume Breakout','OBV Rising','A/D Bullish','VPT Bullish']
    breakout_patterns= ['52-Week High Breakout','Consolidation Breakout',
                        'Pullback to Support','Horizontal S/R Breakout',
                        'Bollinger Squeeze Breakout','Keltner Breakout']

    content_html = ""

    if not matches_data:
        content_html = ('<div class="no-results">'
                        '❌ 沒有符合條件的股票 (No stocks meet the criteria)'
                        '</div>')
    else:
        for item in matches_data:
            if item.get('price_chart_base64'):
                price_chart_html = (
                    f'<img src="{item["price_chart_base64"]}" '
                    f'alt="Candlestick Chart for {item["symbol_display"]}">'
                )
            else:
                price_chart_html = (
                    f'<div class="chart-error">'
                    f'無法載入蠟燭圖 / Could not load candlestick chart. '
                    f'<a href="{item["url"]}" target="_blank">Yahoo Finance で確認</a>'
                    f'</div>'
                )

            if item.get('macd_base64'):
                macd_chart_html = (
                    f'<img src="{item["macd_base64"]}" '
                    f'alt="MACD for {item["symbol_display"]}">'
                )
            else:
                macd_chart_html = (
                    '<div class="chart-error">'
                    '無法生成MACD / Could not generate MACD.'
                    '</div>'
                )

            patterns = item['patterns']
            pattern_tags = ''
            for p in patterns:
                cn = pattern_names.get(p, p)
                if p in trend_patterns:
                    css = 'trend'
                elif p in momentum_patterns:
                    css = 'momentum'
                elif p in volume_patterns:
                    css = 'volume'
                elif p in breakout_patterns:
                    css = 'breakout'
                else:
                    css = ''
                pattern_tags += f'<span class="pattern-tag {css}">{cn}</span>'

            cnt = len(patterns)
            count_class = 'very-high' if cnt >= 20 else ('high' if cnt >= 15 else '')

            patterns_text = (' '.join(patterns) + ' ' +
                             ' '.join(pattern_names.get(p, '') for p in patterns))

            content_html += card_template.format(
                symbol        = item['symbol_display'],
                company_name  = item['company_name'],
                url           = item['url'],
                pattern_count = cnt,
                count_class   = count_class,
                pattern_tags  = pattern_tags,
                patterns_text = patterns_text,
                price_chart_html = price_chart_html,
                macd_chart_html  = macd_chart_html,
            )

    generation_date = time.strftime("%Y-%m-%d %H:%M:%S")
    final_html = html_template.format(
        generation_date = generation_date,
        content         = content_html,
        total_scanned   = total_scanned,
        total_matches   = len(matches_data),
        min_patterns    = min_patterns,
    )

    final_html = _apply_redirect(final_html, "pattern_scan_report_1.html")
    with open(html_output_file, 'w', encoding='utf-8') as f:
        f.write(final_html)

    print(f"\n✅ HTML report generated: {html_output_file}")
    return html_output_file


# ============================================================
# MAIN EXECUTION
# ============================================================

if __name__ == '__main__':
    japan_stocks = [
    "7201.T", "7011.T", "8306.T", "6723.T", "7267.T", "9501.T", "6501.T", "7203.T",
    "4755.T", "4689.T", "9107.T", "8604.T", "9984.T", "6857.T", "8058.T", "8411.T",
    "5020.T", "6525.T", "6752.T", "8308.T", "8031.T", "8801.T", "9434.T", "6503.T",
    "8316.T", "7182.T", "3382.T", "6098.T", "6981.T", "6902.T", "6178.T", "8725.T",
    "7269.T", "3407.T", "6702.T", "6594.T", "6920.T", "8766.T", "8035.T", "8002.T",
    "4063.T", "8601.T", "1605.T", "6301.T", "7272.T", "8802.T", "2413.T", "5019.T",
    "4503.T", "4901.T", "9101.T", "9433.T", "6146.T", "6971.T", "3099.T", "5401.T",
    "7751.T", "2914.T", "7270.T", "9104.T", "6758.T", "6954.T", "4188.T", "4661.T",
    "4612.T", "7733.T", "9020.T", "8593.T", "9201.T", "8410.T", "4502.T", "6326.T",
    "9503.T", "4568.T", "2801.T", "8630.T", "7974.T", "6762.T", "8053.T", "8750.T",
    "7202.T", "4911.T", "8591.T", "8001.T", "5802.T", "9021.T", "8309.T",
    "4519.T", "9064.T", "3659.T", "8233.T", "4307.T", "9143.T", "6383.T", "9022.T",
    "2503.T", "7735.T", "7832.T", "1928.T", "8015.T", "9502.T", "9202.T", "9697.T",
    "8267.T", "1925.T", "7731.T", "5108.T", "2502.T", "9005.T", "7259.T", "8697.T",
    "6869.T", "4452.T", "9531.T", "6506.T", "9983.T", "7532.T", "3003.T", "2802.T",
    "9007.T", "9843.T", "6701.T", "4091.T", "6479.T", "4523.T", "8795.T", "4578.T",
    "5332.T", "6504.T", "8830.T", "4528.T", "7741.T", "2212.T", "4507.T", "6367.T",
    "8113.T", "9532.T", "1812.T", "2269.T", "4151.T", "4324.T", "2002.T", "9009.T",
    "2897.T", "4684.T", "6861.T", "4768.T", "6988.T", "7912.T", "2587.T",
    "9735.T", "2229.T", "2501.T", "6966.T", "9008.T", "9766.T", "7309.T", "2264.T",
    "6273.T", "4716.T", "9432.T", "8918.T", "4564.T", "1360.T", "7013.T", "6740.T",
    "4597.T", "8729.T", "5803.T", "285A.T", "3436.T", "8136.T", "5016.T", "6613.T",
    "3350.T", "6526.T", "1911.T", "7211.T", "4506.T", "3103.T", "7012.T", "1306.T",
    "1579.T", "5411.T", "1570.T", "5801.T", "4062.T", "5706.T", "3563.T", "5344.T",
    "3110.T", "4004.T", "485A.T",
]

    print("\n" + "="*60)
    print("🇯🇵 JAPAN STOCK TECHNICAL PATTERN SCANNER")
    print("   日本株 技術形態掃描器")
    print("="*60)
    print(f"\n🔍 Scanning {len(japan_stocks)} Japanese stocks...")
    print(f"   Debug mode : {'ON' if DEBUG else 'OFF'}")
    print(f"   HTML filter: {MIN_PATTERNS_FOR_HTML}+ patterns required")
    print(f"   Git push   : {'ENABLED' if GIT_ENABLED else 'DISABLED'}")
    if GIT_ENABLED:
        print(f"   Git target : {GIT_REMOTE_FILENAME}")
    print()

    results = scan_patterns(japan_stocks)

    if not results:
        print("\n⚠️ No patterns detected.")
    else:
        all_matches_data = []
        sorted_results = sorted(results.items(), key=lambda x: len(x[1]), reverse=True)

        print(f"\n✅ {len(sorted_results)} stocks with bullish patterns found!")
        print("\nPreparing candlestick charts...\n" + "-"*60)

        for symbol, patterns in sorted_results:
            stock_code   = symbol.replace('.T', '')
            url          = f"https://finance.yahoo.co.jp/quote/{stock_code}.T"
            company_name = japan_company_names.get(symbol, '未知公司')

            print(f"🔹 {symbol} - {company_name} ({len(patterns)} patterns)")
            preview = ', '.join(patterns[:5])
            if len(patterns) > 5:
                preview += f' ... (+{len(patterns)-5} more)'
            print(f"   └─ {preview}")

            # ← Use the new candlestick chart function
            price_chart_base64 = generate_candlestick_chart(symbol, period="90d", interval="1d")
            macd_base64        = generate_macd_chart(symbol, period="90d", interval="1d")

            all_matches_data.append({
                'symbol_display'   : symbol.upper(),
                'company_name'     : company_name,
                'url'              : url,
                'patterns'         : patterns,
                'pattern_text'     : ', '.join(pattern_names.get(p, p) for p in patterns),
                'pattern_count'    : len(patterns),
                'price_chart_base64': price_chart_base64,
                'macd_base64'      : macd_base64,
            })
            time.sleep(0.2)

        # CSV (all results)
        csv_data = [
            (item['symbol_display'], item['company_name'],
             item['pattern_count'], item['url'], item['pattern_text'])
            for item in all_matches_data
        ]
        df_out = pd.DataFrame(csv_data,
                              columns=["Symbol","Company Name",
                                       "Pattern Count","URL","Patterns"])
        df_out.to_csv(csv_output_file, index=False, encoding='utf-8-sig')
        print(f"\n✅ CSV saved: {csv_output_file}")

        # HTML (filtered)
        filtered = [i for i in all_matches_data
                    if i['pattern_count'] > MIN_PATTERNS_FOR_HTML]
        print(f"\n📊 HTML filter: >{MIN_PATTERNS_FOR_HTML} patterns → "
              f"{len(filtered)} / {len(all_matches_data)} stocks")

        report_path = create_html_report(filtered, len(japan_stocks), MIN_PATTERNS_FOR_HTML)

        if GIT_ENABLED:
            git_push_report(report_path)

        # Open in browser (skipped automatically in headless/CI environments)
        if not os.environ.get("CI"):
            try:
                webbrowser.open_new_tab(f'file://{os.path.realpath(report_path)}')
            except Exception:
                pass

        print("\n" + "="*60)
        print("🚀 SCAN COMPLETE!")
        print("="*60)
        print(f"  Scanned        : {len(japan_stocks)}")
        print(f"  With patterns  : {len(sorted_results)}")
        print(f"  In HTML report : {len(filtered)}")
        print(f"  Output dir     : {output_dir}")
        if GIT_ENABLED:
            print(f"  GitHub URL     : https://github.com/matthewyuwanghin/"
                  f"HTML/blob/main/{GIT_REMOTE_FILENAME}")
        print("="*60 + "\n")