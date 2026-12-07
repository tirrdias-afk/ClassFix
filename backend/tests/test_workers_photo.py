"""Жұмысшылар (шеберлер) және сынған заттың суреті."""
import pytest

from app.routers import issues as issues_router

JPEG = bytes([0xFF, 0xD8, 0xFF, 0xE0]) + b"\x00" * 100
PNG = bytes([0x89]) + b"PNG\r\n\x1a\n" + b"\x00" * 50


@pytest.fixture
def uploads(tmp_path, monkeypatch):
    """Суреттер нақты uploads/ папкасына емес, уақытша папкаға жазылады."""
    folder = tmp_path / "uploads" / "issues"
    monkeypatch.setattr(issues_router, "UPLOADS", folder)
    return folder


def categories(client, h):
    return {c["name"]: c["id"] for c in client.get("/categories", headers=h).json()}


def test_workers_list_and_filter(client, teacher):
    h = teacher["headers"]
    everyone = client.get("/workers", headers=h).json()
    assert len(everyone) >= 9 and all(w["is_active"] for w in everyone)
    plumbing = categories(client, h)["Сантехника"]
    plumbers = client.get("/workers", headers=h, params={"category_id": plumbing}).json()
    assert plumbers and all(w["category_id"] == plumbing and w["specialty"] == "Сантехник" for w in plumbers)


def test_create_worker_admin_only(client, admin, teacher):
    body = {"full_name": "Тест Шебер", "specialty": "Электрик",
            "category_id": categories(client, admin["headers"])["Электр"]}
    assert client.post("/workers", headers=teacher["headers"], json=body).status_code == 403
    r = client.post("/workers", headers=admin["headers"], json=body)
    assert r.status_code in (200, 201) and r.json()["full_name"] == "Тест Шебер"


def test_issue_with_worker(client, teacher, room_id):
    h = teacher["headers"]
    worker = client.get("/workers", headers=h).json()[0]
    r = client.post("/issues", headers=h, json={"room_id": room_id, "title": "Шам жанбайды",
                                                 "worker_id": worker["id"]})
    assert r.status_code in (200, 201)
    body = r.json()
    assert body["worker_id"] == worker["id"] and body["worker"] == worker["full_name"]
    assert body["category_id"] is not None  # санат жіберілмесе — ЖИ анықтайды
    assert client.post("/issues", headers=h, json={"room_id": room_id, "title": "Шам жанбайды",
                                                    "worker_id": 999999}).status_code == 404


def test_photo_upload_and_download(client, teacher, other_teacher, new_issue, uploads):
    h, iid = teacher["headers"], new_issue["id"]
    url = f"/issues/{iid}/photo"
    assert client.get(url, headers=h).status_code == 404
    # Тексерулер: түрі, бос, сурет емес
    assert client.post(url, headers={**h, "Content-Type": "image/gif"}, content=b"GIF89a").status_code == 415
    assert client.post(url, headers={**h, "Content-Type": "image/jpeg"}, content=b"").status_code == 400
    assert client.post(url, headers={**h, "Content-Type": "image/png"}, content=JPEG).status_code == 400
    # Дұрыс сурет
    r = client.post(url, headers={**h, "Content-Type": "image/jpeg"}, content=JPEG)
    assert r.status_code == 200 and (uploads / f"{iid}.jpg").exists()
    assert client.get(f"/issues/{iid}", headers=h).json()["has_photo"] is True
    got = client.get(url, headers=h)
    assert got.status_code == 200 and got.content == JPEG
    # PNG-ге ауыстырса — ескі файл өшеді
    assert client.post(url, headers={**h, "Content-Type": "image/png"}, content=PNG).status_code == 200
    assert sorted(p.name for p in uploads.iterdir()) == [f"{iid}.png"]
    # Бөтен мұғалім көре алмайды
    assert client.get(url, headers=other_teacher["headers"]).status_code == 404


