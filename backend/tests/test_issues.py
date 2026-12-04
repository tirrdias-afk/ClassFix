"""Өтінімдер, аудиториялар, іздеу/сүзгі/сұрыптау, мәртебе тарихы, рұқсаттар."""


def test_create_issue_sets_history_and_ai(client, teacher, new_issue):
    detail = client.get(f"/issues/{new_issue['id']}", headers=teacher["headers"]).json()
    assert detail["status"] == "new"
    assert detail["history"][0]["new_status"] == "new"
    assert detail["ai_confidence"] is not None  # ЖИ өтінімге нәтиже жазды
    assert "санаты таңдалды" in detail["ai_explanation"]


def test_issue_validation(client, teacher, room_id):
    assert client.post("/issues", headers=teacher["headers"], json={"room_id": room_id, "title": "ab"}).status_code == 422
    assert client.post("/issues", headers=teacher["headers"], json={"room_id": 999999, "title": "Тест өтінім"}).status_code == 404


def test_status_flow_and_trigger(client, admin, teacher, new_issue):
    iid = new_issue["id"]
    assert client.patch(f"/issues/{iid}/status", headers=teacher["headers"], json={"status": "resolved"}).status_code == 403
    r = client.patch(f"/issues/{iid}/status", headers=admin["headers"], json={"status": "in_progress", "comment": "шебер"})
    assert r.status_code == 200 and r.json()["resolved_at"] is None
    r = client.patch(f"/issues/{iid}/status", headers=admin["headers"], json={"status": "resolved", "repair_cost": 5000})
    body = r.json()
    assert body["resolved_at"] is not None  # PostgreSQL триггері қойды
    assert [h["new_status"] for h in body["history"]] == ["new", "in_progress", "resolved"]
    assert client.patch(f"/issues/{iid}/status", headers=admin["headers"], json={"status": "resolved"}).status_code == 400
    # Шешілген өтінімді мұғалім өзгерте алмайды
    assert client.put(f"/issues/{iid}", headers=teacher["headers"],
                      json={"room_id": body["room_id"], "title": "Өзгерту"}).status_code == 403


def test_teacher_sees_only_own(client, admin, teacher, other_teacher, new_issue):
    assert client.get(f"/issues/{new_issue['id']}", headers=other_teacher["headers"]).status_code == 404
    own = client.get("/issues", headers=teacher["headers"]).json()
    assert own and all(i["reporter_id"] == teacher["id"] for i in own)
    assert len(client.get("/issues", headers=admin["headers"]).json()) >= len(own)


def test_search_filter_sort(client, admin, teacher, room_id):
    for title, pr in (("Радиатордан су ағады", "critical"), ("Парта сынған", "low"), ("Wi-Fi жоқ", "medium")):
        client.post("/issues", headers=teacher["headers"], json={"room_id": room_id, "title": title, "priority": pr})
    h = admin["headers"]
    found = client.get("/issues", headers=h, params={"q": "радиатор"}).json()
    assert found and all("адиатор" in i["title"] for i in found)
    assert all(i["priority"] == "low" for i in client.get("/issues", headers=h, params={"priority": "low"}).json())
    order = {"low": 1, "medium": 2, "high": 3, "critical": 4}
    ranks = [order[i["priority"]] for i in client.get("/issues", headers=h, params={"sort": "priority", "order": "desc"}).json()]
    assert ranks == sorted(ranks, reverse=True)
    stats = client.get("/issues/stats", headers=h).json()
    assert stats["total"] == sum(stats[s] for s in ("new", "in_progress", "resolved", "rejected"))


def test_seed_buildings_floors_rooms(client, admin):
    """seed.sql: 7 корпус; 7-корпуста 12 қабат, әр қабатта 8 кабинет, нөмірі = қабат·100 + n."""
    h = admin["headers"]
    names = [b["name"] for b in client.get("/buildings", headers=h).json()]
    assert all(f"{n}-корпус" in names for n in range(1, 8))
    k7 = next(b["id"] for b in client.get("/buildings", headers=h).json() if b["name"] == "7-корпус")
    floors = client.get("/floors", headers=h, params={"building_id": k7}).json()
    assert [f["number"] for f in floors] == list(range(1, 13)) and all(f["rooms"] == 8 for f in floors)
    fifth = client.get("/rooms", headers=h, params={"building_id": k7, "floor": 5}).json()
    assert [r["number"] for r in fifth] == [str(500 + k) for k in range(1, 9)]
    twelfth = client.get("/rooms", headers=h, params={"building_id": k7, "floor": 12}).json()
    assert twelfth[0]["number"] == "1201" and twelfth[-1]["number"] == "1208"


def test_rooms_and_items_crud(client, admin, teacher):
    h = admin["headers"]
    b = client.get("/buildings", headers=h).json()[0]["id"]
    room = client.post("/rooms", headers=h, json={"building_id": b, "number": "T-500", "room_type": "seminar"}).json()
    assert client.post("/rooms", headers=h, json={"building_id": b, "number": "T-500"}).status_code == 409
    assert client.post("/rooms", headers=teacher["headers"], json={"building_id": b, "number": "T-501"}).status_code == 403
    cat = client.get("/categories", headers=h).json()[0]["id"]
    item = client.post("/items", headers=h, json={"room_id": room["id"], "category_id": cat, "name": "Тест проектор",
                                                  "inventory_number": "TEST-1", "purchase_price": 100000}).json()
    assert client.get(f"/rooms/{room['id']}/items", headers=h).json()[0]["name"] == "Тест проектор"
    # Басқа аудиторияның затын өтінімге қосуға болмайды
    other_room = next(r["id"] for r in client.get("/rooms", headers=h).json() if r["id"] != room["id"])
    r = client.post("/issues", headers=h, json={"room_id": other_room, "item_id": item["id"], "title": "Тексеру өтінімі"})
    assert r.status_code == 400
    # Өтінімі бар аудиторияны жоюға болмайды
    client.post("/issues", headers=h, json={"room_id": room["id"], "item_id": item["id"], "title": "Проектор сынды"})
    assert client.delete(f"/rooms/{room['id']}", headers=h).status_code == 409
