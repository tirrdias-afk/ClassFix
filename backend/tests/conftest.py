"""Тесттерге ортақ дайындық.

Тесттер негізгі «Classfix» базасына ТИМЕЙДІ: сол PostgreSQL серверінде бөлек
«classfix_test» базасы жасалып, әр іске қосылған сайын тазаланады.
Хаттар SMTP-ге емес, уақытша папкаға сақталады.

Іске қосу (backend папкасынан):  python -m pytest -v
"""
import os
import sys
from pathlib import Path

import pytest
from dotenv import load_dotenv
from sqlalchemy.engine import make_url

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

# app.* импортталмай тұрып, тест базасын көрсетеміз
load_dotenv(BACKEND / ".env")
_url = make_url(os.environ.get("DATABASE_URL", "postgresql+psycopg://postgres:postgres@localhost:5432/classfix"))
os.environ["DATABASE_URL"] = _url.set(database="classfix_test").render_as_string(hide_password=False)
os.environ["SMTP_HOST"] = ""  # хаттар файлға сақталады

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402

TEST_PASSWORD = "Test1234"


@pytest.fixture(scope="session", autouse=True)
def database():
    """Тест базасын нөлден жасау: schema.sql + seed.sql."""
    url = make_url(os.environ["DATABASE_URL"])
    server = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with server.connect() as conn:
        conn.execute(text("SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                          "WHERE datname = 'classfix_test' AND pid <> pg_backend_pid()"))
        conn.execute(text('DROP DATABASE IF EXISTS "classfix_test"'))
        conn.execute(text('CREATE DATABASE "classfix_test"'))
    server.dispose()

    from app.database import engine
    with engine.begin() as conn:
        for name in ("schema.sql", "seed.sql"):
            conn.exec_driver_sql((BACKEND / "database" / name).read_text(encoding="utf-8"))
    yield
    engine.dispose()


@pytest.fixture(scope="session")
def client(database):
    from app.main import app
    return TestClient(app)


@pytest.fixture(autouse=True)
def outbox(tmp_path, monkeypatch):
    """Әр тестте хаттар жеке уақытша папкаға түседі."""
    from app.services import emailer
    monkeypatch.setattr(emailer, "OUTBOX", tmp_path / "outbox")
    return tmp_path / "outbox"


def _make_user(email: str, role: str, name: str) -> dict:
    from sqlalchemy import select
    from app.database import SessionLocal
    from app.models import User
    from app.security import create_access_token, hash_password
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            user = User(full_name=name, email=email, password_hash=hash_password(TEST_PASSWORD), role=role)
            db.add(user)
            db.commit()
            db.refresh(user)
        return {"id": user.id, "email": email, "headers": {"Authorization": f"Bearer {create_access_token(user)}"}}


@pytest.fixture(scope="session")
def admin(database):
    return _make_user("admin@test.kz", "admin", "Тест Әкімші")


@pytest.fixture(scope="session")
def teacher(database):
    return _make_user("teacher@test.kz", "teacher", "Тест Мұғалім")


@pytest.fixture(scope="session")
def other_teacher(database):
    return _make_user("teacher2@test.kz", "teacher", "Екінші Мұғалім")


@pytest.fixture(scope="session")
def room_id(client, admin):
    return client.get("/rooms", headers=admin["headers"]).json()[0]["id"]


@pytest.fixture
def new_issue(client, teacher, room_id):
    """Мұғалімнің жаңа өтінімі."""
    r = client.post("/issues", headers=teacher["headers"],
                    json={"room_id": room_id, "title": "Проектор қосылмайды", "priority": "high",
                          "description": "Сабақ өтпей тұр"})
    assert r.status_code == 201, r.text
    return r.json()
