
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
import subprocess  # Added for git commands

# For MACD chart generation
import matplotlib
matplotlib.use("Agg")  # Headless-friendly backend
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

warnings.filterwarnings('ignore')

# === CONFIG ===
days = 30
DEBUG = True  # Set to True to see debug output
MIN_PATTERNS_FOR_HTML = 10  # Minimum patterns required to appear in HTML report

# === GIT CONFIG ===
# Set GIT_ENABLED=false in CI (GitHub Actions) — the workflow handles commit/push itself
GIT_ENABLED = os.environ.get("GIT_ENABLED", "true").lower() in ("1", "true", "yes")
GIT_REPO_PATH = os.path.expanduser("~/Desktop/HTML")  # Local path to your cloned repo
GIT_BRANCH = "main"
GIT_COMMIT_MESSAGE = "Auto-update pattern scan report"

# === Pattern Translation (English to Chinese) ===
pattern_names = {
    # Original patterns
    'Triangle Ascending': '上升三角形',
    'Horizontal S/R Breakout': '水平支持/阻力突破',
    'Wedge Up': '上升楔形',
    'Channel Up': '上升通道',
    'Cup and Handle': '杯型與把手',
    
    # New Chart Patterns
    'Double Bottom': '雙底 (W底)',
    'Inverse Head and Shoulders': '倒頭肩底',
    'Bull Flag': '牛旗形態',
    'Bull Pennant': '牛三角旗',
    'Rounding Bottom': '圓弧底',
    'Triple Bottom': '三重底',
    
    # Moving Average Patterns
    'Golden Cross': '黃金交叉',
    'Price Above MAs': '價格高於均線',
    'MA Bullish Alignment': '均線多頭排列',
    'EMA Crossover': 'EMA交叉',
    
    # Momentum Indicators
    'MACD Bullish': 'MACD多頭',
    'MACD Crossover': 'MACD交叉',
    'MACD Histogram Rising': 'MACD柱狀圖上升',
    'RSI Bullish': 'RSI多頭區',
    'RSI Breakout': 'RSI突破50',
    'Stochastic Bullish': '隨機指標多頭',
    
    # Trend Strength
    'ADX Strong Uptrend': 'ADX強勢上升',
    'Higher Highs Higher Lows': '更高高點更高低點',
    'Parabolic SAR Bullish': 'SAR多頭',
    
    # Volume Patterns
    'Volume Breakout': '放量突破',
    'OBV Rising': 'OBV上升',
    'A/D Bullish': '積累/派發線上升',
    'VPT Bullish': '量價趨勢上升',
    
    # Volatility Patterns
    'Bollinger Squeeze Breakout': '布林帶收縮突破',
    'Keltner Breakout': '肯特納通道突破',
    'ATR Expansion': 'ATR擴張',
    
    # Candlestick Patterns
    'Bullish Engulfing': '看漲吞噬',
    'Morning Star': '晨星',
    'Hammer': '錘子線',
    'Three White Soldiers': '三白兵',
    'Bullish Harami': '看漲孕線',
    'Piercing Line': '穿刺線',
    
    # Breakout Patterns
    '52-Week High Breakout': '52週新高突破',
    'Consolidation Breakout': '整理區突破',
    'Pullback to Support': '回測支撐',
    
    # Simple Trend Indicators
    'Uptrend': '上升趨勢',
    'Price Rising': '價格上升',
    'Above 20 MA': '高於20日均線',
    'Above 50 MA': '高於50日均線',
    'Positive Momentum': '正向動能',
}

# === Output and Save Paths ===
# SCAN_OUTPUT_DIR can be overridden (used by GitHub Actions to write into the workspace)
output_dir = os.environ.get("SCAN_OUTPUT_DIR") or os.path.expanduser("~/Desktop/tradingview_scan/")
os.makedirs(output_dir, exist_ok=True)
csv_output_file = os.path.join(output_dir, "pattern_scan_results.csv")
html_output_file = os.path.join(output_dir, "pattern_scan_report.html")


# ============================================================
# GIT FUNCTIONS
# ============================================================

def setup_git_repo():
    """
    Ensure the git repo exists locally. Clone if it doesn't exist.
    Returns True if setup is successful, False otherwise.
    """
    if not GIT_ENABLED:
        return False
    
    try:
        if not os.path.exists(GIT_REPO_PATH):
            print(f"\n📁 Git repo not found at {GIT_REPO_PATH}")
            print("   Cloning repository...")
            
            # Create parent directory if it doesn't exist
            parent_dir = os.path.dirname(GIT_REPO_PATH)
            os.makedirs(parent_dir, exist_ok=True)
            
            # Clone the repository
            clone_url = "https://github.com/matthewyuwanghin/HTML.git"
            result = subprocess.run(
                ["git", "clone", clone_url, GIT_REPO_PATH],
                capture_output=True,
                text=True
            )
            
            if result.returncode != 0:
                print(f"   ❌ Clone failed: {result.stderr}")
                return False
            
            print("   ✅ Repository cloned successfully!")
        
        # Verify it's a git repository
        git_dir = os.path.join(GIT_REPO_PATH, ".git")
        if not os.path.exists(git_dir):
            print(f"   ❌ {GIT_REPO_PATH} is not a git repository!")
            return False
        
        return True
        
    except Exception as e:
        print(f"   ❌ Git setup error: {e}")
        return False


