# 喜+喜小程序 · 项目工程约束

本仓库包含三期演进规划（见 [docs/roadmap.md](./docs/roadmap.md)）与一期定稿规格（见 [docs/phase1-prd.md](./docs/phase1-prd.md)）。后续二期、三期开发须遵守以下工程不变量：

1. **聊天零三方月费**：文字聊天（A-11）统一使用自建 FastAPI WebSocket + MySQL + Redis Pub/Sub（`backend/app/ws/`），**禁止引入腾讯云 IM 等按月计费的第三方 IM SDK**。
2. **实名证件照隔离**：身份证件照（A-02）必须存放在私有目录 `PRIVATE_UPLOAD_DIR`（默认 `./data/private_uploads`），严禁挂载到公开 `/uploads/` 或 Nginx 静态路由，仅限管理员携带 Token 流式查看与审后清理。
3. **核心业务状态机不变量**：
   - 牵线额度按「当日免费/VIP 额度 → 注册赠送 → 最先到期次卡」顺序扣减；
   - 破冰阶段未回复或同意前发起方最多发送 2 条消息，对方回复或点击同意后转为永久免费畅聊；
   - 红娘锁粉遵循 90 天保护期与有效消费顺延机制，分佣遵循方案 B 月度业绩阶梯（10%–30%），订单退款须联动回退权益、撤销佣金并扣减月度业绩。
4. **修改后必跑全端校验**（Windows PowerShell）：
   - 后端：`cd backend; .\.venv\Scripts\pytest.exe -v`
   - 后台：`cd admin; npm run build`
   - 小程序与 H5：`cd miniprogram; npm run build:h5; if ($LASTEXITCODE -eq 0) { npm run build:mp-weixin }`
