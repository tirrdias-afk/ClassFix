"""API клиенті: десктоп Backend-пен тек осы класс арқылы сөйлеседі."""
import requests

from config import API_URL


class ApiError(Exception):
    """API қатесі — пайдаланушыға көрсетуге болатын хабарламасы бар."""


class ApiClient:
    def __init__(self, base_url: str = API_URL):
        self.base_url = base_url.rstrip("/")
        self.token: str | None = None  # кіргеннен кейін сақталады
        self.user: dict | None = None  # кірген пайдаланушы

    @property
    def is_admin(self) -> bool:
        return bool(self.user) and self.user["role"] == "admin"

    # ---------- Ішкі көмекші әдіс ----------

    def _request(self, method: str, path: str, raw: bool = False, **kwargs):
        headers = kwargs.pop("headers", {})
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        # Бос сүзгілерді (None, "") жібермейміз
        if "params" in kwargs:
            kwargs["params"] = {k: v for k, v in kwargs["params"].items() if v not in (None, "")}
        try:
            response = requests.request(
                method, self.base_url + path, headers=headers, timeout=60 if raw else 20, **kwargs
            )
        except requests.ConnectionError:
            raise ApiError("Серверге қосылу мүмкін емес. Backend іске қосылғанын тексеріңіз.")
        except requests.Timeout:
            raise ApiError("Сервер жауап бермеді. Кейінірек қайталаңыз.")

        if response.ok:
            if raw:
                return response.content
            return response.json() if response.content else {}

        # Сервер қайтарған қате хабарламасын аламыз
        try:
            detail = response.json().get("detail", "Белгісіз қате")
        except ValueError:
            detail = f"Сервер қатесі ({response.status_code})"
        raise ApiError(str(detail))

    def get(self, path, **params):
        return self._request("GET", path, params=params)

    def post(self, path, data):
        return self._request("POST", path, json=data)

    def put(self, path, data):
        return self._request("PUT", path, json=data)

    def patch(self, path, data):
        return self._request("PATCH", path, json=data)

    def delete(self, path):
        return self._request("DELETE", path)

    # ---------- Авторизация ----------

    def register(self, full_name: str, email: str, password: str) -> dict:
        """Десктоптан тіркелген пайдаланушы — мұғалім."""
        return self.post("/auth/register", {
            "full_name": full_name, "email": email, "password": password, "role": "teacher",
        })

    def login(self, email: str, password: str) -> dict:
        data = self.post("/auth/login", {"email": email, "password": password})
        self.token = data["access_token"]
        self.user = data["user"]
        return self.user

    def logout(self):
        """Сеансты аяқтау: серверге хабарлап (тарихқа жазылады), токенді өшіреміз."""
        if self.token:
            try:
                self.post("/auth/logout", {})
            except ApiError:
                pass  # сервер қолжетімсіз болса да, жергілікті сеанс аяқталады
        self.token = None
        self.user = None

    # ---------- Профиль және құпиясөз ----------

    def update_profile(self, full_name: str, phone: str | None, department: str | None) -> dict:
        self.user = self.put("/auth/me", {"full_name": full_name, "phone": phone,
                                          "department": department})
        return self.user

    def change_password(self, old: str, new: str) -> dict:
        return self.post("/auth/change-password", {"old_password": old, "new_password": new})

    def forgot_password(self, email: str) -> dict:
        return self.post("/auth/forgot-password", {"email": email})

    def reset_password(self, email: str, code: str, new: str) -> dict:
        return self.post("/auth/reset-password", {"email": email, "code": code, "new_password": new})

    # ---------- Статистика және ЖИ ----------

    def dashboard(self) -> dict:
        return self.get("/dashboard")

    def stats(self) -> dict:
        return self.get("/stats/overview")

    def ai_classify(self, text: str) -> dict:
        return self.post("/ai/classify", {"text": text})

    def ai_insights(self) -> dict:
        return self.get("/ai/insights")

    def ai_model(self) -> dict:
        return self.get("/ai/model")

    # ---------- Шешім қабылдау (SAW) ----------

    def criteria(self) -> list[dict]:
        return self.get("/decision/criteria")

    def set_weight(self, criterion_id: int, weight: float) -> list[dict]:
        return self.put(f"/decision/criteria/{criterion_id}", {"weight": weight})

    def options(self, issue_id: int) -> list[dict]:
        return self.get(f"/issues/{issue_id}/options")

    def add_option(self, issue_id: int, name: str, values: dict) -> dict:
        return self.post(f"/issues/{issue_id}/options", {"name": name, "values": values})

    def delete_option(self, option_id: int):
        return self.delete(f"/options/{option_id}")

    def decide(self, issue_id: int) -> dict:
        return self.post(f"/issues/{issue_id}/decide", {})

    # ---------- Тарих және есептер ----------

    def history(self, **filters) -> list[dict]:
        return self.get("/history", **filters)

    def export_report(self, fmt: str, **filters) -> bytes:
        params = {k: v for k, v in filters.items() if v not in (None, "")}
        params["format"] = fmt
        return self._request("GET", "/reports/export", raw=True, params=params)

    def email_report(self, to: str, fmt: str, message: str | None, filters: dict) -> dict:
        return self.post("/reports/email", {"to": to, "format": fmt, "message": message,
                                            "filters": {k: v for k, v in filters.items() if v}})

    def reports(self) -> list[dict]:
        return self.get("/reports")

    # ---------- Өтінімдер ----------

    def issues(self, **filters) -> list[dict]:
        return self.get("/issues", **filters)

    def issue_stats(self) -> dict:
        return self.get("/issues/stats")

    def issue(self, issue_id: int) -> dict:
        return self.get(f"/issues/{issue_id}")

    def create_issue(self, data: dict) -> dict:
        return self.post("/issues", data)

    def update_issue(self, issue_id: int, data: dict) -> dict:
        return self.put(f"/issues/{issue_id}", data)

    def change_status(self, issue_id: int, status: str, comment: str | None,
                      repair_cost: float | None) -> dict:
        return self.patch(f"/issues/{issue_id}/status",
                          {"status": status, "comment": comment, "repair_cost": repair_cost})

    def delete_issue(self, issue_id: int):
        return self.delete(f"/issues/{issue_id}")

    def upload_photo(self, issue_id: int, data: bytes, content_type: str = "image/jpeg") -> dict:
        """Сынған заттың суретін серверге жіберу (JPEG/PNG байттары)."""
        return self._request("POST", f"/issues/{issue_id}/photo", data=data,
                             headers={"Content-Type": content_type})

    def photo(self, issue_id: int) -> bytes:
        return self._request("GET", f"/issues/{issue_id}/photo", raw=True)

    # ---------- Жұмысшылар ----------

    def workers(self, category_id: int | None = None, q: str | None = None,
                include_inactive: bool = False) -> list[dict]:
        return self.get("/workers", category_id=category_id, q=q,
                        include_inactive="true" if include_inactive else None)

    def save_worker(self, data: dict, worker_id: int | None = None) -> dict:
        return self.put(f"/workers/{worker_id}", data) if worker_id else self.post("/workers", data)

    def deactivate_worker(self, worker_id: int):
        return self.delete(f"/workers/{worker_id}")

    # ---------- Аудиториялар, санаттар, заттар ----------

    def buildings(self) -> list[dict]:
        return self.get("/buildings")

    def categories(self) -> list[dict]:
        return self.get("/categories")

    def floors(self, building_id: int | None = None) -> list[dict]:
        return self.get("/floors", building_id=building_id)

    def rooms(self, **filters) -> list[dict]:
        return self.get("/rooms", **filters)

    def save_room(self, data: dict, room_id: int | None = None) -> dict:
        return self.put(f"/rooms/{room_id}", data) if room_id else self.post("/rooms", data)

    def delete_room(self, room_id: int):
        return self.delete(f"/rooms/{room_id}")

    def items(self, room_id: int) -> list[dict]:
        return self.get(f"/rooms/{room_id}/items")

    def save_item(self, data: dict, item_id: int | None = None) -> dict:
        return self.put(f"/items/{item_id}", data) if item_id else self.post("/items", data)

    def delete_item(self, item_id: int):
        return self.delete(f"/items/{item_id}")
