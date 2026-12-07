r"""№8 есебі үшін нақты HTTP жауаптарын жинау (тест базасындағы серверге).

API (2-тапсырма) мен қауіпсіздік (5-тапсырма) сценарийлерінің статус-коды мен
жауап мәтінін docs/lab8/evidence.json файлына жазады.
Іске қосу (жоба түбірінен, backend тесттерінен кейін):
    .venv\Scripts\python docs\lab8\collect_evidence.py
"""
import json
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "loadtest"))
from run_scenarios import HOST, start_server, test_db_env  # noqa: E402

OUT = Path(__file__).resolve().parent / "evidence.json"


def short(r):
    if not r.content:
        return "(бос жауап)"
    try:
        body = r.json()
    except ValueError:
        return r.text[:160]
    text = json.dumps(body, ensure_ascii=False)
    return text if len(text) <= 160 else text[:157] + "..."


def main():
    server = start_server(test_db_env())
    rows = []
    try:
        s = requests.Session()
        admin = s.post(HOST + "/auth/login", json={"email": "admin@test.kz", "password": "Test1234"}).json()
        teacher = s.post(HOST + "/auth/login", json={"email": "teacher@test.kz", "password": "Test1234"}).json()
        A = {"Authorization": "Bearer " + admin["access_token"]}
        T = {"Authorization": "Bearer " + teacher["access_token"]}
        bid = s.get(HOST + "/buildings", headers=A).json()[0]["id"]

        def rec(group, name, method, path, expected, **kw):
            r = s.request(method, HOST + path, **kw)
            rows.append({"group": group, "name": name, "request": f"{method} {path}",
                         "expected": expected, "status": r.status_code, "body": short(r)})
            return r

        rec("api", "GET — деректерді алу", "GET", "/rooms", "200", headers=A)
        room = rec("api", "POST — жаңа кабинет қосу", "POST", "/rooms", "201", headers=A,
                   json={"building_id": bid, "number": "LAB8-1", "floor": 1, "capacity": 25}).json()
        rec("api", "PUT — кабинетті өзгерту", "PUT", f"/rooms/{room['id']}", "200", headers=A,
            json={"building_id": bid, "number": "LAB8-2", "floor": 2, "capacity": 30})
        rec("api", "DELETE — кабинетті жою", "DELETE", f"/rooms/{room['id']}", "204", headers=A)
        rec("api", "Қате сұраныс: жоқ өтінім", "GET", "/issues/999999", "404", headers=A)
        rec("api_extra", "Бос дерек {}", "POST", "/rooms", "400/422", headers=A, json={})
        rec("api_extra", "Қате форматтағы JSON", "POST", "/rooms", "400/422",
            headers={**A, "Content-Type": "application/json"}, data=b'{"number": "101", ')
        rec("api_extra", "Жоқ пайдаланушы/шебер id", "PUT", "/workers/999999", "404", headers=A,
            json={"full_name": "Жоқ Шебер", "specialty": "Электрик"})
        rec("api_extra", "Авторизациясыз қорғалған ресурс", "GET", "/issues", "401")

        rec("sec", "Бос пароль", "POST", "/auth/login", "422 (қабылданбайды)",
            json={"email": "teacher@test.kz", "password": ""})
        rec("sec", "Қате логин (қате құпиясөз)", "POST", "/auth/login", "401",
            json={"email": "teacher@test.kz", "password": "Wrong123"})
        rec("sec", "Қате логин (тіркелмеген пошта)", "POST", "/auth/login", "401",
            json={"email": "ghost@test.kz", "password": "Wrong123"})
        rec("sec", "Рұқсатсыз API сұранысы (жалған токен)", "GET", "/issues", "401",
            headers={"Authorization": "Bearer abc.def.ghi"})
        rec("sec", "Қате деректер форматы", "POST", "/auth/login", "400/422",
            json={"email": "not-an-email", "password": 12345})
        rec("sec", "Мұғалім кабинет қосады (әкімші әрекеті)", "POST", "/rooms", "403", headers=T,
            json={"building_id": bid, "number": "HACK"})
        rec("sec", "Мұғалім шеберді жұмыстан шығарады", "DELETE", "/workers/1", "403", headers=T)
        rec("sec", "Әлсіз пароль «qwerty123»", "POST", "/auth/register", "422",
            json={"full_name": "Әлсіз Пароль", "email": "weak2@test.kz", "password": "qwerty123"})
        rec("sec", "Тек әріптен тұратын пароль", "POST", "/auth/register", "422",
            json={"full_name": "Әлсіз Пароль", "email": "weak3@test.kz", "password": "abcdefgh"})
        rec("sec", "SQL-инъекция іздеуде", "GET", "/issues?q=' OR '1'='1", "200, бос тізім", headers=A)
        rec("sec", "Тіркелу арқылы admin болу", "POST", "/auth/register", "422",
            json={"full_name": "Жалған Әкімші", "email": "fake2@test.kz", "password": "Strong123", "role": "admin"})
    finally:
        server.terminate()
        server.wait(timeout=10)
    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    for r in rows:
        print(r["status"], r["expected"], r["name"])


if __name__ == "__main__":
    main()
