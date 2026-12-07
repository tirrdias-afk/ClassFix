"""Басқару тақтасы (/dashboard) тесттері."""


def test_dashboard_requires_login(client):
    assert client.get("/dashboard").status_code == 401


def test_dashboard_admin(client, admin, teacher, room_id):
    # Шұғыл өтінім тізімнің басына шығуы керек
    r = client.post("/issues", headers=teacher["headers"],
                    json={"room_id": room_id, "title": "Розетка ұшқын шығарады", "priority": "critical"})
    urgent_id = r.json()["id"]
    d = client.get("/dashboard", headers=admin["headers"]).json()

    k = d["kpi"]
    assert k["open"] == k["new"] + k["in_progress"]
    assert k["today"] >= 1 and k["urgent"] >= 1
    assert sum(d["by_status"].values()) >= k["open"]
    assert len(d["trend"]) == 14 and d["trend"][-1]["created"] >= 1
    assert d["recent"][0]["id"] >= urgent_id               # ең жаңасы бірінші
    first = d["attention"][0]
    assert first["overdue"] or first["priority"] == "critical"
    assert len(d["attention"]) <= 6 and len(d["recent"]) <= 6
    assert isinstance(d["workers"], list) and d["workers"]  # әкімші шеберлерді көреді
    assert {"full_name", "active", "resolved"} <= d["workers"][0].keys()


def test_dashboard_teacher_sees_only_own(client, teacher, other_teacher, room_id):
    client.post("/issues", headers=other_teacher["headers"], json={"room_id": room_id, "title": "Бөтен өтінім"})
    d = client.get("/dashboard", headers=teacher["headers"]).json()
    assert d["workers"] == []
    assert all(i["reporter_id"] == teacher["id"] for i in d["recent"] + d["attention"])


def test_build_dashboard_orders_overdue_first(monkeypatch):
    from datetime import datetime, timedelta, timezone
    from types import SimpleNamespace
    from app.routers import dashboard

    now = datetime.now(timezone.utc)
    mk = lambda i, prio, age, status="new": SimpleNamespace(
        id=i, priority=prio, status=status, created_at=now - timedelta(days=age), resolved_at=None, worker_id=None)
    issues = [mk(1, "critical", 0), mk(2, "low", 20), mk(3, "high", 0), mk(4, "medium", 1, "resolved")]
    issues[3].resolved_at = now
    monkeypatch.setattr(dashboard, "issue_to_dict", lambda i: {"id": i.id})     # тек ретін тексереміз
    d = dashboard.build_dashboard(issues, [], now)
    assert [x["id"] for x in d["attention"]] == [2, 1, 3]  # мерзімі өткен low → critical → high
    assert d["kpi"]["overdue"] == 1 and d["kpi"]["resolved_week"] == 1 and d["kpi"]["urgent"] == 2
    assert d["kpi"]["avg_hours_30d"] == 24.0
