# 喜+喜小程序

相亲交友与红娘婚介双板块小程序项目。

参考功能架构图已保存至：[docs/architecture.jpg](./docs/architecture.jpg)
三期优先级划分与开发规划见：[docs/roadmap.md](./docs/roadmap.md)
一期完整 PRD 与系统设计定稿见：[docs/phase1-prd.md](./docs/phase1-prd.md)
技术架构文档见：[docs/tech-architecture.md](./docs/tech-architecture.md)

---

## 功能架构清单（共 39 项）

### 板块一 · 单身找对象（21 项）

#### 3.1 注册与真实认证（4 项）
| 编号 | 功能项 | 来源标注 |
| --- | --- | --- |
| A-01 | 注册登录 | 公开 |
| A-02 | 实名认证 | 官方 |
| A-03 | 视频 AI 认证 | 官方 |
| A-04 | 资料人工审核 | 官方 |

#### 3.2 发现与匹配（5 项）
| 编号 | 功能项 | 来源标注 |
| --- | --- | --- |
| A-05 | 智能匹配推荐 | 公开 |
| A-06 | 基础筛选 | 公开 |
| A-07 | 高级筛选 | 公开 |
| A-08 | 关键词搜索 | 公开 |
| A-09 | 附近的人 | 公开 |

#### 3.3 建联与沟通（4 项）
| 编号 | 功能项 | 来源标注 |
| --- | --- | --- |
| A-10 | 牵线发起 | 公开 |
| A-11 | 文字聊天 | 公开 |
| A-12 | 语音与视频聊天 | 官方 |
| A-13 | 消息中心 | 公开 |

#### 3.4 内容社区（4 项）
| 编号 | 功能项 | 来源标注 |
| --- | --- | --- |
| A-14 | 发布动态 | 公开 |
| A-15 | 动态浏览与互动 | 公开 |
| A-16 | 搭子社区 | 公开 |
| A-17 | 关注与拉黑 | 推断 |

#### 3.5 个人中心与增值（4 项）
| 编号 | 功能项 | 来源标注 |
| --- | --- | --- |
| A-18 | 个人资料编辑 | 公开 |
| A-19 | 个人主页展示 | 公开 |
| A-20 | VIP 会员特权 | 推断 |
| A-21 | 线下活动报名 | 公开 |

---

### 板块二 · 当婚介（18 项）

#### 4.1 入驻与三级晋升（4 项）
| 编号 | 功能项 | 来源标注 |
| --- | --- | --- |
| B-01 | 热心红娘 | 官方 |
| B-02 | 线上红娘合伙人 | 官方 |
| B-03 | 实体店服务红娘合伙人 | 官方 |
| B-04 | 入驻资质审核 | 推断 |

#### 4.2 推广获客工具（4 项）
| 编号 | 功能项 | 来源标注 |
| --- | --- | --- |
| B-05 | 专属推广链接 | 官方 |
| B-06 | 专属手机海报 | 官方 |
| B-07 | 专属推广二维码 | 官方 |
| B-08 | 邀请关系绑定 | 官方 |

#### 4.3 收益与分佣（4 项）
| 编号 | 功能项 | 来源标注 |
| --- | --- | --- |
| B-09 | 消费提成 10%–30% | 官方 |
| B-10 | 团队管道收益 | 官方 |
| B-11 | 奖金明细后台 | 官方 |
| B-12 | 佣金结算与提现 | 推断 |

#### 4.4 红娘工作台（3 项）
| 编号 | 功能项 | 来源标注 |
| --- | --- | --- |
| B-13 | 客户档案管理 | 推断 |
| B-14 | 人工精准牵线 | 推断 |
| B-15 | 服务订单管理 | 推断 |

#### 4.5 赋能与团队（3 项）
| 编号 | 功能项 | 来源标注 |
| --- | --- | --- |
| B-16 | 培训与指导 | 官方 |
| B-17 | 组建婚介团队 | 官方 |
| B-18 | 公共客资与话术库 | 推断 |

---

## 本地快速启动（Windows PowerShell）

