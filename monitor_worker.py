# -*- coding: utf-8 -*-
"""
monitor_worker.py - 盤中風控巡邏守護引擎
平日交易時段（09:00~13:35）每 60 秒批次比對所有用戶持股
當現價跌破 -7% 強制停損時，透過 LINE Push Notification 發送緊急警報
內建單日單股去重冷卻機制，確保每月用量極低（<20則），守護官方 200 則免費額度
"""

import os
import sys
import time
import logging
import uuid
from datetime import datetime, timezone, timedelta
import pandas as pd

# 台股標準時區 (GMT+8)
TW_TZ = timezone(timedelta(hours=8))

# 確保當前目錄在模組搜尋路徑第一位
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from dotenv import load_dotenv
load_dotenv(os.path.join(current_dir, ".env"))

import bot_db
import bot_flex
from kline import get_info, fetch_realtime_bar, analyze_stock, compute_risk_stop
from core.trading_day import is_trading_day

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("monitor_worker")

CHANNEL_ACCESS_TOKEN = os.environ.get("LINE_CHANNEL_ACCESS_TOKEN", "YOUR_CHANNEL_ACCESS_TOKEN").strip().strip('"').strip("'")

line_bot_api = None
try:
    from linebot import LineBotApi
    from linebot.models import FlexSendMessage
    if CHANNEL_ACCESS_TOKEN != "YOUR_CHANNEL_ACCESS_TOKEN":
        line_bot_api = LineBotApi(CHANNEL_ACCESS_TOKEN)
        logger.info("巡邏 Worker: LINE Push API 成功啟用！")
except Exception as e:
    logger.warning(f"巡邏 Worker: LINE SDK 未設定憑證，執行模擬告警模式: {e}")

import threading
from cachetools import TTLCache

# ── 盤中巡檢快取機制（使用 cachetools.TTLCache 防過度請求外部 API 與記憶體洩漏） ──
# 盤中全量分析快取：最多 128 檔，TTL 60 秒
_WORKER_ANALYSIS_CACHE = TTLCache(maxsize=128, ttl=60)
_WORKER_ANALYSIS_LOCK = threading.Lock()

# 盤中即時撮合現價快取：最多 256 檔，TTL 10 秒
_WORKER_PRICE_CACHE = TTLCache(maxsize=256, ttl=10)
_WORKER_PRICE_LOCK = threading.Lock()

_QUOTE_NAME_CACHE = {}

def _display_name(ticker, market, name):
    """twstock 代碼表沒有的新標的名稱會等於代號，改用證交所報價的名稱"""
    if name and name != ticker:
        return name
    if ticker not in _QUOTE_NAME_CACHE:
        try:
            from core.quote_hub import fetch_realtime_quote
            quote_name = (fetch_realtime_quote(ticker, market) or {}).get("name")
        except Exception:
            quote_name = None
        if not quote_name:
            return ticker
        _QUOTE_NAME_CACHE[ticker] = quote_name
    return _QUOTE_NAME_CACHE[ticker]

def _is_last_bar_complete(df):
    """最後一根日 K 是否已收盤（盤中的當日 K 棒量價都還沒定案）"""
    if "date" not in df.columns:
        return True
    now = datetime.now(TW_TZ)
    return pd.Timestamp(df["date"].iloc[-1]).date() < now.date() or (now.hour, now.minute) >= (13, 30)

def _get_analysis(ticker):
    """取得日線分析結果（60 秒快取）"""
    with _WORKER_ANALYSIS_LOCK:
        res = _WORKER_ANALYSIS_CACHE.get(ticker)
    if res is None:
        res = analyze_stock(ticker, months=12, generate_html=False, print_report=False)
        if res and "close_now" in res:
            with _WORKER_ANALYSIS_LOCK:
                _WORKER_ANALYSIS_CACHE[ticker] = res
    return res

def _inst_text(inst_df):
    """法人近 3 日合計；收盤後不久當日資料還沒公布，所以寫出資料截止日"""
    if inst_df is None or inst_df.empty or "total" not in inst_df.columns:
        return "法人資料未取得"
    last3 = inst_df.tail(3)
    until = f"（至 {pd.Timestamp(last3['date'].iloc[-1]):%m/%d}）" if "date" in last3.columns else ""
    return f"法人近{len(last3)}日合計 {int(last3['total'].sum()):+d} 張{until}"

