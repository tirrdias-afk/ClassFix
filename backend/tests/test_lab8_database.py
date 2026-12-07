"""№8 зертханалық жұмыс — 3-тапсырма: деректер қорының интеграциялық тестілеуі.

Алгоритм: қосылу → енгізу → оқу → өзгерту → жою → транзакцияны тексеру.
Күрделендірілген бөлім: транзакция ортасында әдейі қате жасап, база өзгеріссіз
қалғанын (ROLLBACK) және деректердің тұтастығы сақталғанын тексереміз.
"""
import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError


@pytest.fixture
def db(database):
    from app.database import SessionLocal
    with SessionLocal() as session:
        yield session


def _ids(db):
    from app.models import Room, User
    room = db.scalar(select(Room.id).limit(1))
    user = db.scalar(select(User.id).limit(1))
    return room, user


def _count(db, model):
    return db.scalar(select(func.count()).select_from(model))


def test_connection(db):
    assert db.execute(text("SELECT 1")).scalar() == 1
    assert db.execute(text("SELECT current_database()")).scalar() == "classfix_test"


def test_crud_directly_in_database(db):
    from app.models import Issue
    room_id, user_id = _ids(db)

    # Енгізу
    issue = Issue(room_id=room_id, reporter_id=user_id, title="DB-тест: парта сынған")
    db.add(issue)
    db.commit()
    assert issue.id is not None
    assert issue.status == "new" and issue.priority == "medium"   # DEFAULT мәндер

    # Оқу
    found = db.get(Issue, issue.id)
    assert found.title == "DB-тест: парта сынған"

    # Өзгерту — триггер resolved_at уақытын өзі қояды
    found.status = "resolved"
    db.commit()
    db.refresh(found)
    assert found.resolved_at is not None

    # Жою
    db.delete(found)
    db.commit()
    assert db.get(Issue, issue.id) is None


def test_transaction_rollback_on_not_null_violation(db):
    """Міндетті өріс бос (title = NULL) → бүкіл транзакция кері қайтарылады."""
    from app.models import Issue
    room_id, user_id = _ids(db)
    before = _count(db, Issue)

    db.add(Issue(room_id=room_id, reporter_id=user_id, title="Дұрыс жазба"))   # 1-жазба дұрыс
    db.add(Issue(room_id=room_id, reporter_id=user_id, title=None))            # 2-жазба қате
    with pytest.raises(IntegrityError) as err:
        db.commit()
    assert "title" in str(err.value.orig)        # база қай өріс бұзылғанын хабарлады
    db.rollback()

    assert _count(db, Issue) == before           # дұрыс жазба да сақталмады
    assert db.scalar(select(func.count()).where(Issue.title == "Дұрыс жазба")) == 0


def test_transaction_rollback_on_check_constraint(db):
    from app.models import Issue
    room_id, user_id = _ids(db)
    before = _count(db, Issue)
    db.add(Issue(room_id=room_id, reporter_id=user_id, title="Қате басымдық", priority="super"))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    assert _count(db, Issue) == before


def test_foreign_key_protects_integrity(db):
    from app.models import Issue
    _, user_id = _ids(db)
    db.add(Issue(room_id=987654, reporter_id=user_id, title="Жоқ кабинет"))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_cascade_delete_removes_status_history(db):
    from app.models import Issue, IssueStatusHistory
    room_id, user_id = _ids(db)
    issue = Issue(room_id=room_id, reporter_id=user_id, title="Каскад тесті")
    db.add(issue)
    db.flush()
    db.add(IssueStatusHistory(issue_id=issue.id, old_status=None, new_status="new", changed_by=user_id))
    db.commit()
    issue_id = issue.id

    db.delete(issue)
    db.commit()
    left = db.scalar(select(func.count()).where(IssueStatusHistory.issue_id == issue_id))
    assert left == 0


def test_api_reports_db_error_without_partial_write(client, admin, room_id):
    """Қайталанған кабинет нөмірі → 409, базада екінші жазба пайда болмайды."""
    h = admin["headers"]
    building_id = client.get("/buildings", headers=h).json()[0]["id"]
    body = {"building_id": building_id, "number": "L8-DUP", "floor": 1}
    first = client.post("/rooms", headers=h, json=body)
    assert first.status_code == 201
    r = client.post("/rooms", headers=h, json=body)
    assert r.status_code == 409
    assert "кабинет бар" in r.json()["detail"]
    same = [x for x in client.get("/rooms", headers=h).json() if x["number"] == "L8-DUP"]
    assert len(same) == 1
    client.delete(f"/rooms/{first.json()['id']}", headers=h)
