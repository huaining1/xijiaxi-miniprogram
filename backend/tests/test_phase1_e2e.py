import io
import os
import tempfile
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

_tmp_dir = tempfile.mkdtemp(prefix="xijiaxi_test_")
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp_dir, 'test.db').as_posix()}"
os.environ["UPLOAD_DIR"] = Path(_tmp_dir, "uploads").as_posix()
os.environ["PRIVATE_UPLOAD_DIR"] = Path(_tmp_dir, "private_uploads").as_posix()
os.environ["REDIS_URL"] = ""
os.environ["MOCK_EXTERNAL_SERVICES"] = "true"
os.environ["COMMISSION_FREEZE_DAYS"] = "7"

from app.core.config import get_settings

get_settings.cache_clear()

from app.core.database import SessionLocal  # noqa: E402
from app.core.external import MOCK_SUBSCRIBE_LOG  # noqa: E402
from app.core.security import utc_now  # noqa: E402
from app.main import app  # noqa: E402
from app.models.commerce import CommissionLedger  # noqa: E402
from app.models.social import UserSubscribeQuota  # noqa: E402
from app.models.user import RealnameVerification, User, UserProfile  # noqa: E402
from app.services.commerce import month_range, previous_year_month, resolve_commission_tier  # noqa: E402

_seq = {"n": 300}


def next_phone() -> str:
    _seq["n"] += 1
    return f"136{_seq['n']:08d}"


def next_id_card() -> str:
    _seq["n"] += 1
    return f"3301061992{_seq['n']:08d}"[:18]


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def tiny_jpeg() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (80, 80), (210, 30, 40)).save(buf, format="JPEG", quality=85)
    return buf.getvalue()


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def admin_token(client: TestClient) -> str:
    res = client.post(
        "/api/v1/auth/login",
        json={"phone": "13800000000", "password": "Admin@123456", "agreed_terms": True},
    )
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def register(client: TestClient, *, gender: str = "female", nickname: str = "测试用户", invite_code: str | None = None, channel: str = "link"):
    payload = {
        "phone": next_phone(),
        "password": "Password123",
        "nickname": nickname,
        "gender": gender,
        "agreed_terms": True,
        "channel": channel,
    }
    if invite_code:
        payload["invite_code"] = invite_code
    res = client.post("/api/v1/auth/register", json=payload)
    assert res.status_code == 201, res.text
    data = res.json()
    return data["access_token"], data["user_id"]


def put_profile(client: TestClient, token: str, **overrides):
    body = {
        "birth_year": 1995,
        "height_cm": 170,
        "city": "杭州",
        "education": "本科",
        "occupation": "工程师",
        "income_range": "20-30万",
        "housing_status": "已购房",
        "car_status": "已购车",
        "bio": "认真找对象，期待稳定的长期关系。",
        "avatar_url": "/uploads/avatars/demo.jpg",
        "pref_age_min": 24,
        "pref_age_max": 35,
        "pref_height_min": 160,
        "pref_city": "杭州",
        "pref_education": "本科",
        "pref_desc": "三观合拍，愿意一起经营生活。",
    }
    body.update(overrides)
    res = client.put("/api/v1/profile/me", headers=auth(token), json=body)
    assert res.status_code == 200, res.text
    return res.json()


def approve_profile(client: TestClient, admin_token: str, user_id: int, action: str = "approved"):
    res = client.post(
        f"/api/admin/audits/profiles/{user_id}",
        headers=auth(admin_token),
        json={"action": action, "remark": "审核完成"},
    )
    assert res.status_code == 200, res.text
    return res.json()


def approve_realname(client: TestClient, admin_token: str, token: str, real_name: str, id_card: str | None = None, image_path: str = ""):
    res = client.post(
        "/api/v1/verification/realname",
        headers=auth(token),
        json={"real_name": real_name, "id_card": id_card or next_id_card(), "private_image_path": image_path},
    )
    assert res.status_code == 200, res.text
    rn_id = res.json()["id"]
    audit = client.post(
        f"/api/admin/audits/realnames/{rn_id}",
        headers=auth(admin_token),
        json={"action": "approved", "remark": "实名通过"},
    )
    assert audit.status_code == 200, audit.text
    return rn_id


def make_verified(client: TestClient, admin_token: str, gender: str, nickname: str):
    token, user_id = register(client, gender=gender, nickname=nickname)
    put_profile(client, token, city="杭州")
    approve_profile(client, admin_token, user_id)
    approve_realname(client, admin_token, token, nickname)
    return token, user_id


def put_config(client: TestClient, admin_token: str, configs: dict[str, str]):
    res = client.put("/api/admin/system-configs", headers=auth(admin_token), json={"configs": configs})
    assert res.status_code == 200, res.text
    return res.json()


def plan_by_code(client: TestClient, code: str) -> dict:
    items = client.get("/api/v1/store/plans").json()["items"]
    return next(item for item in items if item["code"] == code)


def pay_plan(client: TestClient, token: str, code: str) -> dict:
    plan = plan_by_code(client, code)
    created = client.post(
        "/api/v1/store/orders",
        headers=auth(token),
        json={"plan_id": plan["id"], "pay_channel": "mock"},
    )
    assert created.status_code == 200, created.text
    order_no = created.json()["order_no"]
    paid = client.post(f"/api/v1/store/orders/{order_no}/mock-pay", headers=auth(token))
    assert paid.status_code == 200, paid.text
    return paid.json()


def test_public_config_guest_recommend_and_promo(client: TestClient):
    assert client.get("/health").status_code == 200
    config = client.get("/api/v1/public/config")
    assert config.status_code == 200
    assert config.json()["audit_mode"] is False
    assert config.json()["user_service_agreement"]

    guest = client.get("/api/v1/discovery/recommend", params={"page_size": 50})
    assert guest.status_code == 200
    items = guest.json()["items"]
    assert guest.json()["guest"] is True
    assert items
    assert all(item["income_range"] == "" for item in items)
    assert all("income_range" in item["vip_locked_fields"] for item in items)
    lin = next((item for item in items if item["nickname"] == "林清浅"), None)
    if lin:
        assert len(lin["photos"]) == 1
        assert "photos" in lin["vip_locked_fields"]
        assert len(lin["bio"]) <= 60

    assert client.get("/api/v1/discovery/filter").status_code == 401
    assert client.get("/api/v1/users/1/profile").status_code == 401

    promo = client.get("/api/v1/public/promo-preview", params={"invite_code": "xx888888"})
    assert promo.status_code == 200, promo.text
    body = promo.json()
    assert body["invite_code"] == "XX888888"
    assert body["matchmaker"]["real_name"] == "王红梅"
    assert "XX888888" in body["h5_link"]
    assert body["url_link"] == "https://wxaurl.cn/mock/XX888888"
    assert body["qrcode_data_url"].startswith("data:image/png;base64,")
    assert body["guests"]
    assert all(guest_item["income_range"] == "" for guest_item in body["guests"])
    assert all("上海" not in (guest_item["city"] or "") for guest_item in body["guests"])
    assert client.get("/api/v1/public/promo-preview", params={"invite_code": "NOTEXIST"}).status_code == 404

    vip = client.get("/api/v1/vip/plans").json()["items"]
    assert {item["code"] for item in vip} == {"VIP_MONTH", "VIP_QUARTER", "SVIP_YEAR"}
    month = next(item for item in vip if item["code"] == "VIP_MONTH")
    assert month["price"] == pytest.approx(68)
    assert month["original_price"] == pytest.approx(98)
    assert month["daily_match_limit"] == 25
    assert month["duration_days"] == 30


