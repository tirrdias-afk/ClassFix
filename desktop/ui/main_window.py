"""Негізгі терезе (кіргеннен кейін): сол жақта мәзір, оң жақта беттер."""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from api_client import ApiClient
from config import ROLE_NAMES
from ui.decor import SceneWidget
from ui.pages.ai_page import AiPage
from ui.pages.history_page import HistoryPage
from ui.pages.issues_page import IssuesPage
from ui.pages.profile_page import ProfilePage
from ui.pages.reports_page import ReportsPage
from ui.pages.rooms_page import RoomsPage
from ui.pages.stats_page import StatsPage
from ui.pages.themes_page import ThemesPage
from ui.theme import glow, theme_manager

# Мәзір бөлімдерінің әдепкі белгішелері (кейбірін тақырып өзгертеді)
DEFAULT_ICONS = {"issues": "📋", "stats": "📊", "ai": "🤖", "rooms": "🏫", "history": "🕘",
                 "reports": "📤", "profile": "👤", "themes": "🎨"}


class MainWindow(QWidget):
    logged_out = Signal()

    def __init__(self, api: ApiClient):
        super().__init__()
        self.api = api

        # --- Беттер: (кілт, атауы, бет) ---
        self.sections = [
            ("issues", "Өтінімдер", IssuesPage(api)),
            ("stats", "Статистика", StatsPage(api)),
            ("ai", "ЖИ талдау", AiPage(api)),
            ("rooms", "Аудиториялар", RoomsPage(api)),
            ("history", "Тарих", HistoryPage(api)),
            ("reports", "Есептер", ReportsPage(api)),
            ("profile", "Профиль", ProfilePage(api, self.on_user_changed)),
            ("themes", "Тақырыптар", ThemesPage()),
        ]
        self.pages = QStackedWidget()
        for _, _, page in self.sections:
            self.pages.addWidget(page)
        # Ескі кодпен үйлесімділік үшін
        self.issues_page = self.sections[0][2]
        self.rooms_page = self.sections[3][2]
        self.themes_page = self.sections[7][2]

        # --- Бүйір мәзірі ---
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(250)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(0, 20, 0, 14)
        side.setSpacing(2)

        self.logo = QLabel()
        self.logo.setObjectName("logo")
        self.logo.setContentsMargins(20, 0, 20, 0)
        glow(self.logo, 0.9)
        self.user_name = QLabel()
        self.user_name.setContentsMargins(20, 10, 20, 0)
        self.user_name.setWordWrap(True)
        self.user_role = QLabel()
        self.user_role.setObjectName("subtitle")
        self.user_role.setContentsMargins(20, 0, 20, 10)
        side.addWidget(self.logo)
        side.addWidget(self.user_name)
        side.addWidget(self.user_role)

        self.nav_group = QButtonGroup(self)
        self.nav_buttons = []
        for index in range(len(self.sections)):
            btn = QPushButton()
            btn.setObjectName("nav")
            btn.setCheckable(True)
            btn.clicked.connect(lambda _=False, i=index: self.open_page(i))
            self.nav_group.addButton(btn)
            self.nav_buttons.append(btn)
            side.addWidget(btn)
        side.addStretch()

        # Тақырыптың қозғалатын суреті (терезе биік болса ғана көрінеді)
        self.art = SceneWidget(animated=True, border=True, caption=True)
        self.art.setFixedHeight(170)
        self.art_wrap = QWidget()
        aw = QHBoxLayout(self.art_wrap)
        aw.setContentsMargins(16, 0, 16, 8)
        aw.addWidget(self.art)
        side.addWidget(self.art_wrap)

        # Ақ / Қара режимді жылдам ауыстыру және шығу
        self.mode_btn = QPushButton()
        self.mode_btn.setObjectName("secondary")
        self.mode_btn.clicked.connect(self.toggle_mode)
        logout_btn = QPushButton("🚪  Аккаунттан шығу")
        logout_btn.setObjectName("danger")
        logout_btn.clicked.connect(self.logged_out.emit)
        for b in (self.mode_btn, logout_btn):
            wrap = QHBoxLayout()
            wrap.setContentsMargins(16, 3, 16, 3)
            wrap.addWidget(b)
            side.addLayout(wrap)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(sidebar)
        layout.addWidget(self.pages, 1)

        theme_manager.changed.connect(self.update_theme_labels)
        self.update_theme_labels()

    def resizeEvent(self, event):
        # Терезе аласа болса — суретті жасырамыз, мәзір батырмалары сыйсын
        self.art_wrap.setVisible(self.height() >= 900)
        super().resizeEvent(event)

    def set_user(self, user: dict):
        self.on_user_changed(user)
        self.open_page(0)

    def on_user_changed(self, user: dict):
        self.user_name.setText(user["full_name"])
        self.user_role.setText(ROLE_NAMES.get(user["role"], user["role"]))

    def open_page(self, index: int):
        self.nav_buttons[index].setChecked(True)
        page = self.sections[index][2]
        self.pages.setCurrentWidget(page)
        page.on_show()

    def open_by_key(self, key: str):
        for i, (k, _, _) in enumerate(self.sections):
            if k == key:
                self.open_page(i)

    def toggle_mode(self):
        theme_manager.set_theme(mode="light" if theme_manager.mode == "dark" else "dark")

    def update_theme_labels(self):
        th = theme_manager.theme
        icons = dict(DEFAULT_ICONS)
        icons.update(zip(("issues", "rooms", "themes"), th.nav_icons))  # тақырыптың өз белгішелері
        self.logo.setText(f"{th.emoji} " + ("CLASSFIX" if th.upper else "ClassFix"))
        for btn, (key, name, _) in zip(self.nav_buttons, self.sections):
            btn.setText(f"{icons[key]}   {name.upper() if th.upper else name}")
        self.mode_btn.setText("☀  Ақ режим" if theme_manager.mode == "dark" else "🌙  Қара режим")
