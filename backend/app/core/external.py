import base64
import hashlib
import io
import re
from dataclasses import dataclass

import httpx
import qrcode

from app.core.config import get_settings

SENSITIVE_WORDS = (
    "赌博",
    "色情",
    "诈骗",
    "刷单",
    "代孕",
    "裸聊",
    "杀猪盘",
    "办假证",
)

ID_CARD_PATTERN = re.compile(r"^[1-9]\d{5}(19|20)\d{2}(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])\d{3}[\dXx]$")


@dataclass
class ContentSafetyResult:
    passed: bool
    reason: str = ""


def check_text_safety(text: str) -> ContentSafetyResult:
    if not text:
        return ContentSafetyResult(passed=True)
    lowered = text.lower()
    for word in SENSITIVE_WORDS:
        if word in lowered:
            return ContentSafetyResult(passed=False, reason=f"包含敏感违规词：{word}")
    return ContentSafetyResult(passed=True)


def msg_sec_check(text: str) -> ContentSafetyResult:
    """文本安全适配层。Mock 或未配置微信时走本地敏感词，正式环境可切换 msgSecCheck。"""
    return check_text_safety(text)


def check_image_safety(_filename: str) -> ContentSafetyResult:
    """图片安全适配层。Mock 模式下默认通过，正式环境对接 mediaCheckAsync。"""
    return ContentSafetyResult(passed=True)


MOCK_SUBSCRIBE_LOG: list[dict] = []


def build_miniprogram_url_link(invite_code: str) -> str:
    """生成拉起小程序的 URL Link。Mock 模式返回可断言的稳定地址。"""
    code = invite_code.strip().upper()
    return f"https://wxaurl.cn/mock/{code}"


def push_subscribe_message(*, openid: str, template_type: str, page: str, data: dict) -> dict:
    """微信一次性订阅消息适配层。Mock 模式写入内存日志，不请求外网。"""
    settings = get_settings()
    record = {
        "openid": openid,
        "template_type": template_type,
        "page": page,
        "data": data,
        "mocked": bool(settings.MOCK_EXTERNAL_SERVICES or not settings.WECHAT_APPID),
    }
    if record["mocked"]:
        MOCK_SUBSCRIBE_LOG.append(record)
        return record
    return record


def validate_cn_id_card(id_card: str) -> bool:
    cleaned = id_card.strip().upper()
    if not ID_CARD_PATTERN.match(cleaned):
        return False
    weights = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
    check_map = "10X98765432"
    total = sum(int(cleaned[i]) * weights[i] for i in range(17))
    return check_map[total % 11] == cleaned[17]


async def exchange_wx_code(code: str) -> tuple[str, str | None]:
    """将小程序 wx.login() 的 code 换取 openid / unionid；Mock 模式下自动生成确定性 openid。"""
    settings = get_settings()
    if settings.MOCK_EXTERNAL_SERVICES or not settings.WECHAT_APPID or not settings.WECHAT_APPSECRET:
        digest = hashlib.sha256(f"mock_wx:{code}".encode("utf-8")).hexdigest()[:24]
        return f"mock_openid_{digest}", None

    url = "https://api.weixin.qq.com/sns/jscode2session"
    params = {
        "appid": settings.WECHAT_APPID,
        "secret": settings.WECHAT_APPSECRET,
        "js_code": code,
        "grant_type": "authorization_code",
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(url, params=params)
        data = resp.json()
    if "openid" not in data:
        raise ValueError(data.get("errmsg", "微信登录换取 openid 失败"))
    return data["openid"], data.get("unionid")


def generate_qr_data_url(content: str) -> str:
    """生成推广二维码 PNG Data URL（上线后可按配置替换为微信 wxacode.getUnlimited）。"""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(content)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#1f2937", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"