def test_terms_wx_login_and_deactivate(client: TestClient):
    denied = client.post(
        "/api/v1/auth/register",
        json={"phone": next_phone(), "password": "Password123", "nickname": "未同意", "gender": "male", "agreed_terms": False},
    )
    assert denied.status_code == 400
    assert "协议" in denied.json()["detail"]

    denied_login = client.post(
        "/api/v1/auth/login",
        json={"phone": "13800000000", "password": "Admin@123456", "agreed_terms": False},
    )
    assert denied_login.status_code == 400

    token, user_id = register(client, gender="male", nickname="协议用户")
    me = client.get("/api/v1/auth/me", headers=auth(token)).json()
    assert me["bonus_match_quota"] == 3
    assert me["agreed_terms_at"]
    original_phone = me["phone"]

    wx_denied = client.post("/api/v1/auth/wx-login", json={"code": "wx_terms_demo", "agreed_terms": False})
    assert wx_denied.status_code == 400
    wx_new = client.post(
        "/api/v1/auth/wx-login",
        json={"code": "wx_terms_demo", "nickname": "微信新用户", "gender": "female", "agreed_terms": True},
    )
    assert wx_new.status_code == 200, wx_new.text
    assert wx_new.json()["is_new_user"] is True
    wx_again = client.post(
        "/api/v1/auth/wx-login",
        json={"code": "wx_terms_demo", "agreed_terms": True},
    )
    assert wx_again.status_code == 200
    assert wx_again.json()["is_new_user"] is False
    assert wx_again.json()["user_id"] == wx_new.json()["user_id"]

    bogus = register(client, gender="female", nickname="无效邀请码用户", invite_code="NOTEXIST")
    me_bogus = client.get("/api/v1/auth/me", headers=auth(bogus[0])).json()
    assert me_bogus["bound_inviter_matchmaker_id"] is None

    gone = client.post("/api/v1/auth/deactivate", headers=auth(token))
    assert gone.status_code == 200, gone.text
    assert client.get("/api/v1/profile/me", headers=auth(token)).status_code == 403
    relogin = client.post(
        "/api/v1/auth/login",
        json={"phone": original_phone, "password": "Password123", "agreed_terms": True},
    )
    assert relogin.status_code == 401
    db = SessionLocal()
    try:
        user = db.get(User, user_id)
        assert user is not None
        assert user.status == "deactivated"
        assert user.deactivated_at is not None
        assert user.phone != original_phone
        profile = db.query(UserProfile).filter(UserProfile.user_id == user_id).one()
        assert profile.nickname == "已注销用户"
        assert profile.bio == ""
        assert profile.profile_audit_status == "rejected"
    finally:
        db.close()

    guest = client.get("/api/v1/discovery/recommend", params={"page_size": 50})
    assert all(item["user_id"] != user_id for item in guest.json()["items"])


def test_pending_profile_snapshot_and_private_idcard(client: TestClient, admin_token: str):
    token, user_id = register(client, gender="female", nickname="原始昵称")
    viewer_token, _viewer_id = register(client, gender="male", nickname="旁观者")
    city = f"测城{user_id}"
    first = put_profile(client, token, city=city, nickname="原始昵称")
    assert first["profile_audit_status"] == "pending"
    hidden = client.get("/api/v1/discovery/filter", headers=auth(viewer_token), params={"city": city, "page_size": 20})
    assert hidden.status_code == 200
    assert all(item["user_id"] != user_id for item in hidden.json()["items"])

    approve_profile(client, admin_token, user_id)
    visible = client.get("/api/v1/discovery/filter", headers=auth(viewer_token), params={"city": city, "page_size": 20})
    assert any(item["user_id"] == user_id for item in visible.json()["items"])

    edited = put_profile(client, token, nickname="待审新昵称")
    assert edited["nickname"] == "原始昵称"
    assert edited["has_pending_edit"] is True
    assert edited["pending_profile"]["nickname"] == "待审新昵称"
    public = client.get(f"/api/v1/users/{user_id}/profile", headers=auth(viewer_token))
    assert public.status_code == 200
    assert public.json()["nickname"] == "原始昵称"

    pending_rows = client.get("/api/admin/audits/profiles", headers=auth(admin_token), params={"status": "pending"})
    row = next(item for item in pending_rows.json()["items"] if item["user_id"] == user_id)
    assert row["pending_profile"]["nickname"] == "待审新昵称"
    approve_profile(client, admin_token, user_id)
    public_after = client.get(f"/api/v1/users/{user_id}/profile", headers=auth(viewer_token)).json()
    assert public_after["nickname"] == "待审新昵称"

    original_bio = "认真找对象，期待稳定的长期关系。"
    put_profile(client, token, bio="这段修改不该直接生效")
    rejected = approve_profile(client, admin_token, user_id, action="rejected")
    assert rejected["has_pending_edit"] is False
    me = client.get("/api/v1/profile/me", headers=auth(token)).json()
    assert me["bio"] == original_bio
    assert me["nickname"] == "待审新昵称"
    assert me["has_pending_edit"] is False

    upload = client.post(
        "/api/v1/uploads/private-idcard",
        headers=auth(token),
        files={"file": ("id.jpg", tiny_jpeg(), "image/jpeg")},
    )
    assert upload.status_code == 200, upload.text
    relative = upload.json()["private_image_path"]
    assert relative.startswith("idcards/")
    assert not relative.startswith("/uploads")
    private_file = Path(os.environ["PRIVATE_UPLOAD_DIR"]) / relative
    assert private_file.exists()
    assert client.get(f"/uploads/{relative}").status_code == 404

    id_card = next_id_card()
    submit = client.post(
        "/api/v1/verification/realname",
        headers=auth(token),
        json={"real_name": "原始昵称", "id_card": id_card, "private_image_path": relative},
    )
    assert submit.status_code == 200, submit.text
    assert "****" in submit.json()["id_card_masked"] or "*" in submit.json()["id_card_masked"]
    rn_id = submit.json()["id"]

    other_token, _other_id = register(client, gender="male", nickname="同证用户")
    dup = client.post(
        "/api/v1/verification/realname",
        headers=auth(other_token),
        json={"real_name": "另一人", "id_card": id_card},
    )
    # 未审核通过前不拦截；审核通过后再提交同一证件应失败。
    assert dup.status_code == 200

    assert client.get(f"/api/admin/audits/realnames/{rn_id}/image").status_code == 401
    assert client.get(f"/api/admin/audits/realnames/{rn_id}/image", headers=auth(token)).status_code == 403
    image = client.get(f"/api/admin/audits/realnames/{rn_id}/image", headers=auth(admin_token))
    assert image.status_code == 200
    assert image.headers["content-type"].startswith("image/")
    assert image.content == private_file.read_bytes()

    audit = client.post(
        f"/api/admin/audits/realnames/{rn_id}",
        headers=auth(admin_token),
        json={"action": "approved", "remark": "证件清晰"},
    )
    assert audit.status_code == 200
    assert client.get("/api/v1/profile/me", headers=auth(token)).json()["is_realname_verified"] is True
    dup_after = client.post(
        "/api/v1/verification/realname",
        headers=auth(other_token),
        json={"real_name": "另一人", "id_card": id_card},
    )
    assert dup_after.status_code == 400
    assert "身份证" in dup_after.json()["detail"]

    deleted = client.delete(f"/api/admin/audits/realnames/{rn_id}/image", headers=auth(admin_token))
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True
    assert not private_file.exists()
    assert client.get(f"/api/admin/audits/realnames/{rn_id}/image", headers=auth(admin_token)).status_code == 404
    assert client.get("/api/v1/profile/me", headers=auth(token)).json()["is_realname_verified"] is True


