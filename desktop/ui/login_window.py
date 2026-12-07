"""Кіру терезесі."""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLabel, QPushButton

from api_client import ApiClient, ApiError
from config import ALLOWED_ROLES
from ui.theme import glow, theme_manager, themed_text
from ui.widgets import CenteredCard, MessageLabel, is_valid_email, make_input, make_lang_combo, mark_invalid


class LoginWindow(CenteredCard):
    # Сигналдар — басқа терезелерге ауысу үшін main.py-ға хабар береді
    logged_in = Signal(dict)        # сәтті кірді (пайдаланушы мәліметімен)
    go_register = Signal()          # «Тіркелу» батырмасы басылды

    def __init__(self, api: ApiClient):
        super().__init__()
        self.api = api

        title = QLabel()
        title.setObjectName("logo")
        # Логотипте тақырыптың белгішесі көрінеді (⛏, 🌸, 🐺 ...)
        update_title = lambda: title.setText(
            f"{theme_manager.theme.emoji}  " + ("CLASSFIX" if theme_manager.theme.upper else "ClassFix"))
        update_title()
        theme_manager.changed.connect(update_title)
        subtitle = QLabel()
        subtitle.setObjectName("sectionTitle")
        themed_text(subtitle, "Жүйеге кіру", decorate=True)
        tagline = QLabel()
        tagline.setObjectName("subtitle")
        update_tagline = lambda: tagline.setText(theme_manager.theme.tagline)
        update_tagline()
        theme_manager.changed.connect(update_tagline)

        self.message = MessageLabel()
        self.email = make_input("Электрондық пошта")
        self.password = make_input("Құпиясөз", password=True)
        self.password.returnPressed.connect(self.on_login)  # Enter басқанда кіру

        self.login_btn = QPushButton("Кіру")
        self.login_btn.clicked.connect(self.on_login)
        glow(self.login_btn, 0.7)

        register_btn = QPushButton("Аккаунтыңыз жоқ па? Тіркелу")
        register_btn.setObjectName("link")
        register_btn.clicked.connect(self.go_register.emit)

        forgot_btn = QPushButton("Құпиясөзді ұмыттыңыз ба?")
        forgot_btn.setObjectName("link")
        forgot_btn.clicked.connect(self.forgot_password)

        themed_text(self.login_btn, "Кіру")
        for widget in (title, tagline, subtitle, self.message, self.email, self.password,
                       forgot_btn, self.login_btn, register_btn, make_lang_combo()):
            self.layout_.addWidget(widget)

    def forgot_password(self):
        """«Құпиясөзді ұмыттыңыз ба?» → растау коды арқылы қалпына келтіру."""
        from ui.dialogs.password_dialogs import ForgotPasswordDialog
        dialog = ForgotPasswordDialog(self.api, self.email.text().strip(), self)
        if dialog.exec() and dialog.done_email:
            self.email.setText(dialog.done_email)
            self.password.clear()
            self.message.show_success("Құпиясөз жаңартылды. Жаңа құпиясөзбен кіріңіз.")
            self.password.setFocus()

    def reset(self):
        """Терезені тазалау (шыққаннан кейін қайта ашылғанда)."""
        self.password.clear()
        self.message.hide()
        mark_invalid(self.email, False)
        mark_invalid(self.password, False)

    def show_info(self, text: str):
        self.message.show_success(text)

    def on_login(self):
        email = self.email.text().strip()
        password = self.password.text()

        # 1. Бос өрістерді тексеру
        mark_invalid(self.email, not email)
        mark_invalid(self.password, not password)
        if not email or not password:
            self.message.show_error("Барлық өрістерді толтырыңыз")
            return
        if not is_valid_email(email):
            mark_invalid(self.email, True)
            self.message.show_error("Электрондық пошта форматы қате")
            return

        # 2. Серверге сұраныс
        self.login_btn.setEnabled(False)
        self.login_btn.setText("Тексерілуде...")
        try:
            user = self.api.login(email, password)
        except ApiError as e:
            # Мысалы: «Құпиясөз қате» немесе «Бұл пошта тіркелмеген»
            mark_invalid(self.password, True)
            self.message.show_error(str(e))
            return
        finally:
            self.login_btn.setEnabled(True)
            themed_text(self.login_btn, "Кіру")

        # 3. Десктопқа тек әкімші мен мұғалім кіре алады
        if user["role"] not in ALLOWED_ROLES:
            self.api.logout()
            self.message.show_error("Десктоп-қосымша тек әкімші мен мұғалімдерге арналған. "
                                    "Мобильді қосымшаны пайдаланыңыз.")
            return

        self.reset()
        self.logged_in.emit(user)
