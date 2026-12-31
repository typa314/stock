# -*- coding: utf-8 -*-
"""
core/trading_day.py - 判斷今天台股是否真的有開盤（休市日停止推播用）

兩層判斷：
  1. 證交所官方開休市日曆：國定假日、春節等排定休市。
  2. 加權指數最後成交日是否為今天：涵蓋颱風等臨時休市。
"""
import logging
from datetime import datetime

import requests

from core.constants import TW_TZ, HEADERS
from core.quote_hub import twse_limiter

logger = logging.getLogger("trading_day")

_closed_dates_by_year = {}   # {2027: {"2027-01-01", ...}}
_open_confirmed_date = None  # 已確認有開盤的日期，當天不再重查


def _fetch_closed_dates(year):
    """取得該年度證交所休市日期集合；查不到回傳 None"""
    if year in _closed_dates_by_year:
        return _closed_dates_by_year[year]
    try:
        url = f"https://www.twse.com.tw/rwd/zh/holidaySchedule/holidaySchedule?response=json&date={year}0101"
        rows = requests.get(url, headers=HEADERS, timeout=8).json().get("data") or []
        # 日曆也列出「開始交易日」「最後交易日」，這些日子有開盤
        closed = {r[0] for r in rows if r[0].startswith(f"{year}-") and "交易日" not in r[1]}
        if not closed:
            raise ValueError("日曆沒有該年度資料")
        _closed_dates_by_year[year] = closed
        return closed
    except Exception as e:
        logger.warning(f"證交所休市日曆查詢失敗: {e}")
        return None


def _fetch_last_trade_date():
    """取得加權指數最後成交日 (YYYY-MM-DD)，Yahoo 優先、證交所備援；查不到回傳 None"""
    try:
        url = "https://query1.finance.yahoo.com/v8/finance/chart/%5ETWII?interval=1m&range=1d"
        meta = requests.get(url, headers=HEADERS, timeout=8).json()["chart"]["result"][0]["meta"]
        return datetime.fromtimestamp(meta["regularMarketTime"], TW_TZ).strftime("%Y-%m-%d")
    except Exception as e:
        logger.warning(f"Yahoo 加權指數最後成交日查詢失敗，改查證交所: {e}")
    try:
        twse_limiter.wait()
        url = "https://mis.twse.com.tw/stock/api/getStockInfo.jsp?ex_ch=tse_t00.tw&json=1&delay=0"
        d = requests.get(url, headers=HEADERS, timeout=8).json()["msgArray"][0]["d"]
        return datetime.strptime(d, "%Y%m%d").strftime("%Y-%m-%d")
    except Exception as e:
        logger.warning(f"證交所加權指數最後成交日查詢失敗: {e}")
        return None


def is_trading_day():
    """
    今天台股是否有開盤。
    日曆列為休市 -> 否；指數今天有成交 -> 是（當天不再重查）。
    沒有成交或查不到 -> 否，寧可不推播，下一輪再查。
    """
    global _open_confirmed_date
    now = datetime.now(TW_TZ)
    today = now.strftime("%Y-%m-%d")
    if _open_confirmed_date == today:
        return True

    closed = _fetch_closed_dates(now.year)
    if closed is not None and today in closed:
        return False

    if _fetch_last_trade_date() != today:
        return False
    _open_confirmed_date = today
    return True
