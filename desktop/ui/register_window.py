"""Тіркелу терезесі (мұғалімдер үшін)."""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLabel, QPushButton

from api_client import ApiClient, ApiError
from ui.theme import glow, themed_text
from ui.widgets import CenteredCard, MessageLabel, is_valid_email, make_input, mark_invalid

from ui.dialogs.password_dialogs import MIN_PASSWORD, password_problem


class RegisterWindow(CenteredCard):
    registered = Signal(str)   # сәтті тіркелді (email-мен)
    go_login = Signal()        # «Кіру» терезесіне оралу

    def __init__(self, api: ApiClient):
        super().__init__()
        self.api = api

        title = QLabel()
        title.setObjectName("title")
        themed_text(title, "Тіркелу", decorate=True)
        subtitle = QLabel("Мұғалім аккаунтын жасау")
        subtitle.setObjectName("subtitle")

        self.message = MessageLabel()
        self.full_name = make_input("Аты-жөні")
        self.email = make_input("Электрондық пошта")
        self.password = make_input(f"Құпиясөз (кемінде {MIN_PASSWORD} таңба)", password=True)
        self.password2 = make_input("Құпиясөзді қайталаңыз", password=True)
        self.password2.returnPressed.connect(self.on_register)

        self.register_btn = QPushButton("Тіркелу")
        self.register_btn.clicked.connect(self.on_register)
        glow(self.register_btn, 0.7)
        themed_text(self.register_btn, "Тіркелу")

        back_btn = QPushButton("Аккаунтыңыз бар ма? Кіру")
        back_btn.setObjectName("link")
        back_btn.clicked.connect(self.go_login.emit)

        for widget in (title, subtitle, self.message, self.full_name, self.email,
                       self.password, self.password2, self.register_btn, back_btn):
            self.layout_.addWidget(widget)

    def reset(self):
        for field in (self.full_name, self.email, self.password, self.password2):
            field.clear()
            mark_invalid(field, False)
        self.message.hide()

    def validate(self) -> str | None:
        """Енгізілген деректерді тексереді. Қате болса — хабарлама мәтінін қайтарады."""
        fields = [self.full_name, self.email, self.password, self.password2]
        for field in fields:
            mark_invalid(field, False)

        empty = [f for f in fields if not f.text().strip()]
        if empty:
            for f in empty:
                mark_invalid(f, True)
            return "Барлық өрістерді толтырыңыз"

        if len(self.full_name.text().strip()) < 2:
            mark_invalid(self.full_name, True)
            return "Аты-жөні тым қысқа"

        if not is_valid_email(self.email.text().strip()):
            mark_invalid(self.email, True)
            return "Электрондық пошта форматы қате"

        problem = password_problem(self.password.text())
        if problem:
            mark_invalid(self.password, True)
            return problem

        if self.password.text() != self.password2.text():
            mark_invalid(self.password2, True)
            return "Құпиясөздер сәйкес келмейді"

        return None

    def on_register(self):
        error = self.validate()
        if error:
            self.message.show_error(error)
            return

        email = self.email.text().strip()
        self.register_btn.setEnabled(False)
        try:
            self.api.register(self.full_name.text().strip(), email, self.password.text())
        except ApiError as e:
            # Мысалы: «Бұл электрондық пошта бұрын тіркелген»
            self.message.show_error(str(e))
            return
        finally:
            self.register_btn.setEnabled(True)

        self.reset()
        self.registered.emit(email)