def git_pull():
    """Pull latest changes from remote to avoid conflicts."""
    try:
        result = subprocess.run(
            ["git", "pull", "origin", GIT_BRANCH],
            cwd=GIT_REPO_PATH,
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            print("   ✅ Git pull successful")
            return True
        else:
            print(f"   ⚠️ Git pull warning: {result.stderr}")
            return True  # Continue even if pull has issues
    except Exception as e:
        print(f"   ❌ Git pull error: {e}")
        return False


def git_push_report(html_file_path):
    """
    Copy the HTML report to the git repo and push to GitHub.
    
    Args:
        html_file_path: Path to the generated HTML file
    
    Returns:
        True if push was successful, False otherwise
    """
    if not GIT_ENABLED:
        print("\n⏭️ Git push disabled (GIT_ENABLED = False)")
        return False
    
    print("\n" + "="*60)
    print("🔄 PUSHING TO GITHUB...")
    print("="*60)
    
    try:
        # Setup/verify git repo
        if not setup_git_repo():
            return False
        
        # Pull latest changes first
        print("\n📥 Pulling latest changes...")
        git_pull()
        
        # Copy HTML file to git repo
        import shutil
        dest_file = os.path.join(GIT_REPO_PATH, "pattern_scan_report.html")
        shutil.copy2(html_file_path, dest_file)
        print(f"\n📄 Copied HTML to: {dest_file}")
        
        # Change to git repo directory
        original_dir = os.getcwd()
        os.chdir(GIT_REPO_PATH)
        
        try:
            # Git add
            print("\n📌 Git add...")
            result = subprocess.run(
                ["git", "add", "pattern_scan_report.html"],
                capture_output=True,
                text=True
            )
            if result.returncode != 0:
                print(f"   ❌ Git add failed: {result.stderr}")
                return False
            print("   ✅ File staged")
            
            # Check if there are changes to commit
            status_result = subprocess.run(
                ["git", "status", "--porcelain"],
                capture_output=True,
                text=True
            )
            
            if not status_result.stdout.strip():
                print("\n📝 No changes to commit (file unchanged)")
                return True
            
            # Git commit with timestamp
            timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
            commit_msg = f"{GIT_COMMIT_MESSAGE} - {timestamp}"
            
            print(f"\n📝 Git commit: '{commit_msg}'")
            result = subprocess.run(
                ["git", "commit", "-m", commit_msg],
                capture_output=True,
                text=True
            )
            if result.returncode != 0:
                print(f"   ❌ Git commit failed: {result.stderr}")
                return False
            print("   ✅ Changes committed")
            
            # Git push
            print(f"\n📤 Git push to origin/{GIT_BRANCH}...")
            result = subprocess.run(
                ["git", "push", "origin", GIT_BRANCH],
                capture_output=True,
                text=True
            )
            if result.returncode != 0:
                print(f"   ❌ Git push failed: {result.stderr}")
                print("\n💡 Troubleshooting tips:")
                print("   1. Make sure you have push access to the repository")
                print("   2. Run: git config --global credential.helper store")
                print("   3. Or use SSH: git remote set-url origin git@github.com:matthewyuwanghin/HTML.git")
                return False
            
            print("   ✅ Push successful!")
            print(f"\n🌐 View online: https://github.com/matthewyuwanghin/HTML/blob/main/pattern_scan_report.html")
            
            return True
            
        finally:
            # Change back to original directory
            os.chdir(original_dir)
            
    except FileNotFoundError as e:
        print(f"\n❌ Git not found! Please install Git.")
        print("   Download from: https://git-scm.com/downloads")
        return False
    except Exception as e:
        print(f"\n❌ Git push error: {e}")
        return False


def git_push_with_token(html_file_path, github_token=None):
    """
    Alternative method: Push using GitHub Personal Access Token.
    Use this if regular git push doesn't work.
    
    Args:
        html_file_path: Path to the generated HTML file
        github_token: GitHub Personal Access Token (or set GITHUB_TOKEN env variable)
    """
    if not GIT_ENABLED:
        return False
    
    # Get token from parameter or environment variable
    token = github_token or os.environ.get('GITHUB_TOKEN')
    
    if not token:
        print("\n⚠️ No GitHub token provided. Using regular git push...")
        return git_push_report(html_file_path)
    
    print("\n🔐 Using GitHub token for authentication...")
    
    try:
        # Setup repo with token-based URL
        if not os.path.exists(GIT_REPO_PATH):
            os.makedirs(os.path.dirname(GIT_REPO_PATH), exist_ok=True)
            clone_url = f"https://{token}@github.com/matthewyuwanghin/HTML.git"
            subprocess.run(
                ["git", "clone", clone_url, GIT_REPO_PATH],
                capture_output=True,
                text=True
            )
        
        # Copy file
        import shutil
        dest_file = os.path.join(GIT_REPO_PATH, "pattern_scan_report.html")
        shutil.copy2(html_file_path, dest_file)
        
        # Git operations
        os.chdir(GIT_REPO_PATH)
        
        # Set remote URL with token
        remote_url = f"https://{token}@github.com/matthewyuwanghin/HTML.git"
        subprocess.run(["git", "remote", "set-url", "origin", remote_url], capture_output=True)
        
        subprocess.run(["git", "add", "pattern_scan_report.html"], capture_output=True)
        
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        subprocess.run(
            ["git", "commit", "-m", f"{GIT_COMMIT_MESSAGE} - {timestamp}"],
            capture_output=True
        )
        
        result = subprocess.run(
            ["git", "push", "origin", GIT_BRANCH],
            capture_output=True,
            text=True
        )
        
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
    """
    Process yfinance DataFrame to handle multi-index columns
    and ensure proper data format.
    """
    if df.empty:
        return None
    
    # Handle multi-index columns (yfinance sometimes returns this)
    if isinstance(df.columns, pd.MultiIndex):
        # Flatten multi-index columns
        df.columns = [col[0] if isinstance(col, tuple) else col for col in df.columns]
    
    # Ensure we have required columns
    required_cols = ['Open', 'High', 'Low', 'Close', 'Volume']
    for col in required_cols:
        if col not in df.columns:
            return None
    
    # Convert to numeric and drop NaN
    for col in required_cols:
        df[col] = pd.to_numeric(df[col], errors='coerce')
    
    df.dropna(inplace=True)
    
    # Flatten any remaining nested structures
    for col in required_cols:
        if hasattr(df[col], 'values'):
            df[col] = df[col].values.flatten() if hasattr(df[col].values, 'flatten') else df[col].values
    
    return df if len(df) >= 10 else None


def safe_get_values(series):
    """Safely extract numpy array from pandas series"""
    if isinstance(series, pd.Series):
        return series.values.flatten() if hasattr(series.values, 'flatten') else np.array(series.values)
    elif isinstance(series, np.ndarray):
        return series.flatten() if hasattr(series, 'flatten') else series
    else:
        return np.array(series).flatten()


# ============================================================
# COMPANY NAME FETCHING FUNCTION
# ============================================================

def get_company_name(symbol):
    """
    Fetch company name from yfinance.
    Returns the company name or the symbol if not found.
    """
    try:
        ticker = yf.Ticker(symbol)
        info = ticker.info
        
        # Try different fields for company name
        company_name = info.get('longName') or info.get('shortName') or info.get('name') or symbol
        return company_name
    except Exception as e:
        if DEBUG:
            print(f"\n   ⚠️ Could not fetch company name for {symbol}: {e}")
        return symbol


def get_company_names_batch(symbols):
    """
    Fetch company names for multiple symbols.
    Returns a dictionary mapping symbol to company name.
    """
    company_names = {}
    print("\n📋 Fetching company names...")
    
    for i, symbol in enumerate(symbols):
        print(f"   Getting name for {symbol} ({i+1}/{len(symbols)})...", end='\r')
        company_names[symbol] = get_company_name(symbol)
        time.sleep(0.1)  # Small delay to avoid rate limiting
    
    print(f"\n   ✅ Fetched {len(company_names)} company names")
    return company_names


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def get_slope(y):
    """Calculate the slope of a series using linear regression"""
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
    """Calculate normalized slope (percentage change per period)"""
    try:
        y = safe_get_values(y)
        if len(y) < 2 or np.mean(y) == 0:
            return 0
        slope = get_slope(y)
        return slope / np.mean(y) * 100  # Percentage slope
    except Exception:
        return 0


# ============================================================
# SIMPLE TREND DETECTION (Always work as fallback)
# ============================================================

def is_uptrend(df):
    """Simple uptrend detection - price higher than 20 days ago"""
    try:
        close = safe_get_values(df['Close'])
        if len(close) < 20:
            return False
        return float(close[-1]) > float(close[-20]) * 1.02  # 2% higher
    except Exception:
        return False


def is_price_rising(df):
    """Price has been rising over last 10 days"""
    try:
        close = safe_get_values(df['Close'])
        if len(close) < 10:
            return False
        slope = get_slope_normalized(close[-10:])
        return slope > 0.1  # Positive slope
    except Exception:
        return False


def is_above_20ma(df):
    """Price is above 20-day moving average"""
    try:
        close = safe_get_values(df['Close'])
        if len(close) < 20:
            return False
        ma20 = np.mean(close[-20:])
        return float(close[-1]) > ma20
    except Exception:
        return False


def is_above_50ma(df):
    """Price is above 50-day moving average"""
    try:
        close = safe_get_values(df['Close'])
        if len(close) < 50:
            return False
        ma50 = np.mean(close[-50:])
        return float(close[-1]) > ma50
    except Exception:
        return False


def is_positive_momentum(df):
    """Simple positive momentum check"""
    try:
        close = safe_get_values(df['Close'])
        if len(close) < 14:
            return False
        # Simple momentum: recent average > older average
        recent_avg = np.mean(close[-5:])
        older_avg = np.mean(close[-14:-5])
        return recent_avg > older_avg
    except Exception:
        return False


# ============================================================
# ORIGINAL PATTERN DETECTION FUNCTIONS (Relaxed thresholds)
# ============================================================

def is_ascending_triangle(df):
    """Ascending Triangle - Flat top with rising lows"""
    try:
        if len(df) < 10:
            return False
        highs = safe_get_values(df['High'])
        lows = safe_get_values(df['Low'])
        
        resistance = np.median(highs[-10:])
        flat_top = np.abs(highs[-10:] - resistance) / (resistance + 0.0001) < 0.02  # Relaxed from 0.015
        low_slope = get_slope_normalized(lows[-10:])
        
        return np.mean(flat_top) >= 0.6 and low_slope > 0.05  # Relaxed from 0.7
    except Exception:
        return False


def is_horizontal_breakout(df):
    """Horizontal S/R Breakout - Breaking above resistance"""
    try:
        if len(df) < 20:
            return False
        highs = safe_get_values(df['High'])
        close = safe_get_values(df['Close'])
        
        last_close = float(close[-1])
        prev_high = float(np.max(highs[-20:-3]))
        
        return last_close > prev_high * 1.005  # Relaxed from 1.01
    except Exception:
        return False


def is_wedge_up(df):
    """Rising Wedge - Converging trendlines, both rising"""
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
    """Channel Up - Parallel upward trendlines"""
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
        
        return high_slope > 0.02 and low_slope > 0.02 and ratio < 0.5  # Relaxed
    except Exception:
        return False


def is_cup_and_handle(df):
    """Cup and Handle - U-shaped recovery with small pullback"""
    try:
        close = safe_get_values(df['Close'])
        if len(close) < 30:  # Reduced from 50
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
        
        # Cup should have meaningful depth
        cup_depth = (cup_lip - cup_bottom) / (cup_lip + 0.0001)
        if cup_depth < 0.05:  # At least 5% dip
            return False
        
        # Price should be recovering towards the lip
        is_recovering = current_price > cup_bottom * 1.03
        near_lip = current_price >= cup_lip * 0.90  # Within 10% of lip
        
        return is_recovering and near_lip
    except Exception:
        return False


# ============================================================
# NEW CHART PATTERNS (Relaxed thresholds)
# ============================================================

def is_double_bottom(df):
    """Double Bottom (W Pattern) - Bullish Reversal"""
    try:
        if len(df) < 30:  # Reduced from 40
            return False
        close = safe_get_values(df['Close'])
        lows = safe_get_values(df['Low'])
        
        # Find two significant lows
        mid = len(lows) // 2
        first_half = lows[:mid]
        second_half = lows[mid:]
        
        if len(first_half) < 5 or len(second_half) < 5:
            return False
        
        first_low = float(np.min(first_half))
        second_low = float(np.min(second_half))
        
        # Check if two lows are at similar levels (within 5%)
        avg_low = (first_low + second_low) / 2
        similar_lows = abs(first_low - second_low) / (avg_low + 0.0001) < 0.05
        
        # Current price should be above both lows
        current_above = float(close[-1]) > max(first_low, second_low) * 1.02
        
        return similar_lows and current_above
    except Exception:
        return False


def is_inverse_head_and_shoulders(df):
    """Inverse Head and Shoulders - Bullish Reversal"""
    try:
        if len(df) < 40:  # Reduced from 50
            return False
        lows = safe_get_values(df['Low'])
        close = safe_get_values(df['Close'])
        
        # Divide into 5 sections
        section_len = len(lows) // 5
        if section_len < 2:
            return False
        
        left_shoulder = float(np.min(lows[:section_len]))
        head = float(np.min(lows[section_len*2:section_len*3]))
        right_shoulder = float(np.min(lows[section_len*3:section_len*4]))
        
        # Head should be lower than both shoulders
        head_is_lowest = head < left_shoulder * 0.98 and head < right_shoulder * 0.98
        
        # Shoulders should be at similar levels (within 8%)
        avg_shoulder = (left_shoulder + right_shoulder) / 2
        shoulders_similar = abs(left_shoulder - right_shoulder) / (avg_shoulder + 0.0001) < 0.08
        
        # Current price should be above the shoulders
        current_above = float(close[-1]) > avg_shoulder
        
        return head_is_lowest and shoulders_similar and current_above
    except Exception:
        return False


def is_bull_flag(df):
    """Bull Flag - Bullish Continuation Pattern"""
    try:
        if len(df) < 20:  # Reduced from 25
            return False
        close = safe_get_values(df['Close'])
        
        mid = len(close) // 2
        pole_section = close[:mid]
        flag_section = close[mid:]
        
        if len(pole_section) < 5 or len(flag_section) < 5:
            return False
        
        # Pole gain
        pole_start = float(pole_section[0])
        pole_end = float(pole_section[-1])
        pole_gain = (pole_end - pole_start) / (pole_start + 0.0001)
        
        # Flag consolidation
        flag_slope = get_slope_normalized(flag_section)
        
        # Strong pole (>5%) and flat/slight down flag
        strong_pole = pole_gain > 0.05
        consolidating = abs(flag_slope) < 0.3
        
        return strong_pole and consolidating
    except Exception:
        return False


def is_bull_pennant(df):
    """Bull Pennant - Bullish Continuation (Converging Trendlines)"""
    try:
        if len(df) < 15:  # Reduced from 20
            return False
        close = safe_get_values(df['Close'])
        highs = safe_get_values(df['High'])
        lows = safe_get_values(df['Low'])
        
        mid = len(close) // 2
        pole_section = close[:mid]
        
        if len(pole_section) < 3:
            return False
        
        pole_gain = (float(pole_section[-1]) - float(pole_section[0])) / (float(pole_section[0]) + 0.0001)
        
        # Pennant section
        pennant_highs = highs[mid:]
        pennant_lows = lows[mid:]
        
        if len(pennant_highs) < 3:
            return False
        
        high_slope = get_slope_normalized(pennant_highs)
        low_slope = get_slope_normalized(pennant_lows)
        
        # Strong pole and converging pattern
        strong_pole = pole_gain > 0.05
        converging = high_slope < 0.1 and low_slope > -0.1
        
        return strong_pole and converging
    except Exception:
        return False


def is_rounding_bottom(df):
    """Rounding Bottom (Saucer) - Long-term Bullish Reversal"""
    try:
        if len(df) < 40:  # Reduced from 60
            return False
        close = safe_get_values(df['Close'])
        
        min_idx = np.argmin(close)
        
        # Minimum should be roughly in the middle
        if min_idx < len(close) * 0.2 or min_idx > len(close) * 0.8:
            return False
        
        left_section = close[:min_idx]
        right_section = close[min_idx:]
        
        if len(left_section) < 5 or len(right_section) < 5:
            return False
        
        left_slope = get_slope_normalized(left_section)
        right_slope = get_slope_normalized(right_section)
        
        # Left going down, right going up
        return left_slope < -0.005 and right_slope > 0.005
    except Exception:
        return False


def is_triple_bottom(df):
    """Triple Bottom - Strong Bullish Reversal"""
    try:
        if len(df) < 40:  # Reduced from 50
            return False
        lows = safe_get_values(df['Low'])
        close = safe_get_values(df['Close'])
        
        # Divide into 3 sections
        section_len = len(lows) // 3
        if section_len < 5:
            return False
        
        low1 = float(np.min(lows[:section_len]))
        low2 = float(np.min(lows[section_len:section_len*2]))
        low3 = float(np.min(lows[section_len*2:]))
        
        avg_low = (low1 + low2 + low3) / 3
        
        # All three lows should be within 5% of each other
        similar_lows = (abs(low1 - avg_low) / (avg_low + 0.0001) < 0.05 and 
                        abs(low2 - avg_low) / (avg_low + 0.0001) < 0.05 and 
                        abs(low3 - avg_low) / (avg_low + 0.0001) < 0.05)
        
        # Current price should be above all three lows
        above_lows = float(close[-1]) > max(low1, low2, low3) * 1.02
        
        return similar_lows and above_lows
    except Exception:
        return False


# ============================================================
# MOVING AVERAGE PATTERNS
# ============================================================

def is_golden_cross(df):
    """Golden Cross - 50 MA crosses above 200 MA (Bullish)"""
    try:
        if len(df) < 200:
            return False
        close = safe_get_values(df['Close'])
        
        ma50 = pd.Series(close).rolling(window=50).mean()
        ma200 = pd.Series(close).rolling(window=200).mean()
        
        # Current: 50 MA above 200 MA
        current_golden = float(ma50.iloc[-1]) > float(ma200.iloc[-1])
        # Check if cross happened recently (within last 10 days)
        recent_values = ma50.iloc[-10:-1].values - ma200.iloc[-10:-1].values
        had_cross = any(v <= 0 for v in recent_values)
        
        return current_golden and had_cross
    except Exception:
        return False


def is_price_above_moving_averages(df):
    """Price Above Key Moving Averages (20, 50 MA)"""
    try:
        close = safe_get_values(df['Close'])
        if len(close) < 50:
            return False
        
        current_price = float(close[-1])
        ma20 = float(np.mean(close[-20:]))
        ma50 = float(np.mean(close[-50:]))
        
        # Price above both MAs
        return current_price > ma20 and current_price > ma50
    except Exception:
        return False


def is_ma_bullish_alignment(df):
    """Moving Averages Bullish Alignment (shorter MA > longer MA)"""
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
    """EMA Crossover - Short EMA crosses above Long EMA"""
    try:
        if len(df) < long + 5:
            return False
        close = safe_get_values(df['Close'])
        close_series = pd.Series(close)
        
        ema_short = close_series.ewm(span=short, adjust=False).mean()
        ema_long = close_series.ewm(span=long, adjust=False).mean()
        
        # Current: short above long
        current_bullish = float(ema_short.iloc[-1]) > float(ema_long.iloc[-1])
        
        # Recently crossed
        recent_diff = ema_short.iloc[-5:-1].values - ema_long.iloc[-5:-1].values
        had_cross = any(d <= 0 for d in recent_diff)
        
        return current_bullish and had_cross
    except Exception:
        return False


# ============================================================
# MOMENTUM INDICATORS
# ============================================================

def is_macd_bullish(df):
    """MACD Bullish - MACD line above Signal line"""
    try:
        if len(df) < 35:
            return False
        close = safe_get_values(df['Close'])
        close_series = pd.Series(close)
        
        ema12 = close_series.ewm(span=12, adjust=False).mean()
        ema26 = close_series.ewm(span=26, adjust=False).mean()
        macd = ema12 - ema26
        signal = macd.ewm(span=9, adjust=False).mean()
        
        # MACD above signal
        macd_above_signal = float(macd.iloc[-1]) > float(signal.iloc[-1])
        
        return macd_above_signal
    except Exception:
        return False


def is_macd_crossover(df):
    """MACD Bullish Crossover - MACD crosses above Signal"""
    try:
        if len(df) < 35:
            return False
        close = safe_get_values(df['Close'])
        close_series = pd.Series(close)
        
        ema12 = close_series.ewm(span=12, adjust=False).mean()
        ema26 = close_series.ewm(span=26, adjust=False).mean()
        macd = ema12 - ema26
        signal = macd.ewm(span=9, adjust=False).mean()
        
        # Current: MACD above signal
        current_bullish = float(macd.iloc[-1]) > float(signal.iloc[-1])
        
        # Recent: MACD was below signal
        recent_diff = macd.iloc[-5:-1].values - signal.iloc[-5:-1].values
        had_bearish = any(d <= 0 for d in recent_diff)
        
        return current_bullish and had_bearish
    except Exception:
        return False


def is_macd_histogram_rising(df):
    """MACD Histogram Rising - Momentum increasing"""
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
        
        # Histogram rising for last 3 periods
        h = histogram.iloc[-4:].values
        rising = h[-1] > h[-2] and h[-2] > h[-3]
        
        return rising
    except Exception:
        return False


def is_rsi_bullish(df, period=14):
    """RSI in Bullish Zone (45-70)"""
    try:
        if len(df) < period + 5:
            return False
        close = safe_get_values(df['Close'])
        
        # Calculate RSI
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
        
        # RSI in bullish zone (45-70) - not overbought
        bullish_zone = 45 <= rsi <= 75
        
        return bullish_zone
    except Exception:
        return False


def is_rsi_breakout(df, period=14):
    """RSI Breaking Above 50 (Bullish Momentum Shift)"""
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
        
        # RSI crossing above 50
        return current_rsi > 50 and prev_rsi < 50
    except Exception:
        return False


def is_stochastic_bullish(df, k_period=14, d_period=3):
    """Stochastic Oscillator Bullish"""
    try:
        if len(df) < k_period + d_period + 5:
            return False
        
        high = safe_get_values(df['High'])
        low = safe_get_values(df['Low'])
        close = safe_get_values(df['Close'])
        
        # Calculate %K
        lowest_low = pd.Series(low).rolling(window=k_period).min()
        highest_high = pd.Series(high).rolling(window=k_period).max()
        
        k = 100 * (close - lowest_low.values) / (highest_high.values - lowest_low.values + 0.0001)
        d = pd.Series(k).rolling(window=d_period).mean()
        
        # %K above %D and both rising
        k_val = float(k[-1])
        d_val = float(d.iloc[-1])
        
        bullish = k_val > d_val and k_val > 20 and k_val < 80
        
        return bullish
    except Exception:
        return False


# ============================================================
# TREND STRENGTH INDICATORS
# ============================================================

def is_adx_strong_uptrend(df, period=14):
    """ADX Strong Uptrend - ADX > 20 with +DI > -DI"""
    try:
        if len(df) < period * 2:
            return False
        
        high = safe_get_values(df['High'])
        low = safe_get_values(df['Low'])
        close = safe_get_values(df['Close'])
        
        # Calculate True Range
        tr1 = high[1:] - low[1:]
        tr2 = np.abs(high[1:] - close[:-1])
        tr3 = np.abs(low[1:] - close[:-1])
        tr = np.maximum(np.maximum(tr1, tr2), tr3)
        
        # Calculate +DM and -DM
        up_move = high[1:] - high[:-1]
        down_move = low[:-1] - low[1:]
        
        plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0)
        minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0)
        
        # Smooth with simple moving average
        atr = pd.Series(tr).rolling(window=period).mean()
        plus_di = 100 * pd.Series(plus_dm).rolling(window=period).mean() / (atr + 0.0001)
        minus_di = 100 * pd.Series(minus_dm).rolling(window=period).mean() / (atr + 0.0001)
        
        # Current values
        plus_di_val = float(plus_di.iloc[-1])
        minus_di_val = float(minus_di.iloc[-1])
        
        # +DI > -DI indicates uptrend
        bullish = plus_di_val > minus_di_val
        
        return bullish
    except Exception:
        return False