需要 Python 3.12、Node.js 20 或更高版本。下面的命令在 Windows PowerShell 5.1 中直接执行。

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
cd ..\admin
npm install
cd ..\miniprogram
npm install
cd ..
powershell -ExecutionPolicy Bypass -File .\start-dev.ps1
```

`start-dev.ps1` 会做这些事：

1. 若还没有 `backend\.env`，从 `backend\.env.example` 复制一份。
2. 用 `backend\.venv\Scripts\python.exe -m app.seed` 幂等灌入管理员、商品、阶梯和演示嘉宾。
3. 在独立窗口启动后端（8000）、管理后台（5173）和 H5（5174）。端口已在监听时会跳过，避免重复启动。

启动后终端会打印这些地址：

| 用途 | 地址 |
| --- | --- |
| 后端 API | http://127.0.0.1:8000 |
| Swagger | http://127.0.0.1:8000/docs |
| ReDoc | http://127.0.0.1:8000/redoc |
| 管理后台 | http://127.0.0.1:5173 |
| H5 | http://127.0.0.1:5174 |
| 推广落地页 | http://127.0.0.1:5174/#/pages/promo/h5?invite_code=XX888888&channel=h5 |

本地 H5 使用哈希路由，落地页请打开上面的 `#/pages/promo/h5` 链接。账号密码见文末「默认测试账号一览」。

---

## 微信小程序开发者工具导入步骤

1. 安装微信开发者工具，并完成本地后端启动（`start-dev.ps1`），保证 `http://127.0.0.1:8000` 可访问。
2. 在 `miniprogram` 目录执行 `npm install`（上面的快速启动已经装过可跳过）。
3. 需要真实微信登录时，把测试号 AppID 写到 `miniprogram/src/manifest.json` 的 `mp-weixin.appid`。只在模拟器里看界面时，可以在开发者工具里选择测试号。
4. 启动编译监听：

```powershell
cd miniprogram
npm run dev:mp-weixin
```

5. 打开微信开发者工具，选择「导入项目」。目录选 `miniprogram\dist\dev\mp-weixin`（第一次编译完成后才会出现）。AppID 与 manifest 中的测试号一致，或直接使用测试号。
6. 在工具的「详情 → 本地设置」勾选「不校验合法域名、web-view（业务域名）、TLS 版本以及 HTTPS 证书」。`manifest.json` 里的 `urlCheck` 已是 `false`，工具里仍建议勾上。
7. 未设置 `VITE_API_BASE` / `VITE_WS_BASE` 时，小程序请求回退到 `http://127.0.0.1:8000` 与 `ws://127.0.0.1:8000`。模拟器与电脑在同一台机器上即可联调。
8. 真机预览时，手机访问不到电脑的 `127.0.0.1`。把 `miniprogram/.env` 写成电脑的局域网地址，例如 `VITE_API_BASE=http://192.168.1.10:8000`、`VITE_WS_BASE=ws://192.168.1.10:8000`，然后重新执行 `npm run dev:mp-weixin`。后端若只绑定了 `127.0.0.1`，需要让 uvicorn 监听 `0.0.0.0` 后，手机才能连上。

正式版小程序要求 HTTPS 合法域名。上线前把该域名配进 `.env.prod` 的 `PUBLIC_BASE_URL`、`PROMO_H5_BASE_URL`、`WECHAT_NOTIFY_URL`，并在微信公众平台配置 request 与 socket 合法域名。

---

## 单台 Linux 云服务器 Docker Compose 一键部署与每日备份

目标机器：一台 Linux 云服务器，建议 2 核 4G，系统时区 `Asia/Shanghai`。安装 Docker Engine 与 Compose v2 插件，确认 `docker compose version` 可用。构建两个前端镜像时内存比较紧，可先加 2G swap。

```bash
sudo timedatectl set-timezone Asia/Shanghai
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

### 1. 准备环境变量

在项目根目录：

```bash
cp .env.prod.example .env.prod
chmod 600 .env.prod
```

打开 `.env.prod`，至少替换这些项：

- `MYSQL_ROOT_PASSWORD`、`MYSQL_PASSWORD`、`REDIS_PASSWORD`
- `DATABASE_URL`、`REDIS_URL` 里的同一组密码（主机名保持 `mysql` 和 `redis`）
- `SECRET_KEY`（`openssl rand -hex 32`）
- `DEFAULT_ADMIN_PHONE`、`DEFAULT_ADMIN_PASSWORD`（必须在第一次启动前改好）
- `PUBLIC_BASE_URL`、`PROMO_H5_BASE_URL`、`WECHAT_NOTIFY_URL`、`CORS_ORIGINS` 中的公网域名
- `WECHAT_APPID`、`WECHAT_APPSECRET`、`WECHAT_MCH_ID`、`WECHAT_API_V3_KEY`
- 确认 `MOCK_EXTERNAL_SERVICES=false`

`UPLOAD_DIR` 与 `PRIVATE_UPLOAD_DIR` 保持容器内路径。compose 还会再写一次这两个变量，公开图进 `./volumes/uploads`，证件照进 `./volumes/private_uploads`。私有目录只挂在 backend 容器上，网关没有静态映射，并额外对 `/private_uploads/` 返回 404。

MySQL、Redis 密码在对应数据卷第一次初始化时写入。管理员密码在该手机号第一次入库时写入。数据已经存在时，更换密码需要同时改数据库账号或用户表；只改 `.env.prod` 然后重建容器，库里的旧密码仍然有效。

### 2. 启动

```bash
docker compose up -d --build
docker compose ps
```

云厂商安全组放行 TCP 80 和 443。MySQL 3306、Redis 6379、后端 8000 不映射到宿主机。

| 访问 | 地址 |
| --- | --- |
| H5 | `http://服务器/` |
| 推广落地页 | `http://服务器/promo?invite_code=XX888888&channel=h5` |
| 管理后台 | `http://服务器/admin/` |
| API | `http://服务器/api/v1/...` |
| WebSocket | `ws://服务器/ws/chat?token=...` |
| 健康检查 | `docker compose exec backend python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health').read().decode())"` |

