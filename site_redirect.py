#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""舊網域 → 新網域跳轉（GitHub Pages 唔會自動 redirect 舊 github.io）。

背景：GitHub 改咗用戶名之後（`matthewyuwanghin` → `matthewyuyu`），
`https://matthewyuwanghin.github.io/HTML/...` **唔會**自動跳去新網址
（GitHub 只 redirect repo 頁面同 git 操作，Pages 網域冇 redirect）。

呢個 module 會喺每一頁 `<head>` 插入兩樣嘢：

1. `<link rel="canonical" href="https://matthewyuyu.github.io/HTML/...">`
   —— 正式網址講清楚，避免 SEO 混亂
2. 一段 JS：**只喺舊 host 載入時**，即刻 `location.replace` 去同一路徑新 host

新網域上嘅頁面完全唔受影響（host 唔喺 `OLD_HOSTS` 就乜都唔做）。
如果舊 host 因為任何原因仍然 serve 到（GitHub 有時會有殘留），呢段就會即刻跳走。
"""
from __future__ import annotations

OLD_HOSTS = ("matthewyuwanghin.github.io",)
NEW_HOST = "matthewyuyu.github.io"
REPO_PATH = "HTML"          # 舊 project site 嘅 repo 名（路徑唔變，只換 host）
MARKER = "data-old-host-redirect"


def canonical(path: str = "") -> str:
    """`stockscope/` → https://matthewyuyu.github.io/HTML/stockscope/"""
    p = (path or "").lstrip("/")
    return f"https://{NEW_HOST}/{REPO_PATH}/" + p


def head_html(path: str = "") -> str:
    olds = ", ".join('"%s"' % h for h in OLD_HOSTS)
    return (
        f'<link rel="canonical" href="{canonical(path)}">\n'
        f'<script {MARKER}="1">/* 舊網域 → 新網域（同路徑，只喺舊 host 觸發） */'
        f'(function(){{var o=[{olds}],n="{NEW_HOST}";'
        f'if(o.indexOf(location.hostname)<0)return;'
        f'location.replace(location.protocol+"//"+n+location.pathname'
        f'+location.search+location.hash);}})();</script>\n'
    )


def apply_redirect(html: str, path: str = "") -> str:
    """喺 `<head>` 之後插入 canonical ＋ 舊網域跳轉（重複呼叫唔會加多過一次）。"""
    if MARKER in html:
        return html
    snippet = head_html(path)
    for anchor in ("<head>", "<head ", "<HEAD>"):
        i = html.find(anchor)
        if i >= 0:
            j = html.find(">", i) + 1
            return html[:j] + "\n" + snippet + html[j:]
    return snippet + html


if __name__ == "__main__":       # 手動檢查輸出
    print(head_html("stockscope/"))