def is_higher_highs_higher_lows(df, periods=5):
    """Higher Highs and Higher Lows - Classic Uptrend Definition"""
    try:
        if len(df) < periods * 3:
            return False
        
        highs = safe_get_values(df['High'])
        lows = safe_get_values(df['Low'])
        
        # Get swing highs and lows
        recent_high_1 = float(np.max(highs[-periods:]))
        recent_high_2 = float(np.max(highs[-periods*2:-periods]))
        
        recent_low_1 = float(np.min(lows[-periods:]))
        recent_low_2 = float(np.min(lows[-periods*2:-periods]))
        
        # Check for higher highs and higher lows
        higher_highs = recent_high_1 >= recent_high_2 * 0.99  # Allow 1% tolerance
        higher_lows = recent_low_1 >= recent_low_2 * 0.99
        
        return higher_highs and higher_lows
    except Exception:
        return False


def is_parabolic_sar_bullish(df):
    """Parabolic SAR Bullish - Simplified version"""
    try:
        if len(df) < 10:
            return False
        
        close = safe_get_values(df['Close'])
        low = safe_get_values(df['Low'])
        
        # Simplified: price above recent lows (SAR would be below price in uptrend)
        recent_low = float(np.min(low[-5:]))
        current_price = float(close[-1])
        
        # Price should be significantly above recent low
        return current_price > recent_low * 1.02
    except Exception:
        return False


