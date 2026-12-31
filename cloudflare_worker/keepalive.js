/**
 * Cloudflare Worker - Render 交易時段喚醒
 *
 * Render 免費方案閒置 15 分鐘會休眠，休眠時收盤後的每日通知不會執行。
 * 由 Cron Trigger 於台灣時間週一至週五 08:40-14:50 每 10 分鐘呼叫一次 /health。
 * 部署：python scripts/deploy_cf_keepalive.py（排程時間也在該檔）
 */
const URL = "https://tw-stock-bpa-bot.onrender.com/health?src=cf-cron";

export default {
  async scheduled(event, env, ctx) {
    // 冷啟動可能超過 30 秒，失敗時再試一次
    for (let i = 0; i < 2; i++) {
      try {
        const res = await fetch(URL, { signal: AbortSignal.timeout(90000) });
        console.log(`keepalive ${event.cron} -> ${res.status}`);
        if (res.ok) return;
      } catch (err) {
        console.log(`keepalive ${event.cron} -> ${err.message}`);
      }
    }
    throw new Error("Render 喚醒失敗");
  },
};
