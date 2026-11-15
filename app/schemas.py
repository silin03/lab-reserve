"""请求/响应模型与输入校验。"""
import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ResourceStatus = Literal["available", "maintenance", "disabled"]

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _validate_email(value: str) -> str:
    value = value.strip().lower()
    if not _EMAIL_RE.match(value):
        raise ValueError("邮箱格式不正确")
    return value


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    role: str


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=50)
    email: str = Field(max_length=120)
    password: str = Field(min_length=8, max_length=72)

    _email = field_validator("email")(_validate_email)

    @field_validator("password")
    @classmethod
    def password_strength(cls, value: str) -> str:
        if not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
            raise ValueError("密码需同时包含字母和数字")
        return value


class LoginIn(BaseModel):
    email: str = Field(max_length=120)
    password: str

    _email = field_validator("email")(_validate_email)


class ResourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str
    location: str
    capacity: int
    description: str
    status: str


class ResourceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    category: str = Field(min_length=1, max_length=40)
    location: str = Field(min_length=1, max_length=80)
    capacity: int = Field(default=1, ge=1, le=100)
    description: str = Field(default="", max_length=500)
    status: ResourceStatus = "available"


class ResourceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    category: str | None = Field(default=None, min_length=1, max_length=40)
    location: str | None = Field(default=None, min_length=1, max_length=80)
    capacity: int | None = Field(default=None, ge=1, le=100)
    description: str | None = Field(default=None, max_length=500)
    status: ResourceStatus | None = None


class ReservationCreate(BaseModel):
    resource_id: int
    start_time: datetime
    end_time: datetime
    purpose: str = Field(min_length=2, max_length=200)


class ReservationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    resource_id: int
    start_time: datetime
    end_time: datetime
    purpose: str
    status: str
    review_note: str
    created_at: datetime
    resource: ResourceOut
    user: UserOut


class ReviewIn(BaseModel):
    note: str = Field(default="", max_length=200)


class AvailabilitySlot(BaseModel):
    start_time: datetime
    end_time: datetime
    status: str


class StatsOut(BaseModel):
    pending_count: int
    today_reservations: int
    total_reservations: int
    active_resources: int
    total_resources: int
    approval_rate: float
    top_resources: list[dict]


class MessageOut(BaseModel):
    message: str
