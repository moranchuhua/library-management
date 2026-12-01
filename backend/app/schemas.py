"""请求结构负责字段类型、长度和基础业务参数验证。"""

from datetime import date
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator


class InputModel(BaseModel):
    """禁止额外字段，统一去除文本字段两侧空白。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class LoginInput(InputModel):
    """登录账号和密码。"""

    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=128)


class ProfileInput(InputModel):
    """可由本人修改的资料。"""

    name: str = Field(min_length=1, max_length=50)
    phone: str = Field(default="", max_length=30)
    email: str = Field(default="", max_length=100)


class UserInput(ProfileInput):
    """管理员创建或编辑读者使用的字段。"""

    username: str = Field(min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_]+$")
    active: bool = True


class PasswordInput(InputModel):
    """修改密码时必须验证原密码。"""

    old_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=6, max_length=128)


class CategoryInput(InputModel):
    """分类名称和说明。"""

    name: str = Field(min_length=1, max_length=50)
    description: str = Field(default="", max_length=255)


class BookInput(InputModel):
    """图书可编辑字段，可借库存由服务端计算。"""

    title: str = Field(min_length=1, max_length=200)
    isbn: str = Field(min_length=1, max_length=30)
    author: str = Field(min_length=1, max_length=100)
    publisher: str = Field(default="", max_length=100)
    publish_date: date | None = None
    category_id: int = Field(gt=0)
    cover: str = Field(default="", max_length=255)
    description: str = Field(default="", max_length=10000)
    total_copies: int = Field(default=1, ge=1, le=10000)
    active: bool = True

    @field_validator("cover")
    @classmethod
    def validate_cover(cls, value):
        """封面仅允许系统上传路径或 ISBN 书目封面路径。"""
        import re
        if value and not re.fullmatch(r"/uploads/(?:[a-f0-9]{32}\.(?:jpg|png|webp)|book-covers/[0-9]{13}\.jpg)", value):
            raise ValueError("封面必须使用系统上传或馆藏书目封面路径")
        return value


class LoanInput(InputModel):
    """读者提交借阅申请。"""

    book_id: int = Field(gt=0)


class LoanAction(InputModel):
    """执行审批、取消或归还操作。"""

    action: Literal["approve", "reject", "cancel", "return"]
    reason: str = Field(default="", max_length=255)
