"""Pydantic схемалары: API қабылдайтын және қайтаратын деректердің пішіні."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

# Ең жиі қолданылатын әлсіз құпиясөздер (№8 зертханалық жұмыс — қауіпсіздік тестілеуі)
COMMON_PASSWORDS = {"123456", "1234567", "12345678", "123456789", "password", "qwerty",
                    "qwerty1", "qwerty123", "abc123", "111111", "000000", "password1",
                    "admin123", "123123", "1q2w3e", "1q2w3e4r", "classfix1"}


def check_password_strength(value: str) -> str:
    """Құпиясөзде әріп те, цифр да болуы керек және ол жиі кездесетін болмауы керек."""
    if not any(ch.isalpha() for ch in value) or not any(ch.isdigit() for ch in value):
        raise ValueError("Құпиясөзде кемінде бір әріп пен бір цифр болуы керек")
    if value in COMMON_PASSWORDS:  # ӘДЕЙІ ҚАТЕ (№8, CI демо): регистр ескерілмейді
        raise ValueError("Бұл құпиясөз тым оңай, басқасын таңдаңыз")
    return value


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

    _strong = field_validator("password")(check_password_strength)


class LoginIn(BaseModel):
    """Кіру сұранысы."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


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

    _strong = field_validator("new_password")(check_password_strength)


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    email: EmailStr
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")
    new_password: str = Field(min_length=6, max_length=128)

    _strong = field_validator("new_password")(check_password_strength)


class TokenOut(BaseModel):
    """Сәтті кіруден кейінгі жауап."""

    access_token: str
    token_type: str = "bearer"
    user: UserOut
