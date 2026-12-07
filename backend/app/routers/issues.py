"""Өтінімдер (сынған заттар туралы хабарламалар): /issues"""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.actions import log_action
from app.database import get_db
from app.models import Building, Category, Issue, IssueStatusHistory, Item, Room, User, Worker
from app.security import get_current_user, require_roles

router = APIRouter(prefix="/issues", tags=["Өтінімдер"])

# Өтінім суреттері осы папкада сақталады: uploads/issues/<id>.jpg
UPLOADS = Path(__file__).resolve().parent.parent.parent / "uploads" / "issues"
MAX_PHOTO_BYTES = 5 * 1024 * 1024
PHOTO_TYPES = {"image/jpeg": (".jpg", bytes([0xFF, 0xD8, 0xFF])), "image/png": (".png", bytes([0x89]) + b"PNG")}

Status = Literal["new", "in_progress", "resolved", "rejected"]
Priority = Literal["low", "medium", "high", "critical"]

# Мәртебе өзгергенде заттың күйі де өзгереді
ITEM_CONDITION_BY_STATUS = {
    "new": "broken",
    "in_progress": "in_repair",
    "resolved": "working",
}

# Басымдықты сұрыптау үшін санға айналдырамыз
PRIORITY_ORDER = case(
    {"low": 1, "medium": 2, "high": 3, "critical": 4}, value=Issue.priority
)
SORT_COLUMNS = {
    "created_at": Issue.created_at,
    "priority": PRIORITY_ORDER,
    "status": Issue.status,
    "title": Issue.title,
    "room": Room.number,
}


# ---------- Схемалар ----------

class IssueIn(BaseModel):
    room_id: int
    category_id: int | None = None
    item_id: int | None = None
    worker_id: int | None = None  # шақырылатын жұмысшы (шебер)
    title: str = Field(min_length=3, max_length=150)
    description: str | None = Field(default=None, max_length=2000)
    priority: Priority = "medium"

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 3:
            raise ValueError("Тақырып тым қысқа")
        return value


class StatusChangeIn(BaseModel):
    status: Status
    comment: str | None = Field(default=None, max_length=1000)
    repair_cost: Decimal | None = Field(default=None, ge=0)


# ---------- Көмекші функциялар ----------

# Жөндеу мерзімі (SLA): басымдыққа қарай өтінім неше күнде шешілуі керек
SLA_DAYS = {"critical": 1, "high": 3, "medium": 7, "low": 14}
OPEN_STATUSES = ("new", "in_progress")


def deadline_of(issue: Issue) -> datetime | None:
    if issue.created_at is None:
        return None
    return issue.created_at + timedelta(days=SLA_DAYS[issue.priority])


def is_overdue(issue: Issue) -> bool:
    """Ашық өтінімнің мерзімі өтіп кетті ме?"""
    deadline = deadline_of(issue)
    return issue.status in OPEN_STATUSES and deadline is not None and datetime.now(timezone.utc) > deadline


def overdue_condition():
    """SQL шарты: ашық және created_at + SLA күн < қазір."""
    days = case(*((Issue.priority == p, d) for p, d in SLA_DAYS.items()), else_=7)
    return (Issue.status.in_(OPEN_STATUSES)
            & (Issue.created_at + func.make_interval(0, 0, 0, days) < func.now()))


def issue_to_dict(issue: Issue) -> dict:
    return {
        "id": issue.id,
        "title": issue.title,
        "description": issue.description,
        "status": issue.status,
        "priority": issue.priority,
        "room_id": issue.room_id,
        "room": issue.room.number,
        "building_id": issue.room.building_id,
        "building": issue.room.building.name,
        "floor": issue.room.floor,
        "category_id": issue.category_id,
        "category": issue.category.name if issue.category else None,
        "item_id": issue.item_id,
        "item": issue.item.name if issue.item else None,
        "worker_id": issue.worker_id,
        "worker": issue.worker.full_name if issue.worker else None,
        "worker_specialty": issue.worker.specialty if issue.worker else None,
        "worker_phone": issue.worker.phone if issue.worker else None,
        "has_photo": bool(issue.photo_path),
        "reporter_id": issue.reporter_id,
        "reporter": issue.reporter.full_name,
        "reporter_role": issue.reporter.role,
        "repair_cost": issue.repair_cost,
        "ai_priority": issue.ai_priority,
        "ai_confidence": issue.ai_confidence,
        "ai_explanation": issue.ai_explanation,
        "created_at": issue.created_at,
        "updated_at": issue.updated_at,
        "resolved_at": issue.resolved_at,
        "deadline": deadline_of(issue),
        "overdue": is_overdue(issue),
    }


def load_options():
    """Байланысты кестелерді бір сұраныспен жүктеу (N+1 мәселесін болдырмау)."""
    return (
        selectinload(Issue.room).selectinload(Room.building),
        selectinload(Issue.category),
        selectinload(Issue.item),
        selectinload(Issue.reporter),
        selectinload(Issue.worker),
    )


