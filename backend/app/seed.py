import json
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password, utc_now
from app.models.commerce import CommissionTierConfig, Matchmaker, ProductPlan, SystemConfig
from app.models.user import User, UserProfile
from app.services.common import calc_profile_completeness, set_config_value

LIN_BIO = (
    "喜欢摄影、爬山和做手冲咖啡，周末常去西湖边散步。"
    "期待遇见情绪稳定、三观合拍、愿意一起认真经营生活的另一半。"
    "希望未来可以一起旅行、做饭、养猫，把日子过得温暖而踏实。"
)


def ensure_base_seed(db: Session) -> None:
    """初始化管理员、6 款商品、5 档阶梯与系统配置（幂等）。"""
    settings = get_settings()
    now = utc_now()

    admin = db.query(User).filter(User.phone == settings.DEFAULT_ADMIN_PHONE).first()
    if not admin:
        admin = User(
            phone=settings.DEFAULT_ADMIN_PHONE,
            password_hash=hash_password(settings.DEFAULT_ADMIN_PASSWORD),
            role="admin",
            status="active",
            bonus_match_quota=0,
            agreed_terms_at=now,
        )
        db.add(admin)
        db.flush()
        db.add(
            UserProfile(
                user_id=admin.id,
                nickname="平台管理员",
                gender="female",
                city="杭州",
                profile_audit_status="approved",
                is_realname_verified=True,
                completeness_score=100,
            )
        )

    default_plans = [
        {
            "code": "VIP_MONTH",
            "name": "月度 VIP 会员",
            "plan_type": "vip",
            "vip_level": 1,
            "duration_days": 30,
            "price": Decimal("68.00"),
            "original_price": Decimal("98.00"),
            "daily_match_limit": 25,
            "pack_count": 0,
            "benefits": ["每日 25 次主动牵线", "解锁完整资料", "VIP 尊贵标识", "推荐靠前曝光"],
            "sort_order": 1,
        },
        {
            "code": "VIP_QUARTER",
            "name": "季度 VIP 会员",
            "plan_type": "vip",
            "vip_level": 1,
            "duration_days": 90,
            "price": Decimal("168.00"),
            "original_price": Decimal("294.00"),
            "daily_match_limit": 25,
            "pack_count": 0,
            "benefits": ["含月卡全部特权", "每日 25 次主动牵线", "红娘牵线优先响应"],
            "sort_order": 2,
        },
        {
            "code": "SVIP_YEAR",
            "name": "年度尊享 SVIP",
            "plan_type": "vip",
            "vip_level": 2,
            "duration_days": 365,
            "price": Decimal("498.00"),
            "original_price": Decimal("998.00"),
            "daily_match_limit": 50,
            "pack_count": 0,
            "benefits": ["含季卡全部特权", "每日 50 次主动牵线", "线下活动优先名额"],
            "sort_order": 3,
        },
        {
            "code": "PACK_5",
            "name": "破冰体验次卡",
            "plan_type": "match_pack",
            "vip_level": 0,
            "duration_days": 30,
            "price": Decimal("19.90"),
            "original_price": Decimal("19.90"),
            "daily_match_limit": 0,
            "pack_count": 5,
            "benefits": ["5 次牵线", "30 天有效", "适合首单体验"],
            "sort_order": 4,
        },
        {
            "code": "PACK_15",
            "name": "缘分畅聊次卡",
            "plan_type": "match_pack",
            "vip_level": 0,
            "duration_days": 90,
            "price": Decimal("49.00"),
            "original_price": Decimal("49.00"),
            "daily_match_limit": 0,
            "pack_count": 15,
            "benefits": ["15 次牵线", "90 天有效"],
            "sort_order": 5,
        },
        {
            "code": "PACK_40",
            "name": "尊享多次卡",
            "plan_type": "match_pack",
            "vip_level": 0,
            "duration_days": 180,
            "price": Decimal("99.00"),
            "original_price": Decimal("99.00"),
            "daily_match_limit": 0,
            "pack_count": 40,
            "benefits": ["40 次牵线", "180 天有效"],
            "sort_order": 6,
        },
    ]
    for item in default_plans:
        exists = db.query(ProductPlan).filter(ProductPlan.code == item["code"]).first()
        if exists:
            continue
        db.add(
            ProductPlan(
                code=item["code"],
                name=item["name"],
                plan_type=item["plan_type"],
                vip_level=item["vip_level"],
                duration_days=item["duration_days"],
                price=item["price"],
                original_price=item["original_price"],
                daily_match_limit=item["daily_match_limit"],
                pack_count=item["pack_count"],
                benefits_json=json.dumps(item["benefits"], ensure_ascii=False),
                is_active=True,
                sort_order=item["sort_order"],
            )
        )

    default_tiers = [
        ("T1", Decimal("0.00"), Decimal("999.99"), Decimal("0.1000"), 1),
        ("T2", Decimal("1000.00"), Decimal("4999.99"), Decimal("0.1500"), 2),
        ("T3", Decimal("5000.00"), Decimal("14999.99"), Decimal("0.2000"), 3),
        ("T4", Decimal("15000.00"), Decimal("29999.99"), Decimal("0.2500"), 4),
        ("T5", Decimal("30000.00"), None, Decimal("0.3000"), 5),
    ]
    for code, min_amount, max_amount, rate, sort_order in default_tiers:
        exists = db.query(CommissionTierConfig).filter(CommissionTierConfig.tier_code == code).first()
        if exists:
            continue
        db.add(
            CommissionTierConfig(
                tier_code=code,
                min_amount=min_amount,
                max_amount=max_amount,
                commission_rate=rate,
                sort_order=sort_order,
            )
        )

    default_configs = {
        "audit_mode": "false",
        "commission_freeze_days": "7",
        "min_withdrawal_amount": "50.00",
        "invite_protect_days": "90",
        "user_service_agreement": "欢迎使用喜+喜。注册或登录即表示你已阅读并同意本用户服务协议。",
        "privacy_policy": "我们仅在婚恋匹配、实名审核与红娘服务所必需的范围内处理你的个人信息。",
    }
    for key, value in default_configs.items():
        if not db.query(SystemConfig).filter(SystemConfig.key == key).first():
            set_config_value(db, key, value)

    db.commit()


