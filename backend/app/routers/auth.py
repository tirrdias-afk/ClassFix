"""Тіркеу, авторизация, профиль және құпиясөз: /auth/..."""
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app import config
from app.actions import log_action
from app.database import get_db
from app.models import PasswordResetCode, User
from app.schemas import (ChangePasswordIn, ForgotPasswordIn, LoginIn, ProfileIn, RegisterIn,
                         ResetPasswordIn, TokenOut, UserOut)
from app.security import create_access_token, get_current_user, hash_password, verify_password
from app.services.emailer import EmailError, send_email

router = APIRouter(prefix="/auth", tags=["Авторизация"])

MAX_CODE_ATTEMPTS = 5


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(data: RegisterIn, db: Session = Depends(get_db)):
    """Жаңа пайдаланушыны тіркеу."""
    email = data.email.lower()

    # 1. Email бұрын тіркелген бе?
    exists = db.scalar(select(User).where(User.email == email))
    if exists:
        raise HTTPException(status_code=409, detail="Бұл электрондық пошта бұрын тіркелген")

    # 2. Құпиясөзді хэштеп, базаға сақтаймыз
    user = User(
        full_name=data.full_name,
        email=email,
        password_hash=hash_password(data.password),
        role=data.role,
    )
    db.add(user)
    db.flush()
    log_action(db, user, "register", "user", user.id)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, db: Session = Depends(get_db)):
    """Жүйеге кіру: email мен құпиясөзді тексеріп, токен береді."""
    user = db.scalar(select(User).where(User.email == data.email.lower()))

    # Пошта тіркелмеген не құпиясөз қате — бірдей жауап береміз, әйтпесе
    # шабуылдаушы қай пошталар тіркелгенін анықтай алады (user enumeration)
    if user is None or not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Пошта немесе құпиясөз қате")
    # Әкімші бұғаттаған аккаунт
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Аккаунт бұғатталған")

    log_action(db, user, "login", "user", user.id)
    db.commit()

    return TokenOut(access_token=create_access_token(user), user=UserOut.model_validate(user))


@router.post("/logout")
def logout(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Сеансты аяқтау (тарихқа жазу; токенді клиент өшіреді)."""
    log_action(db, user, "logout", "user", user.id)
    db.commit()
    return {"detail": "Сеанс аяқталды"}


# ---------- Профиль ----------

@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    """Ағымдағы (кірген) пайдаланушының мәліметі. Токенсіз жұмыс істемейді."""
    return current_user


@router.put("/me", response_model=UserOut)
def update_profile(data: ProfileIn, db: Session = Depends(get_db),
                   user: User = Depends(get_current_user)):
    """Профильдегі өзгерістерді сақтау."""
    user.full_name = data.full_name.strip()
    user.phone = (data.phone or "").strip() or None
    user.department = (data.department or "").strip() or None
    log_action(db, user, "update", "profile", user.id)
    db.commit()
    db.refresh(user)
    return user


@router.post("/change-password")
def change_password(data: ChangePasswordIn, db: Session = Depends(get_db),
                    user: User = Depends(get_current_user)):
    """Құпиясөзді өзгерту: алдымен ескі құпиясөздің дұрыстығын тексереміз."""
    if not verify_password(data.old_password, user.password_hash):
        raise HTTPException(400, "Ескі құпиясөз қате")
    if data.old_password == data.new_password:
        raise HTTPException(400, "Жаңа құпиясөз ескісінен өзгеше болуы керек")
    user.password_hash = hash_password(data.new_password)
    log_action(db, user, "password", "user", user.id)
    db.commit()
    return {"detail": "Құпиясөз өзгертілді"}


# ---------- «Құпиясөзді ұмыттыңыз ба?» ----------

@router.post("/forgot-password")
def forgot_password(data: ForgotPasswordIn, db: Session = Depends(get_db)):
    """1-қадам: 6 таңбалы қалпына келтіру кодын жасап, поштаға жіберу."""
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    if user is None:
        raise HTTPException(404, "Бұл пошта тіркелмеген")

    # Ескі кодтарды жарамсыз етеміз
    db.execute(update(PasswordResetCode)
               .where(PasswordResetCode.user_id == user.id, PasswordResetCode.is_used.is_(False))
               .values(is_used=True))

    code = f"{secrets.randbelow(1_000_000):06d}"  # криптографиялық кездейсоқ код
    db.add(PasswordResetCode(
        user_id=user.id,
        code_hash=hash_password(code),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=config.RESET_CODE_MINUTES),
    ))
    db.commit()

    body = (f"Сәлеметсіз бе, {user.full_name}!\n\n"
            f"ClassFix жүйесінде құпиясөзді қалпына келтіру коды: {code}\n"
            f"Код {config.RESET_CODE_MINUTES} минут жарамды.\n\n"
            "Егер сіз сұрамасаңыз, бұл хатты елемеңіз.")
    try:
        delivery = send_email(db, user, user.email, "ClassFix: құпиясөзді қалпына келтіру коды",
                              body, email_type="reset_code")
    except EmailError as e:
        raise HTTPException(502, str(e))
    log_action(db, user, "reset_code", "user", user.id, {"delivery": delivery})
    db.commit()
    return {"detail": "Растау коды поштаға жіберілді", "delivery": delivery}


@router.post("/reset-password")
def reset_password(data: ResetPasswordIn, db: Session = Depends(get_db)):
    """2-қадам: кодты тексеріп, жаңа құпиясөз орнату."""
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    if user is None:
        raise HTTPException(404, "Бұл пошта тіркелмеген")

    record = db.scalar(
        select(PasswordResetCode)
        .where(PasswordResetCode.user_id == user.id, PasswordResetCode.is_used.is_(False))
        .order_by(PasswordResetCode.created_at.desc())
    )
    if record is None:
        raise HTTPException(400, "Алдымен растау кодын сұратыңыз")
    expires = record.expires_at if record.expires_at.tzinfo else record.expires_at.replace(tzinfo=timezone.utc)
    if expires < datetime.now(timezone.utc):
        record.is_used = True
        db.commit()
        raise HTTPException(400, "Кодтың мерзімі өтіп кетті, жаңасын сұратыңыз")
    if record.attempts >= MAX_CODE_ATTEMPTS:
        raise HTTPException(429, "Тым көп қате әрекет. Жаңа код сұратыңыз")
    if not verify_password(data.code, record.code_hash):
        record.attempts += 1
        db.commit()
        left = MAX_CODE_ATTEMPTS - record.attempts
        raise HTTPException(400, f"Код қате. Қалған әрекет: {left}")

    record.is_used = True
    user.password_hash = hash_password(data.new_password)
    log_action(db, user, "password_reset", "user", user.id)
    db.commit()
    return {"detail": "Құпиясөз жаңартылды. Енді жүйеге кіре аласыз"}
