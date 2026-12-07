# 喜+喜小程序 · 技术架构与一期详细设计

> 对应规划文档：[docs/roadmap.md](./roadmap.md) ｜ 原架构图：[docs/architecture.jpg](./architecture.jpg)

---

## 一、最终确定的技术栈

| 层级 | 技术选型 | 核心理由 |
| --- | --- | --- |
| **后端框架** | **Python 3.12 + FastAPI** + SQLAlchemy 2.0 + Alembic + Pydantic v2 | 类 Flask 简洁风格；原生 `async/await` 与 `WebSocket`；自动 OpenAPI/Swagger 联调文档 |
| **小程序端** | **uni-app (Vue 3 + Vite)** | 一套代码同时构建 **微信小程序** 与 **H5 推广落地页**（红娘分享/海报承接），与管理后台技术栈完全统一 |
| **运营后台** | **Vue 3 + Vite + Element Plus** | 前后端分离 SPA，高效支撑资料/照片审核、红娘审批、订单与提现审核 |
| **主数据库** | **MySQL 8.0**（生产） / SQLite（本地免装库极速调试） | 强事务与行锁保障支付与分佣账本一致；支持 JSON、空间索引（二期 LBS）与递归 CTE（三期团队树） |
| **缓存与广播** | **Redis 7**（开发期自动降级为内存模式） | 支付/分佣分布式防重锁、登录黑名单、接口限流、多实例 WebSocket Pub/Sub 广播 |
| **文字聊天 (A-11)** | **自建 FastAPI WebSocket + MySQL 持久化 + Redis Pub/Sub** | **零第三方 IM 月费**、消息数据 100% 自主可控、内置拉黑拦截与敏感词过滤；三期音视频按需单独接 RTC |
| **文件存储** | **抽象 Storage 接口（本地目录 / 腾讯云 COS / 阿里云 OSS）** | 开发期零配置落本地，生产切 COS/OSS 零代码改动 |
| **部署运维** | **Docker + Docker Compose + Nginx (HTTPS)** | 一台 2核4G 云服务器即可完成一期生产部署 |

---

## 二、系统架构概览

```mermaid
flowchart TB
    subgraph Client["客户端层"]
        MP["uni-app 小程序 / H5<br/>单身找对象 + 当婚介"]
        ADM["运营管理后台<br/>Vue 3 + Element Plus"]
    end

    subgraph Gateway["接入层"]
        NGX["Nginx (HTTPS / WSS 反向代理)"]
    end

    subgraph Backend["FastAPI 后端服务"]
        API["REST API (/api/v1, /api/admin)"]
        WS["WebSocket 聊天网关 (/ws/chat)"]
        SVC["业务服务层<br/>认证/推荐/牵线/VIP/红娘分佣/审核"]
        EXT["外部适配层 (支持 Mock 开关)<br/>微信登录 / 微信支付v3 / 实名认证 / 内容安全"]
    end

    subgraph Data["数据与存储层"]
        MYSQL[("MySQL 8.0<br/>业务数据 + 资金分佣账本 + 消息持久化")]
        REDIS[("Redis 7<br/>缓存 / 防重锁 / WS PubSub")]
        OSS["对象存储 (本地 / COS / OSS)"]
    end

    MP -->|HTTPS / WSS| NGX
    ADM -->|HTTPS| NGX
    NGX --> API
    NGX --> WS
    API --> SVC
    WS --> SVC
    SVC --> EXT
    SVC --> MYSQL
    SVC --> REDIS
    SVC --> OSS
```

---

## 三、MySQL 8.0 核心表结构设计（一期全量 + 二三期字段预埋）

所有表统一使用 `BIGINT` 主键、`DATETIME` UTC 时间戳、金额统一使用 `DECIMAL(12, 2)` 严禁浮点运算。