def seed_demo_data(db: Session) -> None:
    """灌入同城演示嘉宾与认证红娘，便于直接体验一期全流程。"""
    ensure_base_seed(db)
    now = utc_now()
    demo_users = [
        {
            "phone": "13900000001",
            "nickname": "林清浅",
            "gender": "female",
            "birth_year": 1996,
            "height_cm": 165,
            "city": "杭州",
            "district": "西湖区",
            "education": "硕士",
            "occupation": "互联网产品经理",
            "income_range": "20-30万",
            "housing_status": "已购房",
            "car_status": "已购车",
            "bio": LIN_BIO,
            "photos": ["/uploads/photos/lin_1.jpg", "/uploads/photos/lin_2.jpg"],
            "pref_age_min": 27,
            "pref_age_max": 36,
            "pref_height_min": 173,
            "pref_city": "杭州",
            "pref_education": "本科",
            "pref_desc": "真诚有责任心，计划 1-2 年内结婚。",
            "verified": True,
        },
        {
            "phone": "13900000002",
            "nickname": "周明远",
            "gender": "male",
            "birth_year": 1994,
            "height_cm": 178,
            "city": "杭州",
            "district": "滨江区",
            "education": "本科",
            "occupation": "算法工程师",
            "income_range": "30-50万",
            "housing_status": "已购房",
            "car_status": "已购车",
            "bio": "作息规律，热爱跑步和烹饪，周末常去周边自驾，认真找结婚对象。",
            "pref_age_min": 24,
            "pref_age_max": 33,
            "pref_height_min": 158,
            "pref_city": "杭州",
            "pref_education": "本科",
            "pref_desc": "善良开朗，愿意一起经营小家庭。",
            "verified": True,
        },
        {
            "phone": "13900000003",
            "nickname": "苏婉清",
            "gender": "female",
            "birth_year": 1998,
            "height_cm": 168,
            "city": "上海",
            "district": "徐汇区",
            "education": "本科",
            "occupation": "UI 设计师",
            "income_range": "15-20万",
            "housing_status": "租房",
            "car_status": "未购车",
            "bio": "爱逛展、看话剧，养了一只布偶猫，希望遇到幽默温柔的你。",
            "pref_age_min": 26,
            "pref_age_max": 35,
            "pref_height_min": 175,
            "pref_city": "上海",
            "pref_education": "本科",
            "pref_desc": "有上进心、尊重彼此空间。",
            "verified": True,
        },
        {
            "phone": "13900000004",
            "nickname": "陈致远",
            "gender": "male",
            "birth_year": 1992,
            "height_cm": 181,
            "city": "上海",
            "district": "浦东新区",
            "education": "硕士",
            "occupation": "金融分析师",
            "income_range": "50万以上",
            "housing_status": "已购房",
            "car_status": "已购车",
            "bio": "踏实稳重，喜欢羽毛球和旅行，希望早日遇见携手余生的人。",
            "pref_age_min": 24,
            "pref_age_max": 34,
            "pref_height_min": 160,
            "pref_city": "上海",
            "pref_education": "本科",
            "pref_desc": "乐观真诚，孝顺父母。",
            "verified": True,
        },
        {
            "phone": "13900000005",
            "nickname": "王红梅·金牌红娘",
            "gender": "female",
            "birth_year": 1988,
            "height_cm": 163,
            "city": "杭州",
            "district": "拱墅区",
            "education": "本科",
            "occupation": "婚恋顾问",
            "income_range": "20-30万",
            "housing_status": "已购房",
            "car_status": "已购车",
            "bio": "从业 5 年热心红娘，已促成 30+ 对新人步入婚姻殿堂。",
            "pref_age_min": 25,
            "pref_age_max": 40,
            "pref_height_min": 165,
            "pref_city": "杭州",
            "pref_education": "本科",
            "pref_desc": "欢迎单身朋友联系牵线。",
            "verified": True,
            "is_demo_matchmaker": True,
        },
    ]

    for item in demo_users:
        user = db.query(User).filter(User.phone == item["phone"]).first()
        if not user:
            user = User(
                phone=item["phone"],
                password_hash=hash_password("Demo@123456"),
                role="user",
                status="active",
                bonus_match_quota=3,
                agreed_terms_at=now,
            )
            db.add(user)
            db.flush()
            profile = UserProfile(
                user_id=user.id,
                nickname=item["nickname"],
                gender=item["gender"],
                birth_year=item["birth_year"],
                height_cm=item["height_cm"],
                city=item["city"],
                district=item["district"],
                education=item["education"],
                occupation=item["occupation"],
                income_range=item["income_range"],
                housing_status=item["housing_status"],
                car_status=item["car_status"],
                bio=item["bio"],
                photos_json=json.dumps(item.get("photos") or [], ensure_ascii=False),
                pref_age_min=item["pref_age_min"],
                pref_age_max=item["pref_age_max"],
                pref_height_min=item["pref_height_min"],
                pref_city=item["pref_city"],
                pref_education=item["pref_education"],
                pref_desc=item["pref_desc"],
                profile_audit_status="approved",
                is_realname_verified=item["verified"],
            )
            profile.completeness_score = calc_profile_completeness(profile)
            db.add(profile)

        if item.get("is_demo_matchmaker"):
            mm = db.query(Matchmaker).filter(Matchmaker.user_id == user.id).first()
            if not mm:
                db.add(
                    Matchmaker(
                        user_id=user.id,
                        invite_code="XX888888",
                        level=1,
                        commission_rate=Decimal("0.1000"),
                        status="approved",
                        real_name="王红梅",
                        wechat_id="hongniang_wang",
                        city="杭州",
                        intro="专注杭州本地优质单身牵线服务",
                        approved_at=now,
                    )
                )
    db.commit()


if __name__ == "__main__":
    import app.models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    try:
        seed_demo_data(session)
        print("Demo seed completed successfully.")
    finally:
        session.close()