# ============================================================
# VOLUME-BASED INDICATORS
# ============================================================

def is_volume_breakout(df):
    """Volume Breakout - Price breakout with above-average volume"""
    try:
        if len(df) < 25:
            return False
        
        close = safe_get_values(df['Close'])
        volume = safe_get_values(df['Volume'])
        high = safe_get_values(df['High'])
        
        avg_volume = float(np.mean(volume[-20:-1]))
        current_volume = float(volume[-1])
        
        # Recent high breakout
        prev_high = float(np.max(high[-15:-1]))
        current_close = float(close[-1])
        price_breakout = current_close > prev_high
        
        # Volume above average
        volume_surge = current_volume > avg_volume * 1.2
        
        return price_breakout and volume_surge
    except Exception:
        return False


def is_obv_rising(df, periods=10):
    """On-Balance Volume Rising - Accumulation Signal"""
    try:
        if len(df) < periods + 5:
            return False
        
        close = safe_get_values(df['Close'])
        volume = safe_get_values(df['Volume'])
        
        # Calculate OBV
        obv = np.zeros(len(close))
        obv[0] = volume[0]
        
        for i in range(1, len(close)):
            if close[i] > close[i-1]:
                obv[i] = obv[i-1] + volume[i]
            elif close[i] < close[i-1]:
                obv[i] = obv[i-1] - volume[i]
            else:
                obv[i] = obv[i-1]
        
        # OBV trending up
        obv_slope = get_slope(obv[-periods:])
        
        return obv_slope > 0
    except Exception:
        return False


def is_accumulation_distribution_bullish(df, periods=10):
    """A/D Line Rising - Money flowing into stock"""
    try:
        if len(df) < periods + 5:
            return False
        
        high = safe_get_values(df['High'])
        low = safe_get_values(df['Low'])
        close = safe_get_values(df['Close'])
        volume = safe_get_values(df['Volume'])
        
        # Money Flow Multiplier
        hl_range = high - low + 0.0001
        mfm = ((close - low) - (high - close)) / hl_range
        
        # Money Flow Volume
        mfv = mfm * volume
        
        # A/D Line
        ad_line = np.cumsum(mfv)
        
        # A/D trending up
        ad_slope = get_slope(ad_line[-periods:])
        
        return ad_slope > 0
    except Exception:
        return False


def is_volume_price_trend_bullish(df, periods=10):
    """Volume Price Trend Rising"""
    try:
        if len(df) < periods + 5:
            return False
        
        close = safe_get_values(df['Close'])
        volume = safe_get_values(df['Volume'])
        
        # VPT calculation
        vpt = np.zeros(len(close))
        vpt[0] = 0
        
        for i in range(1, len(close)):
            if close[i-1] != 0:
                price_change_pct = (close[i] - close[i-1]) / close[i-1]
                vpt[i] = vpt[i-1] + volume[i] * price_change_pct
            else:
                vpt[i] = vpt[i-1]
        
        # VPT rising
        vpt_slope = get_slope(vpt[-periods:])
        
        return vpt_slope > 0
    except Exception:
        return False


# ============================================================
# VOLATILITY-BASED PATTERNS
# ============================================================

def is_bollinger_squeeze_breakout(df, period=20, std_dev=2):
    """Bollinger Band Squeeze Breakout"""
    try:
        if len(df) < period + 10:
            return False
        
        close = safe_get_values(df['Close'])
        close_series = pd.Series(close)
        
        # Calculate Bollinger Bands
        sma = close_series.rolling(window=period).mean()
        std = close_series.rolling(window=period).std()
        
        upper_band = sma + (std * std_dev)
        
        # Breakout: price above upper band
        breakout_up = float(close[-1]) > float(upper_band.iloc[-1])
        
        return breakout_up
    except Exception:
        return False


def is_keltner_channel_breakout(df, ema_period=20, atr_period=10, multiplier=2):
    """Keltner Channel Breakout - Price breaking above upper channel"""
    try:
        if len(df) < max(ema_period, atr_period) + 5:
            return False
        
        close = safe_get_values(df['Close'])
        high = safe_get_values(df['High'])
        low = safe_get_values(df['Low'])
        
        close_series = pd.Series(close)
        
        # Calculate EMA
        ema = close_series.ewm(span=ema_period, adjust=False).mean()
        
        # Calculate ATR
        tr = np.maximum(high[1:] - low[1:], 
                        np.maximum(np.abs(high[1:] - close[:-1]),
                                  np.abs(low[1:] - close[:-1])))
        atr = float(np.mean(tr[-atr_period:]))
        
        # Upper Keltner Channel
        upper_kc = float(ema.iloc[-1]) + multiplier * atr
        
        # Breakout above upper channel
        return float(close[-1]) > upper_kc
    except Exception:
        return False


def is_atr_expansion(df, period=14):
    """ATR Expansion with rising price"""
    try:
        if len(df) < period + 10:
            return False
        
        high = safe_get_values(df['High'])
        low = safe_get_values(df['Low'])
        close = safe_get_values(df['Close'])
        
        # Calculate True Range
        tr = np.maximum(high[1:] - low[1:], 
                        np.maximum(np.abs(high[1:] - close[:-1]),
                                  np.abs(low[1:] - close[:-1])))
        
        # ATR
        current_atr = float(np.mean(tr[-period:]))
        prev_atr = float(np.mean(tr[-period-5:-5]))
        
        # ATR expanding and price rising
        atr_rising = current_atr > prev_atr
        price_rising = float(close[-1]) > float(close[-5])
        
        return atr_rising and price_rising
    except Exception:
        return False


# ============================================================
# CANDLESTICK PATTERNS
# ============================================================

def is_bullish_engulfing(df):
    """Bullish Engulfing - Strong reversal pattern"""
    try:
        if len(df) < 3:
            return False
        
        open_p = safe_get_values(df['Open'])
        close_p = safe_get_values(df['Close'])
        
        # Previous candle: bearish (red)
        prev_bearish = float(close_p[-2]) < float(open_p[-2])
        
        # Current candle: bullish (green) and engulfs previous
        curr_bullish = float(close_p[-1]) > float(open_p[-1])
        engulfs = float(open_p[-1]) <= float(close_p[-2]) and float(close_p[-1]) >= float(open_p[-2])
        
        return prev_bearish and curr_bullish and engulfs
    except Exception:
        return False


def is_morning_star(df):
    """Morning Star - Three-candle bullish reversal"""
    try:
        if len(df) < 4:
            return False
        
        open_p = safe_get_values(df['Open'])
        close_p = safe_get_values(df['Close'])
        
        # First candle: bearish
        first_bearish = float(close_p[-3]) < float(open_p[-3])
        first_body = abs(float(close_p[-3]) - float(open_p[-3]))
        
        # Second candle: small body
        second_body = abs(float(close_p[-2]) - float(open_p[-2]))
        small_body = second_body < first_body * 0.5
        
        # Third candle: bullish
        third_bullish = float(close_p[-1]) > float(open_p[-1])
        
        return first_bearish and small_body and third_bullish
    except Exception:
        return False


def is_hammer(df):
    """Hammer - Bullish reversal at bottom"""
    try:
        if len(df) < 5:
            return False
        
        open_p = safe_get_values(df['Open'])
        close_p = safe_get_values(df['Close'])
        high_p = safe_get_values(df['High'])
        low_p = safe_get_values(df['Low'])
        
        # Current candle
        body = abs(float(close_p[-1]) - float(open_p[-1]))
        candle_range = float(high_p[-1]) - float(low_p[-1])
        
        if candle_range == 0:
            return False
        
        lower_shadow = min(float(open_p[-1]), float(close_p[-1])) - float(low_p[-1])
        upper_shadow = float(high_p[-1]) - max(float(open_p[-1]), float(close_p[-1]))
        
        # Hammer: long lower shadow, small body and upper shadow
        small_body = body < candle_range * 0.35
        long_lower = lower_shadow > body * 1.5
        small_upper = upper_shadow < body
        
        return small_body and long_lower and small_upper
    except Exception:
        return False


def is_three_white_soldiers(df):
    """Three White Soldiers - Strong bullish pattern"""
    try:
        if len(df) < 4:
            return False
        
        open_p = safe_get_values(df['Open'])
        close_p = safe_get_values(df['Close'])
        
        # Three consecutive bullish candles
        bull1 = float(close_p[-3]) > float(open_p[-3])
        bull2 = float(close_p[-2]) > float(open_p[-2])
        bull3 = float(close_p[-1]) > float(open_p[-1])
        all_bullish = bull1 and bull2 and bull3
        
        # Each close higher than previous
        ascending = float(close_p[-1]) > float(close_p[-2]) > float(close_p[-3])
        
        return all_bullish and ascending
    except Exception:
        return False