def test_photo_too_big(client, teacher, new_issue, uploads, monkeypatch):
    monkeypatch.setattr(issues_router, "MAX_PHOTO_BYTES", 50)
    r = client.post(f"/issues/{new_issue['id']}/photo",
                    headers={**teacher["headers"], "Content-Type": "image/jpeg"}, content=JPEG)
    assert r.status_code == 413


def test_worker_update_search_and_deactivate(client, admin, teacher, room_id):
    h = admin["headers"]
    cats = categories(client, h)
    w = client.post("/workers", headers=h, json={"full_name": "Жаңа Шебер", "specialty": "Сантехник",
                                                 "category_id": cats["Сантехника"], "phone": "+7 700 000 00 01"}).json()
    # Іздеу: аты-жөні мен телефоны бойынша
    assert [x["id"] for x in client.get("/workers", headers=h, params={"q": "Жаңа Шеб"}).json()] == [w["id"]]
    assert any(x["id"] == w["id"] for x in client.get("/workers", headers=h, params={"q": "000 00 01"}).json())
    # Өзгерту (тек әкімші)
    body = {**{k: w[k] for k in ("full_name", "category_id", "phone")}, "specialty": "Бас сантехник"}
    assert client.put(f"/workers/{w['id']}", headers=teacher["headers"], json=body).status_code == 403
    r = client.put(f"/workers/{w['id']}", headers=h, json=body)
    assert r.status_code == 200 and r.json()["specialty"] == "Бас сантехник"
    # Жүктеме: шеберге өтінім берсек — active_issues өседі
    client.post("/issues", headers=teacher["headers"], json={"room_id": room_id, "title": "Кран ағып тұр",
                                                            "worker_id": w["id"]})
    me = next(x for x in client.get("/workers", headers=h).json() if x["id"] == w["id"])
    assert me["active_issues"] == 1 and me["resolved_issues"] == 0
    # Жұмыстан босату: тізімнен шығады, бірақ include_inactive-та бар
    assert client.delete(f"/workers/{w['id']}", headers=h).status_code == 200
    assert all(x["id"] != w["id"] for x in client.get("/workers", headers=h).json())
    gone = next(x for x in client.get("/workers", headers=h, params={"include_inactive": True}).json()
                if x["id"] == w["id"])
    assert gone["is_active"] is False
    assert client.delete("/workers/999999", headers=h).status_code == 404


def test_overdue_issues(client, admin, teacher, room_id):
    from datetime import datetime, timedelta, timezone
    from sqlalchemy import update
    from app.database import SessionLocal
    from app.models import Issue
    h = admin["headers"]
    fresh = client.post("/issues", headers=teacher["headers"],
                        json={"room_id": room_id, "title": "Шам жанбайды", "priority": "critical"}).json()
    old = client.post("/issues", headers=teacher["headers"],
                      json={"room_id": room_id, "title": "Розетка істемейді", "priority": "critical"}).json()
    assert fresh["overdue"] is False and fresh["deadline"]
    with SessionLocal() as db:  # «шұғыл» өтінімнің мерзімі — 1 күн; 2 күн бұрын жасалған деп қоямыз
        db.execute(update(Issue).where(Issue.id == old["id"])
                   .values(created_at=datetime.now(timezone.utc) - timedelta(days=2)))
        db.commit()
    assert client.get(f"/issues/{old['id']}", headers=h).json()["overdue"] is True
    late = [i["id"] for i in client.get("/issues", headers=h, params={"overdue": True}).json()]
    assert old["id"] in late and fresh["id"] not in late
    stats = client.get("/issues/stats", headers=h).json()
    assert stats["overdue"] >= 1 and stats["last_id"] >= old["id"]
    # Жөнделсе — мерзімі өткен болып саналмайды
    client.patch(f"/issues/{old['id']}/status", headers=h, json={"status": "resolved"})
    assert client.get(f"/issues/{old['id']}", headers=h).json()["overdue"] is False