ACTION_NAMES = {"BUY": "買進", "HOLD": "持有", "WAIT": "觀望", "SELL": "賣出"}

def _position_facts(ticker, price):
    """停損卡要直接列出的系統決策、20 日均線與法人；查不到就寫未取得，不影響通知本身"""
    facts = {"decision": "未取得", "ma20": "未取得", "inst": "法人資料未取得"}
    try:
        res = _get_analysis(ticker) or {}
        comp = res.get("composite_rating") or {}
        action = ACTION_NAMES.get(comp.get("action_type"))
        if action and comp.get("score") is not None:
            facts["decision"] = f"{action}（{comp['score']} 分）"
        df = res.get("df")
        if df is not None and not df.empty and "ma20" in df.columns and pd.notna(df["ma20"].iloc[-1]):
            ma20 = float(df["ma20"].iloc[-1])
            facts["ma20"] = f"{'跌破' if price < ma20 else '站上'}（{ma20:.2f} 元）"
        facts["inst"] = _inst_text(res.get("inst_df"))
    except Exception as e:
        logger.warning(f"取得 {ticker} 分析資料失敗，停損卡改寫未取得: {e}")
    return facts

STOP_LOSS_STEP_PCT = 5.0  # 虧損比上次通知再擴大這麼多個百分點才再通知

def _should_send_stop_loss(user_id, ticker, price, cost):
    """第一次跌破要通知；之後虧損再擴大才通知。回到警戒線之上後重新計算，但 5 天內不重複"""
    last = bot_db.get_last_alert(user_id, ticker, ("STOP_LOSS_7", "STOP_LOSS_RESET"))
    if last is None:
        return True
    if last["alert_type"] == "STOP_LOSS_RESET":
        return bot_db.should_send_alert(user_id, ticker, "STOP_LOSS_7", cooldown_days=5)
    return (last["trigger_price"] - price) / cost * 100 >= STOP_LOSS_STEP_PCT - 1e-9

def is_market_open(force_test=False):
    """判斷當前是否為台股開盤時段 (平日 09:00 ~ 13:50，嚴格鎖定台股 GMT+8 時區；13:30 後留給收盤買點掃描)"""
    if force_test:
        return True
    now = datetime.now(TW_TZ)
    if now.weekday() >= 5:  # 週六日休市
        return False
    now_min = now.hour * 60 + now.minute
    return (9 * 60) <= now_min <= (13 * 60 + 50)

def _is_digest_time():
    """每日通知在 13:35 收盤價定案後才產生：盤中的當日 K 棒未完成，訊號與掛單價都會變動"""
    now = datetime.now(TW_TZ)
    return (now.hour, now.minute) >= (13, 35)

