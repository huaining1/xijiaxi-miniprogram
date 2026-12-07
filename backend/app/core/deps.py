from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_access_token, utc_now
from app.models.commerce import Matchmaker
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)


def _resolve_user(
    credentials: HTTPAuthorizationCredentials | None,
    db: Session,
    *,
    required: bool,
) -> User | None:
    if credentials is None or not credentials.credentials:
        if required:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="未登录或登录已失效")
        return None

    payload = decode_access_token(credentials.credentials)
    if not payload or "sub" not in payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="登录凭证无效或已过期")

    user = db.get(User, int(payload["sub"]))
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户不存在")
    if user.status == "deactivated":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="账号已注销")
    if user.status != "active":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="账号已被禁用，请联系客服")

    user.last_active_at = utc_now()
    db.commit()
    return user


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    user = _resolve_user(credentials, db, required=True)
    assert user is not None
    return user


def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    return _resolve_user(credentials, db, required=False)


def get_current_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="需要管理员权限")
    return current_user


def get_approved_matchmaker(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Matchmaker:
    mm = db.query(Matchmaker).filter(Matchmaker.user_id == current_user.id).first()
    if not mm or mm.status != "approved":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="您尚未通过红娘入驻审核")
    return mm
