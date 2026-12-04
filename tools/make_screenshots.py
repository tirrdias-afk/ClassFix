"""Жазбаша есепке арналған скриншоттарды автоматты түсіру.

Backend іске қосылып тұруы керек (http://127.0.0.1:8000).
Іске қосу (жоба папкасынан):
    .venv\\Scripts\\python tools\\make_screenshots.py
Нәтиже: docs/screenshots/*.png

Ескерту: әзірлеу құралы — әкімші токенін backend/.env ішіндегі SECRET_KEY арқылы өзі жасайды.
"""
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "screenshots"
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "desktop")]
os.chdir(ROOT / "backend")

from sqlalchemy import select  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models import User  # noqa: E402
from app.security import create_access_token  # noqa: E402

os.chdir(ROOT / "desktop")
from PySide6.QtCore import QSettings, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from ui.theme import load_fonts, theme_manager  # noqa: E402

load_fonts()
theme_manager.settings = QSettings("ClassFix", "Screenshots")  # пайдаланушы баптауына тимейміз
from main import App  # noqa: E402


def pump(seconds: float = 1.5):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.03)


def shot(widget, name: str, seconds: float = 1.5):
    pump(seconds)
    widget.grab().save(str(OUT / f"{name}.png"))
    print("✔", name)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    with SessionLocal() as db:
        admin = db.scalar(select(User).where(User.role == "admin"))
        token = create_access_token(admin)
        user = {"id": admin.id, "full_name": admin.full_name, "email": admin.email, "role": admin.role,
                "phone": admin.phone, "department": admin.department, "created_at": admin.created_at.isoformat()}

    w = App()
    w.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    w.resize(1440, 900)
    w.show()
    theme_manager.set_theme(key="neon", mode="dark")

    # 1. Кіру, тіркелу, қате хабарламасы
    shot(w, "01_login")
    w.login_page.on_login()
    shot(w, "02_login_empty_error", 0.3)
    w.show_register()
    rp = w.register_page
    rp.full_name.setText("Нурасыл Турарбек")
    rp.email.setText("nurasyl@example.kz")
    rp.password.setText("secret1")
    rp.password2.setText("secret2")
    rp.on_register()
    shot(w, "03_register_mismatch", 0.3)

    # 2. Негізгі беттер
    w.api.token, w.api.user = token, user
    w.show_main(user)
    mp = w.main_page
    for key, name in (("issues", "04_issues"), ("stats", "05_stats"), ("ai", "06_ai"),
                      ("rooms", "07_rooms"), ("history", "08_history"), ("reports", "09_reports"),
                      ("profile", "10_profile"), ("themes", "11_themes")):
        mp.open_by_key(key)
        if key == "rooms":
            mp.rooms_page.room_table.selectRow(2)
        shot(w, name, 2.0)

    ai = mp.sections[2][2]
    mp.open_by_key("ai")
    ai.text.setPlainText("Радиатордан су ағып жатыр, еден су болды")
    ai.analyze()
    shot(w, "12_ai_analysis", 2.0)

    # 3. Диалог терезелері
    from ui.dialogs.decision_dialog import DecisionDialog
    from ui.dialogs.issue_detail import IssueDetailDialog
    from ui.dialogs.issue_form import IssueFormDialog
    from ui.dialogs.password_dialogs import ForgotPasswordDialog

    mp.open_by_key("issues")
    issue = mp.issues_page.issues[0]
    for dialog, name, prep in (
        (IssueDetailDialog(w.api, issue["id"], w), "13_issue_detail", None),
        (IssueFormDialog(w.api, w), "14_issue_form_ai", "form"),
        (DecisionDialog(w.api, issue, w), "15_decision_saw", "decision"),
        (ForgotPasswordDialog(w.api, "", w), "16_forgot_password", None),
    ):
        dialog.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        dialog.resize(max(dialog.width(), 760), max(dialog.height(), 700) if prep == "decision" else dialog.height())
        dialog.show()
        if prep == "form":
            dialog.room.setCurrentIndex(3)
            dialog.title.setText("Розеткадан ұшқын шығады")
            dialog.ask_ai()
        if prep == "decision":
            dialog.resize(980, 980)
            dialog.fill_example()
            dialog.calculate()
        shot(dialog, name, 1.8)
        if prep == "decision":
            for o in w.api.options(issue["id"]):
                w.api.delete_option(o["id"])
        dialog.close()

    # 4. Бірнеше тақырып
    mp.open_by_key("issues")
    for key, mode in (("minecraft", "dark"), ("anime", "light"), ("witcher", "dark"), ("cyberpunk", "dark")):
        theme_manager.set_theme(key=key, mode=mode)
        shot(w, f"20_theme_{key}_{mode}", 1.2)
    theme_manager.set_theme(key="neon", mode="dark")
    print(f"Дайын: {OUT}")


if __name__ == "__main__":
    main()
