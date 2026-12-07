r"""Төрт жүктеме сценарийін ретімен орындап, нәтижелерді loadtest/results/ папкасына жазады.

  1) 5 пайдаланушы — 1 мин    2) 20 — 2 мин    3) 50 — 3 мин    4) 100 — 3 мин

Сервер негізгі «Classfix» базасына ЕМЕС, «classfix_test» базасына қосылады.
Әр сценарий кезінде сервер процесінің CPU% және RAM (МБ) мәні секунд сайын жазылады.

Іске қосу (жоба түбірінен):  .venv\Scripts\python loadtest\run_scenarios.py
Қысқа тексеру үшін:          set LOAD_SCALE=0.1  (ұзақтықты 10 есе қысқартады)
"""
import csv
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import psutil
import requests
from dotenv import load_dotenv
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
OUT = Path(__file__).resolve().parent / "results"
PORT = 8010
HOST = f"http://127.0.0.1:{PORT}"
SCALE = float(os.environ.get("LOAD_SCALE", "1"))
SCENARIOS = [(1, 5, 60), (2, 20, 120), (3, 50, 180), (4, 100, 180)]
# Оңтайландыруды тексеру: LOAD_WORKERS=4 LOAD_ONLY=4 → тек 4-сценарий, 4 uvicorn процесімен
WORKERS = int(os.environ.get("LOAD_WORKERS", "1"))
ONLY = {int(x) for x in os.environ.get("LOAD_ONLY", "").split(",") if x}
TAG = f"_w{WORKERS}" if WORKERS > 1 else ""
EMAIL, PASSWORD = "load@test.kz", "Load12345"


def test_db_env() -> dict:
    load_dotenv(BACKEND / ".env")
    url = make_url(os.environ["DATABASE_URL"]).set(database="classfix_test")
    env = dict(os.environ, DATABASE_URL=url.render_as_string(hide_password=False), SMTP_HOST="")
    return env


def start_server(env):
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(PORT),
                             "--log-level", "warning", "--workers", str(WORKERS)], cwd=BACKEND, env=env)
    for _ in range(100):
        try:
            requests.get(HOST + "/docs", timeout=1)
            return proc
        except requests.ConnectionError:
            time.sleep(0.2)
    proc.kill()
    raise SystemExit("Сервер іске қосылмады")


def ensure_user():
    r = requests.post(HOST + "/auth/register", json={"full_name": "Жүктеме Тест", "email": EMAIL,
                                                     "password": PASSWORD, "role": "teacher"})
    assert r.status_code in (201, 409), r.text


def sample(proc_pid, stop, rows):
    """Сервер процесі мен оның еншілес процестерінің (venv іске қосқышы) CPU/RAM қосындысы."""
    root = psutil.Process(proc_pid)
    tracked = {}
    t0 = time.time()
    while not stop.is_set():
        procs = [root] + root.children(recursive=True)
        for p in procs:
            if p.pid not in tracked:
                tracked[p.pid] = p
                p.cpu_percent(None)
        time.sleep(1)
        cpu = ram = 0.0
        for p in procs:
            try:
                cpu += tracked[p.pid].cpu_percent(None)
                ram += p.memory_info().rss
            except psutil.NoSuchProcess:
                pass
        rows.append({"t": round(time.time() - t0, 1), "cpu": round(cpu, 1),
                     "ram_mb": round(ram / 2**20, 1)})


def run(num, users, seconds):
    seconds = max(10, int(seconds * SCALE))
    prefix = OUT / f"s{num}_{users}u{TAG}"
    stop, rows = threading.Event(), []
    sampler = threading.Thread(target=sample, args=(server.pid, stop, rows), daemon=True)
    sampler.start()
    subprocess.run([sys.executable, "-m", "locust", "-f", str(ROOT / "loadtest" / "locustfile.py"),
                    "--host", HOST, "--headless", "-u", str(users), "-r", str(max(1, users // 10)),
                    "-t", f"{seconds}s", "--csv", str(prefix), "--only-summary"],
                   env=dict(os.environ, LOAD_EMAIL=EMAIL, LOAD_PASSWORD=PASSWORD), check=False)
    stop.set()
    sampler.join()
    with open(f"{prefix}_resources.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["t", "cpu", "ram_mb"])
        w.writeheader()
        w.writerows(rows)

    with open(f"{prefix}_stats.csv", encoding="utf-8") as f:
        total = [r for r in csv.DictReader(f) if r["Name"] == "Aggregated"][0]
    reqs, fails = int(total["Request Count"]), int(total["Failure Count"])
    return {
        "scenario": num, "users": users, "workers": WORKERS, "duration_s": seconds,
        "requests": reqs, "failures": fails,
        "error_rate_pct": round(100 * fails / reqs, 2) if reqs else 0,
        "rps": round(float(total["Requests/s"]), 2),
        "avg_ms": round(float(total["Average Response Time"]), 1),
        "median_ms": float(total["Median Response Time"]),
        "p95_ms": float(total["95%"]), "max_ms": round(float(total["Max Response Time"]), 1),
        "cpu_avg_pct": round(sum(r["cpu"] for r in rows) / len(rows), 1) if rows else 0,
        "cpu_max_pct": max((r["cpu"] for r in rows), default=0),
        "ram_max_mb": max((r["ram_mb"] for r in rows), default=0),
    }


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    server = start_server(test_db_env())
    try:
        ensure_user()
        summary = []
        for num, users, seconds in [s for s in SCENARIOS if not ONLY or s[0] in ONLY]:
            print(f"\n=== Сценарий {num}: {users} пайдаланушы ===", flush=True)
            summary.append(run(num, users, seconds))
            print(json.dumps(summary[-1], ensure_ascii=False), flush=True)
        (OUT / f"summary{TAG}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    finally:
        server.terminate()
        server.wait(timeout=10)
    if not TAG:
        subprocess.run([sys.executable, str(ROOT / "loadtest" / "make_charts.py")], check=False)
