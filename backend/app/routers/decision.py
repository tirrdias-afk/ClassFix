"""Шешім қабылдау (SAW әдісі): /decision/..., /issues/{id}/options"""
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.actions import log_action
from app.database import get_db
from app.models import DecisionCriterion, Issue, OptionValue, RepairOption, User
from app.security import get_current_user, require_roles
from app.services.saw import explain, saw

router = APIRouter(tags=["Шешім қабылдау"])
admin_only = require_roles("admin")


class CriterionIn(BaseModel):
    weight: float = Field(gt=0, le=1)


class OptionIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    values: dict[int, float]  # {criterion_id: мән}


def criteria_list(db: Session) -> list[dict]:
    return [{"id": c.id, "name": c.name, "weight": float(c.weight),
             "is_benefit": c.is_benefit, "unit": c.unit}
            for c in db.scalars(select(DecisionCriterion).order_by(DecisionCriterion.id))]


def option_to_dict(o: RepairOption) -> dict:
    return {"id": o.id, "name": o.name, "description": o.description,
            "score": float(o.score) if o.score is not None else None, "is_chosen": o.is_chosen,
            "values": {v.criterion_id: float(v.value) for v in o.values}}


def get_issue(db: Session, issue_id: int) -> Issue:
    issue = db.get(Issue, issue_id)
    if issue is None:
        raise HTTPException(404, "Өтінім табылмады")
    return issue


def load_options(db: Session, issue_id: int) -> list[RepairOption]:
    return list(db.scalars(select(RepairOption).where(RepairOption.issue_id == issue_id)
                           .options(selectinload(RepairOption.values)).order_by(RepairOption.id)))


@router.get("/decision/criteria")
def get_criteria(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return criteria_list(db)


@router.put("/decision/criteria/{criterion_id}")
def set_weight(criterion_id: int, data: CriterionIn, db: Session = Depends(get_db),
               user: User = Depends(admin_only)):
    c = db.get(DecisionCriterion, criterion_id)
    if c is None:
        raise HTTPException(404, "Критерий табылмады")
    c.weight = Decimal(str(round(data.weight, 3)))
    log_action(db, user, "update", "criterion", c.id, {"weight": data.weight})
    db.commit()
    return criteria_list(db)


@router.get("/issues/{issue_id}/options")
def list_options(issue_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    get_issue(db, issue_id)
    return [option_to_dict(o) for o in load_options(db, issue_id)]


@router.post("/issues/{issue_id}/options", status_code=201)
def add_option(issue_id: int, data: OptionIn, db: Session = Depends(get_db),
               user: User = Depends(admin_only)):
    get_issue(db, issue_id)
    criteria_ids = {c["id"] for c in criteria_list(db)}
    if set(data.values) != criteria_ids:
        raise HTTPException(400, "Барлық критерий бойынша мән енгізіңіз")
    if any(v < 0 for v in data.values.values()):
        raise HTTPException(400, "Мәндер теріс болмауы керек")
    option = RepairOption(issue_id=issue_id, name=data.name.strip(), description=data.description)
    option.values = [OptionValue(criterion_id=cid, value=Decimal(str(v))) for cid, v in data.values.items()]
    db.add(option)
    db.flush()
    log_action(db, user, "create", "option", option.id, {"issue": issue_id, "name": option.name})
    db.commit()
    return option_to_dict(option)


@router.delete("/options/{option_id}", status_code=204)
def delete_option(option_id: int, db: Session = Depends(get_db), user: User = Depends(admin_only)):
    option = db.get(RepairOption, option_id)
    if option is None:
        raise HTTPException(404, "Нұсқа табылмады")
    log_action(db, user, "delete", "option", option.id)
    db.delete(option)
    db.commit()


@router.post("/issues/{issue_id}/decide")
def decide(issue_id: int, db: Session = Depends(get_db), user: User = Depends(admin_only)):
    """SAW есептеп, ең тиімді нұсқаны белгілеу."""
    get_issue(db, issue_id)
    options = load_options(db, issue_id)
    if len(options) < 2:
        raise HTTPException(400, "Салыстыру үшін кемінде екі нұсқа қосыңыз")
    criteria = criteria_list(db)
    try:
        result = saw([option_to_dict(o) for o in options], criteria)
    except ValueError as e:
        raise HTTPException(400, str(e))

    scores = {r["id"]: r["score"] for r in result["ranking"]}
    for o in options:
        o.score = Decimal(str(scores[o.id]))
        o.is_chosen = o.id == result["best"]["id"]
    log_action(db, user, "decision", "issue", issue_id,
               {"best": result["best"]["name"], "score": result["best"]["score"]})
    db.commit()
    return {**result, "criteria": criteria, "explanation": explain(result, criteria)}
