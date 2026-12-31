# -*- coding: utf-8 -*-
"""
bot_flex.py - LINE Flex Message 精美卡片渲染模組
產生深色專業操盤風格的 Flex Message JSON 結構
"""

def get_tw_pnl_color(pnl):
    """台股紅漲綠跌慣例：正值為紅色 #ef4444，負值為綠色 #22c55e"""
    if pnl > 0:
        return "#ef4444"
    elif pnl < 0:
        return "#22c55e"
    return "#94a3b8"


def _to_flex_bg_hex(raw_bg: str, border_hex: str = "#fbbf24") -> str:
    """將 CSS rgba(...) 或任意背景色安全轉換為 LINE Flex 支援之 #RRGGBB 深色十六進位色碼"""
    s = str(raw_bg or "").strip()
    if s.startswith("#") and len(s) in (7, 9):
        return s
    key = f"{s} {border_hex}".lower()
    if "34, 197, 94" in key or "34,197,94" in key or "#22c55e" in key or "#4ade80" in key:
        return "#052e16"
    if "239, 68, 68" in key or "239,68,68" in key or "244, 63, 94" in key or "244,63,94" in key or "#ef4444" in key or "#f43f5e" in key:
        return "#450a0a"
    if "56, 189, 248" in key or "56,189,248" in key or "#38bdf8" in key:
        return "#082f49"
    if "245, 158, 11" in key or "245,158,11" in key or "#fbbf24" in key or "#f59e0b" in key:
        return "#422006"
    return "#1e293b"

def build_portfolio_flex(user_name, items, total_pnl, total_pnl_pct):
    """
    建立個人持股風控總覽 Flex Bubble
    items: list of dict(ticker, stock_name, shares, cost_price, current_price, pnl, pnl_pct, stop_7, buf_7, tag, tag_color)
    """
    total_color = get_tw_pnl_color(total_pnl)
    total_sign = "+" if total_pnl > 0 else ""

    body_contents = []

    if not items:
        body_contents.append({
            "type": "text",
            "text": "目前尚無持倉記錄。\n請輸入「買 2330 980」建立首檔持股！",
            "wrap": True,
            "color": "#94a3b8",
            "size": "sm",
            "margin": "md"
        })
    else:
        for idx, item in enumerate(items):
            if idx > 0:
                body_contents.append({
                    "type": "separator",
                    "margin": "lg",
                    "color": "#334155"
                })

            item_pnl_color = get_tw_pnl_color(item["pnl"])
            pnl_amt_val = int(item.get("pnl_amount", 0))
            if pnl_amt_val > 0:
                item_amt_str = f"+${pnl_amt_val:,}"
            elif pnl_amt_val < 0:
                item_amt_str = f"-${abs(pnl_amt_val):,}"
            else:
                item_amt_str = "$0"

            body_contents.append({
                "type": "box",
                "layout": "vertical",
                "margin": "md",
                "contents": [
                    {
                        "type": "box",
                        "layout": "horizontal",
                        "contents": [
                            {
                                "type": "text",
                                "text": f"{item['stock_name']} ({item['ticker']})",
                                "weight": "bold",
                                "size": "md",
                                "color": "#f8fafc",
                                "flex": 3
                            },
                            {
                                "type": "text",
                                "text": item["tag"],
                                "size": "xs",
                                "color": item["tag_color"],
                                "weight": "bold",
                                "align": "end",
                                "flex": 2
                            }
                        ]
                    },
                    {
                        "type": "box",
                        "layout": "horizontal",
                        "margin": "sm",
                        "contents": [
                            {
                                "type": "text",
                                "text": f"成本 {item['cost_price']:.2f} ➔ 現價 {item['current_price']:.2f}",
                                "size": "xs",
                                "color": "#94a3b8",
                                "flex": 3
                            },
                            {
                                "type": "text",
                                "text": f"{item['pnl_pct']:+.2f}%",
                                "size": "sm",
                                "color": item_pnl_color,
                                "weight": "bold",
                                "align": "end",
                                "flex": 2
                            }
                        ]
                    },
                    {
                        "type": "box",
                        "layout": "horizontal",
                        "margin": "xs",
                        "contents": [
                            {
                                "type": "text",
                                "text": f"浮虧警戒: {item['stop_7']:.2f} 元 (-{item.get('stop_pct', 0.07) * 100:.1f}%)",
                                "size": "xxs",
                                "color": "#f59e0b",
                                "flex": 3
                            },
                            {
                                "type": "text",
                                "text": f"損益 {item_amt_str}",
                                "size": "xs",
                                "color": item_pnl_color,
                                "align": "end",
                                "flex": 2
                            }
                        ]
                    }
                ]
            })

    # 投資組合總損益字串格式化
    tot_pnl_val = int(total_pnl)
    if tot_pnl_val > 0:
        tot_amt_str = f"+${tot_pnl_val:,}"
    elif tot_pnl_val < 0:
        tot_amt_str = f"-${abs(tot_pnl_val):,}"
    else:
        tot_amt_str = "$0"

    flex_bubble = {
        "type": "bubble",
        "size": "giga",
        "header": {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": "#0f172a",
            "paddingAll": "16px",
            "contents": [
                {
                    "type": "text",
                    "text": "💼 個人持股風控總覽",
                    "weight": "bold",
                    "size": "lg",
                    "color": "#38bdf8"
                },
                {
                    "type": "text",
                    "text": f"用戶: {user_name} ｜ 警戒幅度依個股 20 日波動度自動調整",
                    "size": "xxs",
                    "color": "#64748b",
                    "margin": "xs"
                }
            ]
        },
        "body": {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": "#1e293b",
            "paddingAll": "16px",
            "contents": body_contents
        },
        "footer": {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": "#0f172a",
            "paddingAll": "14px",
            "contents": [
                {
                    "type": "box",
                    "layout": "horizontal",
                    "contents": [
                        {
                            "type": "text",
                            "text": "投資組合總損益",
                            "size": "sm",
                            "color": "#cbd5e1",
                            "weight": "bold"
                        },
                        {
                            "type": "text",
                            "text": f"{tot_amt_str} ({total_pnl_pct:+.2f}%)",
                            "size": "md",
                            "color": total_color,
                            "weight": "bold",
                            "align": "end"
                        }
                    ]
                },
                {
                    "type": "text",
                    "text": "💡 提示：輸入「買 [代號] [成本]」加倉 ｜「賣 [代號]」平倉",
                    "size": "xxs",
                    "color": "#64748b",
                    "margin": "md",
                    "align": "center"
                }
            ]
        }
    }
    return flex_bubble

def build_stop_loss_alert_flex(stock_name, ticker, current_price, cost_price, stop_price, pnl_pct,
                               stop_pct=0.07, stop_basis="固定 -7%", shares=None, facts=None, as_of="日期未取得"):
    """
    建立跌破浮虧警戒線的紅色高警戒 Flex Bubble。

    stop_pct / stop_basis 由 kline.compute_risk_stop 提供（波動度自適應）。
    警戒線沒有回測過，本卡片只列事實供檢視部位，不建議賣出或續抱。
    facts 為 monitor_worker._position_facts 的結果；shares 有值才顯示損益金額。
    """
    diff_pct = (current_price - cost_price) / cost_price * 100
    facts = facts or {}

    def _row(label, value, color="#ffffff"):
        return {"type": "box", "layout": "horizontal", "margin": "sm", "contents": [
            {"type": "text", "text": label, "size": "sm", "color": "#94a3b8", "flex": 2},
            {"type": "text", "text": value, "size": "sm", "color": color, "align": "end", "flex": 4, "wrap": True}]}

    pnl_rows = []
    if shares:
        pnl_rows = [_row("帳面損益", f"{(current_price - cost_price) * shares:+,.0f} 元（{shares:,.0f} 股，未計稅費）",
                         get_tw_pnl_color(diff_pct))]

    flex_bubble = {
        "type": "bubble",
        "size": "mega",
        "header": {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": "#7f1d1d",
            "paddingAll": "16px",
            "contents": [
                {
                    "type": "text",
                    "text": "⚠️ 浮虧警戒通知",
                    "weight": "bold",
                    "size": "lg",
                    "color": "#fecaca"
                },
                {
                    "type": "text",
                    "text": f"現價低於浮虧警戒線｜{as_of}",
                    "size": "xs",
                    "color": "#fca5a5",
                    "margin": "xs"
                }
            ]
        },
        "body": {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": "#1e293b",
            "paddingAll": "16px",
            "contents": [
                {
                    "type": "text",
                    "text": f"{stock_name} ({ticker})",
                    "weight": "bold",
                    "size": "xl",
                    "color": "#ffffff"
                },
                {
                    "type": "separator",
                    "margin": "md",
                    "color": "#334155"
                },
                {
                    "type": "box",
                    "layout": "horizontal",
                    "margin": "md",
                    "contents": [
                        {"type": "text", "text": "買進成本", "size": "sm", "color": "#94a3b8", "flex": 2},
                        {"type": "text", "text": f"{cost_price:.2f} 元", "size": "sm", "color": "#ffffff", "align": "end", "flex": 3}
                    ]
                },
                {
                    "type": "box",
                    "layout": "horizontal",
                    "margin": "sm",
                    "contents": [
                        {"type": "text", "text": "目前現價", "size": "sm", "color": "#94a3b8", "flex": 2},
                        {"type": "text", "text": f"{current_price:.2f} 元 ({diff_pct:+.2f}%)", "size": "sm", "color": "#22c55e", "weight": "bold", "align": "end", "flex": 3}
                    ]
                },
                *pnl_rows,
                {
                    "type": "box",
                    "layout": "horizontal",
                    "margin": "sm",
                    "contents": [
                        {"type": "text", "text": "浮虧警戒線", "size": "sm", "color": "#f87171", "weight": "bold", "flex": 2},
                        {"type": "text", "text": f"{stop_price:.2f} 元 (-{stop_pct * 100:.1f}%)", "size": "sm", "color": "#f87171", "weight": "bold", "align": "end", "flex": 3}
                    ]
                },
                {"type": "separator", "margin": "md", "color": "#334155"},
                _row("系統決策", facts.get("decision", "未取得")),
                _row("20 日均線", facts.get("ma20", "未取得")),
                _row("法人", facts.get("inst", "法人資料未取得").removeprefix("法人")),
                {
                    "type": "box",
                    "layout": "vertical",
                    "margin": "lg",
                    "backgroundColor": "#3b1414",
                    "paddingAll": "10px",
                    "cornerRadius": "6px",
                    "contents": [
                        {
                            "type": "text",
                            "text": f"警戒線依據：{stop_basis}。警戒線未經回測，僅供檢視部位。",
                            "size": "xs",
                            "color": "#fca5a5",
                            "wrap": True
                        }
                    ]
                }
            ]
        }
    }
    return flex_bubble