def test_discovery_gate_for_unverified_user(client: TestClient, admin_token: str):
    token, user_id = register(client, gender="male", nickname="未实名男生")
    put_profile(client, token)
    approve_profile(client, admin_token, user_id)
    listed = client.get("/api/v1/discovery/recommend", headers=auth(token))
    assert listed.status_code == 200
    filtered = client.get(
        "/api/v1/discovery/filter",
        headers=auth(token),
        params={"gender": "female", "city": "杭州", "verified_only": True},
    )
    assert filtered.status_code == 200
    assert filtered.json()["items"]
    target_id = filtered.json()["items"][0]["user_id"]
    blocked = client.post(
        "/api/v1/matches/request",
        headers=auth(token),
        json={"to_user_id": target_id, "greeting": "还未实名先打个招呼"},
    )
    assert blocked.status_code == 403
    assert "实名" in blocked.json()["detail"]


def test_icebreaker_chat_subscribe_block_and_report(client: TestClient, admin_token: str):
    male_token, male_id = make_verified(client, admin_token, "male", "牵线男生")
    female_token, female_id = make_verified(client, admin_token, "female", "牵线女生")
    quota = client.get("/api/v1/matches/quota", headers=auth(male_token)).json()
    assert quota["daily_limit"] == 3
    assert quota["daily_remaining"] == 3
    assert quota["bonus_remaining"] == 3
    assert quota["next_consume_source"] == "daily"

    requested = client.post(
        "/api/v1/matches/request",
        headers=auth(male_token),
        json={"to_user_id": female_id, "greeting": "你好，同在杭州很开心认识你"},
    )
    assert requested.status_code == 200, requested.text
    body = requested.json()
    match_id = body["id"]
    conv_id = body["conversation_id"]
    assert body["conversation_status"] == "pending_reply"
    assert body["initiator_msg_count"] == 1
    summary = client.get("/api/v1/messages/summary", headers=auth(female_token)).json()
    assert summary["pending_matches"] >= 1
    history = client.get(f"/api/v1/chat/conversations/{conv_id}/messages", headers=auth(female_token)).json()
    assert any(item["content"] == "你好，同在杭州很开心认识你" for item in history["items"])
    after_one = client.get("/api/v1/matches/quota", headers=auth(male_token)).json()
    assert after_one["daily_used"] == 1
    assert after_one["bonus_remaining"] == 3

    second = client.post(
        f"/api/v1/chat/conversations/{conv_id}/messages",
        headers=auth(male_token),
        json={"msg_type": "text", "content": "第二条破冰"},
    )
    assert second.status_code == 200, second.text
    third = client.post(
        f"/api/v1/chat/conversations/{conv_id}/messages",
        headers=auth(male_token),
        json={"msg_type": "text", "content": "第三条不该成功"},
    )
    assert third.status_code == 403
    assert "2 条" in third.json()["detail"]

    with client.websocket_connect(f"/ws/chat?token={male_token}") as ws_limit:
        assert ws_limit.receive_json()["type"] == "connected"
        ws_limit.send_json(
            {
                "type": "send_message",
                "client_msg_id": "over-limit",
                "conversation_id": conv_id,
                "msg_type": "text",
                "content": "WS 第三条也不该成功",
            }
        )
        err_limit = ws_limit.receive_json()
        assert err_limit["type"] == "error"
        assert err_limit["data"]["code"] == 403

    pending_conv = client.get("/api/v1/chat/conversations", headers=auth(male_token)).json()["items"]
    mine = next(item for item in pending_conv if item["id"] == conv_id)
    assert mine["status"] == "pending_reply"
    assert mine["initiator_id"] == male_id
    assert mine["initiator_msg_count"] == 2

    replied = client.post(
        f"/api/v1/chat/conversations/{conv_id}/messages",
        headers=auth(female_token),
        json={"msg_type": "text", "content": "那我们聊聊吧"},
    )
    assert replied.status_code == 200, replied.text
    active = client.get("/api/v1/chat/conversations", headers=auth(female_token)).json()["items"]
    assert next(item for item in active if item["id"] == conv_id)["status"] == "active"
    sent = client.get("/api/v1/matches/sent", headers=auth(male_token)).json()["items"]
    assert next(item for item in sent if item["id"] == match_id)["status"] == "accepted"
    assert (
        client.post(
            f"/api/v1/chat/conversations/{conv_id}/messages",
            headers=auth(male_token),
            json={"msg_type": "text", "content": "畅聊后可以继续说"},
        ).status_code
        == 200
    )

    with (
        client.websocket_connect(f"/ws/chat?token={male_token}") as ws_male,
        client.websocket_connect(f"/ws/chat?token={female_token}") as ws_female,
    ):
        assert ws_male.receive_json()["type"] == "connected"
        assert ws_female.receive_json()["type"] == "connected"
        ws_male.send_json({"type": "ping"})
        assert ws_male.receive_json()["type"] == "pong"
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
        ws_male.send_json(
            {
                "type": "send_message",
                "client_msg_id": "c-bad",
                "conversation_id": conv_id,
                "msg_type": "text",
                "content": "带你一起做刷单赚钱",
            }
        )
        bad = ws_male.receive_json()
        assert bad["type"] == "error"
        assert bad["data"]["code"] == 400
        ws_female.send_json({"type": "mark_read", "conversation_id": conv_id})
        receipt = ws_male.receive_json()
        assert receipt["type"] == "read_receipt"
        assert receipt["data"]["reader_id"] == female_id

    hist = client.get(f"/api/v1/chat/conversations/{conv_id}/messages", headers=auth(female_token)).json()
    assert any(item["content"] == "周末西湖边喝咖啡吗？" and item["is_read"] is True for item in hist["items"])
    last_id = max(item["id"] for item in hist["items"])
    extra = client.post(
        f"/api/v1/chat/conversations/{conv_id}/messages",
        headers=auth(male_token),
        json={"msg_type": "text", "content": "增量同步这一条"},
    )
    assert extra.status_code == 200
    synced = client.get(
        f"/api/v1/chat/conversations/{conv_id}/messages",
        headers=auth(female_token),
        params={"after_id": last_id},
    ).json()["items"]
    assert synced
    assert all(item["id"] > last_id for item in synced)
    assert any(item["content"] == "增量同步这一条" for item in synced)

    granted = client.post(
        "/api/v1/notifications/subscribe-quota",
        headers=auth(female_token),
        json={"template_type": "offline_remind", "count": 3},
    )
    assert granted.status_code == 200
    assert granted.json()["remaining_count"] == 3
    with client.websocket_connect(f"/ws/chat?token={female_token}") as ws_online:
        assert ws_online.receive_json()["type"] == "connected"
        online_send = client.post(
            f"/api/v1/chat/conversations/{conv_id}/messages",
            headers=auth(male_token),
            json={"msg_type": "text", "content": "你在线时不推订阅"},
        )
        assert online_send.status_code == 200
        still = client.get("/api/v1/notifications/subscribe-quota", headers=auth(female_token)).json()["items"]
        assert next(item for item in still if item["template_type"] == "offline_remind")["remaining_count"] == 3

    MOCK_SUBSCRIBE_LOG.clear()
    offline_send = client.post(
        f"/api/v1/chat/conversations/{conv_id}/messages",
        headers=auth(male_token),
        json={"msg_type": "text", "content": "离线第一条提醒"},
    )
    assert offline_send.status_code == 200
    throttled = client.post(
        f"/api/v1/chat/conversations/{conv_id}/messages",
        headers=auth(male_token),
        json={"msg_type": "text", "content": "五分钟内合并"},
    )
    assert throttled.status_code == 200
    mid = client.get("/api/v1/notifications/subscribe-quota", headers=auth(female_token)).json()["items"]
    assert next(item for item in mid if item["template_type"] == "offline_remind")["remaining_count"] == 2
    db = SessionLocal()
    try:
        row = (
            db.query(UserSubscribeQuota)
            .filter(UserSubscribeQuota.user_id == female_id, UserSubscribeQuota.template_type == "offline_remind")
            .one()
        )
        row.last_pushed_at = utc_now() - timedelta(minutes=6)
        db.commit()
    finally:
        db.close()
    again = client.post(
        f"/api/v1/chat/conversations/{conv_id}/messages",
        headers=auth(male_token),
        json={"msg_type": "text", "content": "超过五分钟再次提醒"},
    )
    assert again.status_code == 200
    final_quota = client.get("/api/v1/notifications/subscribe-quota", headers=auth(female_token)).json()["items"]
    assert next(item for item in final_quota if item["template_type"] == "offline_remind")["remaining_count"] == 1
    assert len(MOCK_SUBSCRIBE_LOG) == 2
    notes = client.get("/api/v1/notifications", headers=auth(female_token), params={"category": "subscribe"}).json()
    assert any(item["title"] == "您收到一条新的牵线/聊天消息" for item in notes["items"])

    assert client.post(f"/api/v1/relations/follow/{female_id}", headers=auth(male_token)).status_code == 200
    assert client.post(f"/api/v1/relations/block/{female_id}", headers=auth(male_token)).status_code == 200
    blocked_send = client.post(
        f"/api/v1/chat/conversations/{conv_id}/messages",
        headers=auth(male_token),
        json={"msg_type": "text", "content": "拉黑后消息应被拒绝"},
    )
    assert blocked_send.status_code == 403
    rec = client.get("/api/v1/discovery/recommend", headers=auth(male_token), params={"page_size": 50}).json()["items"]
    assert all(item["user_id"] != female_id for item in rec)
    report = client.post(
        "/api/v1/reports",
        headers=auth(female_token),
        json={"target_user_id": male_id, "reason": "骚扰行为", "detail": "测试举报流程"},
    )
    assert report.status_code == 200
    handled = client.post(
        f"/api/admin/reports/{report.json()['id']}/handle",
        headers=auth(admin_token),
        json={"action": "resolved", "ban_target_user": False, "remark": "已警告处理"},
    )
    assert handled.status_code == 200
    assert client.delete(f"/api/v1/relations/block/{female_id}", headers=auth(male_token)).status_code == 200