### 1. 用户、资料与实名审核（A-01, A-02, A-04, A-18, A-19）
- **`users`**：账号主表
  - `id`, `phone` (unique), `wx_openid` (unique), `wx_unionid`, `password_hash`, `role` (`user`/`admin`), `status` (`active`/`banned`), `vip_level` (0普通/1VIP/2SVIP), `vip_expire_at`, `created_at`, `last_active_at`
- **`user_profiles`**：单身资料与择偶意向表（1:1 关联 `users`）
  - 基础信息：`nickname`, `gender` (`male`/`female`), `birth_year`, `height_cm`, `city`, `district`, `education`, `occupation`, `income_range`, `marital_status`, `housing_status`, `car_status`, `bio`, `avatar_url`, `photos_json`
  - 择偶意向：`pref_age_min`, `pref_age_max`, `pref_height_min`, `pref_city`, `pref_education`, `pref_desc`
  - 审核与预埋字段：`profile_audit_status` (`pending`/`approved`/`rejected`), `profile_audit_remark`, `is_realname_verified`, `is_video_ai_verified`（二期预埋）, `latitude`, `longitude`（二期 LBS 预埋）, `completeness_score`（推荐加权用）
- **`realname_verifications`**：实名认证记录表（A-02）
  - `id`, `user_id`, `real_name`, `id_card_masked`, `id_card_hash`（防重复实名）, `front_image_url`, `status` (`pending`/`approved`/`rejected`), `provider` (`mock`/`aliyun`/`tencent`), `remark`, `reviewed_by`, `reviewed_at`
- **`audit_records`**：通用人工审核日志表（A-04, B-04 及二期动态审核复用）
  - `id`, `target_type` (`profile`/`realname`/`matchmaker`/`withdrawal`/`report`), `target_id`, `action` (`approved`/`rejected`), `remark`, `operator_id`, `created_at`

### 2. 牵线、自建 WebSocket 聊天、消息与安全关系（A-10, A-11, A-13, A-17）
- **`match_requests`**：牵线发起表（A-10）
  - `id`, `from_user_id`, `to_user_id`, `matchmaker_id`（二期 `B-14` 人工精准牵线预埋，一期可为空）, `greeting`, `status` (`pending`/`accepted`/`rejected`/`expired`), `created_at`, `handled_at`
- **`conversations`**：单聊会话表（A-11, A-13）
  - `id`, `user_a_id`, `user_b_id`（约束 `user_a_id < user_b_id` 唯一索引防重复会话）, `last_message_preview`, `last_message_at`, `user_a_unread`, `user_b_unread`
- **`chat_messages`**：消息持久化表（A-11）
  - `id`, `conversation_id`, `sender_id`, `receiver_id`, `msg_type` (`text`/`image`/`system`), `content`, `is_read`, `created_at`
- **`notifications`**：系统通知表（A-13）
  - `id`, `user_id`, `category` (`match`/`audit`/`commission`/`system`), `title`, `content`, `related_id`, `is_read`, `created_at`
- **`user_relations`**：关注与拉黑表（A-17）
  - `id`, `user_id`, `target_user_id`, `relation_type` (`follow`/`block`), `created_at`（联合唯一索引）
- **`user_reports`**：举报记录表（A-17 合规过审必备）
  - `id`, `reporter_id`, `target_user_id`, `reason`, `detail`, `evidence_urls_json`, `status` (`pending`/`resolved`/`dismissed`), `handle_remark`, `handled_by`, `created_at`

### 3. VIP 会员与订单（A-20）
- **`vip_plans`**：VIP 套餐配置表
  - `id`, `code`, `name`, `duration_days`, `price`, `original_price`, `daily_match_limit`, `benefits_json`, `is_active`, `sort_order`
- **`vip_orders`**：支付订单表（幂等防重）
  - `id`, `order_no` (unique), `user_id`, `plan_id`, `amount`, `pay_channel` (`wechat`/`mock`), `status` (`pending`/`paid`/`refunded`/`closed`), `wx_transaction_id`, `paid_at`, `created_at`