def get_issue_for_user(db: Session, issue_id: int, user: User) -> Issue:
    """Өтінімді алу. Әкімші барлығын, басқалар тек өз өтінімдерін көреді."""
    issue = db.scalar(select(Issue).where(Issue.id == issue_id).options(*load_options()))
    if issue is None or (user.role != "admin" and issue.reporter_id != user.id):
        raise HTTPException(404, "Өтінім табылмады")
    return issue


def validate_links(db: Session, data: IssueIn):
    """Аудитория, санат және заттың бар екенін және бір-біріне сәйкестігін тексеру."""
    if db.get(Room, data.room_id) is None:
        raise HTTPException(404, "Аудитория табылмады")
    if data.category_id and db.get(Category, data.category_id) is None:
        raise HTTPException(404, "Санат табылмады")
    if data.item_id:
        item = db.get(Item, data.item_id)
        if item is None or item.room_id != data.room_id:
            raise HTTPException(400, "Таңдалған зат бұл аудиторияда жоқ")
        if data.category_id is None:
            data.category_id = item.category_id
    if data.worker_id:
        worker = db.get(Worker, data.worker_id)
        if worker is None or not worker.is_active:
            raise HTTPException(404, "Жұмысшы табылмады")


# ---------- Эндпоинттер ----------

