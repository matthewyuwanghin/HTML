"""公司名稱解析：唔再 hard code 任何股票名。

三層來源（優先次序）：
  1. ``data/names_zh.json``  —— 可選嘅中文名覆寫表（純資料檔，可以刪）
  2. ``data/names.json``     —— 由供應商（yfinance）自動抓到嘅公司名，會自動累積
  3. ticker 本身             —— 兩樣都冇（例如新上市／供應商未收錄）

用法：
    from app import names
    names.resolve(["7203.T", "285A.T"])   # 補抓未有名嘅股票（會寫返 data/names.json）
    names.display("7203.T")               # 顯示用名稱（中文 > 供應商 > ticker）

加新股票時，只需要將 ticker 加入 ``app/universe.py``；
下一次 export 會自動問供應商攞公司名，唔需要改 code、唔需要改 dict。
CLI：
    python3 -m app.names 7203.T 9984.T    # 即時查／補抓指定股票
    python3 -m app.names --universe       # 補抓整個 universe
"""
from __future__ import annotations

import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

DATA_DIR = Path(os.environ.get("NAMES_DIR") or (Path(__file__).resolve().parents[1] / "data"))
NAMES_PATH = Path(os.environ.get("NAMES_FILE") or (DATA_DIR / "names.json"))
ZH_PATH = Path(os.environ.get("NAMES_ZH_FILE") or (DATA_DIR / "names_zh.json"))

_CACHE: dict[str, str] = {}
_CACHE_READY = {"v": False}
_ZH: dict[str, str] | None = None
_LOADED = {"n": 0}


def _read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8")) or {}
    except Exception:                                     # noqa: BLE001
        return {}


def _norm(d: dict) -> dict[str, str]:
    out: dict[str, str] = {}
    for k, v in (d or {}).items():
        if not isinstance(v, str):
            continue
        t = str(k).strip().upper()
        nm = " ".join(v.split())
        if t and nm and nm.upper() != t:
            out[t] = nm
    return out


# ---------------------------------------------------------------- 中文覆寫表
def load_zh(refresh: bool = False) -> dict[str, str]:
    """讀 ``data/names_zh.json``（有 ``names`` 包住或者淨係 key→value 都接受）。"""
    global _ZH
    if _ZH is not None and not refresh:
        return _ZH
    raw = _read_json(ZH_PATH)
    if isinstance(raw, dict) and isinstance(raw.get("names"), dict):
        raw = raw["names"]
    _ZH = _norm(raw)
    return _ZH


# ------------------------------------------------------------ 供應商名稱快取
def load(refresh: bool = False) -> dict[str, str]:
    """讀 ``data/names.json``（供應商抓到嘅名）。"""
    global _CACHE
    if _CACHE_READY["v"] and not refresh:
        return _CACHE
    raw = _read_json(NAMES_PATH)
    _CACHE = _norm(raw.get("names") if isinstance(raw, dict) else raw)
    _CACHE_READY["v"] = True
    _LOADED["n"] = len(_CACHE)
    return _CACHE


def save() -> None:
    """寫返 ``data/names.json``（自動建立資料夾）。"""
    try:
        NAMES_PATH.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "_note": "由 app/names.py 自動抓（yfinance longName/shortName）。可以隨時刪，會自動重建。",
            "updated": time.strftime("%Y-%m-%d"),
            "names": dict(sorted((_CACHE or {}).items())),
        }
        tmp = NAMES_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
        tmp.replace(NAMES_PATH)
        _CACHE_READY["v"] = True
    except Exception:                                     # noqa: BLE001
        pass


# ---------------------------------------------------------------- 供應商查詢
def _provider_name(ticker: str) -> str | None:
    """問供應商攞公司名；攞唔到就回 None。"""
    try:
        from .data import get_info                        # 延遲匯入，避免循環
        info = get_info(ticker) or {}
    except Exception:                                     # noqa: BLE001
        return None
    for key in ("longName", "shortName", "displayName"):
        v = info.get(key)
        if isinstance(v, str) and v.strip():
            nm = " ".join(v.split())
            if nm.upper() != ticker.upper():
                return nm
    return None


def resolve(tickers: list[str], workers: int = 8, limit: int = 0, persist: bool = True) -> dict:
    """補抓未有名嘅 ticker，寫返 names.json。回傳 {ticker: name}（今次新抓到嘅）。"""
    load()
    zh = load_zh()
    todo = []
    for t in tickers or []:
        t = str(t).strip().upper()
        if not t or t in _CACHE or t in zh:
            continue
        if t not in todo:
            todo.append(t)
    if limit and len(todo) > limit:
        todo = todo[:limit]
    got: dict[str, str] = {}
    if todo:
        with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
            futs = {ex.submit(_provider_name, t): t for t in todo}
            for f in as_completed(futs):
                t = futs[f]
                try:
                    nm = f.result()
                except Exception:                         # noqa: BLE001
                    nm = None
                if nm:
                    got[t] = nm
                    _CACHE[t] = nm
        _LOADED["n"] = len(_CACHE)
        if got and persist:
            save()
    return got


# -------------------------------------------------------------------- 顯示用
def display(ticker: str, fallback: bool = True) -> str:
    """顯示名稱：中文覆寫 > 供應商 > ticker。"""
    t = str(ticker or "").strip().upper()
    if not t:
        return ""
    nm = load_zh().get(t) or load().get(t)
    if nm:
        return nm
    return t if fallback else ""


def name(ticker: str) -> str | None:
    """同 display() 一樣，但攞唔到就回 None（俾程式判斷「仲未有公司名」）。"""
    return display(ticker, fallback=False) or None


def status() -> dict:
    load()
    return {"provider_cached": len(_CACHE), "zh_overlay": len(load_zh()),
            "names_file": str(NAMES_PATH), "zh_file": str(ZH_PATH)}


# ------------------------------------------------------------------------ CLI
def _main() -> None:
    import sys

    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--universe" in sys.argv or not args:
        from .universe import DEFAULT_UNIVERSE
        args = list(DEFAULT_UNIVERSE)
        print(f"補抓 universe {len(args)} 隻 …", flush=True)
    got = resolve(args, workers=8)
    print(f"新抓到 {len(got)} 個名稱（已寫入 {NAMES_PATH}）")
    for t in args[:40]:
        print(f"  {t:10} {display(t)}")
    if len(args) > 40:
        print(f"  … 其餘 {len(args) - 40} 隻省略")
    print(status())


if __name__ == "__main__":
    _main()