def build_single_stock_flex(stock_name, ticker, close_now, chg_val, chg_pct, ema20_val, action_tag, action_sub, s1, r1):
    """建立單檔個股即時診斷 Flex Bubble（輕量版相容接口）"""
    chg_color = get_tw_pnl_color(chg_val)
    chg_sign = "+" if chg_val > 0 else ""

    flex_bubble = {
        "type": "bubble",
        "size": "giga",
        "header": {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": "#0f172a",
            "paddingAll": "16px",
            "contents": [
                {
                    "type": "box",
                    "layout": "horizontal",
                    "contents": [
                        {
                            "type": "text",
                            "text": f"{stock_name} ({ticker})",
                            "weight": "bold",
                            "size": "lg",
                            "color": "#ffffff",
                            "flex": 3
                        },
                        {
                            "type": "text",
                            "text": f"{close_now:.2f}",
                            "weight": "bold",
                            "size": "lg",
                            "color": chg_color,
                            "align": "end",
                            "flex": 2
                        }
                    ]
                },
                {
                    "type": "text",
                    "text": f"漲跌 {chg_sign}{chg_val:.2f} ({chg_sign}{chg_pct:.2f}%) ｜ 20 EMA: {ema20_val:.2f} 元",
                    "size": "xs",
                    "color": "#94a3b8",
                    "margin": "xs"
                }
            ]
        },
        "body": {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": "#1e293b",
            "paddingAll": "16px",
            "contents": [
                {
                    "type": "box",
                    "layout": "vertical",
                    "backgroundColor": "#0f2942",
                    "paddingAll": "10px",
                    "cornerRadius": "6px",
                    "contents": [
                        {
                            "type": "text",
                            "text": action_tag,
                            "weight": "bold",
                            "size": "sm",
                            "color": "#38bdf8"
                        },
                        {
                            "type": "text",
                            "text": action_sub,
                            "size": "xs",
                            "color": "#cbd5e1",
                            "margin": "xs",
                            "wrap": True
                        }
                    ]
                },
                {
                    "type": "box",
                    "layout": "horizontal",
                    "margin": "lg",
                    "contents": [
                        {"type": "text", "text": f"支撐 S1: {s1:.2f} 元", "size": "xs", "color": "#4ade80"},
                        {"type": "text", "text": f"壓力 R1: {r1:.2f} 元", "size": "xs", "color": "#f87171", "align": "end"}
                    ]
                }
            ]
        },
        "footer": {
            "type": "box",
            "layout": "horizontal",
            "backgroundColor": "#0f172a",
            "paddingAll": "12px",
            "spacing": "sm",
            "contents": [
                {
                    "type": "button",
                    "style": "primary",
                    "color": "#d97706",
                    "height": "sm",
                    "action": {
                        "type": "message",
                        "label": f"⭐ 關注 {ticker}",
                        "text": f"+{ticker}"
                    }
                },
                {
                    "type": "button",
                    "style": "primary",
                    "color": "#2563eb",
                    "height": "sm",
                    "action": {
                        "type": "message",
                        "label": "💼 查看持倉",
                        "text": "持倉"
                    }
                }
            ]
        }
    }
    return flex_bubble

