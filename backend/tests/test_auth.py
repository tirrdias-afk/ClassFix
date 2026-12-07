"""Тіркеу, авторизация, профиль, құпиясөз және оны қалпына келтіру."""
import email
import re

from conftest import TEST_PASSWORD


def test_register_and_duplicate(client):
    data = {"full_name": "Жаңа Мұғалім", "email": "New@Test.kz", "password": "secret1", "role": "teacher"}
    r = client.post("/auth/register", json=data)
    assert r.status_code == 201
    assert r.json()["email"] == "new@test.kz"  # пошта кіші әріппен сақталады
    assert "password" not in r.json() and "password_hash" not in r.json()
    r = client.post("/auth/register", json=data)
    assert r.status_code == 409
    assert "бұрын тіркелген" in r.json()["detail"]


def test_register_cannot_become_admin(client):
    r = client.post("/auth/register", json={"full_name": "Хакер", "email": "h@test.kz",
                                            "password": "secret1", "role": "admin"})
    assert r.status_code == 422


def test_register_validation(client):
    r = client.post("/auth/register", json={"full_name": "А", "email": "bad", "password": "1"})
    assert r.status_code == 422
    for field in ("Аты-жөні", "Электрондық пошта", "Құпиясөз"):
        assert field in r.json()["detail"]


def test_password_is_hashed(client):
    from sqlalchemy import select
    from app.database import SessionLocal
    from app.models import User
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "new@test.kz"))
        assert user.password_hash.startswith("$2b$")  # bcrypt
        assert "secret1" not in user.password_hash


def test_login(client, teacher):
    assert client.post("/auth/login", json={"email": teacher["email"], "password": "wrong"}).json()["detail"] == "Пошта немесе құпиясөз қате"
    assert client.post("/auth/login", json={"email": "nobody@test.kz", "password": "x"}).status_code == 401
    r = client.post("/auth/login", json={"email": teacher["email"], "password": TEST_PASSWORD})
    assert r.status_code == 200 and r.json()["access_token"]


def test_protected_routes_need_token(client):
    for path in ("/auth/me", "/issues", "/stats/overview", "/history", "/ai/insights"):
        assert client.get(path).status_code == 401, path
    assert client.get("/auth/me", headers={"Authorization": "Bearer xxx"}).status_code == 401


def test_profile_update(client, teacher):
    r = client.put("/auth/me", headers=teacher["headers"],
                   json={"full_name": "Тест Мұғалім", "phone": "+7 701 111 22 33", "department": "АЖ"})
    assert r.status_code == 200 and r.json()["phone"] == "+7 701 111 22 33"
    assert client.get("/auth/me", headers=teacher["headers"]).json()["department"] == "АЖ"
    assert client.put("/auth/me", headers=teacher["headers"], json={"full_name": "A", "phone": "abc"}).status_code == 422


def test_change_password(client, other_teacher):
    h = other_teacher["headers"]
    r = client.post("/auth/change-password", headers=h, json={"old_password": "wrong", "new_password": "newpass1"})
    assert r.status_code == 400 and r.json()["detail"] == "Ескі құпиясөз қате"
    assert client.post("/auth/change-password", headers=h,
                       json={"old_password": TEST_PASSWORD, "new_password": "newpass1"}).status_code == 200
    assert client.post("/auth/login", json={"email": other_teacher["email"], "password": "newpass1"}).status_code == 200
    client.post("/auth/change-password", headers=h, json={"old_password": "newpass1", "new_password": TEST_PASSWORD})


def _code_from_outbox(outbox) -> str:
    eml = sorted(outbox.glob("*reset_code.eml"))[-1]
    body = email.message_from_bytes(eml.read_bytes()).get_payload(decode=True).decode("utf-8")
    return re.search(r"коды: (\d{6})", body).group(1)


def test_forgot_and_reset_password(client, teacher, outbox):
    assert client.post("/auth/forgot-password", json={"email": "nobody@test.kz"}).status_code == 404
    r = client.post("/auth/forgot-password", json={"email": teacher["email"]})
    assert r.status_code == 200 and r.json()["delivery"] == "outbox"
    code = _code_from_outbox(outbox)
    wrong = "000000" if code != "000000" else "111111"
    r = client.post("/auth/reset-password", json={"email": teacher["email"], "code": wrong, "new_password": "reset12"})
    assert r.status_code == 400 and "Қалған әрекет" in r.json()["detail"]
    assert client.post("/auth/reset-password", json={"email": teacher["email"], "code": code,
                                                     "new_password": "reset12"}).status_code == 200
    # Код екінші рет жарамайды
    assert client.post("/auth/reset-password", json={"email": teacher["email"], "code": code,
                                                     "new_password": "reset12"}).status_code == 400
    assert client.post("/auth/login", json={"email": teacher["email"], "password": "reset12"}).status_code == 200
    # Құпиясөзді қайтарамыз
    client.post("/auth/change-password", headers=teacher["headers"],
                json={"old_password": "reset12", "new_password": TEST_PASSWORD})


def test_reset_code_attempt_limit(client, other_teacher, outbox):
    client.post("/auth/forgot-password", json={"email": other_teacher["email"]})
    code = _code_from_outbox(outbox)
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        client.post("/auth/reset-password", json={"email": other_teacher["email"], "code": wrong, "new_password": "x12345"})
    r = client.post("/auth/reset-password", json={"email": other_teacher["email"], "code": code, "new_password": "x12345"})
    assert r.status_code == 429  # 5 қате әрекеттен кейін бұғатталады
