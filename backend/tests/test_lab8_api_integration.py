"""№8 зертханалық жұмыс — 2-тапсырма: REST API интеграциялық тестілеу.

Тексерілетіндер: GET / POST / PUT / DELETE, қате сұраныстар (бос дерек, бұзылған JSON,
жоқ идентификатор, авторизациясыз сұраныс), сонымен қатар
«десктоп клиенті (ApiClient) → нақты HTTP-сервер → PostgreSQL» тізбегі.
"""
import socket
import sys
import threading
import time
from pathlib import Path

import pytest

DESKTOP = Path(__file__).resolve().parents[2] / "desktop"


# ---------- 1–4. CRUD: GET, POST, PUT, DELETE ----------

def test_crud_room_full_cycle(client, admin):
    h = admin["headers"]
    building_id = client.get("/buildings", headers=h).json()[0]["id"]

    # GET → 200
    r = client.get("/rooms", headers=h)
    assert r.status_code == 200 and isinstance(r.json(), list)
    before = len(r.json())

    # POST → 201
    r = client.post("/rooms", headers=h, json={"building_id": building_id, "number": "L8-101",
                                                "floor": 1, "capacity": 30})
    assert r.status_code == 201, r.text
    room = r.json()
    assert room["number"] == "L8-101" and room["capacity"] == 30
    assert len(client.get("/rooms", headers=h).json()) == before + 1

    # PUT → 200, өзгеріс базаға жазылды
    r = client.put(f"/rooms/{room['id']}", headers=h,
                   json={"building_id": building_id, "number": "L8-102", "floor": 2, "capacity": 45})
    assert r.status_code == 200
    again = [x for x in client.get("/rooms", headers=h).json() if x["id"] == room["id"]][0]
    assert again["number"] == "L8-102" and again["capacity"] == 45

    # DELETE → 204, жазба жоқ
    assert client.delete(f"/rooms/{room['id']}", headers=h).status_code == 204
    assert all(x["id"] != room["id"] for x in client.get("/rooms", headers=h).json())


def test_issue_lifecycle_across_modules(client, teacher, admin, room_id):
    """Өтінім: мұғалім жасайды → ЖИ санатын қояды → әкімші мәртебесін өзгертеді → тарихқа жазылады."""
    r = client.post("/issues", headers=teacher["headers"],
                    json={"room_id": room_id, "title": "Розетка ұшқын шығарады",
                          "description": "Ток соғады, қауіпті"})
    assert r.status_code == 201
    issue = r.json()
    assert issue["category"] == "Электр"          # ЖИ модулі санатты анықтады

    r = client.patch(f"/issues/{issue['id']}/status", headers=admin["headers"],
                     json={"status": "in_progress", "comment": "Электрик шақырылды"})
    assert r.status_code == 200 and r.json()["status"] == "in_progress"

    detail = client.get(f"/issues/{issue['id']}", headers=teacher["headers"]).json()
    assert [h["new_status"] for h in detail["history"]][-1] == "in_progress"


# ---------- 5. Қате сұраныстар ----------

def test_empty_body_is_rejected(client, admin):
    r = client.post("/rooms", headers=admin["headers"], json={})
    assert r.status_code == 422
    assert "Мына өрістер қате толтырылған" in r.json()["detail"]


def test_malformed_json_is_rejected(client, admin):
    r = client.post("/rooms", headers={**admin["headers"], "Content-Type": "application/json"},
                    content=b'{"number": "101", ')
    assert r.status_code == 422


def test_nonexistent_ids_return_404(client, admin):
    h = admin["headers"]
    assert client.get("/issues/999999", headers=h).status_code == 404
    assert client.delete("/rooms/999999", headers=h).status_code == 404
    r = client.put("/workers/999999", headers=h, json={"full_name": "Жоқ Шебер", "specialty": "Электрик"})
    assert r.status_code == 404


def test_protected_resource_without_token(client):
    for method, path in (("GET", "/issues"), ("GET", "/rooms"), ("POST", "/rooms"),
                         ("GET", "/history"), ("GET", "/stats/overview")):
        r = client.request(method, path)
        assert r.status_code == 401, (method, path, r.status_code)
        assert r.json()["detail"] == "Жүйеге кіру қажет"


# ---------- Десктоп клиенті ↔ нақты HTTP-сервер ↔ деректер базасы ----------

@pytest.fixture(scope="module")
def live_server(database):
    """uvicorn-ды бөлек ағында нақты портта іске қосамыз."""
    import uvicorn
    from app.main import app

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5)


def test_desktop_client_talks_to_real_server(live_server, teacher, room_id):
    sys.path.insert(0, str(DESKTOP))
    try:
        from api_client import ApiClient, ApiError
    finally:
        sys.path.remove(str(DESKTOP))

    from conftest import TEST_PASSWORD
    api = ApiClient(live_server)
    with pytest.raises(ApiError):                      # токенсіз → сервер қатесі клиентке жетеді
        api.issues()

    user = api.login(teacher["email"], TEST_PASSWORD)
    assert user["role"] == "teacher" and api.token

    created = api.create_issue({"room_id": room_id, "title": "Монитор жыпылықтайды"})
    assert created["id"] in [i["id"] for i in api.issues()]
    assert api.issue(created["id"])["title"] == "Монитор жыпылықтайды"

    api.logout()
    assert api.token is None