def build_dashboard_stock_flex(
    stock_name: str,
    ticker: str,
    market: str,
    close_now: float,
    chg_val: float,
    chg_pct: float,
    realtime_info: dict,
    df,
    bpa_res: dict,
    trend_score: int,
    trend_stage: str,
    rating_badge: str,
    comp: dict,
    sr: dict,
    mtf_status: str = None,
    conformal_status: str = None,
    regime_status: str = None,
    arbitration: dict = None
):
    """
    建立 1:1 復刻 Web 儀表板的旗艦級 4合1 多維綜合評鑑 Flex Bubble
    包含：
    1. 頂部行情 + 盤中撮合標籤 + 漲跌幅
    2. 行動指引橫幅 (綜合評分 / 星級評等 / 操盤建議)
    3. 4 大核心量化指標 (市場趨勢狀態 / 20 EMA位階 / 多維量化評級 / 當前K線結構)
    4. 巨星多維綜合評級 (Minervini趨勢樣板 / CANSLIM成長動能 / 價格行為Price Action / 量能籌碼法人)
    5. 操盤方針指引與支撐壓力 S1/R1
    6. 一鍵下單買進與持倉查詢按鈕
    """
    m_label = "上市 (TSE)" if str(market).lower() == "tse" else "上櫃 (OTC)"
    is_rt = bool(realtime_info and realtime_info.get("is_realtime"))
    rt_time = realtime_info.get("time", "") if realtime_info else ""
    rt_text = f"⚡ 盤中即時 {rt_time}" if is_rt else "📅 盤後定盤"
    rt_bg = "#064e3b" if is_rt else "#1e293b"
    rt_color = "#34d399" if is_rt else "#94a3b8"

    chg_color = get_tw_pnl_color(chg_val)
    chg_sign = "+" if chg_val > 0 else ""

    # 行動指引與綜合評鑑
    comp = comp or {}
    action_tag = comp.get("action_tag", "🟡 建議觀望")
    action_advice = comp.get("action_sub", "順應 20 EMA 趨勢動態運行")
    score_val = comp.get("score", 70)
    badge_text = comp.get("badge", "⭐⭐⭐⭐ 優質多頭")

    if "買" in action_tag:
        act_bg = "#052e16"
        act_border = "#22c55e"
        act_color = "#4ade80"
    elif "空" in action_tag or "賣" in action_tag or "減" in action_tag:
        act_bg = "#450a0a"
        act_border = "#ef4444"
        act_color = "#f87171"
    elif "持" in action_tag:
        act_bg = "#082f49"
        act_border = "#38bdf8"
        act_color = "#38bdf8"
    else:
        act_bg = "#422006"
        act_border = "#f59e0b"
        act_color = "#fbbf24"

    # 4 大量化指標
    bpa_res = bpa_res or {}
    ai_zh = bpa_res.get("always_in_zh", "箱型震盪")
    ai_desc = bpa_res.get("always_in_desc", "區間高出低進 (突破易失敗)")
    ai_color = "#4ade80" if "多" in ai_zh else ("#f87171" if "空" in ai_zh else "#fbbf24")

    ema_val = float(df["ema20"].iloc[-1]) if (df is not None and hasattr(df, "columns") and "ema20" in df.columns and not df.empty) else close_now
    bias_ema = bpa_res.get("bias_ema20", 0.0)
    slope_ema = bpa_res.get("ema_slope", 0.0)

    last_bar = bpa_res.get("last_bar_type", "普通K線").split("/")[0].strip()
    stage_text = trend_stage.split("（")[0] if trend_stage else "常態整理"
    rating_short = rating_badge.split("（")[0] if rating_badge else "量化平穩"

    # 巨星多維 4 格
    m_passed = comp.get("minervini_passed")
    m_passed_txt = f"{m_passed}/7 項" if m_passed is not None else "--/7 項"
    m_status = comp.get("minervini_status", "符合樣板")
    m_color = comp.get("minervini_color", "#4ade80")

    c_grade = comp.get("canslim_grade", "A+ 卓越")
    c_sub = comp.get("canslim_sub", "動能穩健")
    c_color = comp.get("canslim_color", "#4ade80")

    b_zh = comp.get("bpa_zh", ai_zh)
    b_sub = comp.get("bpa_sub", "區間運行")
    b_color = comp.get("bpa_color", ai_color)

    chip_zh = comp.get("chip_zh", "籌碼常態")
    chip_sub = comp.get("chip_sub", "動向中性")
    chip_color = comp.get("chip_color", "#94a3b8")

    summary_advice = comp.get("summary_advice", "中期架構穩健，順應 20 EMA 支撐防守操作。")

    # 多時框位階 (MTF) 與 Conformal 雜訊評估
    if not mtf_status:
        if "多" in ai_zh:
            mtf_status = f"日線順勢多方 ({ai_zh})"
        elif "空" in ai_zh:
            mtf_status = f"日線偏空防守 ({ai_zh})"
        else:
            mtf_status = f"日線箱型區間 ({ai_zh})"

    if not conformal_status:
        if df is not None and hasattr(df, "columns") and len(df) >= 5 and "high" in df.columns and "low" in df.columns and "close" in df.columns:
            import pandas as pd
            tr1 = df["high"] - df["low"]
            tr2 = (df["high"] - df["close"].shift(1)).abs()
            tr3 = (df["low"] - df["close"].shift(1)).abs()
            daily_tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
            atr20_d = float(daily_tr.tail(20).mean()) if len(daily_tr) >= 5 else 1.0
            today_rng = float(df["high"].iloc[-1] - df["low"].iloc[-1])
            ratio_d = today_rng / (atr20_d + 1e-9)
            if ratio_d > 2.5:
                conformal_status = f"雜訊比 {ratio_d:.2f}x (巨震 ⚠️)"
            else:
                conformal_status = f"雜訊比 {ratio_d:.2f}x (合格 🛡️)"
        else:
            conformal_status = "雜訊比合格 🛡️"

    if not regime_status:
        regime_info = comp.get("regime_info") if isinstance(comp, dict) else None
        if regime_info and isinstance(regime_info, dict):
            regime_status = regime_info.get("regime_name", "🟢 順勢波段環境")
        else:
            regime_status = "🟢 順勢波段環境"

    s1 = float(sr.get("s1", close_now * 0.98)) if sr else close_now * 0.98
    r1 = float(sr.get("r1", close_now * 1.02)) if sr else close_now * 1.02

    flex_bubble = {
        "type": "bubble",
        "size": "giga",
        "header": {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": "#0b1120",
            "paddingAll": "16px",
            "contents": [
                {
                    "type": "box",
                    "layout": "horizontal",
                    "contents": [
                        {
                            "type": "box",
                            "layout": "vertical",
                            "flex": 3,
                            "contents": [
                                {
                                    "type": "text",
                                    "text": f"{stock_name} {ticker}",
                                    "weight": "bold",
                                    "size": "xl",
                                    "color": "#f8fafc"
                                },
                                {
                                    "type": "box",
                                    "layout": "horizontal",
                                    "margin": "xs",
                                    "spacing": "xs",
                                    "contents": [
                                        {
                                            "type": "box",
                                            "layout": "vertical",
                                            "backgroundColor": "#1e293b",
                                            "cornerRadius": "4px",
                                            "paddingAll": "2px",
                                            "contents": [
                                                {"type": "text", "text": f" {m_label} ", "size": "xxs", "color": "#94a3b8"}
                                            ]
                                        },
                                        {
                                            "type": "box",
                                            "layout": "vertical",
                                            "backgroundColor": rt_bg,
                                            "cornerRadius": "4px",
                                            "paddingAll": "2px",
                                            "contents": [
                                                {"type": "text", "text": f" {rt_text} ", "size": "xxs", "color": rt_color, "weight": "bold"}
                                            ]
                                        }
                                    ]
                                }
                            ]
                        },
                        {
                            "type": "box",
                            "layout": "vertical",
                            "flex": 2,
                            "contents": [
                                {"type": "text", "text": f"{close_now:.2f}", "weight": "bold", "size": "xl", "color": chg_color, "align": "end"},
                                {"type": "text", "text": f"{chg_sign}{chg_val:.2f} ({chg_sign}{chg_pct:.2f}%)", "weight": "bold", "size": "xs", "color": chg_color, "align": "end"}
                            ]
                        }
                    ]
                }
            ]
        },
        "body": {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": "#0f172a",
            "paddingAll": "14px",
            "contents": [
                # ── 跨時框仲裁主決策橫幅 (若有仲裁結果則顯示) ──
                *([{
                    "type": "box",
                    "layout": "vertical",
                    "backgroundColor": _to_flex_bg_hex(arbitration.get("master_bg", ""), arbitration.get("master_border", "#fbbf24")),
                    "cornerRadius": "8px",
                    "paddingAll": "10px",
                    "borderWidth": "2px",
                    "borderColor": arbitration.get("master_border", "#fbbf24"),
                    "margin": "none",
                    "contents": [
                        {
                            "type": "text",
                            "text": f"🎯 {arbitration.get('master_tag', '')}",
                            "weight": "bold",
                            "size": "xs",
                            "color": arbitration.get("master_color", "#fbbf24"),
                            "wrap": True
                        },
                        {
                            "type": "text",
                            "text": arbitration.get("conflict_reason", ""),
                            "size": "xxs",
                            "color": "#cbd5e1",
                            "wrap": True,
                            "margin": "xs"
                        },
                        {
                            "type": "text",
                            "text": arbitration.get("waiting_conditions", ""),
                            "size": "xxs",
                            "color": "#f8fafc",
                            "wrap": True,
                            "margin": "xs"
                        }
                    ]
                }] if arbitration else []),
                # 行動指引橫幅
                {
                    "type": "box",
                    "layout": "vertical",
                    "backgroundColor": act_bg,
                    "cornerRadius": "8px",
                    "paddingAll": "10px",
                    "borderWidth": "1px",
                    "borderColor": act_border,
                    "contents": [
                        {
                            "type": "box",
                            "layout": "horizontal",
                            "contents": [
                                {
                                    "type": "text",
                                    "text": action_tag,
                                    "weight": "bold",
                                    "size": "xs",
                                    "color": act_color,
                                    "flex": 2
                                },
                                {
                                    "type": "text",
                                    "text": f"評分: {score_val}/100 ｜ {badge_text}",
                                    "size": "xxs",
                                    "color": "#94a3b8",
                                    "align": "end",
                                    "flex": 3
                                }
                            ]
                        },
                        {
                            "type": "text",
                            "text": action_advice,
                            "size": "xs",
                            "color": "#f1f5f9",
                            "wrap": True,
                            "margin": "xs"
                        },
                        {
                            "type": "box",
                            "layout": "horizontal",
                            "margin": "xs",
                            "contents": [
                                {
                                    "type": "text",
                                    "text": f"🌐 {mtf_status} ｜ 🌊 {regime_status} ｜ 🎯 {conformal_status}",
                                    "size": "xxs",
                                    "color": "#38bdf8",
                                    "wrap": True
                                }
                            ]
                        }
                    ]
                },
                # 4 大關鍵指標 Grid
                {
                    "type": "box",
                    "layout": "horizontal",
                    "margin": "md",
                    "spacing": "sm",
                    "contents": [
                        {
                            "type": "box",
                            "layout": "vertical",
                            "backgroundColor": "#1e293b",
                            "cornerRadius": "6px",
                            "paddingAll": "8px",
                            "flex": 1,
                            "contents": [
                                {"type": "text", "text": "市場趨勢狀態", "size": "xxs", "color": "#94a3b8"},
                                {"type": "text", "text": ai_zh, "weight": "bold", "size": "sm", "color": ai_color, "margin": "xs"},
                                {"type": "text", "text": ai_desc, "size": "xxs", "color": "#64748b", "margin": "xs"}
                            ]
                        },
                        {
                            "type": "box",
                            "layout": "vertical",
                            "backgroundColor": "#1e293b",
                            "cornerRadius": "6px",
                            "paddingAll": "8px",
                            "flex": 1,
                            "contents": [
                                {"type": "text", "text": "20 EMA 基準位階", "size": "xxs", "color": "#94a3b8"},
                                {"type": "text", "text": f"{ema_val:.2f}", "weight": "bold", "size": "sm", "color": "#f8fafc", "margin": "xs"},
                                {"type": "text", "text": f"乖離 {bias_ema:+.1f}% ｜ 斜率 {slope_ema:+.1f}%", "size": "xxs", "color": "#64748b", "margin": "xs"}
                            ]
                        }
                    ]
                },
                {
                    "type": "box",
                    "layout": "horizontal",
                    "margin": "sm",
                    "spacing": "sm",
                    "contents": [
                        {
                            "type": "box",
                            "layout": "vertical",
                            "backgroundColor": "#1e293b",
                            "cornerRadius": "6px",
                            "paddingAll": "8px",
                            "flex": 1,
                            "contents": [
                                {"type": "text", "text": "動能評級 (參考)", "size": "xxs", "color": "#94a3b8"},
                                {"type": "text", "text": f"{trend_score:+d} 分", "weight": "bold", "size": "sm", "color": "#38bdf8", "margin": "xs"},
                                {"type": "text", "text": rating_short, "size": "xxs", "color": "#64748b", "margin": "xs"}
                            ]
                        },
                        {
                            "type": "box",
                            "layout": "vertical",
                            "backgroundColor": "#1e293b",
                            "cornerRadius": "6px",
                            "paddingAll": "8px",
                            "flex": 1,
                            "contents": [
                                {"type": "text", "text": "當前 K 線結構", "size": "xxs", "color": "#94a3b8"},
                                {"type": "text", "text": last_bar, "weight": "bold", "size": "sm", "color": "#f8fafc", "margin": "xs"},
                                {"type": "text", "text": stage_text, "size": "xxs", "color": "#64748b", "margin": "xs"}
                            ]
                        }
                    ]
                },
                # 巨星多維綜合評級 (4合1)
                {
                    "type": "text",
                    "text": f"🌟 多維綜合評級 ｜ 評分：{score_val} / 100",
                    "weight": "bold",
                    "size": "xs",
                    "color": "#38bdf8",
                    "margin": "md"
                },
                {
                    "type": "box",
                    "layout": "horizontal",
                    "margin": "xs",
                    "spacing": "sm",
                    "contents": [
                        {
                            "type": "box",
                            "layout": "vertical",
                            "backgroundColor": "#131f33",
                            "cornerRadius": "6px",
                            "paddingAll": "8px",
                            "flex": 1,
                            "contents": [
                                {"type": "text", "text": "趨勢樣板 (Minervini)", "size": "xxs", "color": "#94a3b8"},
                                {"type": "text", "text": m_passed_txt, "weight": "bold", "size": "sm", "color": m_color, "margin": "xs"},
                                {"type": "text", "text": m_status, "size": "xxs", "color": "#64748b", "margin": "xs"}
                            ]
                        },
                        {
                            "type": "box",
                            "layout": "vertical",
                            "backgroundColor": "#131f33",
                            "cornerRadius": "6px",
                            "paddingAll": "8px",
                            "flex": 1,
                            "contents": [
                                {"type": "text", "text": "成長動能 (CANSLIM)", "size": "xxs", "color": "#94a3b8"},
                                {"type": "text", "text": c_grade, "weight": "bold", "size": "sm", "color": c_color, "margin": "xs"},
                                {"type": "text", "text": c_sub, "size": "xxs", "color": "#64748b", "margin": "xs"}
                            ]
                        }
                    ]
                },
                {
                    "type": "box",
                    "layout": "horizontal",
                    "margin": "sm",
                    "spacing": "sm",
                    "contents": [
                        {
                            "type": "box",
                            "layout": "vertical",
                            "backgroundColor": "#131f33",
                            "cornerRadius": "6px",
                            "paddingAll": "8px",
                            "flex": 1,
                            "contents": [
                                {"type": "text", "text": "價格行為 (Price Action)", "size": "xxs", "color": "#94a3b8"},
                                {"type": "text", "text": b_zh, "weight": "bold", "size": "sm", "color": b_color, "margin": "xs"},
                                {"type": "text", "text": b_sub, "size": "xxs", "color": "#64748b", "margin": "xs"}
                            ]
                        },
                        {
                            "type": "box",
                            "layout": "vertical",
                            "backgroundColor": "#131f33",
                            "cornerRadius": "6px",
                            "paddingAll": "8px",
                            "flex": 1,
                            "contents": [
                                {"type": "text", "text": "量能籌碼 (VPA/法人)", "size": "xxs", "color": "#94a3b8"},
                                {"type": "text", "text": chip_zh, "weight": "bold", "size": "sm", "color": chip_color, "margin": "xs"},
                                {"type": "text", "text": chip_sub, "size": "xxs", "color": "#64748b", "margin": "xs"}
                            ]
                        }
                    ]
                },
                # 操盤方針摘要
                {
                    "type": "box",
                    "layout": "vertical",
                    "backgroundColor": "#14243b",
                    "cornerRadius": "6px",
                    "paddingAll": "8px",
                    "margin": "md",
                    "contents": [
                        {
                            "type": "text",
                            "text": f"🎯 操盤方針：{action_tag} ｜ {summary_advice}",
                            "size": "xxs",
                            "color": "#cbd5e1",
                            "wrap": True
                        }
                    ]
                },
                # 支撐 S1 與壓力 R1
                {
                    "type": "box",
                    "layout": "horizontal",
                    "margin": "sm",
                    "contents": [
                        {"type": "text", "text": f"支撐 S1: {s1:.2f} 元 (月線)", "size": "xxs", "color": "#4ade80", "flex": 1},
                        {"type": "text", "text": f"壓力 R1: {r1:.2f} 元 (前高)", "size": "xxs", "color": "#f87171", "align": "end", "flex": 1}
                    ]
                },
                # 雙時框 Carousel 左右滑動提示
                {
                    "type": "box",
                    "layout": "horizontal",
                    "margin": "md",
                    "contents": [
                        {
                            "type": "text",
                            "text": "👉 向左滑動查看 5分K 當沖研判 ⚡",
                            "size": "xxs",
                            "color": "#38bdf8",
                            "align": "center",
                            "flex": 1
                        }
                    ]
                }
            ]
        },
        "footer": {
            "type": "box",
            "layout": "horizontal",
            "backgroundColor": "#0b1120",
            "paddingAll": "12px",
            "spacing": "sm",
            "contents": [
                {
                    "type": "button",
                    "style": "primary",
                    "color": "#d97706",
                    "height": "sm",
                    "flex": 1,
                    "action": {
                        "type": "message",
                        "label": f"⭐ 關注 {ticker}",
                        "text": f"+{ticker}"
                    }
                },
                {
                    "type": "button",
                    "style": "primary",
                    "color": "#2563eb",
                    "height": "sm",
                    "flex": 1,
                    "action": {
                        "type": "message",
                        "label": "💼 查看持倉",
                        "text": "持倉"
                    }
                }
            ]
        }
    }
    return flex_bubble

