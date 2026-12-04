"""Есептер: файлға экспорттау және email-ге жіберу: /reports"""
from datetime import date
from pathlib import Path
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.actions import log_action
from app.database import get_db
from app.models import Report, User
from app.security import get_current_user
from app.services import report_builder as rb
from app.services.emailer import EmailError, is_valid_email, send_email

router = APIRouter(prefix="/reports", tags=["Есептер"])
FILES_DIR = Path(__file__).resolve().parent.parent.parent / "reports_files"

Format = Literal["pdf", "xlsx", "csv"]


class ReportFilters(BaseModel):
    status: Literal["new", "in_progress", "resolved", "rejected"] | None = None
    category_id: int | None = None
    date_from: date | None = None
    date_to: date | None = None


class EmailReportIn(BaseModel):
    to: str = Field(max_length=255)
    format: Format = "pdf"
    message: str | None = Field(default=None, max_length=2000)
    filters: ReportFilters = ReportFilters()


def make_report(db: Session, user: User, fmt: str, filters: ReportFilters,
                title: str = "ClassFix: өтінімдер бойынша есеп") -> tuple[bytes, str]:
    if filters.date_from and filters.date_to and filters.date_from > filters.date_to:
        raise HTTPException(400, "Басталу күні аяқталу күнінен кейін болмауы керек")
    issues, stats = rb.collect(db, user, filters.model_dump())
    try:
        data = rb.build(fmt, issues, stats, title)
    except RuntimeError as e:
        raise HTTPException(500, str(e))
    name = rb.filename(fmt)
    # Көшірмесін серверде сақтаймыз және тізімге жазамыз
    FILES_DIR.mkdir(exist_ok=True)
    (FILES_DIR / name).write_bytes(data)
    report = Report(user_id=user.id, title=title, file_format=fmt, file_path=f"reports_files/{name}",
                    filters={k: str(v) for k, v in filters.model_dump().items() if v is not None})
    db.add(report)
    db.flush()
    log_action(db, user, "export", "report", report.id, {"format": fmt, "rows": len(issues)})
    db.commit()
    return data, name


@router.get("/export")
def export(format: Format = "pdf", status: str | None = None, category_id: int | None = None,
           date_from: date | None = None, date_to: date | None = None,
           db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Есеп файлын жасап, жүктеуге береді."""
    filters = ReportFilters(status=status or None, category_id=category_id,
                            date_from=date_from, date_to=date_to)
    data, name = make_report(db, user, format, filters)
    return Response(content=data, media_type=rb.MIME[format],
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})


@router.post("/email")
def email_report(data: EmailReportIn, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    """Есепті жасап, тіркеме ретінде email-ге жіберу."""
    if not is_valid_email(data.to.strip()):
        raise HTTPException(400, "Алушының электрондық поштасы қате")
    content, name = make_report(db, user, data.format, data.filters)
    body = (data.message.strip() + "\n\n" if data.message and data.message.strip() else "") + \
        f"ClassFix жүйесінің есебі тіркемеде ({data.format.upper()}).\nЖіберген: {user.full_name} ({user.email})"
    try:
        delivery = send_email(db, user, data.to, "ClassFix: өтінімдер бойынша есеп", body,
                              [(name, content, rb.MIME[data.format])])
    except EmailError as e:
        raise HTTPException(502, str(e))
    log_action(db, user, "email", "report", None, {"to_email": data.to, "format": data.format})
    db.commit()
    return {"detail": f"Есеп {data.to} мекенжайына жіберілді", "delivery": delivery, "file": name}


@router.get("")
def list_reports(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Бұрын жасалған есептер (әкімші — барлығы)."""
    stmt = select(Report, User.full_name).outerjoin(User, Report.user_id == User.id) \
        .order_by(Report.created_at.desc()).limit(50)
    if user.role != "admin":
        stmt = stmt.where(Report.user_id == user.id)
    return [{"id": r.id, "title": r.title, "format": r.file_format, "file": r.file_path,
             "filters": r.filters, "user": name, "created_at": r.created_at}
            for r, name in db.execute(stmt)]