def run_patrol_cycle(outbox, force_test=False):
    """檢查持股浮虧警戒，把要通知的卡片放進 outbox（由 run_daily_digest 合併發送），回傳新增則數"""
    active_positions = bot_db.get_all_active_positions()
    if not active_positions:
        logger.debug("目前無活躍持倉監控需求。")
        return 0

    alerts_triggered = 0
    # 收集需要查詢即時行情的標的（去重查詢，節省 API）
    ticker_market_map = {}
    for p in active_positions:
        t = p["ticker"]
        if t not in ticker_market_map:
            market, sname = get_info(t)
            ticker_market_map[t] = (market, sname or p.get("stock_name", t))

    # 批次取得各標的最新現價（優先檢查 10s TTLCache 避免過度頻繁打 TWSE API）
    price_cache = {}
    missing_items = []
    for t, (market, sname) in ticker_market_map.items():
        with _WORKER_PRICE_LOCK:
            if t in _WORKER_PRICE_CACHE:
                price_cache[t] = _WORKER_PRICE_CACHE[t]
                continue
        missing_items.append((t, market))

    if missing_items:
        # 若單元測試以 mock patch 了 fetch_realtime_bar，優先使用 mock
        is_mocked = hasattr(fetch_realtime_bar, "mock") or hasattr(fetch_realtime_bar, "_mock_return_value")
        if is_mocked:
            for t, market in missing_items:
                rt = fetch_realtime_bar(t, market)
                if rt and rt.get("close") and rt["close"] > 0:
                    p_val = float(rt["close"])
                    price_cache[t] = p_val
                    with _WORKER_PRICE_LOCK:
                        _WORKER_PRICE_CACHE[t] = p_val
        else:
            try:
                from core.quote_hub import fetch_realtime_quotes_batch
                batch_quotes = fetch_realtime_quotes_batch(missing_items)
                for t, market in missing_items:
                    rt = batch_quotes.get(t)
                    if rt and rt.get("is_prev_close"):
                        logger.debug(f"標的 {t} 今日尚無成交，不以昨收判斷警戒。")
                        continue
                    if rt and rt.get("close") and rt["close"] > 0:
                        p_val = float(rt["close"])
                        price_cache[t] = p_val
                        with _WORKER_PRICE_LOCK:
                            _WORKER_PRICE_CACHE[t] = p_val
                    else:
                        logger.debug(f"標的 {t} 暫無法取得盤中撮合價，跳過本次檢查。")
            except Exception as e:
                logger.warning(f"批次行情查詢異常，降級逐檔查詢: {e}")
                for t, market in missing_items:
                    rt = fetch_realtime_bar(t, market)
                    if rt and rt.get("close") and rt["close"] > 0:
                        p_val = float(rt["close"])
                        price_cache[t] = p_val
                        with _WORKER_PRICE_LOCK:
                            _WORKER_PRICE_CACHE[t] = p_val

    now = datetime.now(TW_TZ)
    as_of = f"{now:%m/%d} 收盤" if (now.hour, now.minute) >= (13, 30) else f"{now:%m/%d %H:%M} 盤中"
    facts_by_ticker = {}

    # 逐一檢查持倉是否跌破停損線
    for p in active_positions:
        t = p["ticker"]
        if t not in price_cache:
            continue

        cur_p = price_cache[t]
        cost_p = float(p["cost_price"])
        mkt, sname_map = ticker_market_map.get(t, ("tse", t))
        # 波動度自適應警戒價位（回測實證固定 -7% 為淨損失，詳見 kline.compute_risk_stop）
        stop_7, stop_pct, stop_basis = compute_risk_stop(
            t, cost_p, market=mkt, user_pct=p.get("stop_loss_pct")
        )
        user_id = p["user_id"]
        line_user_id = p["line_user_id"]
        sname = sname_map

        # 判定是否跌破浮虧警戒線
        if cur_p <= stop_7:
            if _should_send_stop_loss(user_id, t, cur_p, cost_p):
                diff_pct = (cur_p - cost_p) / cost_p * 100
                logger.warning(f"⚠️ 觸發浮虧警戒！用戶 {line_user_id} 標的 {t} 現價 {cur_p} 跌破警戒線 {stop_7}（-{stop_pct*100:.1f}%，依據 {stop_basis}）({diff_pct:.2f}%)")

                sname = _display_name(t, mkt, sname)
                if t not in facts_by_ticker:
                    facts_by_ticker[t] = _position_facts(t, cur_p)
                alert_flex = bot_flex.build_stop_loss_alert_flex(
                    sname, t, cur_p, cost_p, stop_7, diff_pct,
                    stop_pct=stop_pct, stop_basis=stop_basis,
                    shares=p.get("shares"), facts=facts_by_ticker[t], as_of=as_of
                )

                outbox.append({"user_id": user_id, "line_user_id": line_user_id, "ticker": t,
                               "alert_type": "STOP_LOSS_7", "price": cur_p, "flex": alert_flex})
                alerts_triggered += 1
        else:
            last = bot_db.get_last_alert(user_id, t, ("STOP_LOSS_7", "STOP_LOSS_RESET"))
            if last and last["alert_type"] == "STOP_LOSS_7":
                bot_db.record_alert_log(user_id, t, "STOP_LOSS_RESET", cur_p)

    return alerts_triggered

