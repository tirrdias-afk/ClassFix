"""Деректер базасын дайындау скрипті.

1. classfix базасы жоқ болса, жасайды.
2. database/schema.sql — барлық кестелерді, триггерлерді, көріністерді жасайды.
3. database/seed.sql — санаттар, критерийлер, мысал аудиториялар.
4. Әкімші (admin) аккаунтын жасайды.

Іске қосу (backend папкасынан):
    python init_db.py
Қайта іске қосу қауіпсіз — бар деректер өшірілмейді.
"""
import getpass
import sys
from pathlib import Path

from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url

from app.config import DATABASE_URL

SQL_DIR = Path(__file__).parent / "database"


def create_database_if_missing():
    url = make_url(DATABASE_URL)
    # Жүйелік "postgres" базасына қосылып, біздің базаны тексереміз
    server_engine = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with server_engine.connect() as conn:
        exists = conn.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": url.database}
        )
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{url.database}"'))
            print(f"'{url.database}' базасы жасалды.")
        else:
            print(f"'{url.database}' базасы бар.")
    server_engine.dispose()


def run_sql_files():
    """schema.sql және seed.sql файлдарын орындау."""
    from app.database import engine

    with engine.begin() as conn:
        for name in ("schema.sql", "seed.sql"):
            sql = (SQL_DIR / name).read_text(encoding="utf-8")
            conn.exec_driver_sql(sql)
            print(f"{name} орындалды.")


def create_admin():
    from app.database import SessionLocal
    from app.models import User
    from app.security import hash_password

    with SessionLocal() as db:
        if db.scalar(select(User).where(User.role == "admin")):
            print("Әкімші бұрыннан бар.")
            return

        print("\nӘкімші аккаунтын жасаймыз.")
        full_name = input("Аты-жөні: ").strip() or "Әкімші"
        email = input("Электрондық пошта: ").strip().lower()
        password = getpass.getpass("Құпиясөз (кемінде 6 таңба): ")
        if not email or len(password) < 6:
            print("Қате: пошта бос немесе құпиясөз тым қысқа.")
            return

        db.add(User(full_name=full_name, email=email,
                    password_hash=hash_password(password), role="admin"))
        db.commit()
        print(f"Әкімші жасалды: {email}")


if __name__ == "__main__":
    # Windows консолі қазақ әріптерін (ә, ұ, қ...) дұрыс көрсетуі үшін
    sys.stdout.reconfigure(encoding="utf-8")
    create_database_if_missing()
    run_sql_files()
    create_admin()
