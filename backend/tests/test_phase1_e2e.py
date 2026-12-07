import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# 在导入 app 前指向临时测试库，避免污染开发数据
_tmp_dir = tempfile.mkdtemp(prefix="xijiaxi_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp_dir, 'test.db').as_posix()}"
os.environ["UPLOAD_DIR"] = Path(_tmp_dir, "uploads").as_posix()
os.environ["REDIS_URL"] = ""
os.environ["MOCK_EXTERNAL_SERVICES"] = "true"
os.environ["COMMISSION_FREEZE_DAYS"] = "7"

from app.core.config import get_settings

get_settings.cache_clear()

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_full_phase1_business_closed_loop(client: TestClient):
    # 0. Health & 管理员登录
    assert client.get("/health").status_code == 200
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"phone": "13800000000", "password": "Admin@123456"},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["access_token"]

    # 1. A-01 注册红娘账号 + B-01 申请成为热心红娘 + B-04 管理员审核通过（20%提成）
    mm_reg = client.post(
        "/api/v1/auth/register",
        json={"phone": "13700000001", "password": "Password123", "nickname": "金牌红娘李姐", "gender": "female"},
    )
    assert mm_reg.status_code == 201
    mm_token = mm_reg.json()["access_token"]

    mm_apply = client.post(
        "/api/v1/matchmaker/apply",
        headers=_auth_headers(mm_token),
        json={"real_name": "李红梅", "wechat_id": "li_hongniang", "city": "杭州", "intro": "专注本地牵线"},
    )
    assert mm_apply.status_code == 200
    mm_id = mm_apply.json()["id"]
    invite_code = mm_apply.json()["invite_code"]

    mm_review = client.post(
        f"/api/admin/matchmakers/{mm_id}/review",
        headers=_auth_headers(admin_token),
        json={"action": "approved", "level": 1, "commission_rate": "0.2000", "remark": "资质核验通过"},
    )
    assert mm_review.status_code == 200
    assert mm_review.json()["commission_rate"] == 0.2

    # B-05 / B-07 专属推广链接与二维码生成
    promo = client.get("/api/v1/matchmaker/promo", headers=_auth_headers(mm_token))
    assert promo.status_code == 200
    assert invite_code in promo.json()["promo_link"]
    assert promo.json()["qrcode_data_url"].startswith("data:image/png;base64,")

    # 2. A-01 + B-08 男嘉宾通过红娘邀请码注册并锁粉；女嘉宾通过微信模拟登录注册
    male_reg = client.post(
        "/api/v1/auth/register",
        json={
            "phone": "13700000002",
            "password": "Password123",
            "nickname": "张阳光",
            "gender": "male",
            "invite_code": invite_code,
            "channel": "qrcode",
        },
    )
    assert male_reg.status_code == 201
    male_token = male_reg.json()["access_token"]
    male_id = male_reg.json()["user_id"]

    female_wx = client.post(
        "/api/v1/auth/wx-login",
        json={"code": "mock_wx_code_female_01", "nickname": "林沐雪", "gender": "female"},
    )
    assert female_wx.status_code == 200
    female_token = female_wx.json()["access_token"]
    female_id = female_wx.json()["user_id"]

    # 验证红娘邀请列表已绑定男嘉宾
    invitees = client.get("/api/v1/matchmaker/invitees", headers=_auth_headers(mm_token))
    assert invitees.status_code == 200
    assert any(i["user_id"] == male_id and i["channel"] == "qrcode" for i in invitees.json()["items"])

    # 3. A-18 完善资料 + A-02 实名提交 + A-04 管理员资料与实名人工审核
    for token, data in [
        (
            male_token,
            {
                "birth_year": 1995,
                "height_cm": 178,
                "city": "杭州",
                "education": "本科",
                "occupation": "后端工程师",
                "bio": "喜欢徒步和做饭，认真找对象",
                "pref_age_min": 24,
                "pref_age_max": 34,
                "pref_height_min": 160,
                "pref_city": "杭州",
            },
        ),
        (
            female_token,
            {
                "birth_year": 1997,
                "height_cm": 165,
                "city": "杭州",
                "education": "硕士",
                "occupation": "产品经理",
                "bio": "爱旅行爱摄影，期待灵魂契合",
                "pref_age_min": 25,
                "pref_age_max": 36,
                "pref_height_min": 172,
                "pref_city": "杭州",
            },
        ),
    ]:
        upd = client.put("/api/v1/profile/me", headers=_auth_headers(token), json=data)
        assert upd.status_code == 200
        assert upd.json()["profile_audit_status"] == "pending"

    rn_submit = client.post(
        "/api/v1/verification/realname",
        headers=_auth_headers(female_token),
        json={"real_name": "林沐雪", "id_card": "33010619970512123X"},
    )
    assert rn_submit.status_code == 200
    rn_id = rn_submit.json()["id"]

    # 管理员审核通过资料和实名
    for uid in (male_id, female_id):
        res = client.post(
            f"/api/admin/audits/profiles/{uid}",
            headers=_auth_headers(admin_token),
            json={"action": "approved", "remark": "资料真实完整"},
        )
        assert res.status_code == 200

    rn_audit = client.post(
        f"/api/admin/audits/realnames/{rn_id}",
        headers=_auth_headers(admin_token),
        json={"action": "approved", "remark": "实名核验通过"},
    )
    assert rn_audit.status_code == 200

    # 4. A-05 智能推荐 + A-06 基础筛选 + A-19 个人主页
    rec = client.get("/api/v1/discovery/recommend", headers=_auth_headers(male_token))
    assert rec.status_code == 200
    assert any(item["user_id"] == female_id and item["is_realname_verified"] for item in rec.json()["items"])

    flt = client.get(
        "/api/v1/discovery/filter",
        headers=_auth_headers(male_token),
        params={"gender": "female", "city": "杭州", "verified_only": True},
    )
    assert flt.status_code == 200
    assert any(item["user_id"] == female_id for item in flt.json()["items"])

    pub_profile = client.get(f"/api/v1/users/{female_id}/profile", headers=_auth_headers(male_token))
    assert pub_profile.status_code == 200
    assert pub_profile.json()["nickname"] == "林沐雪"

    # 5. A-10 发起牵线 & 同意 -> 自动建立会话 + A-13 消息中心汇总
    req_match = client.post(
        "/api/v1/matches/request",
        headers=_auth_headers(male_token),
        json={"to_user_id": female_id, "greeting": "你好，同在杭州很开心认识你！"},
    )
    assert req_match.status_code == 200
    match_id = req_match.json()["id"]

    summary_before = client.get("/api/v1/messages/summary", headers=_auth_headers(female_token))
    assert summary_before.status_code == 200
    assert summary_before.json()["pending_matches"] >= 1

    resp_match = client.post(
        f"/api/v1/matches/{match_id}/respond",
        headers=_auth_headers(female_token),
        json={"action": "accept"},
    )
    assert resp_match.status_code == 200
    conv_id = resp_match.json()["conversation_id"]
    assert conv_id is not None

    # 6. A-11 自建 WebSocket 实时双向文字聊天 + 敏感词拦截 + 已读回执
    with (
        client.websocket_connect(f"/ws/chat?token={male_token}") as ws_male,
        client.websocket_connect(f"/ws/chat?token={female_token}") as ws_female,
    ):
        assert ws_male.receive_json()["type"] == "connected"
        assert ws_female.receive_json()["type"] == "connected"

        # 心跳
        ws_male.send_json({"type": "ping"})
        assert ws_male.receive_json()["type"] == "pong"

        # 发送正常文字消息
        ws_male.send_json(
            {
                "type": "send_message",
                "client_msg_id": "c-001",
                "conversation_id": conv_id,
                "msg_type": "text",
                "content": "周末西湖边喝咖啡吗？",
            }
        )
        ack_male = ws_male.receive_json()
        push_female = ws_female.receive_json()
        assert ack_male["type"] == "new_message"
        assert ack_male["data"]["client_msg_id"] == "c-001"
        assert push_female["type"] == "new_message"
        assert push_female["data"]["content"] == "周末西湖边喝咖啡吗？"

        # 敏感词拦截测试
        ws_male.send_json(
            {
                "type": "send_message",
                "client_msg_id": "c-bad",
                "conversation_id": conv_id,
                "msg_type": "text",
                "content": "带你一起做刷单赚钱",
            }
        )
        err_event = ws_male.receive_json()
        assert err_event["type"] == "error"
        assert err_event["data"]["code"] == 400

        # 女方标记已读，男方收到已读回执
        ws_female.send_json({"type": "mark_read", "conversation_id": conv_id})
        receipt = ws_male.receive_json()
        assert receipt["type"] == "read_receipt"
        assert receipt["data"]["reader_id"] == female_id

    # REST 拉取历史持久化消息校验
    hist = client.get(f"/api/v1/chat/conversations/{conv_id}/messages", headers=_auth_headers(female_token))
    assert hist.status_code == 200
    assert any(m["content"] == "周末西湖边喝咖啡吗？" and m["is_read"] is True for m in hist.json()["items"])

    # 7. A-17 关注、拉黑拦截聊天与推荐 + 举报与后台处置
    assert client.post(f"/api/v1/relations/follow/{female_id}", headers=_auth_headers(male_token)).status_code == 200
    assert client.post(f"/api/v1/relations/block/{male_id}", headers=_auth_headers(female_token)).status_code == 200

    blocked_send = client.post(
        f"/api/v1/chat/conversations/{conv_id}/messages",
        headers=_auth_headers(male_token),
        json={"msg_type": "text", "content": "拉黑后消息应被拒绝"},
    )
    assert blocked_send.status_code == 403

    report_res = client.post(
        "/api/v1/reports",
        headers=_auth_headers(female_token),
        json={"target_user_id": male_id, "reason": "骚扰行为", "detail": "测试举报流程"},
    )
    assert report_res.status_code == 200
    report_id = report_res.json()["id"]
    handle_res = client.post(
        f"/api/admin/reports/{report_id}/handle",
        headers=_auth_headers(admin_token),
        json={"action": "resolved", "ban_target_user": False, "remark": "已警告处理"},
    )
    assert handle_res.status_code == 200
    assert client.delete(f"/api/v1/relations/block/{male_id}", headers=_auth_headers(female_token)).status_code == 200

    # 8. A-20 VIP 支付 -> B-09 20% 消费提成 -> B-11 奖金明细 -> B-12 结算与提现闭环
    plans = client.get("/api/v1/vip/plans").json()["items"]
    month_plan = next(p for p in plans if p["code"] == "VIP_MONTH")  # 99.00 元

    order_res = client.post(
        "/api/v1/vip/orders",
        headers=_auth_headers(male_token),
        json={"plan_id": month_plan["id"], "pay_channel": "mock"},
    )
    assert order_res.status_code == 200
    order_no = order_res.json()["order_no"]

    pay_res = client.post(f"/api/v1/vip/orders/{order_no}/mock-pay", headers=_auth_headers(male_token))
    assert pay_res.status_code == 200
    assert pay_res.json()["commission_generated"] is True
    assert pay_res.json()["commission_amount"] == 19.8  # 99 * 20% = 19.80

    # 重复支付回调幂等测试：不应重复产生分佣
    dup_pay = client.post(f"/api/v1/vip/orders/{order_no}/mock-pay", headers=_auth_headers(male_token))
    assert dup_pay.status_code == 200

    comm = client.get("/api/v1/matchmaker/commissions", headers=_auth_headers(mm_token)).json()
    assert len(comm["items"]) == 1
    assert comm["summary"]["frozen_amount"] == 19.8
    assert comm["summary"]["withdrawable_amount"] == 0.0

    # 冻结期内提现应失败
    wd_fail = client.post(
        "/api/v1/matchmaker/withdrawals",
        headers=_auth_headers(mm_token),
        json={"amount": "10.00", "channel": "wechat", "account_info": "li_hongniang"},
    )
    assert wd_fail.status_code == 400

    # 后台解冻结算佣金
    settle_res = client.post("/api/admin/commissions/settle-all", headers=_auth_headers(admin_token))
    assert settle_res.status_code == 200
    assert settle_res.json()["settled_count"] >= 1

    # 申请提现 15 元 -> 驳回 -> 余额自动恢复
    wd1 = client.post(
        "/api/v1/matchmaker/withdrawals",
        headers=_auth_headers(mm_token),
        json={"amount": "15.00", "channel": "wechat", "account_info": "li_hongniang"},
    )
    assert wd1.status_code == 200
    wd1_id = wd1.json()["id"]

    wd1_reject = client.post(
        f"/api/admin/withdrawals/{wd1_id}/review",
        headers=_auth_headers(admin_token),
        json={"action": "rejected", "remark": "收款微信号核对有误"},
    )
    assert wd1_reject.status_code == 200

    comm_after_reject = client.get("/api/v1/matchmaker/commissions", headers=_auth_headers(mm_token)).json()
    assert comm_after_reject["summary"]["withdrawable_amount"] == 19.8

    # 再次提现 19.80 元 -> 审核打款 -> 可提现余额归零
    wd2 = client.post(
        "/api/v1/matchmaker/withdrawals",
        headers=_auth_headers(mm_token),
        json={"amount": "19.80", "channel": "wechat", "account_info": "li_hongniang"},
    )
    assert wd2.status_code == 200
    wd2_id = wd2.json()["id"]

    wd2_paid = client.post(
        f"/api/admin/withdrawals/{wd2_id}/review",
        headers=_auth_headers(admin_token),
        json={"action": "paid", "remark": "已微信零钱打款"},
    )
    assert wd2_paid.status_code == 200

    comm_final = client.get("/api/v1/matchmaker/commissions", headers=_auth_headers(mm_token)).json()
    assert comm_final["summary"]["withdrawable_amount"] == 0.0
    assert comm_final["summary"]["withdrawn_amount"] == 19.8

    # Dashboard 数据校验
    dash = client.get("/api/admin/dashboard", headers=_auth_headers(admin_token))
    assert dash.status_code == 200
    assert dash.json()["total_vip_revenue"] == 99.0
    assert dash.json()["total_commission"] == 19.8
