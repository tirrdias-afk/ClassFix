"""Корпустар, қабаттар, кабинеттер, санаттар және заттар: /buildings, /floors, /rooms, /categories, /items"""
from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.actions import log_action
from app.database import get_db
from app.models import Building, Category, Floor, Issue, Item, Room, User
from app.security import get_current_user, require_roles

router = APIRouter(tags=["Аудиториялар"])
admin_only = require_roles("admin")


# ---------- Схемалар ----------

class RoomIn(BaseModel):
    building_id: int
    number: str = Field(min_length=1, max_length=20)
    floor: int = Field(default=1, ge=-5, le=100)  # қабат нөмірі (floors кестесінде жоқ болса — жасалады)
    room_type: Literal["lecture", "computer", "laboratory", "seminar", "other"] = "lecture"
    capacity: int | None = Field(default=None, gt=0, le=2000)


class ItemIn(BaseModel):
    room_id: int
    category_id: int
    name: str = Field(min_length=2, max_length=100)
    inventory_number: str | None = Field(default=None, max_length=50)
    purchase_date: date | None = None
    purchase_price: Decimal | None = Field(default=None, ge=0)
    condition: Literal["working", "broken", "in_repair", "written_off"] = "working"


def room_to_dict(room: Room, open_issues: int = 0, total_issues: int = 0) -> dict:
    return {
        "id": room.id,
        "building_id": room.building_id,
        "building": room.building.name,
        "number": room.number,
        "floor": room.floor,
        "room_type": room.room_type,
        "capacity": room.capacity,
        "open_issues": open_issues,
        "total_issues": total_issues,
    }


def item_to_dict(item: Item) -> dict:
    return {
        "id": item.id,
        "room_id": item.room_id,
        "category_id": item.category_id,
        "category": item.category.name,
        "name": item.name,
        "inventory_number": item.inventory_number,
        "purchase_date": item.purchase_date,
        "purchase_price": item.purchase_price,
        "condition": item.condition,
    }


# ---------- Анықтамалықтар ----------

