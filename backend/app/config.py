"""Баптаулар модулі: барлық параметрлерді .env файлынан оқиды."""
import os
import secrets

from dotenv import load_dotenv

# backend/.env файлын жүктейміз
load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://postgres:password@localhost:5432/classfix",
)
# JWT кілті .env-те болмаса — белгілі «әдепкі» кілтті ЕМЕС, кездейсоқ кілтті аламыз:
# әйтпесе кез келген адам кілтті біліп, әкімші токенін қолдан жасай алар еді
# (№8 зертханалық жұмыс, Bandit/қауіпсіздік аудиті). Кемшілігі: сервер қайта
# қосылғанда бұрынғы токендер жарамсыз болады.
SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_urlsafe(48)
TOKEN_EXPIRE_MINUTES = int(os.getenv("TOKEN_EXPIRE_MINUTES", "480"))
JWT_ALGORITHM = "HS256"

# ---------- Электрондық пошта (SMTP) ----------
# SMTP_HOST бос болса — «әзірлеу режимі»: хаттар жіберілмей, backend/outbox
# папкасына .eml файл болып сақталады (қорғауда көрсетуге ыңғайлы).
# Gmail үшін: SMTP_HOST=smtp.gmail.com, SMTP_PORT=587, SMTP_USER=сіздің@gmail.com,
# SMTP_PASSWORD=«App password» (Google аккаунт → Қауіпсіздік → App passwords).
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", "") or SMTP_USER or "classfix@localhost"
SMTP_TLS = os.getenv("SMTP_TLS", "true").lower() in ("1", "true", "yes")

# Құпиясөзді қалпына келтіру коды қанша минут жарамды
RESET_CODE_MINUTES = int(os.getenv("RESET_CODE_MINUTES", "10"))
