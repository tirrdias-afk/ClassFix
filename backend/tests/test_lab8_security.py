"""№8 зертханалық жұмыс — 5-тапсырма: қауіпсіздік тестілеуі (тек тест базасында).

Міндетті 5 сценарий + қосымша: әлсіз құпиясөздер, рөлдер, SQL-инъекция,
қолдан жасалған токен, қате хабарламасы мен логтардағы құпия ақпарат.
"""
import logging
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from sqlalchemy import select

from conftest import TEST_PASSWORD


# ---------- 1. Бос пароль ----------

def test_empty_password_is_rejected(client, teacher):
    assert client.post("/auth/login", json={"email": teacher["email"], "password": ""}).status_code == 422
    r = client.post("/auth/register", json={"full_name": "Бос Пароль", "email": "empty@test.kz",
                                            "password": ""})
    assert r.status_code == 422


# ---------- 2. Қате логин ----------

def test_wrong_login_gives_same_answer(client, teacher):
    """Тіркелмеген пошта мен қате құпиясөзге бірдей жауап → пошталарды «теріп» білуге болмайды."""
    wrong_pass = client.post("/auth/login", json={"email": teacher["email"], "password": "Wrong123"})
    no_user = client.post("/auth/login", json={"email": "ghost@test.kz", "password": "Wrong123"})
    assert wrong_pass.status_code == no_user.status_code == 401
    assert wrong_pass.json() == no_user.json() == {"detail": "Пошта немесе құпиясөз қате"}
    assert "access_token" not in wrong_pass.text


# ---------- 3. Рұқсатсыз API сұранысы ----------

def test_unauthorized_requests(client):
    assert client.get("/issues").status_code == 401
    assert client.get("/issues", headers={"Authorization": "Bearer not-a-token"}).status_code == 401
    assert client.get("/issues", headers={"Authorization": "Basic YWRtaW46YWRtaW4="}).status_code == 401


def test_forged_and_expired_tokens(client, admin):
    from app.config import JWT_ALGORITHM, SECRET_KEY
    now = datetime.now(timezone.utc)
    forged = jwt.encode({"sub": str(admin["id"]), "role": "admin", "exp": now + timedelta(hours=1)},
                        "guessed-secret", algorithm="HS256")
    assert client.get("/issues", headers={"Authorization": f"Bearer {forged}"}).status_code == 401

    expired = jwt.encode({"sub": str(admin["id"]), "exp": now - timedelta(minutes=1)},
                         SECRET_KEY, algorithm=JWT_ALGORITHM)
    r = client.get("/issues", headers={"Authorization": f"Bearer {expired}"})
    assert r.status_code == 401 and "мерзімі бітті" in r.json()["detail"]

    unsigned = jwt.encode({"sub": str(admin["id"]), "exp": now + timedelta(hours=1)}, None, algorithm="none")
    assert client.get("/issues", headers={"Authorization": f"Bearer {unsigned}"}).status_code == 401


def test_secret_key_is_not_the_old_default():
    from app.config import SECRET_KEY
    assert SECRET_KEY != "dev-secret-key-change-me" and len(SECRET_KEY) >= 16


# ---------- 4. Қате деректер форматы ----------

@pytest.mark.parametrize("body", [
    {"email": "not-an-email", "password": "Test1234"},
    {"email": 12345, "password": "Test1234"},
    {"password": "Test1234"},
    ["array", "instead", "of", "object"],
])
def test_wrong_data_format(client, body):
    assert client.post("/auth/login", json=body).status_code == 422


def test_wrong_types_in_issue(client, teacher):
    r = client.post("/issues", headers=teacher["headers"],
                    json={"room_id": "бірінші", "title": "Тест", "priority": "super-high"})
    assert r.status_code == 422


# ---------- 5. Қарапайым пайдаланушының әкімші әрекеті ----------

@pytest.mark.parametrize("method,path,body", [
    ("POST", "/rooms", {"building_id": 1, "number": "HACK-1"}),
    ("DELETE", "/rooms/1", None),
    ("POST", "/workers", {"full_name": "Хакер Шебер", "specialty": "Электрик"}),
    ("DELETE", "/workers/1", None),
    ("PUT", "/decision/criteria/1", {"weight": 0.9}),
])
def test_teacher_cannot_do_admin_actions(client, teacher, method, path, body):
    r = client.request(method, path, headers=teacher["headers"], json=body)
    assert r.status_code == 403, (method, path, r.status_code)
    assert r.json()["detail"] == "Бұл әрекетке рұқсатыңыз жоқ"


