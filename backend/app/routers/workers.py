"""Жұмысшылар (шеберлер): /workers"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.actions import log_action
from app.database import get_db
from app.models import Category, Issue, User, Worker
from app.security import get_current_user, require_roles

router = APIRouter(prefix="/workers", tags=["Жұмысшылар"])


class WorkerIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    specialty: str = Field(min_length=2, max_length=50)
    category_id: int | None = None
    phone: str | None = Field(default=None, max_length=20, pattern=r"^[+\d\s()\-]*$")
    is_active: bool = True


def worker_to_dict(w: Worker, stats: dict | None = None) -> dict:
    d = {"id": w.id, "full_name": w.full_name, "specialty": w.specialty,
         "category_id": w.category_id, "category": w.category.name if w.category else None,
         "phone": w.phone, "is_active": w.is_active}
    if stats is not None:
        d["active_issues"], d["resolved_issues"] = stats.get(w.id, (0, 0))
    return d


def worker_stats(db: Session) -> dict[int, tuple[int, int]]:
    """Әр шебердің ашық және жөндеп болған өтінімдер саны."""
    rows = db.execute(
        select(Issue.worker_id,
               func.count().filter(Issue.status.in_(("new", "in_progress"))),
               func.count().filter(Issue.status == "resolved"))
        .where(Issue.worker_id.is_not(None)).group_by(Issue.worker_id)).all()
    return {wid: (active, done) for wid, active, done in rows}


def check_worker(db: Session, data: WorkerIn, worker_id: int | None = None):
    if data.category_id and db.get(Category, data.category_id) is None:
        raise HTTPException(404, "Санат табылмады")
    same = db.scalar(select(Worker).where(Worker.full_name == data.full_name.strip()))
    if same and same.id != worker_id:
        raise HTTPException(409, "Мұндай жұмысшы бар")


@router.get("")
def list_workers(category_id: int | None = None, q: str | None = None, include_inactive: bool = False,
                 db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    """Жұмысшылар (әдепкіде тек белсенділері). category_id — сол техникаға маманданғандар,
    q — аты-жөні, мамандығы не телефоны бойынша іздеу."""
    stmt = select(Worker).options(selectinload(Worker.category)).order_by(Worker.specialty, Worker.full_name)
    if not include_inactive:
        stmt = stmt.where(Worker.is_active.is_(True))
    if category_id:
        stmt = stmt.where(Worker.category_id == category_id)
    if q and q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Worker.full_name.ilike(like), Worker.specialty.ilike(like), Worker.phone.ilike(like)))
    stats = worker_stats(db)
    return [worker_to_dict(w, stats) for w in db.scalars(stmt)]


@router.post("", status_code=201)
def create_worker(data: WorkerIn, db: Session = Depends(get_db),
                  user: User = Depends(require_roles("admin"))):
    check_worker(db, data)
    w = Worker(full_name=data.full_name.strip(), specialty=data.specialty.strip(),
               category_id=data.category_id, phone=data.phone, is_active=data.is_active)
    db.add(w)
    db.flush()
    log_action(db, user, "create", "worker", w.id, {"name": w.full_name})
    db.commit()
    db.refresh(w)
    return worker_to_dict(w)


def get_worker(db: Session, worker_id: int) -> Worker:
    w = db.get(Worker, worker_id)
    if w is None:
        raise HTTPException(404, "Жұмысшы табылмады")
    return w


@router.put("/{worker_id}")
def update_worker(worker_id: int, data: WorkerIn, db: Session = Depends(get_db),
                  user: User = Depends(require_roles("admin"))):
    w = get_worker(db, worker_id)
    check_worker(db, data, worker_id)
    w.full_name, w.specialty = data.full_name.strip(), data.specialty.strip()
    w.category_id, w.phone, w.is_active = data.category_id, data.phone, data.is_active
    log_action(db, user, "update", "worker", w.id, {"name": w.full_name})
    db.commit()
    db.refresh(w)
    return worker_to_dict(w, worker_stats(db))


@router.delete("/{worker_id}")
def deactivate_worker(worker_id: int, db: Session = Depends(get_db),
                      user: User = Depends(require_roles("admin"))):
    """Шеберді өшірмейміз (өтінімдер тарихы сақталуы керек) — тек «жұмыстан босатылды» деп белгілейміз."""
    w = get_worker(db, worker_id)
    w.is_active = False
    log_action(db, user, "delete", "worker", w.id, {"name": w.full_name})
    db.commit()
    return {"detail": "Шебер жұмыстан босатылды"}
