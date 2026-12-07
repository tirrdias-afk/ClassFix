"""Десктоп интерфейсінің тесттеріне ортақ дайындық.

Тесттер нақты серверге қосылмайды — FakeApi жасанды деректер қайтарады.
Терезелер экранға шықпайды (offscreen режимі).

Іске қосу (desktop папкасынан):  python -m pytest -v
"""
import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
DESKTOP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(DESKTOP))

from PySide6.QtWidgets import QApplication  # noqa: E402

from api_client import ApiClient, ApiError  # noqa: E402

NOW = "2026-11-20T10:00:00+05:00"
ISSUE = {"id": 1, "title": "Проектор қосылмайды", "description": "Сабақ өтпей тұр", "status": "new",
         "priority": "high", "room_id": 1, "room": "205", "building": "Бас ғимарат", "category_id": 2,
         "category": "Электроника", "item_id": None, "item": None, "reporter_id": 2,
         "reporter": "Тест Мұғалім", "reporter_role": "teacher", "repair_cost": None,
         "created_at": NOW, "updated_at": NOW, "resolved_at": None,
         "history": [{"old_status": None, "new_status": "new", "comment": "Өтінім жасалды",
                      "changed_by": "Тест Мұғалім", "changed_at": NOW}]}
MONTHS = [{"month": f"2026-{m:02d}", "created": m, "resolved": m - 1} for m in range(1, 13)]
STATS = {"total": 10, "open": 3, "by_status": {"new": 1, "in_progress": 2, "resolved": 6, "rejected": 1},
         "by_priority": {"low": 2, "medium": 4, "high": 3, "critical": 1}, "resolution_rate": 85.7,
         "avg_repair_hours": 30.5, "avg_repair_hours_by_priority": {}, "total_cost": 120000, "avg_cost": 20000,
         "by_category": [{"name": "Электроника", "count": 6, "cost": 80000, "open": 2},
                         {"name": "Жиһаз", "count": 4, "cost": 40000, "open": 1}],
         "top_rooms": [{"room": "Бас ғимарат · 205", "total": 5, "open": 2, "cost": 50000}],
         "by_month": MONTHS}
WORKERS = [{"id": 1, "full_name": "Ержан Сейітов", "specialty": "IT-маман", "category_id": 2,
            "category": "Электроника", "phone": "+7 701 100 30 01", "is_active": True},
           {"id": 2, "full_name": "Арман Қасымов", "specialty": "Сантехник", "category_id": 4,
            "category": "Сантехника", "phone": None, "is_active": True}]
ITEMS = [{"id": 7, "name": "Кран", "category_id": 4, "category": "Сантехника", "room_id": 1}]
DASHBOARD = {
    "kpi": {"open": 3, "new": 1, "in_progress": 2, "overdue": 1, "urgent": 2, "today": 1, "resolved_week": 4,
            "avg_hours_30d": 30.5, "unassigned": 1},
    "attention": [dict(ISSUE, deadline="2026-11-23T10:00:00+05:00", overdue=True)],
    "recent": [dict(ISSUE, deadline="2026-11-23T10:00:00+05:00", overdue=True)],
    "trend": [{"date": f"2026-11-{d:02d}", "created": d % 3, "resolved": d % 2} for d in range(7, 21)],
    "by_status": {"new": 1, "in_progress": 2, "resolved": 6, "rejected": 1},
    "workers": [{"id": 1, "full_name": "Ержан Сейітов", "specialty": "IT-маман", "active": 2, "resolved": 5}],
}
CRITERIA = [{"id": 1, "name": "Баға", "weight": 0.5, "is_benefit": False, "unit": "теңге"},
            {"id": 2, "name": "Сапа", "weight": 0.5, "is_benefit": True, "unit": "балл"}]