def build_watchlist_flex(user_name, items):
    """
    建立用戶自選觀察清單 Flex Bubble
    items: list of dict(ticker, stock_name, current_price, chg_val, chg_pct, bpa_zh, bpa_color, ema20_dist, dist_desc)
    """
    body_contents = []

    if not items:
        body_contents.append({
            "type": "text",
            "text": "目前尚無觀察股票。\n請輸入「關注 2330」或「追蹤 00708L」將標的加入觀察清單！",
            "wrap": True,
            "color": "#94a3b8",
            "size": "sm",
            "margin": "md"
        })
    else:
        for idx, item in enumerate(items):
            if idx > 0:
                body_contents.append({
                    "type": "separator",
                    "margin": "lg",
                    "color": "#334155"
                })

            chg_val = item.get("chg_val", 0.0)
            chg_pct = item.get("chg_pct", 0.0)
            chg_color = get_tw_pnl_color(chg_val)
            chg_sign = "+" if chg_val > 0 else ""

            body_contents.append({
                "type": "box",
                "layout": "vertical",
                "margin": "md",
                "contents": [
                    {
                        "type": "box",
                        "layout": "horizontal",
                        "contents": [
                            {
                                "type": "text",
                                "text": f"{item['stock_name']} ({item['ticker']})",
                                "weight": "bold",
                                "size": "md",
                                "color": "#f8fafc",
                                "flex": 3
                            },
                            {
                                "type": "text",
                                "text": f"{item['current_price']:.2f}",
                                "weight": "bold",
                                "size": "md",
                                "color": chg_color,
                                "align": "end",
                                "flex": 2
                            }
                        ]
                    },
                    {
                        "type": "box",
                        "layout": "horizontal",
                        "margin": "xs",
                        "contents": [
                            {
                                "type": "text",
                                "text": item.get("bpa_zh", "常態運行"),
                                "size": "xs",
                                "color": item.get("bpa_color", "#fbbf24"),
                                "flex": 2
                            },
                            {
                                "type": "text",
                                "text": f"{chg_sign}{chg_val:.2f} ({chg_sign}{chg_pct:.2f}%) ｜ {item.get('dist_desc', '')}",
                                "size": "xs",
                                "color": "#94a3b8",
                                "align": "end",
                                "flex": 3
                            }
                        ]
                    },
                    {
                        "type": "box",
                        "layout": "horizontal",
                        "margin": "sm",
                        "spacing": "xs",
                        "contents": [
                            {
                                "type": "button",
                                "style": "primary",
                                "color": "#0284c7",
                                "height": "sm",
                                "flex": 1,
                                "action": {
                                    "type": "message",
                                    "label": "📊 4合1診斷",
                                    "text": item['ticker']
                                }
                            },
                            {
                                "type": "button",
                                "style": "primary",
                                "color": "#475569",
                                "height": "sm",
                                "flex": 1,
                                "action": {
                                    "type": "message",
                                    "label": "➖ 取消關注",
                                    "text": f"-{item['ticker']}"
                                }
                            }
                        ]
                    }
                ]
            })

    flex_bubble = {
        "type": "bubble",
        "size": "giga",
        "header": {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": "#0f172a",
            "paddingAll": "16px",
            "contents": [
                {
                    "type": "box",
                    "layout": "horizontal",
                    "contents": [
                        {
                            "type": "text",
                            "text": "📋 自選觀察清單",
                            "weight": "bold",
                            "size": "lg",
                            "color": "#f8fafc",
                            "flex": 3
                        },
                        {
                            "type": "text",
                            "text": f"{len(items)} 檔追蹤中",
                            "size": "xs",
                            "color": "#38bdf8",
                            "align": "end",
                            "flex": 2
                        }
                    ]
                },
                {
                    "type": "text",
                    "text": "⚡ 交易日收盤後檢查買點，符合時主動通知",
                    "size": "xs",
                    "color": "#94a3b8",
                    "margin": "xs"
                }
            ]
        },
        "body": {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": "#1e293b",
            "paddingAll": "16px",
            "contents": body_contents
        },
        "footer": {
            "type": "box",
            "layout": "horizontal",
            "backgroundColor": "#0f172a",
            "paddingAll": "12px",
            "spacing": "sm",
            "contents": [
                {
                    "type": "button",
                    "style": "primary",
                    "color": "#2563eb",
                    "height": "sm",
                    "action": {
                        "type": "message",
                        "label": "💼 查看持倉",
                        "text": "持倉"
                    }
                },
                {
                    "type": "button",
                    "style": "primary",
                    "color": "#4f46e5",
                    "height": "sm",
                    "action": {
                        "type": "message",
                        "label": "📖 指令說明",
                        "text": "說明"
                    }
                }
            ]
        }
    }
    return flex_bubble

