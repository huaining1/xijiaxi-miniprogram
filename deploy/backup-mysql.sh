#!/usr/bin/env bash
# 喜+喜 MySQL 逻辑备份。
# 在项目根目录执行：bash deploy/backup-mysql.sh
# 备份写入 ./volumes/backups/xijiaxi_YYYYmmdd_HHMMSS.sql.gz，并删除 14 天前的同类文件。
#
# crontab 示例（每天 03:15，路径改成服务器上的项目根目录）：
# 15 3 * * * /opt/xijiaxi/deploy/backup-mysql.sh >> /opt/xijiaxi/volumes/backups/backup.log 2>&1

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKUP_DIR="${ROOT}/volumes/backups"
STAMP="$(date +%Y%m%d_%H%M%S)"
OUT="${BACKUP_DIR}/xijiaxi_${STAMP}.sql.gz"
PARTIAL="${OUT}.partial"
COMPOSE=(docker compose -f "${ROOT}/docker-compose.yml" --project-directory "${ROOT}")

if [[ ! -f "${ROOT}/.env.prod" ]]; then
  echo "缺少 ${ROOT}/.env.prod，请先复制 .env.prod.example 并填写密码。" >&2
  exit 1
fi

if ! command -v docker >/dev/null 2>&1; then
  echo "未找到 docker。" >&2
  exit 1
fi

mkdir -p "${BACKUP_DIR}"

# 在 mysql 容器内展开 MYSQL_ROOT_PASSWORD / MYSQL_DATABASE，宿主机进程列表不出现明文密码。
if "${COMPOSE[@]}" exec -T mysql sh -c 'exec mysqldump -uroot -p"$MYSQL_ROOT_PASSWORD" --single-transaction --routines --default-character-set=utf8mb4 --no-tablespaces "$MYSQL_DATABASE"' | gzip > "${PARTIAL}"; then
  mv "${PARTIAL}" "${OUT}"
else
  rm -f "${PARTIAL}"
  echo "mysqldump 失败。" >&2
  exit 1
fi

size="$(wc -c < "${OUT}" | tr -d ' ')"
if [[ "${size}" -lt 100 ]]; then
  rm -f "${OUT}"
  echo "备份文件过小（${size} 字节），已删除不完整文件。" >&2
  exit 1
fi

find "${BACKUP_DIR}" -type f -name 'xijiaxi_*.sql.gz' -mtime +14 -print -delete
echo "备份完成：${OUT} （${size} 字节）"