def is_bullish_harami(df):
    """Bullish Harami - Potential reversal pattern"""
    try:
        if len(df) < 3:
            return False
        
        open_p = safe_get_values(df['Open'])
        close_p = safe_get_values(df['Close'])
        
        # First candle: bearish
        first_bearish = float(close_p[-2]) < float(open_p[-2])
        
        # Second candle: bullish and contained within first
        second_bullish = float(close_p[-1]) > float(open_p[-1])
        contained = (float(open_p[-1]) >= float(close_p[-2]) and 
                     float(close_p[-1]) <= float(open_p[-2]))
        
        return first_bearish and second_bullish and contained
    except Exception:
        return False


def is_piercing_line(df):
    """Piercing Line - Bullish reversal"""
    try:
        if len(df) < 3:
            return False
        
        open_p = safe_get_values(df['Open'])
        close_p = safe_get_values(df['Close'])
        
        # First candle: bearish
        first_bearish = float(close_p[-2]) < float(open_p[-2])
        
        # Second candle: bullish
        second_bullish = float(close_p[-1]) > float(open_p[-1])
        
        # Opens below first close, closes above midpoint of first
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
    """52-Week High Breakout — close above the prior 1-year high (last 5 bars excluded)."""
    try:
        if len(df) < 200:  # Reduced from 252
            return False
        
        high = safe_get_values(df['High'])
        close = safe_get_values(df['Close'])
        
        # 52-week (or available data) high
        lookback = min(252, len(high))
        prev_high = float(np.max(high[-lookback:-5]))
        
        # 真突破：收市價一定要高過之前一年高位（唔計最近 5 日）。
        # 以前用「距高位 5% 內」都當突破，結果成 20 隻被標成 52 週新高，
        # 同 StockScope 版（app/patterns.py）嘅定義唔一致。
        current = float(close[-1])
        return current > prev_high
    except Exception:
        return False


def is_consolidation_breakout(df, period=15):
    """Consolidation Breakout - Breaking out of range"""
    try:
        if len(df) < period + 5:
            return False
        
        high = safe_get_values(df['High'])
        low = safe_get_values(df['Low'])
        close = safe_get_values(df['Close'])
        
        # Consolidation range
        consol_high = float(np.max(high[-period:-3]))
        consol_low = float(np.min(low[-period:-3]))
        
        # Breaking above consolidation
        breakout = float(close[-1]) > consol_high
        
        return breakout
    except Exception:
        return False


def is_pullback_to_support(df):
    """Pullback to Support in Uptrend"""
    try:
        if len(df) < 30:
            return False
        
        close = safe_get_values(df['Close'])
        low = safe_get_values(df['Low'])
        
        # Overall uptrend
        uptrend = float(close[-1]) > float(close[-30])
        
        # 20-day MA as support
        ma20 = float(np.mean(close[-20:]))
        
        # Price near or bouncing from MA
        near_support = float(close[-1]) >= ma20 * 0.97 and float(close[-1]) <= ma20 * 1.03
        
        return uptrend and near_support
    except Exception:
        return False


# ============================================================
# PATTERN SCANNER
# ============================================================

def scan_patterns(symbols):
    """Scan all symbols for uptrend patterns"""
    matches = {}
    total = len(symbols)
    error_count = 0
    
    for i, symbol in enumerate(symbols):
        print(f"🔎 Scanning {symbol} ({i+1}/{total})...", end='\r')
        try:
            # Download data
            df = yf.download(symbol, period="1y", interval="1d", progress=False, auto_adjust=True)
            
            if df.empty:
                if DEBUG:
                    print(f"\n   ⚠️ {symbol}: No data returned")
                continue
            
            # Process DataFrame to handle multi-index columns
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
            
            # === Simple Trend Indicators (Most likely to trigger) ===
            if is_uptrend(df): detected.append('Uptrend')
            if is_price_rising(df): detected.append('Price Rising')
            if is_above_20ma(df): detected.append('Above 20 MA')
            if is_above_50ma(df): detected.append('Above 50 MA')
            if is_positive_momentum(df): detected.append('Positive Momentum')
            
            # === Original Patterns ===
            if is_ascending_triangle(df): detected.append('Triangle Ascending')
            if is_horizontal_breakout(df): detected.append('Horizontal S/R Breakout')
            if is_wedge_up(df): detected.append('Wedge Up')
            if is_channel_up(df): detected.append('Channel Up')
            if is_cup_and_handle(df): detected.append('Cup and Handle')
            
            # === New Chart Patterns ===
            if is_double_bottom(df): detected.append('Double Bottom')
            if is_inverse_head_and_shoulders(df): detected.append('Inverse Head and Shoulders')
            if is_bull_flag(df): detected.append('Bull Flag')
            if is_bull_pennant(df): detected.append('Bull Pennant')
            if is_rounding_bottom(df): detected.append('Rounding Bottom')
            if is_triple_bottom(df): detected.append('Triple Bottom')
            
            # === Moving Average Patterns ===
            if is_golden_cross(df): detected.append('Golden Cross')
            if is_price_above_moving_averages(df): detected.append('Price Above MAs')
            if is_ma_bullish_alignment(df): detected.append('MA Bullish Alignment')
            if is_ema_crossover(df): detected.append('EMA Crossover')
            
            # === Momentum Indicators ===
            if is_macd_bullish(df): detected.append('MACD Bullish')
            if is_macd_crossover(df): detected.append('MACD Crossover')
            if is_macd_histogram_rising(df): detected.append('MACD Histogram Rising')
            if is_rsi_bullish(df): detected.append('RSI Bullish')
            if is_rsi_breakout(df): detected.append('RSI Breakout')
            if is_stochastic_bullish(df): detected.append('Stochastic Bullish')
            
            # === Trend Strength ===
            if is_adx_strong_uptrend(df): detected.append('ADX Strong Uptrend')
            if is_higher_highs_higher_lows(df): detected.append('Higher Highs Higher Lows')
            if is_parabolic_sar_bullish(df): detected.append('Parabolic SAR Bullish')
            
            # === Volume Patterns ===
            if is_volume_breakout(df): detected.append('Volume Breakout')
            if is_obv_rising(df): detected.append('OBV Rising')
            if is_accumulation_distribution_bullish(df): detected.append('A/D Bullish')
            if is_volume_price_trend_bullish(df): detected.append('VPT Bullish')
            
            # === Volatility Patterns ===
            if is_bollinger_squeeze_breakout(df): detected.append('Bollinger Squeeze Breakout')
            if is_keltner_channel_breakout(df): detected.append('Keltner Breakout')
            if is_atr_expansion(df): detected.append('ATR Expansion')
            
            # === Candlestick Patterns ===
            if is_bullish_engulfing(df): detected.append('Bullish Engulfing')
            if is_morning_star(df): detected.append('Morning Star')
            if is_hammer(df): detected.append('Hammer')
            if is_three_white_soldiers(df): detected.append('Three White Soldiers')
            if is_bullish_harami(df): detected.append('Bullish Harami')
            if is_piercing_line(df): detected.append('Piercing Line')
            
            # === Breakout Patterns ===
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
# CHART GENERATION FUNCTIONS
# ============================================================

def get_chart_as_base64(symbol):
    """Fetches a chart from Finviz and returns it as a Base64 string."""
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'}
    finviz_symbol = "BTCUSD" if symbol == 'BTC-USD' else symbol
    chart_url = f"https://finviz.com/chart.ashx?t={finviz_symbol}&ty=c&ta=1&p=d&s=l"
    try:
        response = requests.get(chart_url, headers=headers, timeout=10)
        response.raise_for_status()
        if response.content:
            encoded_string = base64.b64encode(response.content).decode('utf-8')
            return f"data:image/png;base64,{encoded_string}"
    except requests.exceptions.RequestException as e:
        if DEBUG:
            print(f"\n   └─ ⚠️  Chart download failed for {symbol}")
    return None


def generate_macd_chart(symbol, period="90d", interval="1d"):
    """Generates a MACD (12, 26, 9) image for the symbol and returns base64 data URI."""
    try:
        df = yf.download(symbol, period=period, interval=interval, progress=False, auto_adjust=True)
        if df.empty:
            return None
        
        df = process_dataframe(df)
        if df is None or 'Close' not in df.columns:
            return None

        close = safe_get_values(df['Close'])
        if len(close) < 35:
            return None

        close_series = pd.Series(close)
        ema12 = close_series.ewm(span=12, adjust=False).mean()
        ema26 = close_series.ewm(span=26, adjust=False).mean()
        macd_series = ema12 - ema26
        signal_series = macd_series.ewm(span=9, adjust=False).mean()
        hist_series = (macd_series - signal_series).dropna()

        if len(hist_series) == 0:
            return None

        # Use simple index for x-axis
        x = np.arange(len(hist_series))
        y = hist_series.values
        macd_vals = macd_series.iloc[-len(hist_series):].values
        signal_vals = signal_series.iloc[-len(hist_series):].values

        mask_pos = y >= 0
        mask_neg = y < 0

        fig, ax = plt.subplots(figsize=(8, 2.6), dpi=160)

        # Histogram via bar chart
        colors = ['#27ae60' if v >= 0 else '#c0392b' for v in y]
        ax.bar(x, y, color=colors, alpha=0.6, width=0.8)

        # MACD and Signal lines
        ax.plot(x, macd_vals, color='#1f77b4', label='MACD', linewidth=1.4)
        ax.plot(x, signal_vals, color='#ff7f0e', label='Signal', linewidth=1.2)

        # Zero line
        ax.axhline(0, color='#888', linewidth=1, alpha=0.6)

        # Cosmetics
        ax.legend(loc='upper left', fontsize=8, frameon=False)
        ax.set_ylabel('Value', fontsize=9)
        ax.grid(True, linestyle='--', alpha=0.25)
        ax.tick_params(axis='x', which='both', labelbottom=False)
        for side in ['top', 'right']:
            ax.spines[side].set_visible(False)

        plt.tight_layout()
        buf = BytesIO()
        fig.savefig(buf, format='png')
        plt.close(fig)
        buf.seek(0)
        encoded = base64.b64encode(buf.read()).decode('utf-8')
        return f"data:image/png;base64,{encoded}"
    except Exception as e:
        if DEBUG:
            print(f"\n   └─ ⚠️  MACD chart failed for {symbol}: {e}")
        return None