@router.get("")
def list_issues(
    q: str | None = None,
    status: Status | None = None,
    priority: Priority | None = None,
    category_id: int | None = None,
    room_id: int | None = None,
    worker_id: int | None = None,
    overdue: bool = False,
    sort: Literal["created_at", "priority", "status", "title", "room"] = "created_at",
    order: Literal["asc", "desc"] = "desc",
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Өтінімдер тізімі: іздеу, сүзгілеу және сұрыптау."""
    stmt = (
        select(Issue)
        .join(Room, Issue.room_id == Room.id)
        .join(Building, Room.building_id == Building.id)
        .join(User, Issue.reporter_id == User.id)
        .options(*load_options())
    )
    # Мұғалім тек өз өтінімдерін көреді
    if user.role != "admin":
        stmt = stmt.where(Issue.reporter_id == user.id)

    # Іздеу: тақырып, сипаттама, аудитория, ғимарат, хабарлаған адам
    if q and q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(
            Issue.title.ilike(like), Issue.description.ilike(like),
            Room.number.ilike(like), Building.name.ilike(like), User.full_name.ilike(like),
        ))

    # Сүзгілер
    if status:
        stmt = stmt.where(Issue.status == status)
    if priority:
        stmt = stmt.where(Issue.priority == priority)
    if category_id:
        stmt = stmt.where(Issue.category_id == category_id)
    if room_id:
        stmt = stmt.where(Issue.room_id == room_id)
    if worker_id:
        stmt = stmt.where(Issue.worker_id == worker_id)
    if overdue:
        stmt = stmt.where(overdue_condition())

    # Сұрыптау
    column = SORT_COLUMNS[sort]
    stmt = stmt.order_by(column.desc() if order == "desc" else column.asc(), Issue.id.desc())

    return [issue_to_dict(i) for i in db.scalars(stmt)]


@router.get("/stats")
def issue_stats(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Мәртебе бойынша өтінімдер саны (жоғарғы карточкалар үшін)."""
    stmt = select(Issue.status, func.count()).group_by(Issue.status)
    if user.role != "admin":
        stmt = stmt.where(Issue.reporter_id == user.id)
    counts = {s: 0 for s in ("new", "in_progress", "resolved", "rejected")}
    counts.update(dict(db.execute(stmt).all()))
    counts["total"] = sum(counts.values())
    late = select(func.count()).select_from(Issue).where(overdue_condition())
    if user.role != "admin":
        late = late.where(Issue.reporter_id == user.id)
    counts["overdue"] = db.scalar(late)
    counts["last_id"] = db.scalar(select(func.max(Issue.id))) or 0  # жаңа өтінімдер туралы хабарлау үшін
    return counts


@router.post("", status_code=201)
def create_issue(data: IssueIn, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    """Жаңа өтінім: сынған зат туралы хабарлау."""
    validate_links(db, data)
    issue = Issue(**data.model_dump(), reporter_id=user.id, status="new")
    db.add(issue)
    db.flush()  # issue.id алу үшін

    # ЖИ: мәтін бойынша санат пен басымдықты болжап, өтінімге жазып қоямыз
    from app.routers.ai import classify_issue
    classify_issue(db, issue)
    # Санат формада сұралмайды: заттан алынады, зат болмаса — ЖИ анықтаған санат
    if issue.category_id is None:
        issue.category_id = issue.ai_category_id

    # Тарихқа алғашқы жазба
    db.add(IssueStatusHistory(issue_id=issue.id, old_status=None, new_status="new",
                              changed_by=user.id, comment="Өтінім жасалды"))
    # Зат «сынған» күйге өтеді
    if issue.item_id:
        db.get(Item, issue.item_id).condition = "broken"
    log_action(db, user, "create", "issue", issue.id, {"title": issue.title})
    db.commit()
    return issue_to_dict(get_issue_for_user(db, issue.id, user))


@router.get("/{issue_id}")
def get_issue(issue_id: int, db: Session = Depends(get_db),
              user: User = Depends(get_current_user)):
    """Өтінімнің толық мәліметі + мәртебе тарихы."""
    issue = get_issue_for_user(db, issue_id, user)
    data = issue_to_dict(issue)
    data["history"] = [
        {
            "old_status": h.old_status,
            "new_status": h.new_status,
            "comment": h.comment,
            "changed_by": h.user.full_name if h.user else None,
            "changed_at": h.changed_at,
        }
        for h in issue.history
    ]
    return data


@router.patch("/{issue_id}/status")
def change_status(issue_id: int, data: StatusChangeIn, db: Session = Depends(get_db),
                  user: User = Depends(require_roles("admin"))):
    """Мәртебені өзгерту (тек әкімші). Әр өзгеріс тарихқа жазылады."""
    issue = get_issue_for_user(db, issue_id, user)
    if issue.status == data.status:
        raise HTTPException(400, "Өтінім қазір осы мәртебеде тұр")

    db.add(IssueStatusHistory(issue_id=issue.id, old_status=issue.status,
                              new_status=data.status, changed_by=user.id, comment=data.comment))
    old_status = issue.status
    issue.status = data.status          # resolved_at-ті базадағы триггер қояды
    if data.repair_cost is not None:
        issue.repair_cost = data.repair_cost
    if issue.item and data.status in ITEM_CONDITION_BY_STATUS:
        issue.item.condition = ITEM_CONDITION_BY_STATUS[data.status]

    log_action(db, user, "status", "issue", issue.id, {"from": old_status, "to": data.status})
    db.commit()
    return get_issue(issue_id, db, user)


@router.put("/{issue_id}")
def update_issue(issue_id: int, data: IssueIn, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    """Өтінімді өзгерту: әкімші — кез келгенін, автор — тек «Жаңа» күйдегісін."""
    issue = get_issue_for_user(db, issue_id, user)
    if user.role != "admin" and issue.status != "new":
        raise HTTPException(403, "Өңделіп жатқан өтінімді өзгертуге болмайды")
    validate_links(db, data)
    old_category = issue.category_id
    for key, value in data.model_dump().items():
        setattr(issue, key, value)
    if issue.category_id is None:  # санат жіберілмесе — бұрынғысы немесе ЖИ-дікі қалады
        issue.category_id = old_category or issue.ai_category_id
    log_action(db, user, "update", "issue", issue.id)
    db.commit()
    return issue_to_dict(get_issue_for_user(db, issue_id, user))


@router.delete("/{issue_id}", status_code=204)
def delete_issue(issue_id: int, db: Session = Depends(get_db),
                 user: User = Depends(require_roles("admin"))):
    issue = get_issue_for_user(db, issue_id, user)
    log_action(db, user, "delete", "issue", issue.id, {"title": issue.title})
    photo = UPLOADS.parent.parent / issue.photo_path if issue.photo_path else None
    db.delete(issue)
    db.commit()
    if photo and photo.exists():
        photo.unlink()  # өтінім жойылса — суреті де өшеді


# ---------- Сурет (сынған заттың фотосы) ----------

@router.post("/{issue_id}/photo")
async def upload_photo(issue_id: int, request: Request, db: Session = Depends(get_db),
                       user: User = Depends(get_current_user)):
    """Суретті жүктеу: сұраныстың денесі — JPEG немесе PNG файлдың өзі (5 МБ-қа дейін)."""
    issue = get_issue_for_user(db, issue_id, user)
    ctype = request.headers.get("content-type", "").split(";")[0].strip()
    if ctype not in PHOTO_TYPES:
        raise HTTPException(415, "Тек JPEG немесе PNG сурет жүктеуге болады")
    data = await request.body()
    if not data:
        raise HTTPException(400, "Сурет бос")
    if len(data) > MAX_PHOTO_BYTES:
        raise HTTPException(413, "Сурет тым үлкен (ең көбі 5 МБ)")
    ext, magic = PHOTO_TYPES[ctype]
    if not data.startswith(magic):  # файлдың шын мәнінде сурет екенін тексереміз
        raise HTTPException(400, "Файл сурет емес")
    UPLOADS.mkdir(parents=True, exist_ok=True)
    for old in UPLOADS.glob(f"{issue.id}.*"):
        old.unlink()
    (UPLOADS / f"{issue.id}{ext}").write_bytes(data)
    issue.photo_path = f"uploads/issues/{issue.id}{ext}"
    log_action(db, user, "update", "issue", issue.id, {"photo": True})
    db.commit()
    return {"detail": "Сурет сақталды", "has_photo": True}


@router.get("/{issue_id}/photo")
def get_photo(issue_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    issue = get_issue_for_user(db, issue_id, user)
    path = UPLOADS.parent.parent / issue.photo_path if issue.photo_path else None
    if path is None or not path.exists():
        raise HTTPException(404, "Сурет жоқ")
    return FileResponse(path)
