# -*- coding: utf-8 -*-
"""
yfinance.download 的執行緒安全包裝。

yfinance 用模組層級的共用變數（shared._DFS）存放下載結果，多個執行緒同時呼叫時，
會拿到別檔股票的資料（實測 6 執行緒同時下載，48 次有 40 次錯）。
LINE 查詢與推播在不同執行緒執行，所以一律從這裡下載，同一時間只跑一個。
"""

import threading

import yfinance as yf

_DOWNLOAD_LOCK = threading.Lock()


def download(*args, **kwargs):
    with _DOWNLOAD_LOCK:
        return yf.download(*args, **kwargs)