### 4. 红娘入驻、邀请锁粉、分佣账本与提现（B-01, B-04, B-05, B-07, B-08, B-09, B-11, B-12）
- **`matchmakers`**：红娘身份表（预埋 L1/L2/L3 与团队上级字段）
  - `id`, `user_id` (unique), `invite_code` (unique 8位邀请码), `level` (`1=热心红娘`, `2=线上合伙人`, `3=实体店合伙人`), `commission_rate` (`DECIMAL(5,4)`, 默认 `0.1000`~`0.3000`), `parent_matchmaker_id`（三期 `B-17` 团队树预埋）, `status` (`pending`/`approved`/`rejected`/`frozen`), `real_name`, `wechat_id`, `city`, `intro`, `audit_remark`, `approved_at`
- **`invite_relations`**：邀请关系绑定表（B-08 核心锁粉表）
  - `id`, `inviter_user_id`, `inviter_matchmaker_id`, `invitee_user_id` (unique，单用户终身/有效期内唯一归属), `channel` (`link`/`qrcode`/`poster`), `created_at`
- **`commission_ledgers`**：不可变分佣账本表（B-09, B-11）
  - `id`, `matchmaker_id`, `order_no`, `order_type` (`vip`/`service`), `buyer_user_id`, `order_amount`, `commission_rate`, `commission_amount`, `level_type` (`direct`/`team`, 一期为 `direct`), `status` (`frozen`/`available`/`withdrawn`/`reversed`), `freeze_until`（冻结期如 7 天防退款）, `settled_at`, `created_at`
- **`withdrawals`**：佣金提现申请表（B-12）
  - `id`, `withdraw_no` (unique), `matchmaker_id`, `amount`, `channel` (`wechat`/`alipay`/`bank`), `account_info`, `status` (`pending`/`approved`/`paid`/`rejected`), `audit_remark`, `reviewed_by`, `paid_at`, `created_at`

---

## 四、自建 WebSocket 实时聊天协议（A-11）

1. **鉴权建连**：`ws(s)://<host>/ws/chat?token=<JWT>`，握手时验证 JWT 并将连接注册至 `ConnectionManager`（多进程部署时自动通过 Redis Channel `chat:user:{user_id}` 路由）。
2. **发送消息（Client → Server）**：
   ```json
   {
     "type": "send_message",
     "client_msg_id": "uuid-1234",
     "conversation_id": 12,
     "msg_type": "text",
     "content": "你好，很高兴认识你！"
   }
   ```
3. **服务端安全校验**：
   - 校验发送者属于该会话，且双方未处于 `block` 拉黑状态；
   - 校验内容安全过滤（敏感词 / 微信 `msgSecCheck`）；
   - 先落库 `chat_messages` 并更新会话未读数与预览，再向双方推送 `new_message` 事件（实现多端同步 + 发送确认 ACK）。
4. **已读回执 & 断线重连**：
   - 客户端发 `{ "type": "mark_read", "conversation_id": 12 }` 清零未读并通知对方；
   - 心跳 `ping` / `pong` 每 25 秒保活；弱网断线重连后通过 `GET /api/v1/chat/conversations/{id}/messages?after_id=<last_id>` 拉取增量消息，确保零丢消息。

---

## 五、目录结构规划

```text
xijiaxi-miniprogram/
├── backend/                 # FastAPI 后端（REST API + WebSocket + Alembic + Pytest）
├── admin/                   # 运营管理后台（Vue 3 + Vite + Element Plus）
├── miniprogram/             # uni-app 小程序端（Vue 3 + Vite，支持微信小程序 + H5）
├── docs/                    # 架构图、三期规划、技术设计文档
├── deploy/                  # Nginx 反向代理配置与生产部署说明
├── docker-compose.yml       # MySQL 8.0 + Redis 7 + Backend + Admin + Nginx 编排
└── start-dev.ps1            # Windows 本地一键开发启动脚本
```
