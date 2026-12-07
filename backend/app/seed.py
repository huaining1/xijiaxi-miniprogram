import json
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password, utc_now
from app.models.commerce import Matchmaker, VipPlan
from app.models.user import User, UserProfile
from app.services.common import calc_profile_completeness


def ensure_base_seed(db: Session) -> None:
    """初始化管理员账号与默认 VIP 套餐（幂等，可重复执行）。"""
    settings = get_settings()

    admin = db.query(User).filter(User.phone == settings.DEFAULT_ADMIN_PHONE).first()
    if not admin:
        admin = User(
            phone=settings.DEFAULT_ADMIN_PHONE,
            password_hash=hash_password(settings.DEFAULT_ADMIN_PASSWORD),
            role="admin",
            status="active",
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
            "vip_level": 1,
            "duration_days": 30,
            "price": Decimal("99.00"),
            "original_price": Decimal("158.00"),
            "daily_match_limit": 30,
            "benefits": ["每日 30 次主动牵线", "VIP 尊贵标识", "优先展示在智能推荐流"],
            "sort_order": 1,
        },
        {
            "code": "VIP_QUARTER",
            "name": "季度 VIP 会员",
            "vip_level": 1,
            "duration_days": 90,
            "price": Decimal("239.00"),
            "original_price": Decimal("399.00"),
            "daily_match_limit": 30,
            "benefits": ["每日 30 次主动牵线", "VIP 尊贵标识", "红娘牵线优先响应", "省 160 元"],
            "sort_order": 2,
        },
        {
            "code": "SVIP_YEAR",
            "name": "年度尊享 SVIP",
            "vip_level": 2,
            "duration_days": 365,
            "price": Decimal("699.00"),
            "original_price": Decimal("1299.00"),
            "daily_match_limit": 50,
            "benefits": ["全年无限次畅聊", "每日 50 次主动牵线", "专属红娘 1v1 咨询优先", "线下活动优先名额"],
            "sort_order": 3,
        },
    ]

    for item in default_plans:
        exists = db.query(VipPlan).filter(VipPlan.code == item["code"]).first()
        if not exists:
            db.add(
                VipPlan(
                    code=item["code"],
                    name=item["name"],
                    vip_level=item["vip_level"],
                    duration_days=item["duration_days"],
                    price=item["price"],
                    original_price=item["original_price"],
                    daily_match_limit=item["daily_match_limit"],
                    benefits_json=json.dumps(item["benefits"], ensure_ascii=False),
                    is_active=True,
                    sort_order=item["sort_order"],
                )
            )
    db.commit()


def seed_demo_data(db: Session) -> None:
    """灌入开发演示数据（单身嘉宾 + 认证红娘），便于直接体验一期全流程。"""
    ensure_base_seed(db)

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
            "bio": "喜欢摄影、爬山和做手冲咖啡，期待遇见情绪稳定、三观合拍的另一半。",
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
            "pref_desc": "欢迎单身朋友联系牵线～",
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
                        commission_rate=Decimal("0.2000"),
                        status="approved",
                        real_name="王红梅",
                        wechat_id="hongniang_wang",
                        city="杭州",
                        intro="专注杭州本地优质单身牵线服务",
                        approved_at=utc_now(),
                    )
                )
    db.commit()


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    try:
        seed_demo_data(session)
        print("Demo seed completed successfully.")
    finally:
        session.close()
