# -*- coding: utf-8 -*-
"""
部署 Render 盤中喚醒 Worker (tw-stock-keepalive) 與排程。
用法：python scripts/deploy_cf_keepalive.py            # 正式排程
      python scripts/deploy_cf_keepalive.py "* * * * *" # 測試用排程
"""
import json
import os
import sys

import requests
from dotenv import dotenv_values

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = "tw-stock-keepalive"
# Cron 以 UTC 計：台灣 08:40、08:50 與 09:00-14:50 每 10 分鐘，涵蓋 13:35 起的每日通知（Cloudflare 的 1 是週日，故用英文縮寫）
CRONS = ["40,50 0 * * MON-FRI", "*/10 1-6 * * MON-FRI"]


def main():
    env = dotenv_values(os.path.join(ROOT, ".env"))
    base = f"https://api.cloudflare.com/client/v4/accounts/{env['CF_ACCOUNT_ID']}/workers/scripts/{NAME}"
    headers = {"Authorization": f"Bearer {env['CF_API_TOKEN']}"}
    with open(os.path.join(ROOT, "cloudflare_worker", "keepalive.js"), encoding="utf-8") as f:
        code = f.read()
    meta = {"main_module": "keepalive.js", "compatibility_date": "2026-01-01", "observability": {"enabled": True}}
    steps = [
        ("Worker", requests.put(base, headers=headers, timeout=30, files={
            "metadata": (None, json.dumps(meta), "application/json"),
            "keepalive.js": ("keepalive.js", code.encode("utf-8"), "application/javascript+module"),
        })),
    ]
    if steps[0][1].ok:
        crons = sys.argv[1:] or CRONS
        steps.append(("排程", requests.put(f"{base}/schedules", headers=headers, timeout=30, json=[{"cron": c} for c in crons])))
        steps.append(("讀回", requests.get(f"{base}/schedules", headers=headers, timeout=30)))
    for name, res in steps:
        body = res.json()
        detail = [s["cron"] for s in body["result"]["schedules"]] if name == "讀回" and res.ok else body.get("errors")
        print(name, res.status_code, detail)
    return 0 if len(steps) == 3 and all(r.ok for _, r in steps) else 1


if __name__ == "__main__":
    sys.exit(main())