# ============================================================
# HTML REPORT GENERATOR (WITH SEARCH BAR)
# ============================================================

def create_html_report(matches_data, total_scanned, min_patterns):
    """Generates a single HTML file from the scan results with search functionality."""
    html_template = """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Pattern Scan Report</title>
        <style>
            body {{ 
                font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; 
                background-color: #f0f2f5; 
                margin: 0; 
                padding: 20px; 
            }}
            h1 {{ 
                text-align: center; 
                color: #1c1e21; 
            }}
            .summary {{
                text-align: center;
                margin: 20px auto;
                padding: 15px;
                background-color: #fff;
                border-radius: 8px;
                max-width: 800px;
                box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            }}
            .summary h3 {{
                margin: 0 0 10px 0;
                color: #333;
            }}
            .filter-note {{
                background-color: #fff3cd;
                color: #856404;
                padding: 10px 15px;
                border-radius: 5px;
                margin: 10px 0;
                font-size: 0.9em;
            }}
            .pattern-legend {{
                display: flex;
                flex-wrap: wrap;
                justify-content: center;
                gap: 8px;
                margin-top: 10px;
            }}
            .legend-item {{
                background-color: #e3f2fd;
                padding: 4px 10px;
                border-radius: 15px;
                font-size: 0.8em;
                color: #1565c0;
            }}
            
            /* Search Bar Styles */
            .search-container {{
                max-width: 600px;
                margin: 20px auto;
                padding: 0 20px;
            }}
            .search-box {{
                display: flex;
                align-items: center;
                background-color: #fff;
                border-radius: 25px;
                box-shadow: 0 2px 8px rgba(0,0,0,0.1);
                padding: 5px 15px;
                transition: box-shadow 0.3s ease;
            }}
            .search-box:focus-within {{
                box-shadow: 0 4px 12px rgba(0,0,0,0.15);
            }}
            .search-icon {{
                font-size: 1.2em;
                margin-right: 10px;
                color: #666;
            }}
            .search-input {{
                flex: 1;
                border: none;
                outline: none;
                font-size: 1em;
                padding: 12px 0;
                background: transparent;
            }}
            .search-input::placeholder {{
                color: #999;
            }}
            .clear-btn {{
                background: none;
                border: none;
                cursor: pointer;
                font-size: 1.2em;
                color: #999;
                padding: 5px;
                display: none;
            }}
            .clear-btn:hover {{
                color: #666;
            }}
            .clear-btn.visible {{
                display: block;
            }}
            .search-stats {{
                text-align: center;
                margin-top: 10px;
                color: #666;
                font-size: 0.9em;
            }}
            .no-results-message {{
                text-align: center;
                padding: 40px;
                color: #666;
                font-size: 1.2em;
                display: none;
            }}
            
            .container {{ 
                display: flex; 
                flex-wrap: wrap; 
                justify-content: center; 
                gap: 20px; 
            }}
            .card {{ 
                background-color: #fff; 
                border: 1px solid #dddfe2; 
                border-radius: 8px; 
                box-shadow: 0 2px 4px rgba(0,0,0,0.1); 
                overflow: hidden; 
                width: 680px; 
                display: flex; 
                flex-direction: column; 
            }}
            .card.hidden {{
                display: none;
            }}
            .card-header {{ 
                padding: 12px 16px; 
                border-bottom: 1px solid #dddfe2;
                display: flex;
                justify-content: space-between;
                align-items: center;
            }}
            .card-header h2 {{ 
                margin: 0; 
                font-size: 1.2em; 
            }}
            .card-header a {{ 
                text-decoration: none; 
                color: #007bff; 
            }}
            .card-header a:hover {{ 
                text-decoration: underline; 
            }}
            .company-name {{
                font-size: 0.85em;
                color: #666;
                font-weight: normal;
                margin-left: 8px;
            }}
            .pattern-count {{
                background-color: #4CAF50;
                color: white;
                padding: 4px 12px;
                border-radius: 15px;
                font-size: 0.85em;
                font-weight: bold;
            }}
            .pattern-count.high {{
                background-color: #2196F3;
            }}
            .pattern-count.very-high {{
                background-color: #9C27B0;
            }}
            .card-patterns {{ 
                margin: 0; 
                padding: 12px 16px; 
                background-color: #f7f7f7; 
                font-size: 0.9em; 
                color: #555;
                line-height: 1.8;
            }}
            .pattern-tag {{
                display: inline-block;
                background-color: #e8f5e9;
                color: #2e7d32;
                padding: 3px 10px;
                border-radius: 4px;
                margin: 2px;
                font-size: 0.85em;
            }}
            .pattern-tag.trend {{
                background-color: #e3f2fd;
                color: #1565c0;
            }}
            .pattern-tag.momentum {{
                background-color: #fff3e0;
                color: #e65100;
            }}
            .pattern-tag.volume {{
                background-color: #fce4ec;
                color: #c2185b;
            }}
            .pattern-tag.breakout {{
                background-color: #f3e5f5;
                color: #7b1fa2;
            }}
            .card-subtitle {{ 
                margin: 0; 
                padding: 8px 16px; 
                background-color: #fafafa; 
                border-top: 1px solid #eee; 
                font-size: 0.9em; 
                color: #333; 
                font-weight: 600; 
            }}
            .card-chart {{ 
                flex-grow: 1; 
                display: flex; 
                align-items: center; 
                justify-content: center; 
            }}
            .card-chart img {{ 
                display: block; 
                width: 100%; 
                height: auto; 
            }}
            .chart-error {{ 
                width: 100%; 
                padding: 20px; 
                text-align: center; 
                background-color: #fafafa; 
                color: #888; 
                border-top: 1px solid #eee; 
            }}
            .chart-error a {{ 
                color: #007bff; 
            }}
            .no-results {{
                text-align: center;
                padding: 40px;
                color: #666;
                font-size: 1.2em;
            }}
            
            /* Highlight matching text */
            .highlight {{
                background-color: #ffeb3b;
                padding: 1px 2px;
                border-radius: 2px;
            }}
        </style>
    </head>
    <body>
        <h1>📊 技術形態偵測結果 (Pattern Scan Report)</h1>
    <div style="background:#fff3cd;color:#856404;border:1px solid #ffeaa7;border-radius:8px;padding:12px 16px;margin:14px auto;max-width:900px;text-align:center;font-size:15px">⚠️ 此頁由舊版掃描程式生成，形態定義同數字可能同 StockScope 有出入，請以 <a href="stockscope/" style="color:#856404;font-weight:700">美股 StockScope</a> 為準。</div>
        <p style="text-align:center; color: #666;">Generated on: {generation_date}</p>
        
        <!-- Search Bar -->
        <div class="search-container">
            <div class="search-box">
                <span class="search-icon">🔍</span>
                <input type="text" 
                       id="searchInput" 
                       class="search-input" 
                       placeholder="搜尋股票代碼或公司名稱 (Search by symbol or company name)..."
                       autocomplete="off">
                <button class="clear-btn" id="clearBtn" onclick="clearSearch()">✕</button>
            </div>
            <div class="search-stats" id="searchStats">
                顯示 <span id="visibleCount">{total_matches}</span> / {total_matches} 支股票
            </div>
        </div>
        
        <div class="summary">
            <h3>📈 掃描摘要 (Scan Summary)</h3>
            <p>總共掃描 <strong>{total_scanned}</strong> 支股票</p>
            <div class="filter-note">
                🔍 篩選條件：僅顯示 <strong>{min_patterns}+ 個形態</strong> 的股票<br>
                Filter: Only showing stocks with <strong>{min_patterns}+ patterns</strong>
            </div>
            <p>符合條件股票數：<strong>{total_matches}</strong> 支</p>
            <div class="pattern-legend">
                <span class="legend-item">📊 圖表形態 (Chart Patterns)</span>
                <span class="legend-item">📈 均線指標 (MA Patterns)</span>
                <span class="legend-item">⚡ 動能指標 (Momentum)</span>
                <span class="legend-item">📊 成交量 (Volume)</span>
                <span class="legend-item">🕯️ K線形態 (Candlestick)</span>
                <span class="legend-item">🚀 突破形態 (Breakout)</span>
            </div>
        </div>
        
        <div class="no-results-message" id="noResultsMessage">
            😕 沒有找到符合的股票 (No matching stocks found)
        </div>
        
        <div class="container" id="cardsContainer">
            {content}
        </div>
        
        <script>
            // Search functionality
            const searchInput = document.getElementById('searchInput');
            const clearBtn = document.getElementById('clearBtn');
            const cardsContainer = document.getElementById('cardsContainer');
            const visibleCountSpan = document.getElementById('visibleCount');
            const noResultsMessage = document.getElementById('noResultsMessage');
            const cards = document.querySelectorAll('.card');
            const totalCards = cards.length;
            
            // Debounce function for better performance
            function debounce(func, wait) {{
                let timeout;
                return function executedFunction(...args) {{
                    const later = () => {{
                        clearTimeout(timeout);
                        func(...args);
                    }};
                    clearTimeout(timeout);
                    timeout = setTimeout(later, wait);
                }};
            }}
            
            // Search function
            function performSearch() {{
                const searchTerm = searchInput.value.toLowerCase().trim();
                let visibleCount = 0;
                
                // Show/hide clear button
                if (searchTerm.length > 0) {{
                    clearBtn.classList.add('visible');
                }} else {{
                    clearBtn.classList.remove('visible');
                }}
                
                cards.forEach(card => {{
                    const symbol = card.getAttribute('data-symbol').toLowerCase();
                    const companyName = card.getAttribute('data-company').toLowerCase();
                    const patterns = card.getAttribute('data-patterns').toLowerCase();
                    
                    // Check if search term matches symbol, company name, or patterns
                    const matches = searchTerm === '' || 
                                   symbol.includes(searchTerm) || 
                                   companyName.includes(searchTerm) ||
                                   patterns.includes(searchTerm);
                    
                    if (matches) {{
                        card.classList.remove('hidden');
                        visibleCount++;
                    }} else {{
                        card.classList.add('hidden');
                    }}
                }});
                
                // Update visible count
                visibleCountSpan.textContent = visibleCount;
                
                // Show/hide no results message
                if (visibleCount === 0 && searchTerm !== '') {{
                    noResultsMessage.style.display = 'block';
                    cardsContainer.style.display = 'none';
                }} else {{
                    noResultsMessage.style.display = 'none';
                    cardsContainer.style.display = 'flex';
                }}
            }}
            
            // Clear search
            function clearSearch() {{
                searchInput.value = '';
                performSearch();
                searchInput.focus();
            }}
            
            // Add event listener with debounce
            searchInput.addEventListener('input', debounce(performSearch, 200));
            
            // Handle Enter key
            searchInput.addEventListener('keydown', function(e) {{
                if (e.key === 'Escape') {{
                    clearSearch();
                }}
            }});
            
            // Focus search on page load
            window.addEventListener('load', function() {{
                searchInput.focus();
            }});
            
            // Keyboard shortcut: Press '/' to focus search
            document.addEventListener('keydown', function(e) {{
                if (e.key === '/' && document.activeElement !== searchInput) {{
                    e.preventDefault();
                    searchInput.focus();
                }}
            }});
        </script>
    </body>
    </html>
    """

    card_template = """
    <div class="card" data-symbol="{symbol_raw}" data-company="{company_name}" data-patterns="{patterns_searchable}">
        <div class="card-header">
            <h2>
                <a href="{url}" target="_blank">{symbol}</a>
                <span class="company-name">{company_name}</span>
            </h2>
            <span class="pattern-count {count_class}">{pattern_count} 個形態</span>
        </div>
        <div class="card-patterns">
            📈 <strong>Detected Patterns:</strong><br>
            {pattern_tags}
        </div>
        <div class="card-chart">
            {price_chart_html}
        </div>
        <p class="card-subtitle">MACD (12, 26, 9)</p>
        <div class="card-chart">
            {macd_chart_html}
        </div>
    </div>
    """
    
    # Pattern categorization for styling
    trend_patterns = ['Uptrend', 'Price Rising', 'Above 20 MA', 'Above 50 MA', 'Positive Momentum', 
                      'Golden Cross', 'Price Above MAs', 'MA Bullish Alignment', 'EMA Crossover',
                      'ADX Strong Uptrend', 'Higher Highs Higher Lows', 'Parabolic SAR Bullish']
    momentum_patterns = ['MACD Bullish', 'MACD Crossover', 'MACD Histogram Rising', 
                         'RSI Bullish', 'RSI Breakout', 'Stochastic Bullish']
    volume_patterns = ['Volume Breakout', 'OBV Rising', 'A/D Bullish', 'VPT Bullish']
    breakout_patterns = ['52-Week High Breakout', 'Consolidation Breakout', 'Pullback to Support',
                         'Horizontal S/R Breakout', 'Bollinger Squeeze Breakout', 'Keltner Breakout']
    
    content_html = ""
    
    if not matches_data:
        content_html = '<div class="no-results">❌ 沒有符合條件的股票 (No stocks meet the criteria)</div>'
    else:
        for item in matches_data:
            if item.get('chart_base64'):
                price_chart_html = f'<a href="{item["url"]}" target="_blank"><img src="{item["chart_base64"]}" alt="Chart for {item["symbol_display"]}"></a>'
            else:
                price_chart_html = f'<div class="chart-error">Could not load chart. <a href="{item["url"]}" target="_blank">View on Finviz</a></div>'

            if item.get('macd_base64'):
                macd_chart_html = f'<img src="{item["macd_base64"]}" alt="MACD for {item["symbol_display"]}">'
            else:
                macd_chart_html = '<div class="chart-error">Could not generate MACD.</div>'

            # Create pattern tags with categories
            patterns = item['patterns']
            pattern_tags = ''
            for p in patterns:
                cn_name = pattern_names.get(p, p)
                if p in trend_patterns:
                    pattern_tags += f'<span class="pattern-tag trend">{cn_name}</span>'
                elif p in momentum_patterns:
                    pattern_tags += f'<span class="pattern-tag momentum">{cn_name}</span>'
                elif p in volume_patterns:
                    pattern_tags += f'<span class="pattern-tag volume">{cn_name}</span>'
                elif p in breakout_patterns:
                    pattern_tags += f'<span class="pattern-tag breakout">{cn_name}</span>'
                else:
                    pattern_tags += f'<span class="pattern-tag">{cn_name}</span>'
            
            # Determine count class for styling
            pattern_count = len(patterns)
            if pattern_count >= 20:
                count_class = "very-high"
            elif pattern_count >= 15:
                count_class = "high"
            else:
                count_class = ""
            
            # Create searchable patterns string (both English and Chinese)
            patterns_searchable = ' '.join(patterns + [pattern_names.get(p, p) for p in patterns])
            
            content_html += card_template.format(
                symbol=item['symbol_display'],
                symbol_raw=item['symbol_display'],
                company_name=item.get('company_name', item['symbol_display']),
                url=item['url'],
                pattern_count=pattern_count,
                count_class=count_class,
                pattern_tags=pattern_tags,
                patterns_searchable=patterns_searchable,
                price_chart_html=price_chart_html,
                macd_chart_html=macd_chart_html
            )
    
    generation_date = time.strftime("%Y-%m-%d %H:%M:%S")
    final_html = html_template.format(
        generation_date=generation_date, 
        content=content_html,
        total_scanned=total_scanned,
        total_matches=len(matches_data),
        min_patterns=min_patterns
    )
    
    final_html = _apply_redirect(final_html, "pattern_scan_report.html")
    with open(html_output_file, 'w', encoding='utf-8') as f:
        f.write(final_html)
    
    print(f"\n✅ HTML report generated: {html_output_file}")
    return html_output_file


