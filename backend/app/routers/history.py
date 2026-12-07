"""Әрекеттер тарихы: /history"""
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import String, cast, or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ActionLog, User
from app.security import get_current_user

router = APIRouter(prefix="/history", tags=["Тарих"])

ACTION_NAMES = {
    "login": "Жүйеге кірді", "logout": "Жүйеден шықты", "register": "Тіркелді",
    "create": "Қосты", "update": "Өзгертті", "delete": "Жойды", "status": "Мәртебені өзгертті",
    "password": "Құпиясөзді өзгертті", "password_reset": "Құпиясөзді қалпына келтірді",  # nosec B105 — аударма белгісі, құпиясөз емес
    "reset_code": "Қалпына келтіру кодын сұрады", "export": "Есеп жасады",
    "email": "Хат жіберді", "ai": "ЖИ талдауын қарады", "decision": "Шешім қабылдады",
}
ENTITY_NAMES = {
    "issue": "өтінім", "room": "аудитория", "item": "зат", "user": "пайдаланушы", "worker": "жұмысшы",
    "profile": "профиль", "report": "есеп", "option": "нұсқа", "criterion": "критерий",
    "insights": "болжам",
}


def describe(a: ActionLog) -> str:
    """Әрекетті адамға түсінікті сөйлемге айналдыру."""
    text = ACTION_NAMES.get(a.action, a.action)
    if a.entity and a.entity not in ("user", "insights"):
        text += f": {ENTITY_NAMES.get(a.entity, a.entity)}"
        if a.entity_id:
            text += f" №{a.entity_id}"
    d = a.details or {}
    if "title" in d:
        text += f" «{d['title']}»"
    if "from" in d and "to" in d:
        text += f" ({d['from']} → {d['to']})"
    if "best" in d:
        text += f" — таңдалды «{d['best']}»"
    if "format" in d:
        text += f" ({d['format'].upper()})"
    if "to_email" in d:
        text += f" → {d['to_email']}"
    return text


@router.get("/actions")
def actions(_: User = Depends(get_current_user)):
    return ACTION_NAMES


@router.get("")
def history(q: str | None = None, action: str | None = None, entity: str | None = None,
            user_id: int | None = None, date_from: date | None = None, date_to: date | None = None,
            limit: int = 300, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Тарих: іздеу және сүзгілеу. Әкімші — барлығының, басқалар — тек өз әрекеттері."""
    stmt = (select(ActionLog, User.full_name)
            .outerjoin(User, ActionLog.user_id == User.id)
            .order_by(ActionLog.created_at.desc(), ActionLog.id.desc())
            .limit(max(1, min(limit, 1000))))
    if user.role != "admin":
        stmt = stmt.where(ActionLog.user_id == user.id)
    elif user_id:
        stmt = stmt.where(ActionLog.user_id == user_id)
    if action:
        stmt = stmt.where(ActionLog.action == action)
    if entity:
        stmt = stmt.where(ActionLog.entity == entity)
    if date_from:
        stmt = stmt.where(ActionLog.created_at >= datetime.combine(date_from, time.min))
    if date_to:
        stmt = stmt.where(ActionLog.created_at < datetime.combine(date_to + timedelta(days=1), time.min))
    if q and q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(User.full_name.ilike(like), cast(ActionLog.details, String).ilike(like),
                              ActionLog.action.ilike(like)))
    return [{
        "id": a.id, "created_at": a.created_at, "user": name or "—", "action": a.action,
        "entity": a.entity, "entity_id": a.entity_id, "details": a.details, "text": describe(a),
    } for a, name in db.execute(stmt)]
