"""№8 зертханалық жұмыс — 4-тапсырма: ClassFix API жүктемелік тестілеуі (Locust).

Виртуалды пайдаланушы — мұғалім: жүйеге бір рет кіреді, содан кейін өтінімдер
тізімін, статистиканы, кабинеттерді қарайды, ЖИ-ге мәтін талдатады және
кейде жаңа өтінім жібереді.

Іске қосу (тек ТЕСТ базасына қосылған серверге!):
    locust -f loadtest/locustfile.py --host http://127.0.0.1:8010 --headless -u 50 -r 10 -t 3m
Немесе төрт сценарийдің бәрі бірден: python loadtest/run_scenarios.py
"""
import os
import random

from locust import HttpUser, between, task

EMAIL = os.environ.get("LOAD_EMAIL", "load@test.kz")
PASSWORD = os.environ.get("LOAD_PASSWORD", "Load12345")
TEXTS = ["Проектор қосылмайды", "Розетка ұшқын шығарады", "Кран ағып тұр",
         "Wi-Fi жоқ, интернет баяу", "Парта сынған", "Терезе жабылмайды"]


class Teacher(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        r = self.client.post("/auth/login", json={"email": EMAIL, "password": PASSWORD}, name="/auth/login")
        r.raise_for_status()
        self.client.headers["Authorization"] = "Bearer " + r.json()["access_token"]
        self.rooms = [room["id"] for room in self.client.get("/rooms", name="/rooms").json()]
        self.issue_ids = []

    @task(5)
    def list_issues(self):
        r = self.client.get("/issues", name="/issues")
        if r.ok:
            self.issue_ids = [i["id"] for i in r.json()[:20]]

    @task(3)
    def issue_stats(self):
        self.client.get("/issues/stats", name="/issues/stats")

    @task(2)
    def open_issue(self):
        if self.issue_ids:
            self.client.get(f"/issues/{random.choice(self.issue_ids)}", name="/issues/{id}")

    @task(2)
    def rooms(self):
        self.client.get("/rooms", name="/rooms")

    @task(2)
    def ai_classify(self):
        self.client.post("/ai/classify", json={"text": random.choice(TEXTS)}, name="/ai/classify")

    @task(1)
    def search(self):
        self.client.get("/issues", params={"q": "проектор"}, name="/issues?q=")

    @task(1)
    def create_issue(self):
        if self.rooms:
            self.client.post("/issues", name="POST /issues", json={
                "room_id": random.choice(self.rooms), "title": random.choice(TEXTS),
                "description": "Жүктемелік тест"})
