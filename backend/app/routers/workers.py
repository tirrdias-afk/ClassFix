"""Жұмысшылар (шеберлер): /workers"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.actions import log_action
from app.database import get_db
from app.models import Category, User, Worker
from app.security import get_current_user, require_roles

router = APIRouter(prefix="/workers", tags=["Жұмысшылар"])


class WorkerIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    specialty: str = Field(min_length=2, max_length=50)
    category_id: int | None = None
    phone: str | None = Field(default=None, max_length=20, pattern=r"^[+\d\s()\-]*$")


def worker_to_dict(w: Worker) -> dict:
    return {"id": w.id, "full_name": w.full_name, "specialty": w.specialty,
            "category_id": w.category_id, "category": w.category.name if w.category else None,
            "phone": w.phone, "is_active": w.is_active}


@router.get("")
def list_workers(category_id: int | None = None, db: Session = Depends(get_db),
                 _: User = Depends(get_current_user)):
    """Белсенді жұмысшылар. category_id берілсе — тек сол техникаға маманданғандар."""
    stmt = (select(Worker).options(selectinload(Worker.category))
            .where(Worker.is_active.is_(True)).order_by(Worker.specialty, Worker.full_name))
    if category_id:
        stmt = stmt.where(Worker.category_id == category_id)
    return [worker_to_dict(w) for w in db.scalars(stmt)]


@router.post("", status_code=201)
def create_worker(data: WorkerIn, db: Session = Depends(get_db),
                  user: User = Depends(require_roles("admin"))):
    if data.category_id and db.get(Category, data.category_id) is None:
        raise HTTPException(404, "Санат табылмады")
    if db.scalar(select(Worker).where(Worker.full_name == data.full_name.strip())):
        raise HTTPException(409, "Мұндай жұмысшы бар")
    w = Worker(full_name=data.full_name.strip(), specialty=data.specialty.strip(),
               category_id=data.category_id, phone=data.phone)
    db.add(w)
    db.flush()
    log_action(db, user, "create", "worker", w.id, {"name": w.full_name})
    db.commit()
    db.refresh(w)
    return worker_to_dict(w)
