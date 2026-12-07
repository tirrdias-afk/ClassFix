"""Әрекеттер тарихы: кім, қашан, не істеді. Іздеу және сүзгілеу."""
import json

from PySide6.QtCore import QDate, QTimer
from PySide6.QtWidgets import (QCheckBox, QDateEdit, QHBoxLayout, QLabel, QMessageBox,
                               QPushButton, QVBoxLayout, QWidget)

from api_client import ApiClient, ApiError
from ui.theme import theme_manager, themed_text
from ui.widgets import (MessageLabel, format_dt, make_combo, make_input, make_table,
                        selected_data, table_item)

ACTIONS = {
    "login": "Кіру", "logout": "Шығу", "register": "Тіркелу", "create": "Қосу", "update": "Өзгерту",
    "delete": "Жою", "status": "Мәртебе", "decision": "Шешім", "export": "Есеп",
    "email": "Хат", "ai": "ЖИ", "password": "Құпиясөз", "password_reset": "Қалпына келтіру",  # nosec B105 — аударма белгісі, құпиясөз емес
}
ENTITIES = {"issue": "Өтінімдер", "room": "Аудиториялар", "item": "Заттар", "report": "Есептер",
            "profile": "Профиль", "option": "Нұсқалар", "user": "Аккаунт",
            "insights": "ЖИ болжамы", "criterion": "Критерийлер"}
ACTION_COLORS = {"delete": "danger", "status": "warning", "create": "success", "decision": "accent",
                 "export": "link", "email": "link", "ai": "accent"}


class HistoryPage(QWidget):
    def __init__(self, api: ApiClient):
        super().__init__()
        self.api = api
        self.rows: list[dict] = []

        heading = QLabel()
        heading.setObjectName("pageTitle")
        themed_text(heading, "Әрекеттер тарихы", decorate=True)
        self.sub = QLabel()
        self.sub.setObjectName("subtitle")
        self.message = MessageLabel()

        # --- Сүзгілер ---
        self.search = make_input("🔍  Іздеу: адам, тақырып, мәтін...")
        self.action = make_combo(ACTIONS, first="Барлық әрекет")
        self.entity = make_combo(ENTITIES, first="Барлық нысан")
        self.use_dates = QCheckBox("Кезең:")
        self.date_from = QDateEdit(QDate.currentDate().addMonths(-1))
        self.date_to = QDateEdit(QDate.currentDate())
        for d in (self.date_from, self.date_to):
            d.setCalendarPopup(True)
            d.setDisplayFormat("dd.MM.yyyy")
            d.setEnabled(False)
            d.dateChanged.connect(self.refresh)
        self.use_dates.toggled.connect(lambda on: (self.date_from.setEnabled(on),
                                                   self.date_to.setEnabled(on), self.refresh()))
        reset = QPushButton("Тазалау")
        reset.setObjectName("link")
        reset.clicked.connect(self.reset)
        self.timer = QTimer(self, singleShot=True, interval=350)
        self.timer.timeout.connect(self.refresh)
        self.search.textChanged.connect(self.timer.start)
        self.action.currentIndexChanged.connect(self.refresh)
        self.entity.currentIndexChanged.connect(self.refresh)

        filters = QHBoxLayout()
        filters.addWidget(self.search, 2)
        filters.addWidget(self.action)
        filters.addWidget(self.entity)
        filters.addWidget(self.use_dates)
        filters.addWidget(self.date_from)
        dash = QLabel("—")
        filters.addWidget(dash)
        filters.addWidget(self.date_to)
        filters.addWidget(reset)

        self.table = make_table(["Уақыт", "Пайдаланушы", "Әрекет", "Нысан"], stretch_column=2)
        self.table.doubleClicked.connect(self.show_details)
        self.count = QLabel()
        self.count.setObjectName("subtitle")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)
        layout.addWidget(heading)
        layout.addWidget(self.sub)
        layout.addWidget(self.message)
        layout.addLayout(filters)
        layout.addWidget(self.table, 1)
        layout.addWidget(self.count)
        theme_manager.changed.connect(self.render)

    def on_show(self):
        self.sub.setText("Жүйедегі барлық пайдаланушылардың әрекеттері" if self.api.is_admin
                         else "Сіздің жүйедегі әрекеттеріңіз")
        self.refresh()

    def reset(self):
        for w in (self.action, self.entity, self.search, self.use_dates):
            w.blockSignals(True)
        self.action.setCurrentIndex(0)
        self.entity.setCurrentIndex(0)
        self.search.clear()
        self.use_dates.setChecked(False)
        self.date_from.setEnabled(False)
        self.date_to.setEnabled(False)
        for w in (self.action, self.entity, self.search, self.use_dates):
            w.blockSignals(False)
        self.refresh()

    def refresh(self):
        if not self.api.token:
            return
        params = {"q": self.search.text().strip(), "action": self.action.currentData(),
                  "entity": self.entity.currentData(), "limit": 500}
        if self.use_dates.isChecked():
            if self.date_from.date() > self.date_to.date():
                self.message.show_error("Басталу күні аяқталу күнінен кейін тұр")
                return
            params["date_from"] = self.date_from.date().toString("yyyy-MM-dd")
            params["date_to"] = self.date_to.date().toString("yyyy-MM-dd")
        try:
            self.rows = self.api.history(**params)
        except ApiError as e:
            self.message.show_error(str(e))
            return
        self.message.hide()
        self.render()

    def render(self):
        p = theme_manager.palette
        self.table.setRowCount(len(self.rows))
        for i, r in enumerate(self.rows):
            color = p.get(ACTION_COLORS.get(r["action"], ""), None)
            entity = ENTITIES.get(r["entity"], r["entity"] or "—")
            cells = [table_item(format_dt(r["created_at"]), data=r["id"]), table_item(r["user"]),
                     table_item(r["text"], color), table_item(entity)]
            for j, c in enumerate(cells):
                self.table.setItem(i, j, c)
        self.count.setText(f"Көрсетілді: {len(self.rows)} жазба · толық мәлімет үшін жолды екі рет басыңыз")

    def show_details(self):
        row_id = selected_data(self.table)
        r = next((x for x in self.rows if x["id"] == row_id), None)
        if not r:
            return
        details = json.dumps(r["details"], ensure_ascii=False, indent=2) if r["details"] else "—"
        QMessageBox.information(self, "Әрекет туралы",
                                f"{format_dt(r['created_at'])}\n{r['user']}\n\n{r['text']}\n\n"
                                f"Нысан: {r['entity'] or '—'} №{r['entity_id'] or '—'}\n\nМәліметтер:\n{details}")