def test_teacher_sees_only_own_history(client, teacher, admin):
    """Мұғалім басқа біреудің user_id-ін жіберсе де, тек өз әрекеттерін көреді."""
    rows = client.get("/history", headers=teacher["headers"], params={"user_id": admin["id"]}).json()
    assert rows and {row["user"] for row in rows} == {"Тест Мұғалім"}


def test_register_cannot_create_admin(client):
    r = client.post("/auth/register", json={"full_name": "Жалған Әкімші", "email": "fake-admin@test.kz",
                                            "password": "Strong123", "role": "admin"})
    assert r.status_code == 422


def test_teacher_cannot_edit_foreign_issue(client, other_teacher, new_issue):
    r = client.put(f"/issues/{new_issue['id']}", headers=other_teacher["headers"],
                   json={"room_id": new_issue["room_id"], "title": "Бөтен өтінімді өзгерту"})
    assert r.status_code in (403, 404)


# ---------- Әлсіз құпиясөздер ----------

@pytest.mark.parametrize("password,reason", [
    ("12", "Құпиясөз"),                                  # тым қысқа
    ("abcdefg", "бір әріп пен бір цифр"),                # тек әріп
    ("12345678", "бір әріп пен бір цифр"),               # тек цифр
    ("qwerty123", "тым оңай"),                           # жиі кездесетін
    ("Password1", "тым оңай"),
])
def test_weak_passwords_are_rejected(client, password, reason):
    r = client.post("/auth/register", json={"full_name": "Әлсіз Пароль", "email": "weak@test.kz",
                                            "password": password})
    assert r.status_code == 422
    assert reason in r.json()["detail"]


def test_strong_password_is_accepted(client):
    r = client.post("/auth/register", json={"full_name": "Мықты Пароль", "email": "strong@test.kz",
                                            "password": "Aud1toriya"})
    assert r.status_code == 201


# ---------- Енгізуді валидациялау: SQL-инъекция, XSS ----------

def test_sql_injection_in_search_is_harmless(client, admin):
    from app.database import SessionLocal
    from app.models import User
    h = admin["headers"]
    for payload in ("' OR '1'='1", "'; DROP TABLE users; --", "%' UNION SELECT password_hash FROM users --"):
        r = client.get("/issues", headers=h, params={"q": payload})
        assert r.status_code == 200
        assert r.json() == []                       # мәтін ретінде ізделді, ештеңе табылмады
    with SessionLocal() as db:                      # users кестесі орнында
        assert db.scalar(select(User).where(User.email == admin["email"])) is not None


def test_script_text_is_stored_as_plain_text(client, teacher, room_id):
    title = "<script>alert('x')</script> проектор"
    r = client.post("/issues", headers=teacher["headers"], json={"room_id": room_id, "title": title})
    assert r.status_code == 201 and r.json()["title"] == title   # орындалмайды, тек мәтін


# ---------- Құпия ақпарат қате хабарламаларында және логтарда ----------

SECRET_MARKERS = ("password_hash", "$2b$", "Traceback", "psycopg", "sqlalchemy", "SELECT ", "SECRET_KEY")


def test_responses_do_not_leak_secrets(client, admin, teacher):
    responses = [
        client.get("/auth/me", headers=teacher["headers"]),
        client.post("/auth/login", json={"email": teacher["email"], "password": TEST_PASSWORD}),
        client.post("/auth/login", json={"email": teacher["email"], "password": "Wrong123"}),
        client.post("/rooms", headers=admin["headers"], json={"building_id": 999999, "number": "X"}),
        client.post("/rooms", headers=admin["headers"], content=b"{broken"),
        client.get("/issues/abc", headers=admin["headers"]),
    ]
    for r in responses:
        for marker in SECRET_MARKERS:
            assert marker not in r.text, (r.request.url, marker)
    assert "password" not in client.get("/auth/me", headers=teacher["headers"]).json()


def test_passwords_are_not_written_to_logs(client, caplog):
    """Құпиясөз action_log кестесіне де, Python логтарына да түспейді; базада тек bcrypt хэші."""
    from app.database import SessionLocal
    from app.models import ActionLog, User
    secret = "Unique7Secret"
    with caplog.at_level(logging.DEBUG):
        client.post("/auth/register", json={"full_name": "Лог Тексеру", "email": "logcheck@test.kz",
                                            "password": secret})
        client.post("/auth/login", json={"email": "logcheck@test.kz", "password": secret})
        client.post("/auth/login", json={"email": "logcheck@test.kz", "password": secret + "x"})
    assert secret not in caplog.text

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "logcheck@test.kz"))
        assert user.password_hash.startswith("$2b$") and secret not in user.password_hash
        for row in db.scalars(select(ActionLog).where(ActionLog.user_id == user.id)):
            assert secret not in str(row.details or "")
