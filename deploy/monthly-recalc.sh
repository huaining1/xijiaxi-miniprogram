#!/usr/bin/env bash
# 方案 B 月结：按上一个自然月的有效销售额，重算本月阶梯提成。
# 手动执行：bash deploy/monthly-recalc.sh
#
# crontab 示例（每月 1 日 00:05；服务器时区请设为 Asia/Shanghai）：
# 5 0 1 * * /opt/xijiaxi/deploy/monthly-recalc.sh >> /opt/xijiaxi/volumes/backups/recalc.log 2>&1
#
# 接口在未传月份时按 UTC 取「上月」。北京时间每月 1 日 00:05 仍可能落在 UTC 的前一天，
# 因此这里按东八区自己算出上一个自然月，再调用
# POST /api/admin/matchmakers/recalc-monthly

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COMPOSE=(docker compose -f "${ROOT}/docker-compose.yml" --project-directory "${ROOT}")

if [[ ! -f "${ROOT}/.env.prod" ]]; then
  echo "缺少 ${ROOT}/.env.prod，请先复制 .env.prod.example。" >&2
  exit 1
fi

if ! command -v docker >/dev/null 2>&1; then
  echo "未找到 docker。" >&2
  exit 1
fi

echo "[$(date '+%F %T')] 开始方案 B 月结重算"

"${COMPOSE[@]}" exec -T -e PYTHONIOENCODING=utf-8 backend python -c 'import datetime, json, os, urllib.request, urllib.error
base = "http://127.0.0.1:8000"

def post(path, payload, token=None):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(base + path, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")
        raise SystemExit(detail or ("HTTP %s" % exc.code))

phone = os.environ.get("DEFAULT_ADMIN_PHONE", "")
password = os.environ.get("DEFAULT_ADMIN_PASSWORD", "")
if not phone or not password:
    raise SystemExit("容器环境变量缺少 DEFAULT_ADMIN_PHONE 或 DEFAULT_ADMIN_PASSWORD")
login = post("/api/v1/auth/login", {"phone": phone, "password": password, "agreed_terms": True})
token = login.get("access_token") or ""
if login.get("role") != "admin" or not token:
    raise SystemExit("管理员登录失败")
now = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=8)
year = now.year
month = now.month - 1
if month == 0:
    month = 12
    year -= 1
year_month = "%04d-%02d" % (year, month)
result = post("/api/admin/matchmakers/recalc-monthly", {"year_month": year_month}, token)
print(json.dumps({"year_month": result.get("year_month"), "updated_count": result.get("updated_count")}, ensure_ascii=False))
'

echo "[$(date '+%F %T')] 方案 B 月结重算结束"