@router.get("/buildings")
def list_buildings(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return [{"id": b.id, "name": b.name, "address": b.address}
            for b in db.scalars(select(Building).order_by(Building.name))]


@router.get("/categories")
def list_categories(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return [{"id": c.id, "name": c.name, "description": c.description}
            for c in db.scalars(select(Category).order_by(Category.name))]


# ---------- Қабаттар ----------

@router.get("/floors")
def list_floors(building_id: int | None = None, db: Session = Depends(get_db),
                _: User = Depends(get_current_user)):
    """Корпустың қабаттары және әр қабаттағы кабинет саны."""
    stmt = (select(Floor, Building.name, func.count(Room.id))
            .join(Building, Floor.building_id == Building.id)
            .outerjoin(Room, Room.floor_id == Floor.id)
            .group_by(Floor.id, Building.name)
            .order_by(Building.name, Floor.number))
    if building_id:
        stmt = stmt.where(Floor.building_id == building_id)
    return [{"id": f.id, "building_id": f.building_id, "building": b, "number": f.number, "rooms": n}
            for f, b, n in db.execute(stmt)]


def get_or_create_floor(db: Session, building_id: int, number: int) -> Floor:
    """Қабатты табу, жоқ болса — жасау."""
    floor = db.scalar(select(Floor).where(Floor.building_id == building_id, Floor.number == number))
    if floor is None:
        floor = Floor(building_id=building_id, number=number)
        db.add(floor)
        db.flush()
    return floor


# ---------- Кабинеттер (аудиториялар) ----------

@router.get("/rooms")
def list_rooms(q: str | None = None, building_id: int | None = None, floor: int | None = None,
               db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    """Кабинеттер тізімі (корпус → қабат → нөмір реті) + әрқайсысындағы өтінімдер саны."""
    open_count = func.count(Issue.id).filter(Issue.status.in_(("new", "in_progress")))
    stmt = (
        select(Room, open_count, func.count(Issue.id))
        .join(Building, Room.building_id == Building.id)
        .join(Floor, Room.floor_id == Floor.id)
        .outerjoin(Issue, Issue.room_id == Room.id)
        .group_by(Room.id, Building.id, Floor.id)
        .order_by(Building.name, Floor.number, func.length(Room.number), Room.number)
    )
    if building_id:
        stmt = stmt.where(Room.building_id == building_id)
    if floor is not None:
        stmt = stmt.where(Floor.number == floor)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Room.number.ilike(like), Building.name.ilike(like)))
    return [room_to_dict(r, o, t) for r, o, t in db.execute(stmt)]


def _check_room_unique(db: Session, data: RoomIn, exclude_id: int | None = None):
    if db.get(Building, data.building_id) is None:
        raise HTTPException(404, "Корпус табылмады")
    stmt = select(Room).where(Room.building_id == data.building_id, Room.number == data.number.strip())
    existing = db.scalar(stmt)
    if existing and existing.id != exclude_id:
        raise HTTPException(409, "Бұл корпуста мұндай нөмірлі кабинет бар")


@router.post("/rooms", status_code=201)
def create_room(data: RoomIn, db: Session = Depends(get_db), user: User = Depends(admin_only)):
    _check_room_unique(db, data)
    floor = get_or_create_floor(db, data.building_id, data.floor)
    room = Room(building_id=data.building_id, floor_id=floor.id, number=data.number.strip(),
                room_type=data.room_type, capacity=data.capacity)
    db.add(room)
    db.flush()
    log_action(db, user, "create", "room", room.id, {"number": room.number})
    db.commit()
    db.refresh(room)
    return room_to_dict(room)


@router.put("/rooms/{room_id}")
def update_room(room_id: int, data: RoomIn, db: Session = Depends(get_db),
                user: User = Depends(admin_only)):
    room = db.get(Room, room_id) or _not_found("Аудитория")
    _check_room_unique(db, data, exclude_id=room_id)
    room.building_id = data.building_id
    room.floor_id = get_or_create_floor(db, data.building_id, data.floor).id
    room.number = data.number.strip()
    room.room_type = data.room_type
    room.capacity = data.capacity
    log_action(db, user, "update", "room", room.id)
    db.commit()
    db.refresh(room)
    return room_to_dict(room)


@router.delete("/rooms/{room_id}", status_code=204)
def delete_room(room_id: int, db: Session = Depends(get_db), user: User = Depends(admin_only)):
    room = db.get(Room, room_id) or _not_found("Аудитория")
    if db.scalar(select(func.count(Issue.id)).where(Issue.room_id == room_id)):
        raise HTTPException(409, "Бұл аудиторияда өтінімдер бар — алдымен оларды жойыңыз")
    log_action(db, user, "delete", "room", room.id, {"number": room.number})
    db.delete(room)
    db.commit()


# ---------- Заттар ----------

@router.get("/rooms/{room_id}/items")
def list_items(room_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    stmt = select(Item).where(Item.room_id == room_id).order_by(Item.name)
    return [item_to_dict(i) for i in db.scalars(stmt)]


def _check_item(db: Session, data: ItemIn, exclude_id: int | None = None):
    if db.get(Room, data.room_id) is None:
        raise HTTPException(404, "Аудитория табылмады")
    if db.get(Category, data.category_id) is None:
        raise HTTPException(404, "Санат табылмады")
    if data.inventory_number:
        existing = db.scalar(select(Item).where(Item.inventory_number == data.inventory_number))
        if existing and existing.id != exclude_id:
            raise HTTPException(409, "Мұндай инвентарлық нөмір бар")


@router.post("/items", status_code=201)
def create_item(data: ItemIn, db: Session = Depends(get_db), user: User = Depends(admin_only)):
    _check_item(db, data)
    item = Item(**data.model_dump())
    db.add(item)
    db.flush()
    log_action(db, user, "create", "item", item.id, {"name": item.name})
    db.commit()
    db.refresh(item)
    return item_to_dict(item)


@router.put("/items/{item_id}")
def update_item(item_id: int, data: ItemIn, db: Session = Depends(get_db),
                user: User = Depends(admin_only)):
    item = db.get(Item, item_id) or _not_found("Зат")
    _check_item(db, data, exclude_id=item_id)
    for key, value in data.model_dump().items():
        setattr(item, key, value)
    log_action(db, user, "update", "item", item.id)
    db.commit()
    db.refresh(item)
    return item_to_dict(item)


@router.delete("/items/{item_id}", status_code=204)
def delete_item(item_id: int, db: Session = Depends(get_db), user: User = Depends(admin_only)):
    item = db.get(Item, item_id) or _not_found("Зат")
    log_action(db, user, "delete", "item", item.id, {"name": item.name})
    db.delete(item)
    db.commit()


def _not_found(what: str):
    raise HTTPException(404, f"{what} табылмады")