# ============================================================
# MAIN EXECUTION
# ============================================================

if __name__ == '__main__':
    stocks = [
    'AA',
    'AAL',
    'AAOI',
    'AAPL',
    'ABEV',
    'ABNB',
    'ABT',
    'ACB',
    'ACGL',
    'ACHR',
    'ACN',
    'ACWI',
    'ADBE',
    'ADDYY',
    'ADI',
    'ADMA',
    'ADP',
    'AEHR',
    'AFRM',
    'AGNC',
    'AI',
    'AIQUY',
    'ALM',
    'AMAT',
    'AMC',
    'AMD',
    'AME',
    'AMPX',
    'AMZN',
    'ANT',
    'APD',
    'APH',
    'APLD',
    'APP',
    'APPS',
    'APTV',
    'ARKF',
    'ARKG',
    'ARKK',
    'ARKQ',
    'ARM',
    'ASAN',
    'ASML',
    'ASTS',
    'ATI',
    'AUR',
    'AVAV',
    'AVGO',
    'AXON',
    'AXP',
    'AXTI',
    'BA',
    'BABA',
    'BAC',
    'BB',
    'BBAI',
    'BBD',
    'BE',
    'BEKE',
    'BIDU',
    'BILI',
    'BITO',
    'BKKT',
    'BKNG',
    'BKSY',
    'BLK',
    'BLSH',
    'BMNR',
    'BMNU',
    'BSX',
    'BTC-USD',
    'BTG',
    'BWXT',
    'BYND',
    'CABO',
    'CAVA',
    'CCJ',
    'CCL',
    'CDE',
    'CEG',
    'CELH',
    'CGC',
    'CIFR',
    'CLF',
    'CLSK',
    'CME',
    'COHR',
    'COIN',
    'COKE',
    'CONL',
    'CORZ',
    'COST',
    'CPNG',
    'CRCL',
    'CRM',
    'CRS',
    'CRSP',
    'CRWD',
    'CRWV',
    'CSCO',
    'CVNA',
    'DAMD',
    'DASH',
    'DB',
    'DBJP',
    'DBX',
    'DDOG',
    'DELL',
    'DEO',
    'DIA',
    'DIS',
    'DJT',
    'DKNG',
    'DLTR',
    'DNN',
    'DOCN',
    'DOCS',
    'DOCU',
    'DRAM',
    'DRIP',
    'DTEGF',
    'DVLT',
    'EEM',
    'EL',
    'EMXC',
    'ENPH',
    'EQIX',
    'EQX',
    'ERY',
    'ESTC',
    'ETHA',
    'ETSY',
    'EXPE',
    'EZGO',
    'F',
    'FCX',
    'FDX',
    'FGL',
    'FIG',
    'FLNC',
    'FLY',
    'FRSH',
    'FSLY',
    'FTNT',
    'FUTU',
    'FVRR',
    'FXI',
    'GBTC',
    'GD',
    'GDDY',
    'GDX',
    'GEV',
    'GHM',
    'GILT',
    'GLD',
    'GLW',
    'GME',
    'GMM',
    'GOOG',
    'GOOGL',
    'GPRO',
    'GPUS',
    'GRAB',
    'GS',
    'GSAT',
    'GTLB',
    'GWRE',
    'HBAN',
    'HD',
    'HEWJ',
    'HIVE',
    'HL',
    'HON',
    'HOOD',
    'HPE',
    'HPQ',
    'HTZ',
    'HUBS',
    'HXL',
    'HYG',
    'IAUX',
    'IBIT',
    'IBKR',
    'IBM',
    'ICHR',
    'IFNNY',
    'IGV',
    'ILMN',
    'INDA',
    'INOD',
    'INTC',
    'INTU',
    'IONQ',
    'IOT',
    'IOVA',
    'IQ',
    'IRDM',
    'IRE',
    'IREN',
    'ISRG',
    'ITUB',
    'IWM',
    'JBLU',
    'JD',
    'JNJ',
    'JOBY',
    'JPM',
    'KEEL',
    'KO',
    'KODK',
    'KORU',
    'KRE',
    'KRMN',
    'KTOS',
    'KULR',
    'KVYO',
    'KWEB',
    'LAES',
    'LGHL',
    'LI',
    'LIF',
    'LIN',
    'LITE',
    'LLY',
    'LMT',
    'LOGI',
    'LOW',
    'LQD',
    'LULU',
    'LUNR',
    'LVMUY',
    'MA',
    'MANU',
    'MAR',
    'MARA',
    'MATX',
    'MBGAF',
    'MCD',
    'MCHP',
    'MCO',
    'MDA',
    'MDB',
    'META',
    'MMM',
    'MNTS',
    'MP',
    'MRCY',
    'MRK',
    'MRNA',
    'MRVL',
    'MSFT',
    'MSTR',
    'MSTU',
    'MTCH',
    'MTLS',
    'MTRN',
    'MU',
    'MUU',
    'NBIS',
    'NCLH',
    'NCPL',
    'NET',
    'NEU',
    'NFLX',
    'NIO',
    'NKE',
    'NOC',
    'NOK',
    'NOW',
    'NOWL',
    'NRIX',
    'NTAP',
    'NTES',
    'NU',
    'NVAX',
    'NVD',
    'NVDA',
    'NVDL',
    'NVTS',
    'OILU',
    'OKLL',
    'OKLO',
    'OKTA',
    'ONDS',
    'ONFO',
    'OPEN',
    'OPTX',
    'ORBS',
    'ORCL',
    'OTLK',
    'OTLY',
    'OWL',
    'PACB',
    'PANW',
    'PATH',
    'PBR',
    'PDD',
    'PFE',
    'PH',
    'PINS',
    'PKE',
    'PL',
    'PLTD',
    'PLTR',
    'PLUG',
    'PM',
    'POET',
    'PTON',
    'PWR',
    'PYPL',
    'QBTS',
    'QCOM',
    'QNME',
    'QQQ',
    'QS',
    'QTEX',
    'QUBT',
    'RACE',
    'RBC',
    'RBLX',
    'RBRK',
    'RCL',
    'RCON',
    'RDDT',
    'RDW',
    'RGTI',
    'RGTZ',
    'RIG',
    'RIOT',
    'RIVN',
    'RKLB',
    'RKT',
    'RL',
    'RMSG',
    'RR',
    'RTX',
    'RVLV',
    'RXRX',
    'RXT',
    'SAP',
    'SBUX',
    'SCHD',
    'SCO',
    'SDOW',
    'SE',
    'SES',
    'SGOV',
    'SHOP',
    'SIDU',
    'SKHY',
    'SLGB',
    'SLNH',
    'SLV',
    'SMCI',
    'SMR',
    'SNAP',
    'SNDK',
    'SNDQ',
    'SNDU',
    'SNOW',
    'SNXX',
    'SOFI',
    'SOUN',
    'SOXL',
    'SOXS',
    'SOXX',
    'SPCE',
    'SPCH',
    'SPCX',
    'SPDN',
    'SPIR',
    'SPY',
    'SQQQ',
    'STLA',
    'STM',
    'STX',
    'SXTC',
    'T',
    'TAL',
    'TDOC',
    'TDY',
    'TE',
    'TEAM',
    'TECK',
    'TEM',
    'TLT',
    'TQQQ',
    'TSAT',
    'TSDD',
    'TSLA',
    'TSLG',
    'TSLL',
    'TSM',
    'TTD',
    'TTMI',
    'TWLO',
    'TZA',
    'U',
    'UBER',
    'UEC',
    'UL',
    'UNG',
    'UNH',
    'UPST',
    'UPWK',
    'USO',
    'UVIX',
    'UWMC',
    'V',
    'VALE',
    'VICR',
    'VIVS',
    'VIXY',
    'VOYG',
    'VRRM',
    'VRT',
    'VSAT',
    'VST',
    'VTRS',
    'VZ',
    'WAT',
    'WDAY',
    'WDC',
    'WFC',
    'WFF',
    'WMT',
    'WULF',
    'XLE',
    'XLF',
    'XLU',
    'XPEV',
    'XYZ',
    'YELP',
    'YSS',
    'YSXT',
    'Z',
    'ZENA',
    'ZM',
    ]

    print("\n" + "="*60)
    print("📊 COMPREHENSIVE TECHNICAL PATTERN SCANNER")
    print("="*60)
    print(f"\n🔍 Scanning {len(stocks)} symbols for uptrend patterns...")
    print("   This includes:")
    print("   • Simple Trend Indicators (Uptrend, MA Position)")
    print("   • Chart Patterns (Cup & Handle, Double Bottom, etc.)")
    print("   • Moving Average Patterns (Golden Cross, MA Alignment)")
    print("   • Momentum Indicators (MACD, RSI, Stochastic)")
    print("   • Volume Patterns (OBV, Volume Breakout)")
    print("   • Candlestick Patterns (Engulfing, Hammer, etc.)")
    print("   • Breakout Patterns (52-Week High, Consolidation)")
    print(f"\n   Debug mode: {'ON' if DEBUG else 'OFF'}")
    print(f"   HTML filter: {MIN_PATTERNS_FOR_HTML}+ patterns required")
    print(f"   Git push: {'ENABLED' if GIT_ENABLED else 'DISABLED'}")
    print("\n")

    results = scan_patterns(stocks)

    if not results:
        print("\n" + "="*60)
        print("⚠️ No patterns detected in any of the scanned symbols.")
        print("="*60)
        print("\nPossible reasons:")
        print("1. Network issues preventing data download")
        print("2. Market conditions not matching any patterns")
        print("3. Set DEBUG = True to see detailed errors")
        print("\nTrying a quick test with a few symbols...")
        
        # Quick test
        test_symbols = ['AAPL', 'MSFT', 'GOOGL']
        for sym in test_symbols:
            try:
                df = yf.download(sym, period="1mo", interval="1d", progress=False)
                print(f"\n{sym}: Downloaded {len(df)} rows")
                if not df.empty:
                    print(f"  Columns: {list(df.columns)}")
                    if isinstance(df.columns, pd.MultiIndex):
                        print("  ⚠️ Multi-index columns detected!")
            except Exception as e:
                print(f"\n{sym}: Error - {e}")
    else:
        all_matches_data = []
        
        # Sort results by number of patterns detected (descending)
        sorted_results = sorted(results.items(), key=lambda x: len(x[1]), reverse=True)
        
        print(f"\n✅ Found {len(sorted_results)} stocks with bullish patterns!")
        print("\n" + "-"*60)
        print("Fetching company names and preparing detailed report...")
        print("-"*60 + "\n")
        
        # Fetch company names for all matched symbols
        matched_symbols = [symbol for symbol, _ in sorted_results]
        company_names = get_company_names_batch(matched_symbols)
        
        for symbol, patterns in sorted_results:
            if symbol == 'BTC-USD':
                url = "https://finviz.com/crypto_charts.ashx?t=BTCUSD&ty=c&ta=1&p=d"
                symbol_display = "BTCUSD"
            else:
                url = f"https://finviz.com/quote.ashx?t={symbol}&p=d"
                symbol_display = symbol.upper()

            company_name = company_names.get(symbol, symbol_display)
            
            print(f"🔹 {symbol_display} - {company_name} ({len(patterns)} patterns)")
            pattern_preview = ', '.join(patterns[:5])
            if len(patterns) > 5:
                pattern_preview += f'... (+{len(patterns)-5} more)'
            print(f"   └─ {pattern_preview}")

            chart_base64 = get_chart_as_base64(symbol)
            macd_base64 = generate_macd_chart(symbol, period="90d", interval="1d")

            all_matches_data.append({
                'symbol_display': symbol_display,
                'company_name': company_name,
                'url': url,
                'patterns': patterns,
                'pattern_text': ', '.join([pattern_names.get(p, p) for p in patterns]),
                'pattern_count': len(patterns),
                'chart_base64': chart_base64,
                'macd_base64': macd_base64
            })

            time.sleep(0.2)

        # Save ALL results to CSV (no filter)
        csv_data = [
            (item['symbol_display'], item['company_name'], item['pattern_count'], item['url'], item['pattern_text']) 
            for item in all_matches_data
        ]
        df_output = pd.DataFrame(csv_data, columns=["Symbol", "Company Name", "Pattern Count", "URL", "Patterns"])
        df_output.to_csv(csv_output_file, index=False, encoding='utf-8-sig')
        print(f"\n✅ CSV results saved to: {csv_output_file}")
        print(f"   (Contains all {len(all_matches_data)} stocks with patterns)")

        # Filter for HTML report - only stocks with more than MIN_PATTERNS_FOR_HTML patterns
        filtered_matches_data = [item for item in all_matches_data if item['pattern_count'] > MIN_PATTERNS_FOR_HTML]
        
        print(f"\n📊 Filtering for HTML report:")
        print(f"   • Minimum patterns required: > {MIN_PATTERNS_FOR_HTML}")
        print(f"   • Stocks meeting criteria: {len(filtered_matches_data)} / {len(all_matches_data)}")

        # Generate HTML report with filtered data
        report_path = create_html_report(filtered_matches_data, len(stocks), MIN_PATTERNS_FOR_HTML)
        
        # ============================================================
        # AUTO GIT PUSH
        # ============================================================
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
        print(f"\n📊 Total stocks scanned: {len(stocks)}")
        print(f"✅ Stocks with any bullish patterns: {len(sorted_results)}")
        print(f"🎯 Stocks with >{MIN_PATTERNS_FOR_HTML} patterns (in HTML): {len(filtered_matches_data)}")
        print(f"\n📁 Files saved to: {output_dir}")
        print("   • pattern_scan_results.csv (all stocks with patterns)")
        print(f"   • pattern_scan_report.html (stocks with >{MIN_PATTERNS_FOR_HTML} patterns)")
        if GIT_ENABLED:
            print(f"\n🌐 GitHub: https://github.com/matthewyuwanghin/HTML/blob/main/pattern_scan_report.html")
        print("\n🌐 Report opened in your browser.")
        print("\n🔍 Search Tips:")
        print("   • Type in the search box to filter by symbol or company name")
        print("   • Press '/' to quickly focus the search bar")
        print("   • Press 'Escape' to clear the search")
        print("="*60 + "\n")