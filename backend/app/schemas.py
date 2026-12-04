"""Pydantic схемалары: API қабылдайтын және қайтаратын деректердің пішіні."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class RegisterIn(BaseModel):
    """Тіркелу сұранысы."""

    full_name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    # Тіркелу арқылы admin болу мүмкін емес — әкімшіні тек init_db.py жасайды
    role: Literal["teacher", "student"] = "student"

    @field_validator("full_name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Аты-жөні тым қысқа")
        return value


class LoginIn(BaseModel):
    """Кіру сұранысы."""

    email: EmailStr
    password: str


class UserOut(BaseModel):
    """Клиентке қайтарылатын пайдаланушы мәліметі (құпиясөзсіз)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    role: str
    phone: str | None = None
    department: str | None = None
    created_at: datetime


class ProfileIn(BaseModel):
    """Профильді өзгерту."""

    full_name: str = Field(min_length=2, max_length=100)
    phone: str | None = Field(default=None, max_length=20, pattern=r"^[+\d\s()\-]*$")
    department: str | None = Field(default=None, max_length=100)


class ChangePasswordIn(BaseModel):
    old_password: str
    new_password: str = Field(min_length=6, max_length=128)


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    email: EmailStr
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")
    new_password: str = Field(min_length=6, max_length=128)


class TokenOut(BaseModel):
    """Сәтті кіруден кейінгі жауап."""

    access_token: str
    token_type: str = "bearer"
    user: UserOut
