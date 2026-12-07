"""Басқару тақтасы (dashboard): жүйеге кіргенде бірінші көрінетін жедел көрсеткіштер.

Статистика бетінен айырмашылығы: тарихи графиктер емес, «қазір не болып жатыр» —
назар аударатын өтінімдер, соңғы түскендер, шеберлердің жүктемесі, 14 күндік динамика.
Мұғалім тек өз өтінімдерін көреді.
"""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Issue, User, Worker
from app.routers.issues import OPEN_STATUSES, deadline_of, is_overdue, issue_to_dict, load_options
from app.routers.workers import worker_stats
from app.security import get_current_user

router = APIRouter(prefix="/dashboard", tags=["Басқару тақтасы"])

PRIORITY_RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3}
TREND_DAYS = 14


def attention_key(issue: Issue):
    """Алдымен мерзімі өткендер, сосын басымдығы жоғары, сосын мерзімі жақындары."""
    return (not is_overdue(issue), PRIORITY_RANK[issue.priority], deadline_of(issue))


def build_dashboard(issues: list[Issue], workers: list[dict], now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    today = now.date()
    week_ago = now - timedelta(days=7)
    month_ago = now - timedelta(days=30)

    open_issues = [i for i in issues if i.status in OPEN_STATUSES]
    resolved_30 = [i for i in issues if i.status == "resolved" and i.resolved_at and i.resolved_at >= month_ago]
    hours = [(i.resolved_at - i.created_at).total_seconds() / 3600 for i in resolved_30]

    kpi = {
        "open": len(open_issues),
        "new": sum(i.status == "new" for i in issues),
        "in_progress": sum(i.status == "in_progress" for i in issues),
        "overdue": sum(is_overdue(i) for i in issues),
        "urgent": sum(i.priority in ("critical", "high") for i in open_issues),
        "today": sum(i.created_at.date() == today for i in issues),
        "resolved_week": sum(i.status == "resolved" and i.resolved_at is not None and i.resolved_at >= week_ago
                             for i in issues),
        "avg_hours_30d": round(sum(hours) / len(hours), 1) if hours else None,
        "unassigned": sum(i.worker_id is None for i in open_issues),
    }

    days = [today - timedelta(days=d) for d in range(TREND_DAYS - 1, -1, -1)]
    created = {d: 0 for d in days}
    resolved = {d: 0 for d in days}
    for i in issues:
        if i.created_at.date() in created:
            created[i.created_at.date()] += 1
        if i.resolved_at and i.resolved_at.date() in resolved:
            resolved[i.resolved_at.date()] += 1

    return {
        "kpi": kpi,
        "attention": [issue_to_dict(i) for i in sorted(open_issues, key=attention_key)[:6]],
        "recent": [issue_to_dict(i) for i in sorted(issues, key=lambda i: (i.created_at, i.id), reverse=True)[:6]],
        "trend": [{"date": d.isoformat(), "created": created[d], "resolved": resolved[d]} for d in days],
        "by_status": {s: sum(i.status == s for i in issues) for s in ("new", "in_progress", "resolved", "rejected")},
        "workers": workers,
    }


@router.get("")
def dashboard(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    stmt = select(Issue).options(*load_options())
    if user.role != "admin":
        stmt = stmt.where(Issue.reporter_id == user.id)
    issues = list(db.scalars(stmt))

    workers = []
    if user.role == "admin":  # шеберлердің жүктемесін тек әкімші көреді
        stats = worker_stats(db)
        for w in db.scalars(select(Worker).where(Worker.is_active.is_(True))):
            active, done = stats.get(w.id, (0, 0))
            workers.append({"id": w.id, "full_name": w.full_name, "specialty": w.specialty,
                            "active": active, "resolved": done})
        workers.sort(key=lambda w: (-w["active"], -w["resolved"], w["full_name"]))
        workers = workers[:6]
    return build_dashboard(issues, workers)
