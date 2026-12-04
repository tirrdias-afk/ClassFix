"""Жасанды интеллект: /ai/classify, /ai/insights, /ai/model"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.actions import log_action
from app.database import get_db
from app.models import Category, Issue, Room, User
from app.routers.stats import compute_overview
from app.security import get_current_user
from app.services import ai

router = APIRouter(prefix="/ai", tags=["Жасанды интеллект"])

# Үйретілген модельдер жадта сақталады; өтінімдер өзгерсе — қайта үйретіледі
_cache: dict = {"signature": None, "models": None}


class TextIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


def issue_text(i: Issue) -> str:
    return f"{i.title}. {i.description or ''}"


def get_models(db: Session) -> dict:
    signature = db.execute(select(func.count(Issue.id), func.max(Issue.updated_at))).one()
    if _cache["signature"] != tuple(signature) or _cache["models"] is None:
        issues = db.scalars(select(Issue).options(selectinload(Issue.category))).all()
        examples = [{"text": issue_text(i), "category": i.category.name if i.category else None,
                     "priority": i.priority} for i in issues]
        _cache["models"] = ai.train_models(examples)
        _cache["signature"] = tuple(signature)
    return _cache["models"]


def classify_issue(db: Session, issue: Issue):
    """Жаңа өтінімге ЖИ нәтижесін жазу (issues.ai_* өрістері)."""
    result = ai.classify(get_models(db), issue_text(issue))
    if not result["ok"]:
        return
    cat = db.scalar(select(Category).where(Category.name == result["category"]["name"]))
    issue.ai_category_id = cat.id if cat else None
    issue.ai_priority = result["priority"]["value"]
    issue.ai_confidence = result["category"]["confidence"]
    issue.ai_explanation = result["explanation"]


@router.post("/classify")
def classify(data: TextIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Мәтін бойынша санат пен басымдықты болжау (интеллектуалды талдау)."""
    result = ai.classify(get_models(db), data.text)
    if result.get("ok"):
        cat = db.scalar(select(Category).where(Category.name == result["category"]["name"]))
        result["category"]["id"] = cat.id if cat else None
    return result


@router.get("/insights")
def insights(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Болжам + ұсыныстар + шектеулер."""
    issues = db.scalars(select(Issue).options(
        selectinload(Issue.room).selectinload(Room.building),
        selectinload(Issue.category), selectinload(Issue.item))).all()
    overview = compute_overview(list(issues), 12)
    months = overview["by_month"]
    created = [m["created"] for m in months]
    total_fc = ai.linear_forecast(created)

    # Санат бойынша болжам (ең көп 4 санат)
    per_cat = []
    for c in overview["by_category"][:4]:
        series = []
        for m in months:
            series.append(sum(1 for i in issues if i.category and i.category.name == c["name"]
                              and f"{i.created_at.year}-{i.created_at.month:02d}" == m["month"]))
        fc = ai.linear_forecast(series)
        trend = "өсу" if fc["slope"] > 0.05 else ("төмендеу" if fc["slope"] < -0.05 else "тұрақты")
        per_cat.append({"name": c["name"], "next": fc["next"], "trend": trend, "slope": fc["slope"]})

    log_action(db, user, "ai", "insights", None)
    db.commit()
    return {
        "history": months,
        "forecast": {"month": ai.next_month_label(months[-1]["month"]), **total_fc},
        "by_category": per_cat,
        "recommendations": ai.recommendations(list(issues)),
        "limitations": ai.LIMITATIONS,
    }


@router.get("/model")
def model_info(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    """Модель туралы: неше мысалда үйретілді және кросс-валидация дәлдігі."""
    issues = db.scalars(select(Issue).options(selectinload(Issue.category))).all()
    texts = [issue_text(i) for i in issues if i.category]
    cats = [i.category.name for i in issues if i.category]
    prs = [i.priority for i in issues if i.category]
    return {
        "examples": len(texts),
        "category_accuracy": ai.cross_validate(texts, cats) if len(texts) >= 10 else None,
        "priority_accuracy": ai.cross_validate(texts, prs) if len(texts) >= 10 else None,
        "method": "Көпмүшелік Naive Bayes (Лаплас тегістеуі) + сызықтық регрессия",
    }
