"""Статистика және графиктерге арналған деректер: /stats"""
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import Issue, Room, User
from app.security import get_current_user

router = APIRouter(prefix="/stats", tags=["Статистика"])


def month_key(dt: datetime) -> str:
    return f"{dt.year}-{dt.month:02d}"


def last_months(n: int) -> list[str]:
    """Соңғы n айдың тізімі ["2026-06", ..., "2026-11"]."""
    now = datetime.now(timezone.utc)
    year, month = now.year, now.month
    keys = []
    for _ in range(n):
        keys.append(f"{year}-{month:02d}")
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    return keys[::-1]


def hours_between(a: datetime, b: datetime) -> float:
    return (b - a).total_seconds() / 3600


def compute_overview(issues: list[Issue], months: int = 12) -> dict:
    """Барлық есептеулер осында — оны есептер (экспорт) де қолданады."""
    total = len(issues)
    by_status = defaultdict(int)
    by_priority = defaultdict(int)
    cat = defaultdict(lambda: {"count": 0, "cost": 0.0, "open": 0})
    rooms = defaultdict(lambda: {"total": 0, "open": 0, "cost": 0.0})
    month_created, month_resolved = defaultdict(int), defaultdict(int)
    repair_hours, repair_by_priority = [], defaultdict(list)
    total_cost = 0.0

    for i in issues:
        by_status[i.status] += 1
        by_priority[i.priority] += 1
        name = i.category.name if i.category else "Белгісіз"
        cost = float(i.repair_cost or 0)
        is_open = i.status in ("new", "in_progress")
        cat[name]["count"] += 1
        cat[name]["cost"] += cost
        cat[name]["open"] += is_open
        room = f"{i.room.building.name} · {i.room.number}"
        rooms[room]["total"] += 1
        rooms[room]["open"] += is_open
        rooms[room]["cost"] += cost
        total_cost += cost
        month_created[month_key(i.created_at)] += 1
        if i.resolved_at:
            month_resolved[month_key(i.resolved_at)] += 1
            h = hours_between(i.created_at, i.resolved_at)
            repair_hours.append(h)
            repair_by_priority[i.priority].append(h)

    resolved = by_status["resolved"]
    closed = resolved + by_status["rejected"]
    avg = lambda xs: round(sum(xs) / len(xs), 1) if xs else 0.0
    return {
        "total": total,
        "open": by_status["new"] + by_status["in_progress"],
        "by_status": {s: by_status[s] for s in ("new", "in_progress", "resolved", "rejected")},
        "by_priority": {p: by_priority[p] for p in ("low", "medium", "high", "critical")},
        "resolution_rate": round(resolved / closed * 100, 1) if closed else 0.0,
        "avg_repair_hours": avg(repair_hours),
        "avg_repair_hours_by_priority": {p: avg(v) for p, v in repair_by_priority.items()},
        "total_cost": round(total_cost, 2),
        "avg_cost": round(total_cost / resolved, 2) if resolved else 0.0,
        "by_category": sorted(({"name": k, **v} for k, v in cat.items()),
                              key=lambda x: -x["count"]),
        "top_rooms": sorted(({"room": k, **v} for k, v in rooms.items()),
                            key=lambda x: (-x["total"], -x["open"]))[:8],
        "by_month": [{"month": m, "created": month_created[m], "resolved": month_resolved[m]}
                     for m in last_months(months)],
    }


def load_issues(db: Session, user: User | None = None) -> list[Issue]:
    stmt = select(Issue).options(
        selectinload(Issue.room).selectinload(Room.building), selectinload(Issue.category))
    if user is not None and user.role != "admin":
        stmt = stmt.where(Issue.reporter_id == user.id)
    return list(db.scalars(stmt))


@router.get("/overview")
def overview(months: int = 12, db: Session = Depends(get_db),
             user: User = Depends(get_current_user)):
    """Статистика беті үшін барлық көрсеткіштер (мұғалім — тек өз өтінімдері)."""
    return compute_overview(load_issues(db, user), max(3, min(months, 24)))