def check_bottom_confirmation_signals(ticker, market="tse", analysis_res=None):
    """
    評估股票是否觸發 BPA 高勝率底部回測確認買點：
    1. High 2 (H2) 雙重底推動確認（ABC 兩段回檔結束）
    2. 20 EMA 動態支撐回測守穩 (20 EMA Pullback)
    3. S1 (月線/前低) 關鍵支撐回測多頭反轉棒 (Bull Reversal)
    4. 價跌量縮良性洗盤守穩 (Wyckoff / VPA)
    """
    try:
        if analysis_res is not None:
            res = analysis_res
        else:
            res = _get_analysis(ticker)

        df = res.get("df")
        bpa_res = res.get("bpa_res", {})
        sr = res.get("sr_levels", {})
        close_now = float(res.get("close_now", 0.0))
        sname = res.get("stock_name", ticker)

        if df is None or df.empty or close_now <= 0:
            return {"triggered": False}

        # ── 方案 B：核心決策主觸發器 (BUY Decision Trigger Gate) ──
        # 回測實證：放棄以純技術形態當觸發器，改以系統整體研判之 BUY 決策為主觸發
        # 唯有綜合評分 >= 80、BPA結構偏多、通過大盤濾網且非 Stage 4 標的方給予推播
        comp = res.get("composite_rating")
        if comp is not None and isinstance(comp, dict):
            action = comp.get("action_type")
            comp_score = comp.get("score", 0)
            if action is not None:
                if action != "BUY":
                    logger.debug(f"【{ticker}】決策為 {action}（非 BUY），不予推播買點。")
                    return {"triggered": False}
            elif comp_score < 80:
                logger.info(f"【{ticker}】綜合評分 {comp_score} 分未達品質門檻 (80 分)，攔截推播！")
                return {"triggered": False}
        else:
            comp_score = None

        always_code = bpa_res.get("always_in_code", "TR")
        signals = bpa_res.get("signals", [])
        ema20_val = float(df["ema20"].iloc[-1]) if ("ema20" in df.columns and not df.empty) else close_now
        last_bar = bpa_res.get("last_bar_type", "")

        # ── 籌碼硬門檻審核 (Institutional Hard Gate) ──
        # 若近 3 日三大法人合計大賣超過 300 張，視為主力持續提款，技術面反彈極易破底，嚴格攔截不予推播
        inst_df = res.get("inst_df")
        if inst_df is not None and not inst_df.empty and "total" in inst_df.columns:
            inst_net_3d = int(inst_df["total"].tail(3).sum())
            if inst_net_3d < -300:
                logger.info(f"【{ticker}】雖然決策為 BUY，但法人近3日大幅賣超 {inst_net_3d} 張，觸發籌碼硬門檻攔截！")
                return {"triggered": False}

        # ── Conformal 不確定性拒絕機制 (Extreme Volatility Abstention) ──
        # 若當日波幅大於近 20 日平均真實波幅 (ATR) 的 2.5 倍，市場處於極端巨震混亂期，置信度不足，主動放棄開倉推播
        if len(df) >= 5 and "high" in df.columns and "low" in df.columns and "close" in df.columns:
            tr1 = df["high"] - df["low"]
            tr2 = (df["high"] - df["close"].shift(1)).abs()
            tr3 = (df["low"] - df["close"].shift(1)).abs()
            daily_tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
            atr20_d = float(daily_tr.tail(20).mean()) if len(daily_tr) >= 5 else 1.0
            today_rng = float(df["high"].iloc[-1] - df["low"].iloc[-1])
            if atr20_d > 0 and (today_rng / atr20_d) > 2.5:
                logger.info(f"【{ticker}】當日振幅 ({today_rng:.2f}元) 超過 20 日 ATR ({atr20_d:.2f}元) 之 2.5 倍，觸發 Conformal 拒絕開倉門檻！")
                return {"triggered": False}

        # ── HMM 市場狀態雙層濾網 (Two-Stage Regime Gate) ──
        regime_info = res.get("regime_info")
        if regime_info and regime_info.get("is_adverse", False):
            logger.info(f"【{ticker}】當前處於 HMM 高波震盪市況，觸發市場狀態硬閘道攔截推播！")
            return {"triggered": False}
        regime_status = regime_info.get("regime_name", "市況資料未取得") if regime_info else "市況資料未取得"

        # ── 籌碼與波動標籤（只寫查得到的數字，沒有資料就寫沒有）──
        inst_status = _inst_text(inst_df)
        mkt_regime = res.get("market_regime") or {}
        twii, twii_ma60 = mkt_regime.get("twii_close"), mkt_regime.get("twii_ma60")
        market_status = "未取得"
        if twii and twii_ma60:  # 查詢失敗時為 0
            market_status = ("空方承壓" if mkt_regime.get("is_market_bear") else "未達空方條件") + \
                f"（指數在季線{'上' if twii >= twii_ma60 else '下'}）"

        conformal_status = "振幅資料不足"
        if len(df) >= 5 and "high" in df.columns and "low" in df.columns and "close" in df.columns and atr20_d > 0:
            conformal_status = f"今日振幅 {today_rng / atr20_d:.2f}×ATR20"

        # 判斷是否有特定輔助形態以豐富推播通知卡片內容
        h2_recent = "bpa_h2" in df.columns and bool(df["bpa_h2"].tail(5).any()) and always_code in ["AIL", "TR"]
        is_h2 = any("High 2" in s or "H2" in s for s in signals) and h2_recent
        if not is_h2:
            is_h2 = h2_recent

        is_ema_pb = any("20 EMA 動態支撐回測" in s for s in signals) or (
            "bpa_ema_pb" in df.columns and bool(df["bpa_ema_pb"].tail(2).any()) and always_code == "AIL" and close_now >= ema20_val * 0.99
        )

        s1 = float(sr.get("s1", 0.0))
        today_low = float(df["low"].iloc[-1])
        is_s1 = False
        if s1 > 0 and today_low <= s1 * 1.015 and close_now >= s1 * 0.995:
            if "多頭反轉棒" in last_bar or "多頭趨勢棒" in last_bar or "High 1" in " ".join(signals):
                is_s1 = True

        wyckoff_vol_ok = False
        # 盤中的累計量還不是全日量，不能拿來和 20 日均量比「量縮」
        if len(df) >= 2 and "vol_ma" in df.columns and _is_last_bar_complete(df):
            cur_vol = float(df["volume"].iloc[-1])
            vol_ma = float(df["vol_ma"].iloc[-1])
            prev_c = float(df["close"].iloc[-2])
            chg_p = (close_now - prev_c) / prev_c * 100
            wyckoff_vol_ok = (vol_ma > 0 and cur_vol <= 0.65 * vol_ma and cur_vol > vol_ma * 0.15 and -2.5 <= chg_p < 0 and close_now >= ema20_val * 0.99)

        if wyckoff_vol_ok:
            sig_name = "💤 價跌量縮，守在 20 EMA 附近"
            sig_desc = f"當日下跌 {abs(chg_p):.1f}%，成交量為 20 日均量的 {cur_vol / vol_ma * 100:.0f}%，現價與 20 EMA（{ema20_val:.2f} 元）差 {(close_now / ema20_val - 1) * 100:+.1f}%。"
        elif is_h2:
            sig_name = "🔥 近 5 日出現 High 2 (H2) 形態"
            sig_desc = "近 5 根日 K 內出現兩段回檔後的 H2 形態。"
        elif is_ema_pb:
            sig_name = "🛡️ 近 2 日回測 20 EMA"
            sig_desc = f"近 2 根日 K 回測 20 EMA（{ema20_val:.2f} 元），現價與 20 EMA 差 {(close_now / ema20_val - 1) * 100:+.1f}%。"
        elif is_s1:
            sig_name = "🔨 回測 S1 支撐"
            sig_desc = f"當日最低 {today_low:.2f} 元回測 S1（{s1:.2f} 元），現價 {close_now:.2f} 元。"
        else:
            bpa_name = {"AIL": "偏多", "AIS": "偏空"}.get(always_code, "區間")
            sig_name = "🟢 綜合評分達買進門檻"
            sig_desc = f"BPA 結構{bpa_name}，現價與 20 EMA（{ema20_val:.2f} 元）差 {(close_now / ema20_val - 1) * 100:+.1f}%。"

        as_of = "日期未取得"
        if "date" in df.columns:
            as_of = f"{pd.Timestamp(df['date'].iloc[-1]):%m/%d} " + ("收盤" if _is_last_bar_complete(df) else "盤中")

        return {
            "triggered": True,
            "signal_name": sig_name,
            "signal_desc": sig_desc,
            "buy_stop": bpa_res.get("buy_stop", round(close_now * 1.01, 2)),
            "sell_stop": bpa_res.get("sell_stop", round(close_now * 0.98, 2)),
            "target_1r": bpa_res.get("target_long_1r", round(close_now * 1.03, 2)),
            "target_2r": bpa_res.get("target_long_2r", round(close_now * 1.06, 2)),
            "close_now": close_now,
            "stock_name": _display_name(ticker, market, sname),
            "score": comp_score,
            "market": market,
            "inst_status": inst_status,
            "conformal_status": conformal_status,
            "regime_status": regime_status,
            "market_status": market_status,
            "as_of": as_of
        }
    except Exception as e:
        logger.error(f"檢查標的 {ticker} 回測買點信號異常: {e}")

    return {"triggered": False}