def test_accept_and_reject_paths(client: TestClient, admin_token: str):
    male_token, male_id = make_verified(client, admin_token, "male", "同意男生")
    female_token, female_id = make_verified(client, admin_token, "female", "同意女生")
    requested = client.post(
        "/api/v1/matches/request",
        headers=auth(male_token),
        json={"to_user_id": female_id, "greeting": "想正式认识你"},
    ).json()
    accepted = client.post(
        f"/api/v1/matches/{requested['id']}/respond",
        headers=auth(female_token),
        json={"action": "accept"},
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["status"] == "accepted"
    assert accepted.json()["conversation_status"] == "active"
    conv_id = accepted.json()["conversation_id"]
    for text in ("畅聊一", "畅聊二", "畅聊三"):
        res = client.post(
            f"/api/v1/chat/conversations/{conv_id}/messages",
            headers=auth(male_token),
            json={"msg_type": "text", "content": text},
        )
        assert res.status_code == 200, res.text

    male2, _male2_id = make_verified(client, admin_token, "male", "被拒男生")
    female2, female2_id = make_verified(client, admin_token, "female", "拒绝女生")
    rejected_req = client.post(
        "/api/v1/matches/request",
        headers=auth(male2),
        json={"to_user_id": female2_id, "greeting": "你好呀"},
    )
    assert rejected_req.status_code == 200, rejected_req.text
    rejected = client.post(
        f"/api/v1/matches/{rejected_req.json()['id']}/respond",
        headers=auth(female2),
        json={"action": "reject"},
    )
    assert rejected.status_code == 200
    assert rejected.json()["conversation_status"] == "rejected"
    denied = client.post(
        f"/api/v1/chat/conversations/{rejected_req.json()['conversation_id']}/messages",
        headers=auth(male2),
        json={"msg_type": "text", "content": "拒绝后还想说"},
    )
    assert denied.status_code == 403
    assert "拒绝" in denied.json()["detail"]


def test_quota_daily_bonus_then_pack_fifo(client: TestClient, admin_token: str):
    male_token, male_id = make_verified(client, admin_token, "male", "额度男生")
    pack15 = pay_plan(client, male_token, "PACK_15")
    pack5 = pay_plan(client, male_token, "PACK_5")
    assert pack15["pack_remaining"] == 15
    assert pack5["pack_remaining"] == 5
    targets: list[int] = []
    for gender in ("female", "male"):
        found = client.get(
            "/api/v1/discovery/filter",
            headers=auth(male_token),
            params={"gender": gender, "page_size": 50},
        ).json()["items"]
        for item in found:
            if item["is_realname_verified"] and item["user_id"] != male_id and item["user_id"] not in targets:
                targets.append(item["user_id"])
    while len(targets) < 7:
        _token, uid = make_verified(client, admin_token, "female", f"额度对象{len(targets)}")
        targets.append(uid)

    for index, target_id in enumerate(targets[:7], start=1):
        res = client.post(
            "/api/v1/matches/request",
            headers=auth(male_token),
            json={"to_user_id": target_id, "greeting": f"第{index}次牵线"},
        )
        assert res.status_code == 200, res.text
        snap = client.get("/api/v1/matches/quota", headers=auth(male_token)).json()
        if index == 3:
            assert snap["daily_remaining"] == 0
            assert snap["bonus_remaining"] == 3
            assert snap["pack_remaining"] == 20
            assert snap["next_consume_source"] == "bonus"
        if index == 6:
            assert snap["bonus_remaining"] == 0
            assert snap["pack_remaining"] == 20
            assert snap["next_consume_source"] == "pack"

    final = client.get("/api/v1/matches/quota", headers=auth(male_token)).json()
    assert final["recent_consume_sources"] == ["daily", "daily", "daily", "bonus", "bonus", "bonus", "pack"]
    assert final["pack_remaining"] == 19
    by_order = {item["order_no"]: item["remaining_count"] for item in final["packs"]}
    assert by_order[pack5["order_no"]] == 4
    assert by_order[pack15["order_no"]] == 15


def test_store_commission_refund_withdrawal_and_vip_mask(client: TestClient, admin_token: str):
    store = client.get("/api/v1/store/plans").json()["items"]
    codes = {item["code"] for item in store}
    assert {"VIP_MONTH", "VIP_QUARTER", "SVIP_YEAR", "PACK_5", "PACK_15", "PACK_40"} <= codes
    prices = {item["code"]: item for item in store}
    assert prices["VIP_QUARTER"]["price"] == pytest.approx(168)
    assert prices["VIP_QUARTER"]["original_price"] == pytest.approx(294)
    assert prices["SVIP_YEAR"]["price"] == pytest.approx(498)
    assert prices["SVIP_YEAR"]["daily_match_limit"] == 50
    assert prices["SVIP_YEAR"]["duration_days"] == 365
    assert prices["PACK_5"]["price"] == pytest.approx(19.9)
    assert prices["PACK_5"]["pack_count"] == 5
    assert prices["PACK_15"]["price"] == pytest.approx(49)
    assert prices["PACK_15"]["duration_days"] == 90
    assert prices["PACK_40"]["price"] == pytest.approx(99)
    assert prices["PACK_40"]["pack_count"] == 40
    assert prices["PACK_40"]["duration_days"] == 180

    mm_token, mm_user_id = register(client, gender="female", nickname="金牌红娘李姐")
    applied = client.post(
        "/api/v1/matchmaker/apply",
        headers=auth(mm_token),
        json={"real_name": "李红梅", "wechat_id": "li_hongniang", "city": "杭州", "intro": "专注本地牵线"},
    )
    assert applied.status_code == 200, applied.text
    assert applied.json()["commission_rate"] == pytest.approx(0.1)
    mm_id = applied.json()["id"]
    invite_code = applied.json()["invite_code"]
    reviewed = client.post(
        f"/api/admin/matchmakers/{mm_id}/review",
        headers=auth(admin_token),
        json={"action": "approved", "level": 1, "commission_rate": "0.2000", "remark": "资质核验通过"},
    )
    assert reviewed.status_code == 200
    assert reviewed.json()["commission_rate"] == pytest.approx(0.2)
    promo = client.get("/api/v1/matchmaker/promo", headers=auth(mm_token))
    assert promo.status_code == 200
    assert invite_code in promo.json()["promo_link"]
    assert promo.json()["qrcode_data_url"].startswith("data:image/png;base64,")

    male_token, male_id = register(client, gender="male", nickname="付费男生", invite_code=invite_code, channel="qrcode")
    me = client.get("/api/v1/auth/me", headers=auth(male_token)).json()
    assert me["bound_inviter_matchmaker_id"] == mm_id
    invitees = client.get("/api/v1/matchmaker/invitees", headers=auth(mm_token)).json()["items"]
    bound = next(item for item in invitees if item["user_id"] == male_id)
    assert bound["channel"] == "qrcode"
    expire = datetime.fromisoformat(bound["expire_at"])
    bound_at = datetime.fromisoformat(bound["bound_at"])
    assert abs((expire - bound_at) - timedelta(days=90)) < timedelta(minutes=2)

    db = SessionLocal()
    try:
        lin = db.query(UserProfile).filter(UserProfile.nickname == "林清浅").one()
        lin_id = lin.user_id
    finally:
        db.close()
    masked = client.get(f"/api/v1/users/{lin_id}/profile", headers=auth(male_token))
    assert masked.status_code == 200
    masked_body = masked.json()
    assert masked_body["income_range"] == ""
    assert masked_body["occupation"] == ""
    assert masked_body["housing_status"] == ""
    assert masked_body["car_status"] == ""
    assert masked_body["pref_desc"] == ""
    assert masked_body["last_active_at"] is None
    assert len(masked_body["photos"]) == 1
    assert len(masked_body["bio"]) <= 60
    assert "income_range" in masked_body["vip_locked_fields"]

    put_config(client, admin_token, {"commission_freeze_days": "0"})
    try:
        before_pack = client.get("/api/admin/dashboard", headers=auth(admin_token)).json()
        pack_pay = pay_plan(client, male_token, "PACK_5")
        assert pack_pay["commission_generated"] is True
        assert pack_pay["commission_amount"] == pytest.approx(3.98)
        assert pack_pay["pack_remaining"] == 5
        after_pack = client.get("/api/admin/dashboard", headers=auth(admin_token)).json()
        assert after_pack["total_pack_revenue"] - before_pack["total_pack_revenue"] == pytest.approx(19.9)
        assert after_pack["total_commission"] - before_pack["total_commission"] == pytest.approx(3.98)
        refund_pack = client.post(
            f"/api/admin/orders/{pack_pay['order_no']}/refund",
            headers=auth(admin_token),
            json={"remark": "次卡退款"},
        )
        assert refund_pack.status_code == 200, refund_pack.text
        assert refund_pack.json()["pack_remaining"] == 0
        ledgers = client.get("/api/v1/matchmaker/commissions", headers=auth(mm_token)).json()["items"]
        assert next(item for item in ledgers if item["order_no"] == pack_pay["order_no"])["status"] == "reversed"
        quota = client.get("/api/v1/matches/quota", headers=auth(male_token)).json()
        assert quota["pack_remaining"] == 0
    finally:
        put_config(client, admin_token, {"commission_freeze_days": "7"})

    month = plan_by_code(client, "VIP_MONTH")
    month_order = client.post(
        "/api/v1/vip/orders",
        headers=auth(male_token),
        json={"plan_id": month["id"], "pay_channel": "mock"},
    )
    assert month_order.status_code == 200, month_order.text
    month_no = month_order.json()["order_no"]
    month_pay = client.post(f"/api/v1/vip/orders/{month_no}/mock-pay", headers=auth(male_token))
    assert month_pay.status_code == 200, month_pay.text
    assert month_pay.json()["commission_amount"] == pytest.approx(13.6)
    dup = client.post(f"/api/v1/vip/orders/{month_no}/mock-pay", headers=auth(male_token))
    assert dup.status_code == 200
    month_ledgers = [
        item
        for item in client.get("/api/v1/matchmaker/commissions", headers=auth(mm_token)).json()["items"]
        if item["order_no"] == month_no
    ]
    assert len(month_ledgers) == 1
    assert month_ledgers[0]["status"] == "frozen"
    opened = client.get(f"/api/v1/users/{lin_id}/profile", headers=auth(male_token)).json()
    assert opened["income_range"] == "20-30万"
    assert opened["occupation"] == "互联网产品经理"
    assert opened["pref_desc"]
    assert opened["last_active_at"]
    assert len(opened["photos"]) == 2
    assert len(opened["bio"]) > 60
    assert opened["vip_locked_fields"] == []
    assert client.get("/api/v1/matches/quota", headers=auth(male_token)).json()["daily_limit"] == 25
    assert client.get("/api/v1/auth/me", headers=auth(male_token)).json()["is_vip"] is True
    refund_month = client.post(
        f"/api/admin/orders/{month_no}/refund",
        headers=auth(admin_token),
        json={"remark": "会员退款"},
    )
    assert refund_month.status_code == 200, refund_month.text
    assert client.get("/api/v1/auth/me", headers=auth(male_token)).json()["is_vip"] is False
    masked_again = client.get(f"/api/v1/users/{lin_id}/profile", headers=auth(male_token)).json()
    assert masked_again["income_range"] == ""
    assert client.get("/api/v1/matches/quota", headers=auth(male_token)).json()["daily_limit"] == 3

    before_svip = client.get("/api/admin/dashboard", headers=auth(admin_token)).json()
    svip_pay = pay_plan(client, male_token, "SVIP_YEAR")
    assert svip_pay["commission_generated"] is True
    assert svip_pay["commission_amount"] == pytest.approx(99.6)
    dup_svip = client.post(f"/api/v1/store/orders/{svip_pay['order_no']}/mock-pay", headers=auth(male_token))
    assert dup_svip.status_code == 200
    svip_ledgers = [
        item
        for item in client.get("/api/v1/matchmaker/commissions", headers=auth(mm_token)).json()["items"]
        if item["order_no"] == svip_pay["order_no"]
    ]
    assert len(svip_ledgers) == 1
    after_svip = client.get("/api/admin/dashboard", headers=auth(admin_token)).json()
    assert after_svip["total_vip_revenue"] - before_svip["total_vip_revenue"] == pytest.approx(498)
    assert after_svip["total_commission"] - before_svip["total_commission"] == pytest.approx(99.6)
    progress = client.get("/api/v1/matchmaker/me", headers=auth(mm_token)).json()
    assert progress["commission_rate"] == pytest.approx(0.2)
    assert progress["current_month_sales"] == pytest.approx(498)
    assert progress["current_sales_tier_code"] == "T1"
    assert progress["next_tier_code"] == "T2"
    assert progress["next_tier_target_amount"] == pytest.approx(1000)
    assert progress["progress_percent"] == pytest.approx(49.8)
    assert client.get("/api/v1/matches/quota", headers=auth(male_token)).json()["daily_limit"] == 50
    full = client.get(f"/api/v1/users/{lin_id}/profile", headers=auth(male_token)).json()
    assert full["income_range"] == "20-30万"
    assert full["vip_locked_fields"] == []

    too_small = client.post(
        "/api/v1/matchmaker/withdrawals",
        headers=auth(mm_token),
        json={"amount": "10.00", "channel": "wechat", "account_info": "li_hongniang"},
    )
    assert too_small.status_code == 400
    assert "50" in too_small.json()["detail"]
    frozen_withdraw = client.post(
        "/api/v1/matchmaker/withdrawals",
        headers=auth(mm_token),
        json={"amount": "60.00", "channel": "wechat", "account_info": "li_hongniang"},
    )
    assert frozen_withdraw.status_code == 400
    assert "可提现" in frozen_withdraw.json()["detail"]

    settled = client.post("/api/admin/commissions/settle-all", headers=auth(admin_token))
    assert settled.status_code == 200
    assert settled.json()["settled_count"] >= 1
    summary = client.get("/api/v1/matchmaker/commissions", headers=auth(mm_token)).json()["summary"]
    assert summary["frozen_amount"] == pytest.approx(0)
    assert summary["withdrawable_amount"] == pytest.approx(99.6)

    below_min = client.post(
        "/api/v1/matchmaker/withdrawals",
        headers=auth(mm_token),
        json={"amount": "49.99", "channel": "wechat", "account_info": "li_hongniang"},
    )
    assert below_min.status_code == 400
    partial = client.post(
        "/api/v1/matchmaker/withdrawals",
        headers=auth(mm_token),
        json={"amount": "60.00", "channel": "wechat", "account_info": "li_hongniang", "receive_qr_url": "https://example.com/qr.png"},
    )
    assert partial.status_code == 200, partial.text
    partial_id = partial.json()["id"]
    locked = client.get("/api/v1/matchmaker/commissions", headers=auth(mm_token)).json()["summary"]
    assert locked["withdrawable_amount"] == pytest.approx(39.6)
    rejected = client.post(
        f"/api/admin/withdrawals/{partial_id}/review",
        headers=auth(admin_token),
        json={"action": "rejected", "remark": "收款信息有误"},
    )
    assert rejected.status_code == 200
    restored = client.get("/api/v1/matchmaker/commissions", headers=auth(mm_token)).json()["summary"]
    assert restored["withdrawable_amount"] == pytest.approx(99.6)

    full_wd = client.post(
        "/api/v1/matchmaker/withdrawals",
        headers=auth(mm_token),
        json={"amount": "99.60", "channel": "wechat", "account_info": "li_hongniang", "receive_qr_url": "https://example.com/qr.png"},
    )
    assert full_wd.status_code == 200, full_wd.text
    paid = client.post(
        f"/api/admin/withdrawals/{full_wd.json()['id']}/review",
        headers=auth(admin_token),
        json={"action": "paid", "remark": "已微信转账", "payout_proof_url": "https://example.com/proof.png"},
    )
    assert paid.status_code == 200, paid.text
    assert paid.json()["payout_proof_url"] == "https://example.com/proof.png"
    final_summary = client.get("/api/v1/matchmaker/commissions", headers=auth(mm_token)).json()["summary"]
    assert final_summary["withdrawable_amount"] == pytest.approx(0)
    assert final_summary["withdrawn_amount"] == pytest.approx(99.6)
    admin_wd = client.get("/api/admin/withdrawals", headers=auth(admin_token)).json()["items"]
    assert any(item["id"] == full_wd.json()["id"] and item["payout_proof_url"] == "https://example.com/proof.png" for item in admin_wd)

    outsider_token, _outsider_id = register(client, gender="female", nickname="无邀请购买")
    outsider_plan = plan_by_code(client, "PACK_15")
    outsider_order = client.post(
        "/api/v1/store/orders",
        headers=auth(outsider_token),
        json={"plan_id": outsider_plan["id"], "pay_channel": "wechat"},
    ).json()["order_no"]
    notified = client.post(
        "/api/v1/store/wechat-notify",
        json={"order_no": outsider_order, "wx_transaction_id": "WX_TEST_001"},
    )
    assert notified.status_code == 200, notified.text
    notified_again = client.post(
        "/api/v1/store/wechat-notify",
        json={"order_no": outsider_order, "wx_transaction_id": "WX_TEST_001_DUP"},
    )
    assert notified_again.status_code == 200
    outsider_quota = client.get("/api/v1/matches/quota", headers=auth(outsider_token)).json()
    assert outsider_quota["pack_remaining"] == 15
    assert sum(1 for item in outsider_quota["packs"] if item["order_no"] == outsider_order) == 1
    assert client.get("/api/admin/dashboard", headers=auth(male_token)).status_code == 403


def test_invite_protection_and_anti_cheat(client: TestClient, admin_token: str):
    mm1_token, mm1_user = register(client, gender="female", nickname="红娘甲")
    mm2_token, mm2_user = register(client, gender="female", nickname="红娘乙")
    approve_realname(client, admin_token, mm1_token, "红娘甲")
    mm1 = client.post(
        "/api/v1/matchmaker/apply",
        headers=auth(mm1_token),
        json={"real_name": "红娘甲", "wechat_id": "mm_jia", "city": "杭州", "intro": "甲"},
    ).json()
    mm2 = client.post(
        "/api/v1/matchmaker/apply",
        headers=auth(mm2_token),
        json={"real_name": "红娘乙", "wechat_id": "mm_yi", "city": "杭州", "intro": "乙"},
    ).json()
    for mm in (mm1, mm2):
        res = client.post(
            f"/api/admin/matchmakers/{mm['id']}/review",
            headers=auth(admin_token),
            json={"action": "approved", "level": 1, "commission_rate": "0.1000"},
        )
        assert res.status_code == 200, res.text

    self_bind = client.post(
        "/api/v1/matchmaker/bind-invite",
        headers=auth(mm1_token),
        json={"invite_code": mm1["invite_code"]},
    )
    assert self_bind.status_code == 400
    assert "自己" in self_bind.json()["detail"]

    buyer_token, buyer_id = register(client, gender="male", nickname="锁粉用户", invite_code=mm1["invite_code"], channel="h5")
    relation = client.get("/api/v1/auth/me", headers=auth(buyer_token)).json()
    assert relation["bound_inviter_matchmaker_id"] == mm1["id"]
    repeat = client.post(
        "/api/v1/matchmaker/bind-invite",
        headers=auth(buyer_token),
        json={"invite_code": mm2["invite_code"]},
    )
    assert repeat.status_code == 400

    fresh_token, fresh_id = register(client, gender="male", nickname="七天内补绑")
    bound = client.post(
        "/api/v1/matchmaker/bind-invite",
        headers=auth(fresh_token),
        json={"invite_code": mm1["invite_code"], "channel": "link"},
    )
    assert bound.status_code == 200, bound.text
    again = client.post(
        "/api/v1/matchmaker/bind-invite",
        headers=auth(fresh_token),
        json={"invite_code": mm2["invite_code"]},
    )
    assert again.status_code == 400

    late_token, late_id = register(client, gender="female", nickname="超期用户")
    db = SessionLocal()
    try:
        user = db.get(User, late_id)
        user.created_at = utc_now() - timedelta(days=8)
        db.commit()
    finally:
        db.close()
    late = client.post(
        "/api/v1/matchmaker/bind-invite",
        headers=auth(late_token),
        json={"invite_code": mm1["invite_code"]},
    )
    assert late.status_code == 400
    assert "7 天" in late.json()["detail"]

    paid_token, _paid_id = register(client, gender="male", nickname="已消费用户")
    pay_plan(client, paid_token, "PACK_5")
    paid_bind = client.post(
        "/api/v1/matchmaker/bind-invite",
        headers=auth(paid_token),
        json={"invite_code": mm1["invite_code"]},
    )
    assert paid_bind.status_code == 400
    assert "消费" in paid_bind.json()["detail"]

    cheat_token, cheat_id = make_verified(client, admin_token, "male", "同证套佣")
    db = SessionLocal()
    try:
        mm_hash = (
            db.query(RealnameVerification)
            .filter(RealnameVerification.user_id == mm1_user, RealnameVerification.status == "approved")
            .one()
            .id_card_hash
        )
        cheat_row = (
            db.query(RealnameVerification)
            .filter(RealnameVerification.user_id == cheat_id, RealnameVerification.status == "approved")
            .one()
        )
        cheat_row.id_card_hash = mm_hash
        db.commit()
    finally:
        db.close()
    cheat = client.post(
        "/api/v1/matchmaker/bind-invite",
        headers=auth(cheat_token),
        json={"invite_code": mm1["invite_code"]},
    )
    assert cheat.status_code == 400
    assert "实名" in cheat.json()["detail"] or "证件" in cheat.json()["detail"]

    rebound_token, rebound_id = register(client, gender="female", nickname="过期换绑", invite_code=mm1["invite_code"])
    db = SessionLocal()
    try:
        from app.models.commerce import InviteRelation

        rel = (
            db.query(InviteRelation)
            .filter(InviteRelation.invitee_user_id == rebound_id, InviteRelation.status == "active")
            .one()
        )
        rel.expire_at = utc_now() - timedelta(days=1)
        db.commit()
    finally:
        db.close()
    rebound = client.post(
        "/api/v1/matchmaker/bind-invite",
        headers=auth(rebound_token),
        json={"invite_code": mm2["invite_code"]},
    )
    assert rebound.status_code == 200, rebound.text
    assert rebound.json()["inviter_matchmaker_id"] == mm2["id"]
    old_customers = client.get("/api/v1/matchmaker/invitees", headers=auth(mm1_token)).json()["items"]
    assert next(item for item in old_customers if item["user_id"] == rebound_id)["protect_status"] == "expired"
    new_customers = client.get("/api/v1/matchmaker/invitees", headers=auth(mm2_token)).json()["items"]
    assert next(item for item in new_customers if item["user_id"] == rebound_id)["protect_status"] == "active"

    extend_token, extend_id = register(client, gender="male", nickname="顺延用户", invite_code=mm1["invite_code"])
    db = SessionLocal()
    try:
        from app.models.commerce import InviteRelation

        rel = (
            db.query(InviteRelation)
            .filter(InviteRelation.invitee_user_id == extend_id, InviteRelation.status == "active")
            .one()
        )
        rel.expire_at = utc_now() + timedelta(days=1)
        db.commit()
    finally:
        db.close()
    extended_pay = pay_plan(client, extend_token, "PACK_5")
    assert extended_pay["commission_generated"] is True
    me_extend = client.get("/api/v1/auth/me", headers=auth(extend_token)).json()
    new_expire = datetime.fromisoformat(me_extend["invite_expire_at"])
    assert abs((new_expire - utc_now()) - timedelta(days=90)) < timedelta(minutes=2)

    expired_token, expired_id = register(client, gender="female", nickname="过期不返佣", invite_code=mm2["invite_code"])
    db = SessionLocal()
    try:
        from app.models.commerce import InviteRelation

        rel = (
            db.query(InviteRelation)
            .filter(InviteRelation.invitee_user_id == expired_id, InviteRelation.status == "active")
            .one()
        )
        rel.expire_at = utc_now() - timedelta(hours=2)
        db.commit()
        stale_expire = rel.expire_at
    finally:
        db.close()
    missed = pay_plan(client, expired_token, "PACK_15")
    assert missed["commission_generated"] is False
    db = SessionLocal()
    try:
        from app.models.commerce import InviteRelation

        rel = db.query(InviteRelation).filter(InviteRelation.invitee_user_id == expired_id).order_by(InviteRelation.id.desc()).first()
        assert rel.expire_at <= utc_now()
        assert rel.expire_at == stale_expire
    finally:
        db.close()

    put_config(client, admin_token, {"invite_protect_days": "30"})
    try:
        short_token, short_id = register(client, gender="male", nickname="三十天保护", invite_code=mm2["invite_code"])
        short_me = client.get("/api/v1/auth/me", headers=auth(short_token)).json()
        short_expire = datetime.fromisoformat(short_me["invite_expire_at"])
        assert abs((short_expire - utc_now()) - timedelta(days=30)) < timedelta(minutes=2)
    finally:
        put_config(client, admin_token, {"invite_protect_days": "90"})
    assert short_id


def test_monthly_tiers_admin_plans_and_configs(client: TestClient, admin_token: str):
    tiers = client.get("/api/admin/commission-tiers", headers=auth(admin_token)).json()["items"]
    assert [item["tier_code"] for item in tiers] == ["T1", "T2", "T3", "T4", "T5"]
    db = SessionLocal()
    try:
        def rate_of(amount: str) -> Decimal:
            return Decimal(resolve_commission_tier(db, Decimal(amount)).commission_rate).quantize(Decimal("0.0001"))

        assert rate_of("0") == Decimal("0.1000")
        assert rate_of("999.99") == Decimal("0.1000")
        assert rate_of("1000") == Decimal("0.1500")
        assert rate_of("4999.99") == Decimal("0.1500")
        assert rate_of("5000") == Decimal("0.2000")
        assert rate_of("14999.99") == Decimal("0.2000")
        assert rate_of("15000") == Decimal("0.2500")
        assert rate_of("29999.99") == Decimal("0.2500")
        assert rate_of("30000") == Decimal("0.3000")
        assert rate_of("88000") == Decimal("0.3000")
    finally:
        db.close()

    t2 = next(item for item in tiers if item["tier_code"] == "T2")
    try:
        changed = client.put(
            f"/api/admin/commission-tiers/{t2['id']}",
            headers=auth(admin_token),
            json={"commission_rate": "0.1600"},
        )
        assert changed.status_code == 200
        db = SessionLocal()
        try:
            assert Decimal(resolve_commission_tier(db, Decimal("1000")).commission_rate).quantize(Decimal("0.0001")) == Decimal("0.1600")
        finally:
            db.close()
    finally:
        client.put(
            f"/api/admin/commission-tiers/{t2['id']}",
            headers=auth(admin_token),
            json={"commission_rate": "0.1500"},
        )

    mm_token, _mm_user = register(client, gender="female", nickname="月结红娘")
    applied = client.post(
        "/api/v1/matchmaker/apply",
        headers=auth(mm_token),
        json={"real_name": "月结红娘", "wechat_id": "mm_month", "city": "杭州", "intro": "月结"},
    ).json()
    review = client.post(
        f"/api/admin/matchmakers/{applied['id']}/review",
        headers=auth(admin_token),
        json={"action": "approved", "level": 1},
    )
    assert review.json()["commission_rate"] == pytest.approx(0.1)
    buyer_token, buyer_id = register(
        client, gender="male", nickname="月结客户", invite_code=applied["invite_code"]
    )
    pay_plan(client, buyer_token, "SVIP_YEAR")
    before = client.get("/api/v1/matchmaker/me", headers=auth(mm_token)).json()
    assert before["commission_rate"] == pytest.approx(0.1)
    assert before["current_month_sales"] == pytest.approx(498)
    assert before["progress_percent"] == pytest.approx(49.8)

    start, _end = month_range(previous_year_month())
    created = start + timedelta(days=2)
    db = SessionLocal()
    try:
        db.add(
            CommissionLedger(
                matchmaker_id=applied["id"],
                order_no=f"TIER6000{applied['id']}",
                order_type="vip",
                buyer_user_id=buyer_id,
                order_amount=Decimal("6000.00"),
                commission_rate=Decimal("0.1000"),
                commission_amount=Decimal("600.00"),
                level_type="direct",
                status="available",
                freeze_until=created,
                created_at=created,
            )
        )
        db.commit()
    finally:
        db.close()

    recalc = client.post("/api/admin/matchmakers/recalc-monthly", headers=auth(admin_token), json={})
    assert recalc.status_code == 200, recalc.text
    assert recalc.json()["year_month"] == previous_year_month()
    row = next(item for item in recalc.json()["items"] if item["matchmaker_id"] == applied["id"])
    assert row["valid_sales_amount"] == pytest.approx(6000)
    assert row["achieved_rate"] == pytest.approx(0.2)
    assert row["tier_code"] == "T3"
    after = client.get("/api/v1/matchmaker/me", headers=auth(mm_token)).json()
    assert after["commission_rate"] == pytest.approx(0.2)
    assert after["current_month_sales"] == pytest.approx(498)

    try:
        put_config(client, admin_token, {"audit_mode": "true", "min_withdrawal_amount": "80.00"})
        public = client.get("/api/v1/public/config").json()
        assert public["audit_mode"] is True
        assert public["min_withdrawal_amount"] == "80.00"
    finally:
        put_config(client, admin_token, {"audit_mode": "false", "min_withdrawal_amount": "50.00"})
    assert client.get("/api/v1/public/config").json()["audit_mode"] is False

    created_plan = client.post(
        "/api/admin/plans",
        headers=auth(admin_token),
        json={
            "code": "PACK_TEST",
            "name": "测试次卡",
            "plan_type": "match_pack",
            "price": "12.00",
            "original_price": "12.00",
            "duration_days": 15,
            "pack_count": 2,
            "benefits": ["测试"],
            "is_active": True,
            "sort_order": 99,
        },
    )
    assert created_plan.status_code == 200, created_plan.text
    plan_id = created_plan.json()["id"]
    try:
        updated = client.put(
            f"/api/admin/plans/{plan_id}",
            headers=auth(admin_token),
            json={"price": "15.50"},
        )
        assert updated.status_code == 200
        listed = client.get("/api/v1/store/plans").json()["items"]
        assert next(item for item in listed if item["code"] == "PACK_TEST")["price"] == pytest.approx(15.5)
    finally:
        client.put(
            f"/api/admin/plans/{plan_id}",
            headers=auth(admin_token),
            json={"is_active": False, "price": "12.00"},
        )
    listed_after = client.get("/api/v1/store/plans").json()["items"]
    assert all(item["code"] != "PACK_TEST" for item in listed_after)
    assert client.get("/api/admin/dashboard", headers=auth(admin_token)).status_code == 200