class FakeApi(ApiClient):
    """Серверсіз API: жолға (path) қарай дайын жауап қайтарады."""

    def __init__(self):
        super().__init__("http://fake")
        self.calls: list[tuple[str, str]] = []
        self.uploaded: tuple | None = None
        self.photo_data = b""
        self.last_id = 1

    def _request(self, method, path, raw=False, **kwargs):
        self.calls.append((method, path))
        body = kwargs.get("json") or {}
        if path == "/auth/login":
            if body.get("password") != "secret1":
                raise ApiError("Құпиясөз қате")
            return {"access_token": "t", "user": {"id": 1, "full_name": "Тест Әкімші", "email": body["email"],
                                                   "role": "admin", "phone": None, "department": None,
                                                   "created_at": NOW}}
        if path == "/auth/register":
            if body.get("email") == "taken@test.kz":
                raise ApiError("Бұл электрондық пошта бұрын тіркелген")
            return {"id": 5, **body}
        if path == "/auth/logout":
            return {}
        if path == "/issues":
            return [ISSUE] if method == "GET" else ISSUE
        if path.startswith("/issues/") and path.endswith("/photo"):
            if method == "POST":
                self.uploaded = (kwargs.get("data"), kwargs.get("headers", {}).get("Content-Type"))
                return {"ok": True}
            return self.photo_data
        if path == "/workers":
            if method == "POST":
                return {"id": 9, **body}
            cat = (kwargs.get("params") or {}).get("category_id")
            return [dict(w, active_issues=1, resolved_issues=3) for w in WORKERS
                    if cat is None or w["category_id"] == cat]
        if path.startswith("/workers/"):
            return {"detail": "ok"} if method == "DELETE" else body
        if path.startswith("/issues/") and path.endswith("/options"):
            return []
        if path == "/issues/stats":
            return {"new": 1, "in_progress": 0, "resolved": 0, "rejected": 0, "total": 1,
                    "overdue": 1, "last_id": self.last_id}
        if path.startswith("/issues/"):
            return ISSUE
        if path == "/floors":
            return [{"id": 1, "building_id": 1, "building": "7-корпус", "number": 1, "rooms": 8}]
        if path == "/rooms":
            return [{"id": 1, "building_id": 1, "building": "Бас ғимарат", "number": "205", "floor": 2,
                     "room_type": "computer", "capacity": 30, "open_issues": 1, "total_issues": 3}]
        if path.startswith("/rooms/") and path.endswith("/items"):
            return ITEMS
        if path == "/buildings":
            return [{"id": 1, "name": "Бас ғимарат", "address": None}]
        if path == "/categories":
            return [{"id": 2, "name": "Электроника", "description": None}]
        if path == "/dashboard":
            return DASHBOARD
        if path == "/stats/overview":
            return STATS
        if path == "/ai/insights":
            return {"history": MONTHS, "forecast": {"month": "2027-01", "next": 13, "slope": 1, "error": 0.5},
                    "by_category": [{"name": "Электроника", "next": 7, "trend": "өсу", "slope": 0.5}],
                    "recommendations": [{"severity": "high", "title": "205: профилактика", "reason": "3 ақау"}],
                    "limitations": ["Тек ұсыныс береді"]}
        if path == "/ai/model":
            return {"examples": 10, "category_accuracy": 0.9, "priority_accuracy": 0.6, "method": "Naive Bayes"}
        if path == "/ai/classify":
            return {"ok": True, "category": {"name": "Электроника", "confidence": 0.9, "id": 2},
                    "priority": {"value": "high", "confidence": 0.7}, "alternatives": [],
                    "keywords": [{"word": "проект", "weight": 2.1}], "priority_keywords": [],
                    "confident": True, "explanation": "Түсіндірме", "trained_on": 10}
        if path == "/history":
            return [{"id": 1, "created_at": NOW, "user": "Тест", "action": "login", "entity": "user",
                     "entity_id": 1, "details": None, "text": "Жүйеге кірді"}]
        if path == "/reports":
            return []
        if path == "/decision/criteria":
            return CRITERIA
        return {}


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    from PySide6.QtCore import QSettings
    from ui.theme import load_fonts, theme_manager
    load_fonts()
    # Пайдаланушының сақталған тақырыбына тимеу үшін — тесттерге бөлек баптаулар
    theme_manager.settings = QSettings("ClassFix", "DesktopTests")
    theme_manager.settings.clear()
    theme_manager.set_theme(key="neon", mode="dark")
    return app


@pytest.fixture
def api():
    return FakeApi()
