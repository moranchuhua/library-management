"""JWT 认证及服务端角色校验。"""

from datetime import datetime, timedelta, timezone
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from .config import settings
from .database import get_db
from .models import User

bearer = HTTPBearer(auto_error=False)


def create_token(user: User):
    """生成有过期时间的登录凭证，角色仍从数据库实时读取。"""
    return jwt.encode({"sub": str(user.id), "exp": datetime.now(timezone.utc) + timedelta(hours=settings.jwt_expire_hours)}, settings.jwt_secret, algorithm="HS256")


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)):
    """验证令牌、账号是否存在，以及当前是否被停用。"""
    try:
        if not credentials:
            raise ValueError()
        payload = jwt.decode(credentials.credentials, settings.jwt_secret, algorithms=["HS256"])
        user = db.get(User, int(payload["sub"]))
        if user is None or not user.active:
            raise ValueError()
        return user
    except (jwt.PyJWTError, ValueError, KeyError, TypeError):
        raise HTTPException(401, "登录已失效，请重新登录")


def admin_user(user: User = Depends(current_user)):
    """限制仅管理员可以调用接口。"""
    if user.role != "admin":
        raise HTTPException(403, "此操作需要管理员权限")
    return user


def user_data(user: User):
    """返回可公开的账号资料，始终排除密码。"""
    return {key: getattr(user, key) for key in ("id", "username", "name", "role", "phone", "email", "active", "created_at")}