def build_buy_signal_alert_flex(
    stock_name: str,
    ticker: str,
    signal_name: str,
    signal_desc: str,
    close_now: float,
    buy_stop: float,
    sell_stop: float,
    target_1r: float,
    target_2r: float,
    inst_status: str = "法人資料未取得",
    conformal_status: str = "振幅資料不足",
    regime_status: str = "市況資料未取得",
    score=None,
    market_status: str = "未取得",
    as_of: str = "日期未取得"
):
    """
    建立觀察名單買點通知的專屬綠色推播 Flex Bubble
    """
    is_etf = str(ticker).startswith("00")
    backtest_note = ("ETF 未納入回測。" if is_etf else
                     "回測 28 檔個股（80 分門檻）：優勢主要在持有 60 個交易日，不是短線訊號。")

    flex_bubble = {
        "type": "bubble",
        "size": "giga",
        "header": {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": "#064e3b",
            "paddingAll": "16px",
            "contents": [
                {
                    "type": "text",
                    "text": "🎯 買點通知",
                    "weight": "bold",
                    "size": "lg",
                    "color": "#6ee7b7"
                },
                {
                    "type": "text",
                    "text": "系統決策：買進" + (f"（綜合評分 {score} 分）" if score is not None else "") + f"｜{as_of}，供次一交易日參考",
                    "size": "xs",
                    "wrap": True,
                    "color": "#a7f3d0",
                    "margin": "xs"
                }
            ]
        },
        "body": {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": "#1e293b",
            "paddingAll": "16px",
            "contents": [
                {
                    "type": "box",
                    "layout": "horizontal",
                    "contents": [
                        {
                            "type": "text",
                            "text": f"{stock_name} ({ticker})",
                            "weight": "bold",
                            "size": "xl",
                            "color": "#ffffff",
                            "flex": 3
                        },
                        {
                            "type": "text",
                            "text": f"{close_now:.2f} 元",
                            "weight": "bold",
                            "size": "xl",
                            "color": "#34d399",
                            "align": "end",
                            "flex": 2
                        }
                    ]
                },
                {
                    "type": "separator",
                    "margin": "md",
                    "color": "#334155"
                },
                # 訊號名稱與形態解析
                {
                    "type": "box",
                    "layout": "vertical",
                    "backgroundColor": "#022c22",
                    "cornerRadius": "6px",
                    "paddingAll": "10px",
                    "margin": "md",
                    "contents": [
                        {
                            "type": "text",
                            "text": signal_name,
                            "weight": "bold",
                            "size": "sm",
                            "color": "#34d399"
                        },
                        {
                            "type": "text",
                            "text": signal_desc,
                            "size": "xs",
                            "color": "#cbd5e1",
                            "margin": "xs",
                            "wrap": True
                        }
                    ]
                },
                # 雙重風控驗證標籤（法人籌碼硬門檻 + Conformal 雜訊過濾）
                {
                    "type": "box",
                    "layout": "horizontal",
                    "backgroundColor": "#022c22",
                    "cornerRadius": "6px",
                    "paddingAll": "6px",
                    "margin": "xs",
                    "contents": [
                        {
                            "type": "text",
                            "text": f"{inst_status}\n{conformal_status}\n大盤：{market_status}\n個股：{regime_status}",
                            "size": "xxs",
                            "color": "#6ee7b7",
                            "align": "center",
                            "weight": "bold",
                            "wrap": True
                        }
                    ]
                },
                # 風控掛單指標
                {
                    "type": "box",
                    "layout": "vertical",
                    "margin": "md",
                    "contents": [
                        {
                            "type": "box",
                            "layout": "horizontal",
                            "contents": [
                                {"type": "text", "text": "參考突破價 (Buy Stop)", "size": "xs", "color": "#94a3b8", "flex": 3},
                                {"type": "text", "text": f"{buy_stop:.2f} 元", "size": "xs", "color": "#38bdf8", "weight": "bold", "align": "end", "flex": 2}
                            ]
                        },
                        {
                            "type": "box",
                            "layout": "horizontal",
                            "margin": "xs",
                            "contents": [
                                {"type": "text", "text": "參考停損價 (Stop Loss)", "size": "xs", "color": "#94a3b8", "flex": 3},
                                {"type": "text", "text": f"{sell_stop:.2f} 元", "size": "xs", "color": "#f87171", "weight": "bold", "align": "end", "flex": 2}
                            ]
                        },
                        {
                            "type": "box",
                            "layout": "horizontal",
                            "margin": "xs",
                            "contents": [
                                {"type": "text", "text": "等距目標價 (1R / 2R)", "size": "xs", "color": "#94a3b8", "flex": 3},
                                {"type": "text", "text": f"{target_1r:.2f} / {target_2r:.2f} 元", "size": "xs", "color": "#fbbf24", "weight": "bold", "align": "end", "flex": 2}
                            ]
                        },
                        {
                            "type": "text",
                            "text": f"以上價位未經回測，僅供參考。{backtest_note}",
                            "size": "xxs",
                            "color": "#94a3b8",
                            "margin": "sm",
                            "wrap": True
                        }
                    ]
                }
            ]
        },
        "footer": {
            "type": "box",
            "layout": "horizontal",
            "backgroundColor": "#0f172a",
            "paddingAll": "12px",
            "spacing": "sm",
            "contents": [
                {
                    "type": "button",
                    "style": "primary",
                    "color": "#0284c7",
                    "height": "sm",
                    "action": {
                        "type": "message",
                        "label": "📊 4合1 診斷",
                        "text": ticker
                    }
                },
                {
                    "type": "button",
                    "style": "primary",
                    "color": "#2563eb",
                    "height": "sm",
                    "action": {
                        "type": "message",
                        "label": "📋 查看自選",
                        "text": "自選"
                    }
                }
            ]
        }
    }
    return flex_bubble