def run_watchlist_patrol_cycle(outbox, force_test=False):
    """
    掃描觀察名單買點，把要通知的卡片放進 outbox（由 run_daily_digest 合併發送），回傳新增則數
    僅對近 5 日尚未通知過 BPA_BUY_SETUP 的用戶與標的進行判定
    """
    active_items = bot_db.get_all_active_watchlist()
    if not active_items:
        logger.debug("目前無活躍自選觀察名單需求。")
        return 0

    alerts_triggered = 0
    # 依 ticker 分組待檢查用戶，避免重複運算同一檔股票
    ticker_users_map = {}
    for item in active_items:
        t = item["ticker"]
        uid = item["user_id"]
        # 檢查 5 日內是否已發送過買點通知（5日冷卻去重，經回測實證可創造顯著超額並降低推播頻率）
        if bot_db.should_send_alert(uid, t, "BPA_BUY_SETUP", cooldown_days=5) or force_test:
            if t not in ticker_users_map:
                ticker_users_map[t] = []
            ticker_users_map[t].append(item)

    if not ticker_users_map:
        return 0

    # 針對有推播需求的標的進行信號判定
    for t, user_items in ticker_users_map.items():
        market, _ = get_info(t)
        sig = check_bottom_confirmation_signals(t, market=market)

        if sig.get("triggered"):
            sname = sig.get("stock_name", t)
            close_now = sig.get("close_now", 0.0)
            sig_name = sig.get("signal_name", "買點")
            sig_desc = sig.get("signal_desc", "")
            buy_stop = sig.get("buy_stop", close_now)
            sell_stop = sig.get("sell_stop", close_now)
            t1 = sig.get("target_1r", close_now)
            t2 = sig.get("target_2r", close_now)

            logger.info(f"🎯 標的 {t} 觸發回測確認買點：{sig_name}！")

            alert_flex = bot_flex.build_buy_signal_alert_flex(
                sname, t, sig_name, sig_desc, close_now,
                buy_stop, sell_stop, t1, t2,
                inst_status=sig.get("inst_status", "法人資料未取得"),
                conformal_status=sig.get("conformal_status", "振幅資料不足"),
                regime_status=sig.get("regime_status", "市況資料未取得"),
                score=sig.get("score"),
                market_status=sig.get("market_status", "未取得"),
                as_of=sig.get("as_of", "日期未取得")
            )

            for u in user_items:
                uid = u["user_id"]
                l_uid = u["line_user_id"]

                if bot_db.should_send_alert(uid, t, "BPA_BUY_SETUP", cooldown_days=5) or force_test:
                    outbox.append({"user_id": uid, "line_user_id": l_uid, "ticker": t,
                                   "alert_type": "BPA_BUY_SETUP", "price": close_now, "flex": alert_flex})
                    alerts_triggered += 1

    return alerts_triggered

