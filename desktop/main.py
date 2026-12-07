"""ClassFix десктоп-қосымшасы — кіру нүктесі.

Іске қосу (desktop папкасынан):
    python main.py
"""
import sys

from PySide6.QtWidgets import QApplication, QMainWindow, QStackedWidget, QVBoxLayout

from api_client import ApiClient
from i18n import tr, translator
from ui.decor import SceneWidget
from ui.login_window import LoginWindow
from ui.main_window import MainWindow
from ui.register_window import RegisterWindow
from ui.theme import load_fonts, theme_manager


class App(QMainWindow):
    """Барлық терезелерді басқарады және олардың арасында ауысады."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("ClassFix")
        self.resize(1280, 800)
        self.setMinimumSize(1000, 640)

        self.api = ApiClient()

        # Фон: бүкіл терезеде қозғалатын тақырып суреті.
        # Кіру бетінде толық, ішкі беттерде сәл күңгірт (мәтін оқылуы үшін).
        self.background = background = SceneWidget(animated=True, fade=0.0, radius=0)
        self.setCentralWidget(background)

        # QStackedWidget — бір орында бірнеше бет, біреуі ғана көрінеді
        self.stack = QStackedWidget()
        box = QVBoxLayout(background)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(self.stack)

        self.login_page = LoginWindow(self.api)
        self.register_page = RegisterWindow(self.api)
        self.main_page = MainWindow(self.api)

        for page in (self.login_page, self.register_page, self.main_page):
            self.stack.addWidget(page)

        # Терезелер арасындағы ауысулар
        self.login_page.go_register.connect(self.show_register)
        self.login_page.logged_in.connect(self.show_main)
        self.register_page.go_login.connect(self.show_login)
        self.register_page.registered.connect(self.on_registered)
        self.main_page.logged_out.connect(self.on_logout)

        self.show_login()

    def show_login(self):
        self.background.fade = 0.0
        self.stack.setCurrentWidget(self.login_page)

    def show_register(self):
        self.background.fade = 0.0
        self.register_page.reset()
        self.stack.setCurrentWidget(self.register_page)

    def show_main(self, user: dict):
        self.background.fade = 0.35
        self.stack.setCurrentWidget(self.main_page)
        self.main_page.set_user(user)

    def on_registered(self, email: str):
        """Тіркелгеннен кейін кіру терезесіне қайтамыз, поштаны толтырып қоямыз."""
        self.login_page.reset()
        self.login_page.email.setText(email)
        self.login_page.show_info(tr("Тіркелу сәтті өтті! Енді жүйеге кіріңіз."))
        self.show_login()

    def on_logout(self):
        """Аккаунттан шығу: сеансты аяқтап, кіру терезесіне бағыттаймыз."""
        self.main_page.stop_notifications()
        self.api.logout()
        self.login_page.reset()
        self.show_login()


def main():
    app = QApplication(sys.argv)
    load_fonts()           # assets/fonts ішіндегі тақырып қаріптері
    theme_manager.apply()  # сақталған тақырыпты қолдану
    translator.install(app)  # сақталған тілді қолдану (қазақша / орысша / ағылшынша)
    window = App()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
