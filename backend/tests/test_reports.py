"""Статистика, тарих, есептерді экспорттау және email-ге жіберу."""
import email


def test_stats_overview(client, admin):
    s = client.get("/stats/overview", headers=admin["headers"]).json()
    assert s["total"] == sum(s["by_status"].values())
    assert s["open"] == s["by_status"]["new"] + s["by_status"]["in_progress"]
    assert sum(c["count"] for c in s["by_category"]) == s["total"]
    assert len(s["by_month"]) == 12
    assert 0 <= s["resolution_rate"] <= 100


def test_history_filters(client, admin, teacher):
    client.post("/auth/login", json={"email": teacher["email"], "password": "Test1234"})
    logins = client.get("/history", headers=admin["headers"], params={"action": "login"}).json()
    assert logins and all(x["action"] == "login" for x in logins)
    own = client.get("/history", headers=teacher["headers"]).json()
    assert own and all(x["user"] == "Тест Мұғалім" for x in own)
    future = client.get("/history", headers=admin["headers"], params={"date_from": "2099-01-01"}).json()
    assert future == []


def test_export_formats(client, admin):
    signatures = {"pdf": b"%PDF", "xlsx": b"PK", "csv": "﻿".encode()}
    for fmt, magic in signatures.items():
        r = client.get("/reports/export", headers=admin["headers"], params={"format": fmt})
        assert r.status_code == 200 and r.content.startswith(magic), fmt
        assert "attachment" in r.headers["content-disposition"]
    assert client.get("/reports/export", headers=admin["headers"],
                      params={"format": "pdf", "date_from": "2026-12-01", "date_to": "2026-01-01"}).status_code == 400
    assert client.get("/reports/export", headers=admin["headers"], params={"format": "doc"}).status_code == 422
    assert len(client.get("/reports", headers=admin["headers"]).json()) >= 3


def test_email_report(client, admin, outbox):
    r = client.post("/reports/email", headers=admin["headers"],
                    json={"to": "dekanat@example.com", "format": "pdf", "message": "Айлық есеп"})
    assert r.status_code == 200 and r.json()["delivery"] == "outbox"
    msg = email.message_from_bytes(next(outbox.glob("*report.eml")).read_bytes())
    assert msg["To"] == "dekanat@example.com"
    attachments = [p for p in msg.walk() if p.get_filename()]
    assert attachments and attachments[0].get_payload(decode=True).startswith(b"%PDF")
    assert client.post("/reports/email", headers=admin["headers"], json={"to": "not-email"}).status_code == 400


def test_email_failure_is_logged(client, admin, monkeypatch):
    """SMTP қатесі болса — 502 және email_log-қа «failed» жазылады."""
    from sqlalchemy import select
    from app import config
    from app.database import SessionLocal
    from app.models import EmailLog
    monkeypatch.setattr(config, "SMTP_HOST", "127.0.0.1")
    monkeypatch.setattr(config, "SMTP_PORT", 1)  # бұл портта сервер жоқ
    r = client.post("/reports/email", headers=admin["headers"], json={"to": "x@example.com", "format": "csv"})
    assert r.status_code == 502 and "Хат жіберілмеді" in r.json()["detail"]
    with SessionLocal() as db:
        last = db.scalars(select(EmailLog).order_by(EmailLog.id.desc())).first()
        assert last.status == "failed" and last.error_text
