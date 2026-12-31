# -*- coding: utf-8 -*-
"""
test_bot_logic.py - LINE Bot 業務邏輯、資料庫、自然語言指令與 Flex Message 整合測試
"""

import os
import sys
import json
import unittest
import tempfile
import shutil

# 確保路徑
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

import bot_db
import bot_flex
import line_server

class TestLineBotCore(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.test_db = os.path.join(self.test_dir, "test_portfolio.db")
        bot_db.init_db(self.test_db)
        self.user_id = "U_test_user_001"

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_01_db_user_and_position_crud(self):
        """測試資料庫用戶與持股新增、修改、查詢、平倉"""
        # 建立用戶
        user = bot_db.get_or_create_user(self.user_id, "測試操盤手", db_path=self.test_db)
        self.assertEqual(user["line_user_id"], self.user_id)
        self.assertEqual(user["display_name"], "測試操盤手")

        # 新增持股 2330 成本 980
        pos = bot_db.add_or_update_position(self.user_id, "2330", 980.0, 1000, "台積電", db_path=self.test_db)
        self.assertEqual(pos["ticker"], "2330")
        self.assertEqual(pos["cost_price"], 980.0)
        self.assertEqual(pos["shares"], 1000)

        # 查詢持倉列表
        positions = bot_db.get_user_positions(self.user_id, db_path=self.test_db)
        self.assertEqual(len(positions), 1)
        self.assertEqual(positions[0]["ticker"], "2330")

        # 更新持股 2330 成本為 950 (加碼攤平)
        pos_updated = bot_db.add_or_update_position(self.user_id, "2330", 950.0, 2000, "台積電", db_path=self.test_db)
        self.assertEqual(pos_updated["cost_price"], 950.0)
        self.assertEqual(pos_updated["shares"], 2000)

        positions_after = bot_db.get_user_positions(self.user_id, db_path=self.test_db)
        self.assertEqual(len(positions_after), 1)
        self.assertEqual(positions_after[0]["cost_price"], 950.0)

        # 新增第二檔持股 3042
        bot_db.add_or_update_position(self.user_id, "3042", 175.0, 1000, "晶技", db_path=self.test_db)
        positions_two = bot_db.get_user_positions(self.user_id, db_path=self.test_db)
        self.assertEqual(len(positions_two), 2)

        # 平倉 2330
        ok = bot_db.close_position(self.user_id, "2330", db_path=self.test_db)
        self.assertTrue(ok)
        positions_remaining = bot_db.get_user_positions(self.user_id, db_path=self.test_db)
        self.assertEqual(len(positions_remaining), 1)
        self.assertEqual(positions_remaining[0]["ticker"], "3042")

        # ── 測試自選觀察名單 (Watchlist) CRUD（預設不設上限） ──
        # 預設不設上限：加入 2330 到觀察名單
        ok_w, msg_w = bot_db.add_to_watchlist(self.user_id, "2330", "台積電", db_path=self.test_db)
        self.assertTrue(ok_w)
        self.assertIn("台積電", msg_w)

        # 加入 00708L
        ok_w2, _ = bot_db.add_to_watchlist(self.user_id, "00708L", "期元大S&P黃金正2", db_path=self.test_db)
        self.assertTrue(ok_w2)

        # 加入第 3 檔（預設無上限，應順利成功）
        ok_w3, _ = bot_db.add_to_watchlist(self.user_id, "2603", "長榮", db_path=self.test_db)
        self.assertTrue(ok_w3)

        # 查詢名單（應有 3 檔）
        wl = bot_db.get_user_watchlist(self.user_id, db_path=self.test_db)
        self.assertEqual(len(wl), 3)

        # 移除 2330
        rm_ok = bot_db.remove_from_watchlist(self.user_id, "2330", db_path=self.test_db)
        self.assertTrue(rm_ok)
        wl_after = bot_db.get_user_watchlist(self.user_id, db_path=self.test_db)
        self.assertEqual(len(wl_after), 2)

    def test_02_alert_throttle_deduplication(self):
        """測試單日單股告警去重冷卻機制"""
        user = bot_db.get_or_create_user(self.user_id, db_path=self.test_db)
        uid = user["id"]

        # 初次應允許發送
        self.assertTrue(bot_db.should_send_alert(uid, "2330", "STOP_LOSS_7", "2026-09-07", db_path=self.test_db))

        # 記錄發送日誌
        bot_db.record_alert_log(uid, "2330", "STOP_LOSS_7", 910.0, "2026-09-07", db_path=self.test_db)

        # 當天同標的同類型告警應被攔截 (False)
        self.assertFalse(bot_db.should_send_alert(uid, "2330", "STOP_LOSS_7", "2026-09-07", db_path=self.test_db))

        # 隔天應恢復允許發送 (True)
        self.assertTrue(bot_db.should_send_alert(uid, "2330", "STOP_LOSS_7", "2026-09-08", db_path=self.test_db))

        # 測試多日冷卻機制 (cooldown_days=5)
        # 在 2026-09-08 記錄 BPA 買點告警
        bot_db.record_alert_log(uid, "2454", "BPA_BUY_SETUP", 1450.0, "2026-09-08", db_path=self.test_db)
        # 於第 1~4 天內 (2026-09-09 至 2026-09-12) 應被攔截
        self.assertFalse(bot_db.should_send_alert(uid, "2454", "BPA_BUY_SETUP", "2026-09-09", db_path=self.test_db, cooldown_days=5))
        self.assertFalse(bot_db.should_send_alert(uid, "2454", "BPA_BUY_SETUP", "2026-09-12", db_path=self.test_db, cooldown_days=5))
        # 於第 5 天 (2026-09-13) 冷卻期滿，應允許發送 (True)
        self.assertTrue(bot_db.should_send_alert(uid, "2454", "BPA_BUY_SETUP", "2026-09-13", db_path=self.test_db, cooldown_days=5))

    def test_03_flex_message_structures(self):
        """測試 LINE Flex Message 結構生成正確性"""
        items = [{
            "ticker": "2330",
            "stock_name": "台積電",
            "shares": 1000,
            "cost_price": 980.0,
            "current_price": 1020.0,
            "pnl": 40.0,
            "pnl_pct": 4.08,
            "pnl_amount": 40000.0,
            "stop_7": 911.40,
            "stop_pct": 0.07,
            "buf_7": 108.60,
            "tag": "🟢 獲利持有",
            "tag_color": "#22c55e"
        }]
        portfolio_flex = bot_flex.build_portfolio_flex("小明", items, 40000.0, 4.08)
        self.assertEqual(portfolio_flex["type"], "bubble")
        self.assertIn("header", portfolio_flex)
        self.assertIn("body", portfolio_flex)

        # 測試停損警報 Flex
        alert_flex = bot_flex.build_stop_loss_alert_flex(
            "晶技", "3042", 160.0, 175.0, 162.75, -8.57,
            stop_pct=0.093, stop_basis="3×ATR20（日波動 3.10%）"
        )
        self.assertEqual(alert_flex["type"], "bubble")
        self.assertIn("浮虧警戒通知", alert_flex["header"]["contents"][0]["text"])
        # 動態警戒幅度與依據必須實際帶進卡片，防止退回硬寫 -7%
        alert_text = json.dumps(alert_flex, ensure_ascii=False)
        self.assertIn("-9.3%", alert_text)
        self.assertIn("3×ATR20", alert_text)
        self.assertNotIn("強制停損", alert_text)
        self.assertNotIn("(-7.0%)", alert_text)  # 幅度必須等於實際警戒幅度
        self.assertIn("(-9.3%)", alert_text)

        # 測試單股 BPA Flex
        single_flex = bot_flex.build_single_stock_flex(
            "台積電", "2330", 1020.0, 15.0, 1.49, 1005.0,
            "🟢 建議買入", "順應 20 EMA 向上推升", 1000.0, 1050.0
        )
        self.assertEqual(single_flex["type"], "bubble")

        # 測試 1:1 復刻 Web 儀表板旗艦級 4合1 多維綜合評鑑 Flex
        dash_flex = bot_flex.build_dashboard_stock_flex(
            stock_name="台積電", ticker="2330", market="tse",
            close_now=1020.0, chg_val=15.0, chg_pct=1.49,
            realtime_info={"is_realtime": True, "time": "13:30:00"},
            df=None, bpa_res={}, trend_score=2, trend_stage="多頭推升",
            rating_badge="優質多頭", comp={"score": 85, "badge": "⭐⭐⭐⭐⭐ 優質多頭", "action_tag": "🟢 建議買入"},
            sr={"s1": 1000.0, "r1": 1050.0}
        )
        self.assertEqual(dash_flex["type"], "bubble")
        self.assertEqual(dash_flex["size"], "giga")
        self.assertIn("台積電", dash_flex["header"]["contents"][0]["contents"][0]["contents"][0]["text"])

        # 驗證日K卡片 footer 已移除 5分K 當沖按鍵
        footer_btn_labels = [b.get("action", {}).get("label", "") for b in dash_flex.get("footer", {}).get("contents", [])]
        self.assertNotIn("⚡ 5分K 當沖", footer_btn_labels, "日K卡片 footer 應已移除 5分K 當沖按鍵")

        # 驗證 5分K 卡片 footer 已移除 查日K 按鍵
        flex_5m = bot_flex.build_5m_stock_flex({
            "ticker": "2330", "stock_name": "台積電", "market": "tse",
            "close_now": 1020.0, "change_today": 15.0, "change_today_pct": 1.49,
            "high_today": 1025.0, "low_today": 1005.0, "range_today": 20.0,
            "data_time_str": "13:30", "ema_now": 1015.0, "ema_bias_pct": 0.5,
            "bpa_status": "多頭順勢", "bpa_status_color": "#22c55e",
            "last_bar_type": "多頭趨勢棒", "vol_now": 2000, "vol_ratio_5m": 1.5,
            "action_tag": "🟢 順勢偏多", "action_sub": "順勢運行", "action_color": "#22c55e",
            "whale_tag": "大單敲進", "whale_color": "#22c55e", "whale_advice": "動能充沛",
            "mtf_status": "多時框多方", "conformal_status": "合格", "noise_ratio": 1.0,
            "buy_stop": 1025.0, "sell_stop": 1005.0, "stop_loss": 995.0,
            "stop_type": "前低防守", "r_val": 25.0, "target_1r": 1045.0, "target_2r": 1070.0
        })
        footer_5m_btns = [b.get("action", {}).get("label", "") for b in flex_5m.get("footer", {}).get("contents", [])]
        self.assertNotIn("📊 查日K (4合1)", footer_5m_btns, "5分K卡片 footer 應已移除 查日K 按鍵")

        # 測試 自選觀察清單 Flex
        wl_flex = bot_flex.build_watchlist_flex("小明", [{
            "ticker": "2330",
            "stock_name": "台積電",
            "current_price": 1020.0,
            "chg_val": 15.0,
            "chg_pct": 1.49,
            "bpa_zh": "AIL 多頭主控",
            "bpa_color": "#4ade80",
            "dist_desc": "回踩月線有守"
        }])
        self.assertEqual(wl_flex["type"], "bubble")
        self.assertIn("自選觀察清單", wl_flex["header"]["contents"][0]["contents"][0]["text"])

        # 測試 高勝率買點觸發推播 Flex
        sig_flex = bot_flex.build_buy_signal_alert_flex(
            "台積電", "2330", "🔥 High 2 (H2) 雙重底回踩買點",
            "波段回檔 ABC 修正結束，空方無力跌破！", 1020.0, 1025.0, 1000.0, 1050.0, 1075.0
        )
        self.assertEqual(sig_flex["type"], "bubble")
        self.assertIn("買點通知", sig_flex["header"]["contents"][0]["text"])
        self.assertNotIn("高勝率", json.dumps(sig_flex, ensure_ascii=False))

    def test_04_command_parser_integration(self):
        """測試自然語言指令解析與相應回覆"""
        # 測試 說明 指令
        res_help = line_server.handle_user_command(self.user_id, "說明")
        self.assertIn("操盤秘書指令指南", res_help)

        # 測試 買 指令
        res_buy = line_server.handle_user_command(self.user_id, "買 2330 980")
        self.assertIn("已成功記錄持股", res_buy)
        self.assertIn("980.00", res_buy)

        # 測試 賣 指令
        res_sell = line_server.handle_user_command(self.user_id, "賣 2330")
        self.assertIn("已成功將【2330】結案平倉", res_sell)

        # 測試 單檔股票 BPA 雙時框輪播查詢 (如 2330 與 00708L / 00708l)
        res_single = line_server.handle_user_command(self.user_id, "2330")
        self.assertIsInstance(res_single, dict)
        self.assertEqual(res_single.get("type"), "carousel")
        self.assertEqual(len(res_single.get("contents", [])), 3, "Carousel 應包含日K、5分K、Fib回測三張圖卡")

        # 測試 槓桿/反向 ETF 與英數字後綴代號 (如 00708L)
        res_etf = line_server.handle_user_command(self.user_id, "00708L")
        self.assertIsInstance(res_etf, dict)
        self.assertEqual(res_etf.get("type"), "carousel")
        self.assertEqual(len(res_etf.get("contents", [])), 3)

        # 測試小寫代號輸入 (如 00708l) 自動轉大寫處理
        res_etf_lower = line_server.handle_user_command(self.user_id, "00708l")
        self.assertIsInstance(res_etf_lower, dict)
        self.assertEqual(res_etf_lower.get("type"), "carousel")
        self.assertEqual(len(res_etf_lower.get("contents", [])), 3)

        # 測試 持倉 / 庫存 指令
        res_pos_empty = line_server.handle_user_command(self.user_id, "持倉")
        self.assertIn("尚無任何持倉記錄", res_pos_empty)

        # 測試 關注 / 追蹤 指令（支援 關注 2330 與快捷指令 +2330, +00708L）
        res_watch = line_server.handle_user_command(self.user_id, "關注 2330")
        self.assertIn("成功將【台積電 (2330)】加入自選觀察名單", res_watch)

        res_plus = line_server.handle_user_command(self.user_id, "+00708L")
        self.assertIn("成功將【期元大S&P黃金正2 (00708L)】加入自選觀察名單", res_plus)

        # 測試 自選 / 清單 指令 (回傳 Flex 卡片)
        res_wl = line_server.handle_user_command(self.user_id, "自選")
        self.assertIsInstance(res_wl, dict)
        self.assertEqual(res_wl.get("type"), "bubble")

        # 測試 取消關注 指令（支援 取消關注 2330 與快捷指令 -2330, -00708L）
        res_unwatch = line_server.handle_user_command(self.user_id, "取消關注 2330")
        self.assertIn("成功將【2330】移出觀察清單", res_unwatch)

        res_minus = line_server.handle_user_command(self.user_id, "-00708L")
        self.assertIn("成功將【00708L】移出觀察清單", res_minus)

    def test_05_patrol_worker_simulation(self):
        """測試盤中巡邏 Worker 跌破停損比對與冷卻去重"""
        import monitor_worker
        from unittest.mock import patch

        old_db = bot_db.DEFAULT_DB_PATH
        try:
            bot_db.DEFAULT_DB_PATH = self.test_db
            # 新增持股：成本 200 元，-7% 停損線為 186 元
            bot_db.add_or_update_position(self.user_id, "2330", 200.0, 1000, "台積電")

            # 模擬撮合現價為 180 元 (已跌破 186 元停損線)
            mock_rt = {"close": 180.0, "price": 180.0, "is_realtime": True}
            with patch("monitor_worker.fetch_realtime_bar", return_value=mock_rt):
                # 第一次巡邏：應觸發 1 則停損告警
                self.assertEqual(monitor_worker.run_patrol_cycle([], force_test=True), 1)
                with patch("monitor_worker.line_bot_api", None):
                    self.assertEqual(monitor_worker.run_daily_digest(), 1)

                # 第二次巡邏：當日已告警過，應啟動冷卻去重 (0 則)
                triggered_second = monitor_worker.run_patrol_cycle([], force_test=True)
                self.assertEqual(triggered_second, 0)
        finally:
            bot_db.DEFAULT_DB_PATH = old_db

    def test_06_watchlist_patrol_simulation(self):
        """測試觀察名單巡邏 Worker 回測買點比對與冷卻去重"""
        import monitor_worker
        from unittest.mock import patch

        old_db = bot_db.DEFAULT_DB_PATH
        try:
            bot_db.DEFAULT_DB_PATH = self.test_db
            # 加入觀察名單
            bot_db.add_to_watchlist(self.user_id, "2330", "台積電")

            # 模擬觸發 High 2 買點信號
            mock_signal = {
                "triggered": True,
                "signal_name": "🔥 High 2 (H2) 雙重底回踩買點",
                "signal_desc": "波段回檔 ABC 修正結束，空方無力跌破！",
                "buy_stop": 1025.0,
                "sell_stop": 1000.0,
                "target_1r": 1050.0,
                "target_2r": 1075.0,
                "close_now": 1020.0,
                "stock_name": "台積電",
                "market": "tse"
            }

            with patch("monitor_worker.check_bottom_confirmation_signals", return_value=mock_signal):
                # 第一次巡邏：應發出 1 則買點通知
                self.assertEqual(monitor_worker.run_watchlist_patrol_cycle([], force_test=True), 1)
                with patch("monitor_worker.line_bot_api", None):
                    self.assertEqual(monitor_worker.run_daily_digest(), 1)

                # 第二次巡邏：當日已推播過，應啟動單日冷卻去重 (0 則)
                triggered_buy2 = monitor_worker.run_watchlist_patrol_cycle([], force_test=False)
                self.assertEqual(triggered_buy2, 0)
        finally:
            bot_db.DEFAULT_DB_PATH = old_db

    def test_07_mtf_and_institutional_gate(self):
        """自動化驗證：多時框對齊 (MTF Alignment) 與法人籌碼硬門檻 (Hard Gate)"""
        import pandas as pd
        import kline
        import monitor_worker
        from unittest.mock import patch

        # 1. 測試法人籌碼硬門檻：若近3日法人賣超超過 300 張，應硬性攔截不予推播
        mock_daily_res_bearish_inst = {
            "df": pd.DataFrame({"close": [180.0], "low": [178.0], "high": [182.0], "ema20": [180.0], "vol_ma": [1000.0], "volume": [500.0]}),
            "bpa_res": {"always_in_code": "AIL", "signals": ["🔥 High 2 (H2) 雙重底回踩買點"]},
            "sr_levels": {"s1": 180.0},
            "close_now": 180.0,
            "stock_name": "晶技",
            "inst_df": pd.DataFrame({"total": [-150, -100, -100]}) # 近3日合計賣超 -350 張
        }
        res_inst_blocked = monitor_worker.check_bottom_confirmation_signals("3042", analysis_res=mock_daily_res_bearish_inst)
        self.assertFalse(res_inst_blocked["triggered"], "法人近3日賣超 > 300張時，應觸發硬門檻攔截！")

        # 2. 測試法人中性或買超時，正常放行
        mock_daily_res_bullish_inst = {
            "df": pd.DataFrame({"close": [180.0], "low": [178.0], "high": [182.0], "ema20": [180.0], "vol_ma": [1000.0], "volume": [500.0], "bpa_h2": [True]}),
            "bpa_res": {"always_in_code": "AIL", "signals": ["🔥 High 2 (H2) 雙重底回踩買點"]},
            "sr_levels": {"s1": 180.0},
            "close_now": 180.0,
            "stock_name": "晶技",
            "inst_df": pd.DataFrame({"total": [50, 100, 200]}) # 近3日合計買超 +350 張
        }
        res_inst_passed = monitor_worker.check_bottom_confirmation_signals("3042", analysis_res=mock_daily_res_bullish_inst)
        self.assertTrue(res_inst_passed["triggered"], "法人買超且技術面吻合時，應正常觸發！")

        # 3. 測試 5分K 多時框箝制：當日線處於空方架構 (AIS 或跌破日MA20)，5m 即使在均線上，也嚴禁偏多買進
        mock_daily_for_5m = {
            "bpa_res": {"always_in_code": "AIS"},
            "trend_score": -4,
            "df": pd.DataFrame({"ma20": [200.0]}), # 現價 180，遠低於日MA20 (200)
            "inst_df": pd.DataFrame({"total": [-100, -100, -100]})
        }
        with patch("core.analyzer.analyze_stock", return_value=mock_daily_for_5m):
            # 注意：analyze_stock_5m 內部呼叫的是 core.analyzer 自身模組內的 analyze_stock，
            # 而不是 kline.py 這個相容性 facade 重新匯出的名稱，兩者是不同的物件參照，
            # 所以必須直接對定義它的模組（core.analyzer）下 patch，才能攔截到內部呼叫。
            res_5m = kline.analyze_stock_5m("3042", days=1)
            self.assertIn("mtf_status", res_5m)
            # 若 bpa_status 出現多頭，必須被壓制，嚴禁給出多方買進建議
            if "多" in res_5m["bpa_status"]:
                self.assertNotIn("建議偏多買進", res_5m["action_tag"])
                self.assertNotIn("建議順勢做多", res_5m["action_tag"])
                self.assertTrue(
                    any(kw in res_5m["action_tag"] for kw in ["逆日線弱彈", "暫緩開倉", "拒絕開倉"]),
                    f"Unexpected action_tag: {res_5m['action_tag']}"
                )

    def test_08_conformal_prediction_abstention(self):
        """自動化驗證：Conformal Prediction 雜訊比與拒絕開倉門檻 (Abstention Gate)"""
        import pandas as pd
        import monitor_worker

        # 1. 測試極端單日巨震 (當日振幅 > 2.5x ATR20) 時，觸發 Conformal 拒絕開倉
        # 構造 ATR 約為 2.0，但當日高低差高達 8.0 元 (4倍 ATR) 的極端巨震日
        fake_high = [100.0 + i * 0.5 for i in range(25)]
        fake_low = [98.0 + i * 0.5 for i in range(25)]
        fake_close = [99.0 + i * 0.5 for i in range(25)]
        # 最後一天巨震
        fake_high[-1] = 120.0
        fake_low[-1] = 110.0
        fake_close[-1] = 115.0

        mock_extreme_vol_df = pd.DataFrame({
            "high": fake_high,
            "low": fake_low,
            "close": fake_close,
            "ema20": fake_close,
            "vol_ma": [1000.0] * 25,
            "volume": [800.0] * 25,
            "bpa_h2": [False] * 24 + [True]
        })

        mock_res = {
            "df": mock_extreme_vol_df,
            "bpa_res": {"always_in_code": "AIL", "signals": ["🔥 High 2 (H2) 雙重底回踩買點"]},
            "sr_levels": {"s1": 110.0},
            "close_now": 115.0,
            "stock_name": "極端波動股",
            "inst_df": pd.DataFrame({"total": [100, 100, 100]})
        }

        res_conformal_blocked = monitor_worker.check_bottom_confirmation_signals("9999", analysis_res=mock_res)
        self.assertFalse(res_conformal_blocked["triggered"], "當日極端巨震 (>2.5x ATR) 時，應啟動 Conformal 拒絕推播！")

    def test_09_hmm_regime_filtering(self):
        """測試方案二：HMM 市場狀態雙層濾網 (Two-Stage Regime Gate)"""
        import monitor_worker
        import kline
        import pandas as pd

        # 構造常態多頭 K 棒
        n = 30
        dates = pd.date_range("2026-08-01", periods=n)
        close = [100.0 + i * 0.5 for i in range(n)]
        df_normal = pd.DataFrame({
            "date": dates,
            "open": close,
            "high": [c + 1.0 for c in close],
            "low": [c - 0.5 for c in close],
            "close": close,
            "ema20": close,
            "volume": [1000.0] * n,
            "vol_ma": [1000.0] * n,
            "bpa_h2": [False] * (n - 1) + [True]
        })

        # 1. 測試自選買點雷達在 HMM 震盪市況下自動攔截
        mock_adverse_res = {
            "df": df_normal,
            "bpa_res": {"always_in_code": "AIL", "signals": ["🔥 High 2 (H2) 雙重底回踩買點"]},
            "sr_levels": {"s1": 110.0},
            "close_now": 115.0,
            "stock_name": "震盪股",
            "inst_df": pd.DataFrame({"total": [100, 100, 100]}),
            "composite_rating": {"score": 88},
            "regime_info": {"is_adverse": True, "regime_name": "⚠️ 高波震盪市況"}
        }
        res_adverse = monitor_worker.check_bottom_confirmation_signals("2454", analysis_res=mock_adverse_res)
        self.assertFalse(res_adverse["triggered"], "處於 HMM 高波震盪市況時，應啟動市場狀態閘道攔截推播！")

        # 2. 測試順勢環境下放行
        mock_healthy_res = {
            **mock_adverse_res,
            "regime_info": {"is_adverse": False, "regime_name": "🟢 順勢波段環境"}
        }
        res_healthy = monitor_worker.check_bottom_confirmation_signals("2454", analysis_res=mock_healthy_res)
        self.assertTrue(res_healthy["triggered"], "處於 HMM 順勢環境且具備優質體質時，應放行推播！")
        self.assertIn("regime_status", res_healthy)

        # 3. 測試 evaluate_composite_rating 的雙層門檻 (80 分 vs 85 分)
        # 構造模擬評級環境
        bpa_mock = {"always_in_zh": "🟢 多頭主升趨勢", "always_in_code": "AIL"}
        vol_mock = {"wyckoff_status": "🟢 放量推升", "summary": "多方量能推升"}
        
        # 80 分在順勢環境 -> BUY
        r_healthy = kline.evaluate_composite_rating(
            df_normal, bpa_mock, vol_mock, pd.DataFrame({"total": [500] * 5}),
            {"eps_ttm": 15.0, "pe_ratio": 15.0, "quarterly_eps": [3.0, 3.5, 4.0, 4.5]},
            "2330", "tse", regime_info={"is_adverse": False}
        )
        if r_healthy["score"] >= 80:
            self.assertEqual(r_healthy["action_type"], "BUY", "順勢市況且評分>=80分時應輸出 BUY")

        # 在高波震盪環境下，評分 80~84 分應降級為 WAIT
        r_adverse_80 = kline.evaluate_composite_rating(
            df_normal, bpa_mock, vol_mock, pd.DataFrame({"total": [500] * 5}),
            {"eps_ttm": 15.0, "pe_ratio": 15.0, "quarterly_eps": [3.0, 3.5, 4.0, 4.5]},
            "2330", "tse", regime_info={"is_adverse": True}
        )
        if 80 <= r_adverse_80["score"] < 85:
            self.assertEqual(r_adverse_80["action_type"], "WAIT", "震盪市況下 80~84 分應降級為 WAIT 觀望")

    def test_flex_colors_strictly_hex(self):
        """驗證所有 Flex Message 卡片（含跨時框仲裁橫幅與關鍵價位地圖）色碼 100% 為合法 Hex (#RRGGBB)，嚴禁 rgba 或 transparent"""
        import re
        from core.decision_engine import arbitrate_signals

        daily_res = {
            "composite_rating": {"score": 88, "action_type": "BUY"},
            "bpa_res": {"always_in_zh": "🟢 多頭主升趨勢"},
            "close_now": 1390.0,
            "ema20": 1363.41,
        }
        res5 = {
            "ticker": "6446",
            "stock_name": "藥華藥",
            "market": "two",
            "close_now": 1390.0,
            "change_today": 15.0,
            "change_today_pct": 1.09,
            "bpa_status": "🟢 多方控盤",
            "noise_ratio": 1.1,
            "action_tag": "🟢 順勢做多",
            "ema_now": 1380.0,
            "high_today": 1405.0,
            "low_today": 1370.0,
            "buy_stop": 1395.0,
            "sell_stop": 1365.0,
            "stop_loss": 1370.0,
            "target_1r": 1420.0,
            "target_2r": 1445.0,
            "fib_levels": {
                "ext_162": 1430.0,
                "ext_127": 1415.0,
                "fib_ladder": [
                    {"ratio": "38.2%", "price": 1391.6, "meaning": "強勢淺回"},
                    {"ratio": "50.0%", "price": 1387.5, "meaning": "中軸支撐"},
                    {"ratio": "61.8%", "price": 1383.4, "meaning": "黃金分割"},
                ],
            },
        }
        arb = arbitrate_signals(daily_res, res5)
        b_daily = bot_flex.build_dashboard_stock_flex(
            stock_name="藥華藥", ticker="6446", market="two",
            close_now=1390.0, chg_val=15.0, chg_pct=1.09,
            realtime_info={"is_realtime": False}, df=None,
            bpa_res=daily_res["bpa_res"], trend_score=85, trend_stage="第二階段",
            rating_badge="A+", comp=daily_res["composite_rating"],
            sr={"s1": 1350.0, "r1": 1420.0}, arbitration=arb
        )
        b_5m = bot_flex.build_5m_stock_flex(res5, arbitration=arb)
        b_map = bot_flex.build_key_levels_flex(res5, daily_res=daily_res, arbitration=arb)
        carousel = bot_flex.build_stock_carousel_flex(b_daily, b_5m, b_map)

        hex_re = re.compile(r"^#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?$")
        invalid = []

        def _walk(obj, path=""):
            if isinstance(obj, dict):
                for k, v in obj.items():
                    cur = f"{path}/{k}"
                    if k in ("color", "backgroundColor", "borderColor") and isinstance(v, str):
                        if not hex_re.match(v):
                            invalid.append((cur, v))
                    _walk(v, cur)
            elif isinstance(obj, list):
                for idx, item in enumerate(obj):
                    _walk(item, f"{path}/{idx}")

        _walk(carousel)
        self.assertEqual(invalid, [], f"Flex Message 發現非法色碼（LINE API 會回傳 400 拒絕）: {invalid}")


    def _run_one_offhours_cycle(self, last_sync_time):
        """非盤中跑一輪巡邏迴圈，回傳 Firestore 拉取的 mock"""
        import monitor_worker
        from unittest.mock import patch

        class _StopLoop(BaseException):
            pass

        with patch("monitor_worker.is_market_open", return_value=False), \
             patch("monitor_worker.time.sleep", side_effect=_StopLoop), \
             patch("firestore_sync._last_sync_time", last_sync_time), \
             patch("firestore_sync.sync_from_firestore", return_value=True) as mock_sync:
            with self.assertRaises(_StopLoop):
                monitor_worker.start_worker_loop(interval_sec=60)
        return mock_sync

    def test_10_firestore_pull_outside_market_hours_until_synced(self):
        """非盤中：尚未成功拉過就要拉（雲端容器重啟後 SQLite 是空的），拉過就不再輪詢"""
        self._run_one_offhours_cycle(None).assert_called_once_with(bot_db.DEFAULT_DB_PATH)
        self._run_one_offhours_cycle("2026-10-06 16:25:42").assert_not_called()

    def test_12_startup_waits_for_first_pull(self):
        """服務開始接訊息前必須先等第一次拉取結束，喚醒容器的那則訊息才查得到資料"""
        import time as _t
        import monitor_worker
        from unittest.mock import patch
        done = []

        def _slow_pull(db_path):
            _t.sleep(0.5)
            done.append(db_path)
            raise SystemExit  # 結束背景執行緒，避免測試後繼續巡邏真實資料庫

        monitor_worker.FIRST_PULL_DONE.clear()
        with patch("monitor_worker.is_market_open", return_value=False), \
             patch("firestore_sync._last_sync_time", None), \
             patch("firestore_sync.sync_from_firestore", side_effect=_slow_pull):
            line_server.startup_event()
            self.assertEqual(done[:1], [bot_db.DEFAULT_DB_PATH])

    def test_11_firestore_dependency_declared(self):
        """firestore_sync 用到的套件必須列在 requirements.txt，否則雲端會靜默停用同步"""
        req_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "requirements.txt")
        with open(req_path, encoding="utf-8") as f:
            self.assertIn("google-cloud-firestore", f.read())

    def test_13_alert_log_survives_restart(self):
        """推播紀錄要存到雲端；空資料庫匯回後，同一則不得再推播"""
        from unittest.mock import patch
        uid = bot_db.get_or_create_user(self.user_id, db_path=self.test_db)["id"]
        with patch("firestore_sync.trigger_delta_write") as mock_write:
            bot_db.record_alert_log(uid, "2330", "BPA_BUY_SETUP", 1000.0, "2026-12-30", db_path=self.test_db)
        kind, line_uid, doc_id, payload = mock_write.call_args[0]
        self.assertEqual((kind, line_uid, doc_id), ("alert_logs", self.user_id, "2330_BPA_BUY_SETUP_2026-12-30"))

        # 模擬容器重啟：全新資料庫，前面多塞一個用戶讓自增 id 錯開
        new_db = os.path.join(self.test_dir, "restarted.db")
        bot_db.init_db(new_db)
        bot_db.get_or_create_user("U_other", db_path=new_db)
        snap = {"users": [{"line_user_id": self.user_id}], "alert_logs": [dict(payload, line_user_id=line_uid)]}
        self.assertTrue(bot_db.import_db_snapshot(snap, db_path=new_db))
        self.assertTrue(bot_db.import_db_snapshot(snap, db_path=new_db))
        new_uid = bot_db.get_or_create_user(self.user_id, db_path=new_db)["id"]
        self.assertFalse(bot_db.should_send_alert(new_uid, "2330", "BPA_BUY_SETUP", "2026-12-31", new_db, cooldown_days=5))
        self.assertTrue(bot_db.should_send_alert(new_uid, "2330", "STOP_LOSS_7", "2026-12-30", new_db))
        with bot_db.get_connection(new_db) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM alert_logs").fetchone()[0], 1)

    def test_14_is_trading_day_rules(self):
        """排定休市、臨時休市、資料來源失效時的判斷"""
        from datetime import datetime as _dt
        from unittest.mock import patch
        import core.trading_day as td
        today = _dt.now(td.TW_TZ).strftime("%Y-%m-%d")
        cases = [  # (日曆休市日, 指數最後成交日, 預期)
            ({today}, today, False),
            ({"2000-01-01"}, today, True),
            ({"2000-01-01"}, "2000-01-03", False),
            ({"2000-01-01"}, None, False),
            (None, today, True),
            (None, None, False),
        ]
        for closed, last_trade, expected in cases:
            with patch.object(td, "_open_confirmed_date", None), \
                 patch.object(td, "_fetch_closed_dates", return_value=closed), \
                 patch.object(td, "_fetch_last_trade_date", return_value=last_trade):
                self.assertEqual(td.is_trading_day(), expected, (closed, last_trade))

    def test_15_calendar_keeps_listed_trading_days_open(self):
        """日曆中的「開始交易日／最後交易日」有開盤，不可當成休市"""
        from unittest.mock import patch, MagicMock
        import core.trading_day as td
        rows = [["2027-01-01", "中華民國開國紀念日", ""], ["2027-01-04", "國曆新年開始交易日", ""],
                ["2027-02-01", "農曆春節前最後交易日", ""], ["2027-02-02", "市場無交易，僅辦理結算交割作業。", ""]]
        resp = MagicMock()
        resp.json.return_value = {"data": rows}
        with patch.object(td, "_closed_dates_by_year", {}), patch.object(td.requests, "get", return_value=resp):
            self.assertEqual(td._fetch_closed_dates(2027), {"2027-01-01", "2027-02-02"})

    def test_16_no_patrol_on_market_holiday(self):
        """盤中時段但今日休市：停損與買點巡邏都不得執行"""
        import monitor_worker
        from unittest.mock import patch

        class _StopLoop(BaseException):
            pass

        for trading, expected_calls in ((False, 0), (True, 1)):
            with patch("monitor_worker.is_market_open", return_value=True), \
                 patch("monitor_worker.is_trading_day", return_value=trading), \
                 patch("monitor_worker._is_digest_time", return_value=True), \
                 patch("monitor_worker._pull_from_firestore"), \
                 patch("monitor_worker.time.sleep", side_effect=_StopLoop), \
                 patch("monitor_worker.run_daily_digest", return_value=0) as digest:
                with self.assertRaises(_StopLoop):
                    monitor_worker.start_worker_loop(interval_sec=60)
            self.assertEqual(digest.call_count, expected_calls)

    def test_17_buy_alert_states_only_available_facts(self):
        """買點卡：缺資料要寫缺，賣超不可寫成安全，盤中累計量不可判成量縮"""
        import pandas as pd
        import monitor_worker
        from unittest.mock import patch
        n = 30
        df = pd.DataFrame({"date": pd.date_range("2026-11-20", periods=n), "close": [100.0] * (n - 1) + [99.0],
                           "high": [101.0] * n, "low": [98.5] * n, "ema20": [99.0] * n,
                           "vol_ma": [1000.0] * n, "volume": [1000.0] * (n - 1) + [300.0]})
        res = {"df": df, "bpa_res": {"always_in_code": "AIL", "signals": []}, "sr_levels": {}, "close_now": 99.0,
               "stock_name": "測試", "composite_rating": {"score": 82, "action_type": "BUY", "action_sub": "x"}}
        chk = monitor_worker.check_bottom_confirmation_signals
        with patch("monitor_worker._is_last_bar_complete", return_value=False):
            sig = chk("2330", analysis_res=res)
        self.assertNotIn("量縮", sig["signal_name"])
        self.assertEqual((sig["inst_status"], sig["regime_status"]), ("法人資料未取得", "市況資料未取得"))
        with patch("monitor_worker._is_last_bar_complete", return_value=True):
            sig = chk("2330", analysis_res=dict(res, inst_df=pd.DataFrame({"total": [-100, -100, -50]})))
        self.assertIn("量縮", sig["signal_name"])
        self.assertIn("-250 張", sig["inst_status"])
        self.assertNotIn("安全", sig["inst_status"])

    def test_19_digest_only_after_close(self):
        """每日通知只在 13:35 之後執行"""
        from datetime import datetime as _dt
        import monitor_worker
        from unittest.mock import patch

        class _StopLoop(BaseException):
            pass

        for hm, buy_calls in (((9, 5), 0), ((13, 34), 0), ((13, 35), 1), ((13, 50), 1)):
            now = _dt(2027, 1, 4, *hm, tzinfo=monitor_worker.TW_TZ)
            with patch("monitor_worker.datetime") as mock_dt, \
                 patch("monitor_worker.is_trading_day", return_value=True), \
                 patch("monitor_worker._pull_from_firestore"), \
                 patch("monitor_worker.time.sleep", side_effect=_StopLoop), \
                 patch("monitor_worker.run_daily_digest", return_value=0) as digest:
                mock_dt.now.return_value = now
                with self.assertRaises(_StopLoop):
                    monitor_worker.start_worker_loop(interval_sec=60)
            self.assertEqual(digest.call_count, buy_calls, hm)

    def test_20_stop_alert_only_when_loss_widens(self):
        """停損通知過後，虧損再擴大 5 個百分點才再通知；回到警戒線上會重新計算，但 5 天內不重複"""
        from datetime import datetime as _dt, timedelta as _td
        import monitor_worker
        from unittest.mock import patch
        ago = lambda d: (_dt.now(monitor_worker.TW_TZ) - _td(days=d)).strftime("%Y-%m-%d")
        S, R = "STOP_LOSS_7", "STOP_LOSS_RESET"
        cases = [  # (既有紀錄, 現價, 預期通知數, 預期最後一筆類型)；成本 1000、警戒線 900
            ([], 850.0, 1, None),
            ([(S, 800.0, 30)], 800.0, 0, S),   # 超過 5 天但沒有擴大
            ([(S, 800.0, 30)], 751.0, 0, S),   # 擴大 4.9 個百分點
            ([(S, 800.0, 1)], 750.0, 1, S),    # 擴大 5 個百分點，隔天就要通知
            ([(S, 800.0, 30)], 950.0, 0, R),   # 回到警戒線上，記錄重新計算
            ([(S, 800.0, 30), (R, 950.0, 2)], 890.0, 1, R),
            ([(S, 890.0, 3), (R, 950.0, 2)], 890.0, 0, R),
            ([(S, 800.0, 30), (S, 800.0, 6), (R, 950.0, 6)], 800.0, 0, S),  # 同一天兩種都有，以通知為準
        ]
        for n, (logs, price, sent, last_type) in enumerate(cases):
            db = os.path.join(self.test_dir, f"stop{n}.db")
            bot_db.init_db(db)
            uid = bot_db.get_or_create_user("U_test", db_path=db)["id"]
            for kind, p, days in logs:
                bot_db.record_alert_log(uid, "2330", kind, p, ago(days), db_path=db)
            pos = {"ticker": "2330", "cost_price": 1000.0, "stop_loss_pct": -10.0, "user_id": uid,
                   "line_user_id": "U_test", "shares": 1000}
            with patch.object(bot_db, "DEFAULT_DB_PATH", db), \
                 patch("monitor_worker.bot_db.get_all_active_positions", return_value=[pos]), \
                 patch("monitor_worker._get_analysis", side_effect=RuntimeError("no data")), \
                 patch("monitor_worker._WORKER_PRICE_CACHE", {}), \
                 patch("monitor_worker.fetch_realtime_bar", return_value={"close": price}):
                self.assertEqual(monitor_worker.run_patrol_cycle([]), sent, n)
                last = bot_db.get_last_alert(uid, "2330", (S, R))
            self.assertEqual(last and last["alert_type"], last_type, n)

    def test_22_alert_cards_do_not_overclaim(self):
        """停損卡直接列出決策、均線、法人；兩張卡的價位都要註明未經回測"""
        import pandas as pd
        import monitor_worker
        from unittest.mock import patch
        res = {"composite_rating": {"score": 52, "action_type": "WAIT"}, "df": pd.DataFrame({"ma20": [70.5]}),
               "inst_df": pd.DataFrame({"date": pd.to_datetime(["2026-12-28", "2026-12-29", "2026-12-30"]), "total": [-100, 25, -50]})}
        with patch("monitor_worker._get_analysis", return_value=res):
            facts = monitor_worker._position_facts("1234", 63.0)
        card = bot_flex.build_stop_loss_alert_flex("測試", "1234", 63.0, 100.0, 92.0, -37.0, stop_pct=0.08,
                                                   stop_basis="2×ATR20", shares=1000, facts=facts, as_of="01/04 收盤")
        text = json.dumps(card, ensure_ascii=False)
        for want in ("觀望（52 分）", "跌破（70.50 元）", "近3日合計 -125 張（至 12/30）", "-37,000 元", "01/04 收盤", "未經回測"):
            self.assertIn(want, text)
        for bad in ("固定 -7%", "機械式砍出", "80 分"):
            self.assertNotIn(bad, text)
        args = ("n", "d", 100.0, 101.0, 94.0, 107.0, 114.0)
        buy = json.dumps(bot_flex.build_buy_signal_alert_flex("測試", "1234", *args, market_status="空方承壓", as_of="01/04 收盤"), ensure_ascii=False)
        etf = json.dumps(bot_flex.build_buy_signal_alert_flex("測試", "0050", *args), ensure_ascii=False)
        for want in ("參考突破價", "未經回測", "大盤：空方承壓", "60 個交易日", "01/04 收盤"):
            self.assertIn(want, buy)
        self.assertNotIn("建議突破買進", buy)
        self.assertIn("ETF 未納入回測", etf)
        self.assertNotIn("28 檔", etf)

    def test_23_firestore_pull_keeps_old_stop_loss_logs(self):
        """重啟拉回紀錄時，7 天前的停損紀錄也要拉回，兩個查詢重疊的文件不可重複"""
        import firestore_sync
        from unittest.mock import patch, MagicMock
        doc = lambda i, **d: MagicMock(id=i, to_dict=lambda d=d: dict(d))
        old = doc("a", ticker="2330", alert_type="STOP_LOSS_7", trigger_price=800.0, alert_date="2026-01-05")
        new = doc("b", ticker="2454", alert_type="STOP_LOSS_7", trigger_price=700.0, alert_date="2026-12-30")
        logs = MagicMock()
        logs.where.side_effect = lambda f, op, v: MagicMock(stream=lambda: [new] if f == "alert_date" else [old, new])
        empty = MagicMock(stream=lambda: [])
        user = doc(self.user_id)
        user.reference.collection.side_effect = lambda n: logs if n == "alert_logs" else empty
        meta = MagicMock(exists=True, to_dict=lambda: {"last_updated_str": "2026-12-31 00:00:00"})
        db = MagicMock()
        db.collection.side_effect = lambda n: MagicMock(stream=lambda: [user]) if n == "users" else \
            MagicMock(document=lambda _: MagicMock(get=lambda: meta))
        with patch("firestore_sync._get_firestore_client", return_value=db), patch.object(firestore_sync, "_last_sync_time", None), \
             patch("bot_db.import_db_snapshot") as imp:
            self.assertTrue(firestore_sync.sync_from_firestore(self.test_db))
        self.assertEqual([a["ticker"] for a in imp.call_args[0][0]["alert_logs"]], ["2454", "2330"])

    def test_24_yfinance_download_is_serialized(self):
        """yfinance 用共用變數存結果，同時下載會拿到別檔資料；所有下載都要經過同一個鎖"""
        import glob
        import re
        import time as _t
        from concurrent.futures import ThreadPoolExecutor
        from unittest.mock import patch
        from core import yf_safe
        shared = {}

        def _fake(sym, **k):
            shared["r"] = sym
            _t.sleep(0.01)
            return shared["r"]

        syms = [str(i) for i in range(24)]
        with patch("yfinance.download", side_effect=_fake), ThreadPoolExecutor(6) as pool:
            self.assertEqual(list(pool.map(yf_safe.download, syms)), syms)
        root = os.path.dirname(os.path.abspath(__file__))
        for path in glob.glob(os.path.join(root, "core", "*.py")) + [os.path.join(root, f) for f in ("line_server.py", "monitor_worker.py", "bot_flex.py")]:
            if os.path.basename(path) != "yf_safe.py":
                with open(path, encoding="utf-8") as f:
                    self.assertIsNone(re.search(r"(?<!\w)yf\.download\(", f.read()), path)

    def test_21_one_push_per_user_per_day(self):
        """停損與買點合併成一則；失敗可重試，成功後當天不再發"""
        import monitor_worker
        from unittest.mock import patch, MagicMock
        uid = bot_db.get_or_create_user(self.user_id, db_path=self.test_db)["id"]
        uid2 = bot_db.get_or_create_user("U_test_2", db_path=self.test_db)["id"]
        card = {"type": "bubble", "size": "giga", "body": {"type": "box", "layout": "vertical", "contents": []}}
        mk = lambda u, l, t, k: {"user_id": u, "line_user_id": l, "ticker": t, "alert_type": k, "price": 1.0, "flex": card}
        stops = lambda out, **k: out.extend([mk(uid, self.user_id, "2330", "STOP_LOSS_7"), mk(uid, self.user_id, "2454", "STOP_LOSS_7"),
                                             mk(uid2, "U_test_2", "2330", "STOP_LOSS_7")])
        buys = lambda out, **k: out.extend(mk(uid, self.user_id, str(3000 + i), "BPA_BUY_SETUP") for i in range(11))

        class _Err(Exception):
            status_code = 500

        class _Dup(Exception):
            status_code = 409

        api = MagicMock()
        api.push_message.side_effect = [_Err(), _Err(), _Err(), _Dup()]
        with patch.object(bot_db, "DEFAULT_DB_PATH", self.test_db), patch("monitor_worker.line_bot_api", api), \
             patch("monitor_worker.time.sleep"), \
             patch("monitor_worker.run_patrol_cycle", side_effect=stops), \
             patch("monitor_worker.run_watchlist_patrol_cycle", side_effect=buys):
            self.assertEqual(monitor_worker.run_daily_digest(), 1)  # 第一人失敗；第二人 409 代表已送過
            api.push_message.side_effect = None
            self.assertEqual(monitor_worker.run_daily_digest(), 1)  # 只補發失敗的第一人
            self.assertEqual(monitor_worker.run_daily_digest(), 0)
        calls = api.push_message.call_args_list
        self.assertEqual([c[0][0] for c in calls], [self.user_id] * 3 + ["U_test_2", self.user_id])
        self.assertEqual(calls[0][1]["retry_key"], calls[4][1]["retry_key"])
        self.assertNotEqual(calls[0][1]["retry_key"], calls[3][1]["retry_key"])
        msgs = calls[4][0][1]
        self.assertEqual([len(json.loads(str(x))["contents"]["contents"]) for x in msgs], [10, 3])
        self.assertIn("浮虧警戒 2 檔、買點 11 檔", msgs[0].alt_text)

    def test_18_capped_stop_basis_is_explained(self):
        """警戒幅度被上限夾住時，依據要寫出來，否則 2×8% 和 -8% 對不起來"""
        import core.indicators as ind
        from unittest.mock import patch
        with patch.object(ind, "_STOP_LEVEL_CACHE", {}), patch.object(ind, "compute_atr_pct", return_value=0.08):
            _, pct, basis = ind.compute_risk_stop("9999", 100.0, analysis_res={"df": None}, is_market_bear=True)
        self.assertAlmostEqual(pct, 0.08)
        self.assertIn("套用上限 8%", basis)

if __name__ == "__main__":
    unittest.main()
