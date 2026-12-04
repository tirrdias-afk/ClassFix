"""Қауіпсіздік модулі: құпиясөз хэші, JWT токендер, рұқсатты тексеру."""
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import JWT_ALGORITHM, SECRET_KEY, TOKEN_EXPIRE_MINUTES
from app.database import get_db
from app.models import User

# ---------- Құпиясөз ----------

def hash_password(password: str) -> str:
    """Құпиясөзді bcrypt арқылы хэштейді (тұзбен бірге). Хэштен құпиясөзді қайтару мүмкін емес."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Енгізілген құпиясөз сақталған хэшке сәйкес келе ме?"""
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


# ---------- JWT токен ----------

def create_access_token(user: User) -> str:
    """Пайдаланушыға уақытша токен жасайды. Клиент оны әр сұраныста жібереді."""
    expire = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_EXPIRE_MINUTES)
    payload = {"sub": str(user.id), "role": user.role, "exp": expire}
    return jwt.encode(payload, SECRET_KEY, algorithm=JWT_ALGORITHM)


# auto_error=False — токен жоқ болса, өз қате хабарламамызды береміз
bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Авторизациясыз кіруге шектеу: токенді тексеріп, пайдаланушыны қайтарады."""
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Жүйеге кіру қажет",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[JWT_ALGORITHM])
        user_id = int(payload["sub"])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Сеанс мерзімі бітті, қайта кіріңіз")
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise unauthorized

    user = db.get(User, user_id)
    if user is None:
        raise unauthorized
    return user


def require_roles(*roles: str):
    """Белгілі бір рөлдерге ғана рұқсат беретін тәуелділік. Мысалы: require_roles("admin")."""

    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="Бұл әрекетке рұқсатыңыз жоқ")
        return user

    return checker
