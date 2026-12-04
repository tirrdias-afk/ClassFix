"""Деректер базасына қосылу модулі (SQLAlchemy)."""
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import DATABASE_URL

# engine — базамен байланыс. pool_pre_ping үзілген байланысты автоматты тексереді.
engine = create_engine(DATABASE_URL, pool_pre_ping=True)

# Әр сұранысқа жеке сессия ашамыз
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    """Барлық кесте модельдерінің ата-класы."""


def get_db():
    """FastAPI тәуелділігі: сұранысқа сессия береді, соңында жабады."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