def build_5m_stock_flex(res5: dict, arbitration: dict = None) -> dict:

    """
    建立 5 分鐘 K 線 (5m) 日內當沖多維研判 Flex Bubble
    包含：
    1. 行情報頭（現價、今日高低振幅、時間）
    2. 操盤方針 & 主力異動雷達橫幅
    3. 4 大量化指標矩陣（5m 市場架構、20 EMA 乖離、最新 K 棒形態、量能倍數）
    4. 當沖風控掛單指引卡（Buy Stop、Sell Stop、硬停損、1R、2R）
    5. 快捷操作按鈕（日K 4合1診斷、關注、持倉，無買入按鈕）
    """
    ticker = str(res5.get("ticker", "")).upper()
    stock_name = res5.get("stock_name", ticker)
    market = str(res5.get("market", "tse")).lower()
    m_label = "上市 (TSE)" if market == "tse" else "上櫃 (OTC)"

    close_now = float(res5.get("close_now", 0.0))
    chg_today = float(res5.get("change_today", 0.0))
    chg_today_pct = float(res5.get("change_today_pct", 0.0))
    chg_color = get_tw_pnl_color(chg_today)
    chg_sign = "+" if chg_today > 0 else ""

    high_today = float(res5.get("high_today", close_now))
    low_today = float(res5.get("low_today", close_now))
    range_today = float(res5.get("range_today", 0.0))
    data_time_str = res5.get("data_time_str", "")

    ema_now = float(res5.get("ema_now", close_now))
    ema_bias_pct = float(res5.get("ema_bias_pct", 0.0))
    ema_bias_sign = "+" if ema_bias_pct > 0 else ""

    bpa_status = res5.get("bpa_status", "箱型震盪")
    bpa_color = res5.get("bpa_status_color", "#fbbf24")

    last_bar_type = res5.get("last_bar_type", "⚪ 普通震盪棒")
    vol_now = float(res5.get("vol_now", 0.0))
    vol_ratio_5m = float(res5.get("vol_ratio_5m", 1.0))

    action_tag = res5.get("action_tag", "🟡 建議觀望整理")
    action_sub = res5.get("action_sub", "")
    action_color = res5.get("action_color", "#fbbf24")

    whale_tag = res5.get("whale_tag", "⚪ 常態量能流動")
    whale_color = res5.get("whale_color", "#94a3b8")
    whale_advice = res5.get("whale_advice", "")
    mtf_status = res5.get("mtf_status", "中性整理")
    conformal_status = res5.get("conformal_status", "充足 (合格)")
    noise_ratio = float(res5.get("noise_ratio", 1.0))

    buy_stop = float(res5.get("buy_stop", close_now))
    sell_stop = float(res5.get("sell_stop", close_now))
    stop_loss = float(res5.get("stop_loss", close_now))
    stop_type = res5.get("stop_type", "防守停損")
    r_val = float(res5.get("r_val", 0.0))
    target_1r = float(res5.get("target_1r", close_now))
    target_2r = float(res5.get("target_2r", close_now))
    pct_stop = abs(close_now - stop_loss) / close_now * 100 if close_now > 0 else 0.0
    pct_1r = abs(target_1r - close_now) / close_now * 100 if close_now > 0 else 0.0
    pct_2r = abs(target_2r - close_now) / close_now * 100 if close_now > 0 else 0.0

    # 提取盤中即時撮合與 5m K 棒時間資訊
    rt_info = res5.get("realtime_info")
    is_rt = bool(rt_info and rt_info.get("is_realtime"))
    rt_time = rt_info.get("time", "") if is_rt else ""
    bar_time = data_time_str.split(" ")[-1] if data_time_str else ""
    time_label = f"⚡ 即時 {rt_time} (5m {bar_time})" if (is_rt and rt_time) else (f"5m棒 {bar_time}" if bar_time else "📅 盤後定盤")

    intraday_pct = float(res5.get("intraday_change_pct", 0.0)) if res5.get("intraday_change_pct") is not None else None
    if intraday_pct is not None:
        intra_sign = "+" if intraday_pct > 0 else ""
        range_label = f"振幅 {range_today:.2f}元 ({low_today:.2f}~{high_today:.2f}) ｜ 今開 {intra_sign}{intraday_pct:.2f}%"
    else:
        range_label = f"振幅 {range_today:.2f}元 ({low_today:.2f}~{high_today:.2f})"

    total_vol = int(rt_info.get("volume", 0)) if (rt_info and rt_info.get("volume")) else 0
    if total_vol >= 10000:
        vol_sub_txt = f"5m {int(vol_now)}張 ｜ 全日 {total_vol / 10000:.1f}萬張"
    elif total_vol > 0:
        vol_sub_txt = f"5m {int(vol_now)}張 ｜ 全日 {total_vol:,}張"
    else:
        vol_sub_txt = f"現量 {int(vol_now)} 張"

    # ── Fibonacci 回測點位 ──────────────────────────────────────────────────
    fib_levels = res5.get("fib_levels", {})
    fib_lvls   = fib_levels.get("levels", {})
    fib_h      = fib_levels.get("swing_high", high_today)
    fib_l      = fib_levels.get("swing_low",  low_today)
    fib_dir    = fib_levels.get("direction", "bull")
    fib_ext127 = fib_levels.get("ext_127", 0.0)
    fib_ext162 = fib_levels.get("ext_162", 0.0)
    fib_sup    = fib_levels.get("nearest_support", (None, None))   # (label, price)
    fib_res    = fib_levels.get("nearest_resist",  (None, None))   # (label, price)

    # 關鍵 Fib 回測位（顯示 38.2 / 61.8 / 78.6）
    fib_382 = fib_lvls.get("38.2%", 0.0)
    fib_500 = fib_lvls.get("50.0%", 0.0)
    fib_618 = fib_lvls.get("61.8%", 0.0)
    fib_786 = fib_lvls.get("78.6%", 0.0)

    # 現價最近支撐/阻力顯示文字
    def _fib_price_txt(tup: tuple, fallback: str) -> str:
        if tup and tup[0] is not None:
            return f"Fib {tup[0]}  {tup[1]:.2f} 元"
        return fallback
    fib_sup_txt = _fib_price_txt(fib_sup, "—")
    fib_res_txt = _fib_price_txt(fib_res, "—")
    fib_dir_icon = "📈" if fib_dir == "bull" else "📉"
    # ────────────────────────────────────────────────────────────────────────

    flex_bubble = {
        "type": "bubble",
        "size": "giga",
        "header": {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": "#0b1329",
            "paddingAll": "16px",
            "contents": [
                # 代號與名稱
                {
                    "type": "box",
                    "layout": "horizontal",
                    "contents": [
                        {
                            "type": "text",
                            "text": f"{stock_name} ({ticker})",
                            "weight": "bold",
                            "size": "lg",
                            "color": "#ffffff",
                            "flex": 4
                        },
                        {
                            "type": "box",
                            "layout": "vertical",
                            "backgroundColor": "#1e293b",
                            "cornerRadius": "4px",
                            "paddingStart": "6px",
                            "paddingEnd": "6px",
                            "paddingTop": "2px",
                            "paddingBottom": "2px",
                            "contents": [
                                {"type": "text", "text": m_label, "size": "xxs", "color": "#94a3b8"}
                            ]
                        }
                    ]
                },
                # 現價與漲跌幅
                {
                    "type": "box",
                    "layout": "horizontal",
                    "margin": "md",
                    "contents": [
                        {
                            "type": "text",
                            "text": f"{close_now:.2f}",
                            "size": "xxl",
                            "weight": "bold",
                            "color": "#ffffff",
                            "flex": 3
                        },
                        {
                            "type": "text",
                            "text": f"{chg_sign}{chg_today:.2f} ({chg_sign}{chg_today_pct:.2f}%)",
                            "size": "sm",
                            "weight": "bold",
                            "color": chg_color,
                            "align": "end",
                            "gravity": "bottom",
                            "flex": 4
                        }
                    ]
                },
                # 日內區間與時間
                {
                    "type": "box",
                    "layout": "horizontal",
                    "margin": "sm",
                    "contents": [
                        {
                            "type": "text",
                            "text": range_label,
                            "size": "xxs",
                            "color": "#94a3b8",
                            "flex": 5
                        },
                        {
                            "type": "text",
                            "text": time_label,
                            "size": "xxs",
                            "color": "#64748b",
                            "align": "end",
                            "flex": 4
                        }
                    ]
                }
            ]
        },
        "body": {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": "#0f172a",
            "paddingAll": "14px",
            "contents": [
                # ── 跨時框仲裁主決策橫幅 (若有仲裁結果則顯示) ──
                *([{
                    "type": "box",
                    "layout": "vertical",
                    "backgroundColor": _to_flex_bg_hex(arbitration.get("master_bg", ""), arbitration.get("master_border", "#fbbf24")),
                    "cornerRadius": "8px",
                    "paddingAll": "10px",
                    "borderWidth": "2px",
                    "borderColor": arbitration.get("master_border", "#fbbf24"),
                    "margin": "none",
                    "contents": [
                        {
                            "type": "text",
                            "text": f"🎯 {arbitration.get('master_tag', '')}",
                            "weight": "bold",
                            "size": "xs",
                            "color": arbitration.get("master_color", "#fbbf24"),
                            "wrap": True
                        },
                        {
                            "type": "text",
                            "text": arbitration.get("waiting_conditions", ""),
                            "size": "xxs",
                            "color": "#f8fafc",
                            "wrap": True,
                            "margin": "xs"
                        }
                    ]
                }] if arbitration else []),
                # 操盤方針與主力雷達橫幅
                {
                    "type": "box",
                    "layout": "vertical",
                    "backgroundColor": "#162235",
                    "cornerRadius": "8px",
                    "paddingAll": "10px",
                    "borderColor": "#1e3a5f",
                    "borderWidth": "1px",
                    "contents": [
                        {
                            "type": "box",
                            "layout": "horizontal",
                            "contents": [
                                {
                                    "type": "text",
                                    "text": action_tag,
                                    "weight": "bold",
                                    "size": "sm",
                                    "color": action_color,
                                    "flex": 5
                                },
                                {
                                    "type": "text",
                                    "text": whale_tag,
                                    "weight": "bold",
                                    "size": "xs",
                                    "color": whale_color,
                                    "align": "end",
                                    "flex": 4
                                }
                            ]
                        },
                        {
                            "type": "text",
                            "text": f"💡 {action_sub}",
                            "size": "xxs",
                            "color": "#cbd5e1",
                            "wrap": True,
                            "margin": "sm"
                        },
                        {
                            "type": "text",
                            "text": f"🌐 多時框位階：{mtf_status}",
                            "size": "xxs",
                            "color": "#38bdf8",
                            "wrap": True,
                            "margin": "xs"
                        },
                        {
                            "type": "text",
                            "text": f"🎯 Conformal 雜訊比：{noise_ratio:.2f}x ATR ｜ {conformal_status}",
                            "size": "xxs",
                            "color": "#fbbf24" if ("過大" in conformal_status or "不足" in conformal_status or "過低" in conformal_status) else "#34d399",
                            "wrap": True,
                            "margin": "xs"
                        },
                        {
                            "type": "text",
                            "text": f"📢 {whale_advice}",
                            "size": "xxs",
                            "color": "#94a3b8",
                            "wrap": True,
                            "margin": "xs"
                        }
                    ]
                },
                # 4 大量化核心指標 (2x2 Grid)
                {
                    "type": "box",
                    "layout": "horizontal",
                    "margin": "md",
                    "spacing": "sm",
                    "contents": [
                        {
                            "type": "box",
                            "layout": "vertical",
                            "backgroundColor": "#131f33",
                            "cornerRadius": "6px",
                            "paddingAll": "8px",
                            "flex": 1,
                            "contents": [
                                {"type": "text", "text": "5m 市場多空架構", "size": "xxs", "color": "#94a3b8"},
                                {"type": "text", "text": bpa_status, "weight": "bold", "size": "xs", "color": bpa_color, "margin": "xs", "wrap": True}
                            ]
                        },
                        {
                            "type": "box",
                            "layout": "vertical",
                            "backgroundColor": "#131f33",
                            "cornerRadius": "6px",
                            "paddingAll": "8px",
                            "flex": 1,
                            "contents": [
                                {"type": "text", "text": "5m 20 EMA 基準", "size": "xxs", "color": "#94a3b8"},
                                {"type": "text", "text": f"{ema_now:.2f} 元", "weight": "bold", "size": "xs", "color": "#38bdf8", "margin": "xs"},
                                {"type": "text", "text": f"乖離 {ema_bias_sign}{ema_bias_pct:.1f}%", "size": "xxs", "color": "#64748b", "margin": "xs"}
                            ]
                        }
                    ]
                },
                {
                    "type": "box",
                    "layout": "horizontal",
                    "margin": "sm",
                    "spacing": "sm",
                    "contents": [
                        {
                            "type": "box",
                            "layout": "vertical",
                            "backgroundColor": "#131f33",
                            "cornerRadius": "6px",
                            "paddingAll": "8px",
                            "flex": 1,
                            "contents": [
                                {"type": "text", "text": "最新 5分K 棒形態", "size": "xxs", "color": "#94a3b8"},
                                {"type": "text", "text": last_bar_type, "weight": "bold", "size": "xs", "color": "#ffffff", "margin": "xs", "wrap": True}
                            ]
                        },
                        {
                            "type": "box",
                            "layout": "vertical",
                            "backgroundColor": "#131f33",
                            "cornerRadius": "6px",
                            "paddingAll": "8px",
                            "flex": 1,
                            "contents": [
                                {"type": "text", "text": "5m 量能倍數", "size": "xxs", "color": "#94a3b8"},
                                {"type": "text", "text": f"{vol_ratio_5m:.1f}倍 均量", "weight": "bold", "size": "xs", "color": whale_color, "margin": "xs"},
                                {"type": "text", "text": vol_sub_txt, "size": "xxs", "color": "#64748b", "margin": "xs"}
                            ]
                        }
                    ]
                },
                # 當沖風控掛單指引卡
                {
                    "type": "box",
                    "layout": "vertical",
                    "backgroundColor": "#14243b",
                    "cornerRadius": "8px",
                    "paddingAll": "10px",
                    "margin": "md",
                    "contents": [
                        {
                            "type": "text",
                            "text": "⚡ 5分K 當沖風控掛單指引",
                            "weight": "bold",
                            "size": "xs",
                            "color": "#38bdf8"
                        },
                        {
                            "type": "separator",
                            "margin": "xs",
                            "color": "#1e3a5f"
                        },
                        {
                            "type": "box",
                            "layout": "horizontal",
                            "margin": "sm",
                            "contents": [
                                {"type": "text", "text": f"突破進場: {buy_stop:.2f}", "size": "xxs", "color": "#ef4444", "weight": "bold", "flex": 1},
                                {"type": "text", "text": f"跌破放空: {sell_stop:.2f}", "size": "xxs", "color": "#22c55e", "weight": "bold", "align": "end", "flex": 1}
                            ]
                        },
                        {
                            "type": "box",
                            "layout": "horizontal",
                            "margin": "xs",
                            "contents": [
                                {"type": "text", "text": f"防守停損: {stop_loss:.2f} (風險 {r_val:.2f}元/{pct_stop:.1f}%)", "size": "xxs", "color": "#f59e0b", "flex": 1}
                            ]
                        },
                        {
                            "type": "box",
                            "layout": "horizontal",
                            "margin": "xs",
                            "contents": [
                                {"type": "text", "text": f"目標 1R: {target_1r:.2f} (+{pct_1r:.1f}%)", "size": "xxs", "color": "#4ade80", "flex": 1},
                                {"type": "text", "text": f"目標 2R: {target_2r:.2f} (+{pct_2r:.1f}%)", "size": "xxs", "color": "#4ade80", "align": "end", "flex": 1}
                            ]
                        }
                    ]
                },
                # 三時框 Carousel 左右滑動提示（Card 2 of 3）
                {
                    "type": "box",
                    "layout": "horizontal",
                    "margin": "md",
                    "contents": [
                        {
                            "type": "text",
                            "text": "👈 日K 4合1 ｜ 📐 Fib 回測 👉",
                            "size": "xxs",
                            "color": "#38bdf8",
                            "align": "center",
                            "flex": 1
                        }
                    ]
                }

            ]
        },
        "footer": {
            "type": "box",
            "layout": "horizontal",
            "backgroundColor": "#0b1120",
            "paddingAll": "12px",
            "spacing": "sm",
            "contents": [
                {
                    "type": "button",
                    "style": "primary",
                    "color": "#d97706",
                    "height": "sm",
                    "flex": 1,
                    "action": {
                        "type": "message",
                        "label": f"⭐ 關注 {ticker}",
                        "text": f"+{ticker}"
                    }
                },
                {
                    "type": "button",
                    "style": "primary",
                    "color": "#2563eb",
                    "height": "sm",
                    "flex": 1,
                    "action": {
                        "type": "message",
                        "label": "💼 查看持倉",
                        "text": "持倉"
                    }
                }
            ]
        }
    }
    return flex_bubble