H5 容器收到 `/promo` 后会 302 到 `/#/pages/promo/h5?invite_code=...`，打开红娘落地页。

证书放到 `deploy/ssl/fullchain.pem` 和 `deploy/ssl/privkey.pem`，按 `deploy/nginx.conf` 底部注释打开 443 与 WSS，再执行 `docker compose up -d gateway`。启用后把 `.env.prod` 里的地址改成 `https://` 与 `wss://`。微信回调地址是 `https://你的域名/api/v1/store/wechat-notify`。

修改 `.env.prod` 后执行 `docker compose up -d`，让 backend 读到新变量。查看日志：`docker compose logs -f backend`。

当前后端进程启动时会创建表并幂等写入演示数据，因此生产库里也会出现文末这些测试账号。上线前改掉管理员密码，并按运营需要停用演示嘉宾。

### 3. 每日备份与每月月结

```bash
chmod +x deploy/backup-mysql.sh deploy/monthly-recalc.sh
bash deploy/backup-mysql.sh
```

备份脚本通过 `docker compose exec -T mysql mysqldump` 导出，gzip 后存到 `./volumes/backups/`，并删除修改时间早于 14 天的 `xijiaxi_*.sql.gz`。

`deploy/monthly-recalc.sh` 用管理员账号登录，按北京时间计算上一个自然月，调用 `POST /api/admin/matchmakers/recalc-monthly`，完成方案 B 月结。

crontab（路径换成实际项目目录）：

```cron
# 每天 03:15 备份 MySQL，保留 14 天
15 3 * * * /opt/xijiaxi/deploy/backup-mysql.sh >> /opt/xijiaxi/volumes/backups/backup.log 2>&1
# 每月 1 日 00:05 重算上月业绩并更新本月提成比例
5 0 1 * * /opt/xijiaxi/deploy/monthly-recalc.sh >> /opt/xijiaxi/volumes/backups/recalc.log 2>&1
```

恢复某个备份时，先确认文件来自同一套库结构，再在维护窗口执行（会覆盖当前库）：

```bash
gunzip -c volumes/backups/xijiaxi_YYYYmmdd_HHMMSS.sql.gz | docker compose exec -T mysql sh -c 'exec mysql -uroot -p"$MYSQL_ROOT_PASSWORD" "$MYSQL_DATABASE"'
```

---

## 默认测试账号一览

演示数据由 `python -m app.seed` 和后端启动流程幂等写入。重复执行不会重置已有账号的密码。

| 角色 | 手机号 | 密码 | 说明 |
| --- | --- | --- | --- |
| 平台管理员 | 13800000000 | Admin@123456 | 管理后台登录。生产环境第一次启动前请改掉 |
| 嘉宾林清浅 | 13900000001 | Demo@123456 | 已实名，杭州 |
| 嘉宾周明远 | 13900000002 | Demo@123456 | 已实名，杭州 |
| 嘉宾苏婉清 | 13900000003 | Demo@123456 | 已实名，上海 |
| 嘉宾陈致远 | 13900000004 | Demo@123456 | 已实名，上海 |
| 红娘王红梅 | 13900000005 | Demo@123456 | 已入驻，邀请码 `XX888888` |

管理后台本地入口是 http://127.0.0.1:5173 ，生产入口是 `https://你的域名/admin/`。嘉宾与红娘用 H5 或小程序登录页的手机号密码登录。推广落地页演示邀请码为 `XX888888`。