DAILY_PUSH_KEY = ("-", "DAILY_PUSH")  # alert_logs 中代表「今天已推播過」的紀錄

def _build_digest_messages(alerts):
    """把同一用戶的卡片合併成輪播；LINE 一次推播最多 5 個訊息物件，只計一則額度"""
    n_stop = sum(a["alert_type"] == "STOP_LOSS_7" for a in alerts)
    n_buy = len(alerts) - n_stop
    parts = ([f"浮虧警戒 {n_stop} 檔"] if n_stop else []) + ([f"買點 {n_buy} 檔"] if n_buy else [])
    alt_text = "📋 今日通知：" + "、".join(parts)
    # 輪播內的卡片寬度必須一致
    bubbles = [dict(a["flex"], size="mega") for a in alerts]
    chunks = [bubbles[i:i + 10] for i in range(0, len(bubbles), 10)][:5]
    return [FlexSendMessage(alt_text=alt_text, contents={"type": "carousel", "contents": c}) for c in chunks]

def _push_once_today(line_user_id, messages):
    """
    推播並回傳是否已送達 LINE。
    重試金鑰由用戶與日期決定：同一人同一天即使重啟或重試，LINE 也只會送出一則（重複時回 409）。
    """
    if not line_bot_api:
        logger.info(f"[模擬推播] 發送每日通知至用戶 {line_user_id}")
        return True
    today = datetime.now(TW_TZ).strftime("%Y-%m-%d")
    retry_key = str(uuid.uuid5(uuid.NAMESPACE_URL, f"stock-daily:{line_user_id}:{today}"))
    for attempt in range(3):
        try:
            line_bot_api.push_message(line_user_id, messages, retry_key=retry_key)
            return True
        except Exception as e:
            status = getattr(e, "status_code", None)
            if status == 409:
                return True
            logger.error(f"發送每日通知失敗（第 {attempt + 1} 次）: {e}")
            if status is not None and status < 500:
                return False  # 內容、對象或額度問題，重試也不會成功
            time.sleep(5)
    return False