def build_key_levels_flex(res5: dict, daily_res: dict = None, arbitration: dict = None) -> dict:
    """
    Card 3: 🗺️ 關鍵價位地圖
    取代原有的 Fib 表格，以垂直階梯式呈現現價相對於各支撐、壓力、停損、目標之位置。
    """
    daily_res = daily_res or {}
    arbitration = arbitration or {}

    ticker     = str(res5.get("ticker", "")).upper()
    stock_name = res5.get("stock_name", ticker)
    market     = str(res5.get("market", "tse")).lower()
    m_label    = "上市 (TSE)" if market == "tse" else "上櫃 (OTC)"

    close_now     = float(res5.get("close_now", 0.0))
    chg_today     = float(res5.get("change_today", 0.0))
    chg_today_pct = float(res5.get("change_today_pct", 0.0))
    chg_color     = get_tw_pnl_color(chg_today)
    chg_sign      = "+" if chg_today > 0 else ""
    
    data_time_str = res5.get("data_time_str", "")
    bar_time      = data_time_str.split(" ")[-1] if data_time_str else ""
    
    # 取得價位
    fib_levels = res5.get("fib_levels", {})
    fib_ext162 = fib_levels.get("ext_162", 0.0)
    fib_ext127 = fib_levels.get("ext_127", 0.0)
    fib_ladder = fib_levels.get("fib_ladder", [])
    
    high_today = float(res5.get("high_today", 0.0))
    low_today  = float(res5.get("low_today", 0.0))
    ema5       = float(res5.get("ema_now", 0.0))
    
    stop_loss  = float(res5.get("stop_loss", 0.0))
    buy_stop   = float(res5.get("buy_stop", 0.0))
    target_1r  = float(res5.get("target_1r", 0.0))
    target_2r  = float(res5.get("target_2r", 0.0))
    
    levels = []
    if fib_ext162 > 0: levels.append({"price": fib_ext162, "label": "Ext 161.8%", "icon": "🎯", "color": "#f43f5e", "meaning": "目標二"})
    if fib_ext127 > 0: levels.append({"price": fib_ext127, "label": "Ext 127.2%", "icon": "🎯", "color": "#f43f5e", "meaning": "目標一"})
    if high_today > 0: levels.append({"price": high_today, "label": "今日最高", "icon": "🔴", "color": "#ef4444", "meaning": "日內頂部"})
    
    fib618_val = 0.0
    for step in fib_ladder:
        ratio = step.get("ratio", "")
        p = step.get("price", 0.0)
        if ratio == "61.8%":
            fib618_val = p
        if ratio not in ["0.0%", "100.0%"] and p > 0:
            levels.append({"price": p, "label": f"Fib {ratio}", "icon": "🟡", "color": "#fbbf24", "meaning": step.get("meaning", "")})
            
    if ema5 > 0: levels.append({"price": ema5, "label": "5m 20 EMA", "icon": "🌀", "color": "#818cf8", "meaning": "均線支撐"})
    if buy_stop > 0: levels.append({"price": buy_stop, "label": "Buy Stop", "icon": "🟢", "color": "#4ade80", "meaning": "觸發價"})
    if stop_loss > 0: levels.append({"price": stop_loss, "label": "Stop Loss", "icon": "🛑", "color": "#f43f5e", "meaning": "結構停損"})
    if low_today > 0: levels.append({"price": low_today, "label": "今日最低", "icon": "🔴", "color": "#ef4444", "meaning": "日內底部"})
    
    levels.sort(key=lambda x: x["price"], reverse=True)
    
    def _build_level_row(price, label, icon, color, meaning, close_val, is_current):
        diff = price - close_val
        diff_str = f"{diff:+.2f}" if not is_current else meaning
        
        weight = "bold" if is_current else "regular"
        sz = "sm" if is_current else "xs"
        
        row_box = {
            "type": "box",
            "layout": "horizontal",
            "cornerRadius": "4px",
            "paddingAll": "4px",
            "margin": "xs" if is_current else "none",
            "contents": [
                {"type": "text", "text": f"{icon} {label}", "size": sz, "color": color, "weight": weight, "flex": 5},
                {"type": "text", "text": f"{price:.2f}", "size": sz, "color": color if is_current else "#e2e8f0", "weight": "bold", "align": "center", "flex": 3},
                {"type": "text", "text": diff_str, "size": "xxs", "color": color if is_current else "#64748b", "align": "end", "flex": 3}
            ]
        }
        if is_current:
            row_box["backgroundColor"] = "#1e3a5f"
        return row_box
        
    levels_contents = []
    inserted_current = False
    
    for i, lv in enumerate(levels):
        if not inserted_current and lv["price"] <= close_now:
            if len(levels_contents) > 0:
                levels_contents.append({"type": "separator", "margin": "sm", "color": "#1e3a5f"})
            levels_contents.append(_build_level_row(close_now, "現   價", "📍", "#38bdf8", "← 此處", close_now, True))
            levels_contents.append({"type": "separator", "margin": "sm", "color": "#1e3a5f"})
            inserted_current = True
            
        levels_contents.append(_build_level_row(lv["price"], lv["label"], lv["icon"], lv["color"], lv["meaning"], close_now, False))
        
    if not inserted_current:
        levels_contents.append({"type": "separator", "margin": "sm", "color": "#1e3a5f"})
        levels_contents.append(_build_level_row(close_now, "現   價", "📍", "#38bdf8", "← 此處", close_now, True))
        
    flex_bubble = {
        "type": "bubble",
        "size": "giga",
        "header": {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": "#0b1329",
            "paddingAll": "16px",
            "contents": [
                {
                    "type": "box",
                    "layout": "horizontal",
                    "contents": [
                        {"type": "text", "text": f"{stock_name} ({ticker})", "weight": "bold", "size": "lg", "color": "#ffffff", "flex": 4},
                        {
                            "type": "box",
                            "layout": "vertical",
                            "backgroundColor": "#1e293b",
                            "cornerRadius": "4px",
                            "paddingAll": "4px",
                            "flex": 2,
                            "contents": [
                                {"type": "text", "text": m_label, "size": "xxs", "color": "#64748b", "align": "center"}
                            ]
                        }
                    ]
                },
                {"type": "text", "text": f"🗺️ 關鍵價位地圖", "weight": "bold", "size": "sm", "color": "#38bdf8", "margin": "sm"},
                {
                    "type": "box",
                    "layout": "horizontal",
                    "margin": "sm",
                    "contents": [
                        {"type": "text", "text": f"{close_now:.1f} 元", "weight": "bold", "size": "xl", "color": chg_color, "flex": 2},
                        {"type": "text", "text": f"{chg_sign}{chg_today:.2f} ({chg_sign}{chg_today_pct:.2f}%)", "size": "xs", "color": chg_color, "align": "end", "flex": 2}
                    ]
                }
            ]
        },
        "body": {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": "#0a0f1e",
            "paddingAll": "12px",
            "contents": [
                {
                    "type": "box",
                    "layout": "horizontal",
                    "paddingAll": "4px",
                    "contents": [
                        {"type": "text", "text": "標籤", "size": "xxs", "color": "#475569", "weight": "bold", "flex": 5},
                        {"type": "text", "text": "價位", "size": "xxs", "color": "#475569", "weight": "bold", "align": "center", "flex": 3},
                        {"type": "text", "text": "距現價", "size": "xxs", "color": "#475569", "weight": "bold", "align": "end", "flex": 3}
                    ]
                },
                *levels_contents,
                {"type": "separator", "margin": "md", "color": "#1e3a5f"},
                {
                    "type": "box",
                    "layout": "horizontal",
                    "margin": "md",
                    "spacing": "sm",
                    "contents": [
                        {
                            "type": "box",
                            "layout": "vertical",
                            "flex": 1,
                            "backgroundColor": "#1e293b",
                            "cornerRadius": "6px",
                            "paddingAll": "8px",
                            "contents": [
                                {"type": "text", "text": "⚡ 進場條件", "size": "xxs", "color": "#fbbf24", "weight": "bold"},
                                {"type": "text", "text": f"Fib 61.8% 守穩", "size": "xs", "color": "#cbd5e1", "margin": "sm"},
                                {"type": "text", "text": f"Buy Stop: {buy_stop:.1f}", "size": "xs", "color": "#4ade80", "weight": "bold", "margin": "xs"}
                            ]
                        },
                        {
                            "type": "box",
                            "layout": "vertical",
                            "flex": 1,
                            "backgroundColor": "#2a1a1a",
                            "cornerRadius": "6px",
                            "paddingAll": "8px",
                            "contents": [
                                {"type": "text", "text": "🛡️ 風控 (1:2)", "size": "xxs", "color": "#f43f5e", "weight": "bold"},
                                {"type": "text", "text": f"停損: {stop_loss:.2f}", "size": "xs", "color": "#f43f5e", "weight": "bold", "margin": "sm"},
                                {"type": "text", "text": f"1R: {target_1r:.1f} / 2R: {target_2r:.1f}", "size": "xs", "color": "#cbd5e1", "margin": "xs"}
                            ]
                        }
                    ]
                },
                {"type": "text", "text": f"5m 棒 {bar_time}  ·  數據僅供參考", "size": "xxs", "color": "#334155", "align": "center", "margin": "md"},
                {
                    "type": "box",
                    "layout": "horizontal",
                    "margin": "xs",
                    "contents": [
                        {"type": "text", "text": "👈 向左滑動返回 5分K 當沖戰略 ⚡", "size": "xxs", "color": "#38bdf8", "align": "center", "flex": 1}
                    ]
                }
            ]
        },
        "footer": {
            "type": "box",
            "layout": "horizontal",
            "backgroundColor": "#0b1120",
            "paddingAll": "12px",
            "spacing": "sm",
            "contents": [
                {
                    "type": "button",
                    "style": "primary",
                    "color": "#d97706",
                    "height": "sm",
                    "flex": 1,
                    "action": {
                        "type": "message",
                        "label": f"⭐ 關注 {ticker}",
                        "text": f"+{ticker}"
                    }
                },
                {
                    "type": "button",
                    "style": "primary",
                    "color": "#2563eb",
                    "height": "sm",
                    "flex": 1,
                    "action": {
                        "type": "message",
                        "label": "💼 查看持倉",
                        "text": "持倉"
                    }
                }
            ]
        }
    }
    return flex_bubble


def build_stock_carousel_flex(bubble_daily: dict, bubble_5m: dict, bubble_map: dict = None) -> dict:
    """
    建立個股三時框 Carousel 輪播卡片容器
    Card 1: 日K 4合1 旗艦研判  |  Card 2: 5分K 當沖戰略  |  Card 3: 關鍵價位地圖（可選）
    向下相容原有 2 卡模式（bubble_map=None 時退化為 2 卡）
    """
    contents = [bubble_daily, bubble_5m]
    if bubble_map:
        contents.append(bubble_map)
    return {
        "type": "carousel",
        "contents": contents
    }

