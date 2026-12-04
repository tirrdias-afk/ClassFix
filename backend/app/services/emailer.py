"""Электрондық пошта сервисі.

SMTP бапталған болса (.env → SMTP_HOST) — хат шынымен жіберіледі.
Бапталмаса — «әзірлеу режимі»: хат backend/outbox/ папкасына .eml файл болып сақталады.
Әр жіберу әрекеті email_log кестесіне жазылады.
"""
import re
import smtplib
import ssl
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

from sqlalchemy.orm import Session

from app import config
from app.models import EmailLog, User

OUTBOX = Path(__file__).resolve().parent.parent.parent / "outbox"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")


class EmailError(Exception):
    """Хат жіберу кезіндегі қате (пайдаланушыға көрсетуге болатын мәтінмен)."""


def is_valid_email(address: str) -> bool:
    return bool(EMAIL_RE.match(address or ""))


def send_email(db: Session, sender: User | None, to: str, subject: str, body: str,
               attachments: list[tuple[str, bytes, str]] | None = None,
               email_type: str = "report") -> str:
    """Хат жібереді. Қайтарады: "smtp" (жіберілді) немесе "outbox" (файлға сақталды).
    attachments: [(файл атауы, байттар, mime түрі "application/pdf")]"""
    to = (to or "").strip()
    if not is_valid_email(to):
        raise EmailError("Электрондық пошта мекенжайы қате")

    msg = EmailMessage()
    msg["From"] = config.SMTP_FROM
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    for filename, data, mime in attachments or []:
        maintype, subtype = mime.split("/", 1)
        msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=filename)

    log = EmailLog(sender_id=sender.id if sender else None, recipient=to, subject=subject,
                   email_type=email_type, status="sent")
    try:
        if not config.SMTP_HOST:
            # Әзірлеу режимі: хатты файлға сақтаймыз
            OUTBOX.mkdir(exist_ok=True)
            name = f"{datetime.now():%Y%m%d_%H%M%S_%f}_{email_type}.eml"
            (OUTBOX / name).write_bytes(bytes(msg))
            log.error_text = f"Әзірлеу режимі: outbox/{name}"
            mode = "outbox"
        else:
            if config.SMTP_PORT == 465:
                server = smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, timeout=20,
                                          context=ssl.create_default_context())
            else:
                server = smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=20)
                if config.SMTP_TLS:
                    server.starttls(context=ssl.create_default_context())
            with server:
                if config.SMTP_USER:
                    server.login(config.SMTP_USER, config.SMTP_PASSWORD)
                server.send_message(msg)
            mode = "smtp"
    except smtplib.SMTPAuthenticationError:
        _fail(db, log, "SMTP логин немесе құпиясөз қате")
    except smtplib.SMTPRecipientsRefused:
        _fail(db, log, "Алушының мекенжайын сервер қабылдамады")
    except (smtplib.SMTPException, OSError) as e:
        _fail(db, log, f"Хат жіберілмеді: {e.__class__.__name__}")

    db.add(log)
    db.commit()
    return mode


def _fail(db: Session, log: EmailLog, text: str):
    log.status = "failed"
    log.error_text = text
    db.add(log)
    db.commit()
    raise EmailError(text)