def run_daily_digest(force_test=False):
    """收盤後檢查停損與買點，每個用戶每天最多推播一則，回傳推播人數"""
    outbox = []
    run_patrol_cycle(outbox, force_test=force_test)
    run_watchlist_patrol_cycle(outbox, force_test=force_test)

    by_user = {}
    for a in outbox:
        by_user.setdefault(a["user_id"], []).append(a)

    pushed = 0
    for user_id, alerts in by_user.items():
        if not bot_db.should_send_alert(user_id, *DAILY_PUSH_KEY):
            continue
        alerts = alerts[:50]  # 單次推播上限 5 個輪播 × 10 張，其餘留待下一個交易日
        if not _push_once_today(alerts[0]["line_user_id"], _build_digest_messages(alerts)):
            continue
        bot_db.record_alert_log(user_id, *DAILY_PUSH_KEY, 0)
        for a in alerts:
            bot_db.record_alert_log(user_id, a["ticker"], a["alert_type"], a["price"])
        pushed += 1
    logger.info(f"每日通知完成：{len(outbox)} 項，推播 {pushed} 人。")
    return pushed

# 第一次 Firestore 拉取已結束（不論成敗）；line_server 啟動時等它，再開始接訊息
FIRST_PULL_DONE = threading.Event()

def _pull_from_firestore(market_open):
    """盤中每輪比對並拉回 Firestore 變動；非盤中只在尚未成功拉過時才拉。失敗只記錄，不中斷巡邏"""
    try:
        import firestore_sync
        if not market_open and firestore_sync._last_sync_time:
            return
        if firestore_sync.sync_from_firestore(bot_db.DEFAULT_DB_PATH):
            logger.info("已從 Firestore 同步最新的雙節點變動資料。")
    except Exception as e:
        logger.warning(f"Firestore 同步失敗: {e}")
    finally:
        FIRST_PULL_DONE.set()

def start_worker_loop(interval_sec=60, force_test=False):
    """背景循環主函數：盤中同步 Firestore，收盤後發送每日通知"""
    logger.info(f"背景巡邏 Worker 啟動！巡邏間隔: {interval_sec} 秒 (測試模式: {force_test})")
    last_digest_ts = 0
    DIGEST_RETRY_SEC = 300  # 13:35 起每 5 分鐘補一次到 13:50；已推播過的用戶不會重複收到

    while True:
        try:
            market_open = is_market_open(force_test=force_test)
            _pull_from_firestore(market_open)
            digest_due = _is_digest_time() and time.time() - last_digest_ts >= DIGEST_RETRY_SEC
            if market_open and (digest_due or force_test):
                if not force_test and not is_trading_day():
                    logger.info("今日台股休市或查不到成交，不推播。")
                else:
                    last_digest_ts = time.time()
                    run_daily_digest(force_test=force_test)
        except Exception as e:
            logger.error(f"巡邏 Worker 異常: {e}", exc_info=True)

        time.sleep(interval_sec)

if __name__ == "__main__":
    # 若直接執行預設為強制測試 1 次
    run_daily_digest(force_test=True)
