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
