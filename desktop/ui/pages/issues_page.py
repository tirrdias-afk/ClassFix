"""Өтінімдер беті: статистика карточкалары, іздеу, сүзгілер, сұрыптау, кесте."""
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QCheckBox, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout,
                               QWidget)

from api_client import ApiClient, ApiError
from config import PRIORITY_NAMES, SORT_OPTIONS, STATUS_NAMES
from ui.dialogs.issue_detail import IssueDetailDialog
from ui.dialogs.issue_form import IssueFormDialog
from ui.theme import glow, theme_manager, themed_text
from ui.widgets import (MessageLabel, format_dt, make_combo, make_input, make_table,
                        selected_data, set_combo_value, table_item)

COLUMNS = ["№", "Тақырып", "Аудитория", "Санат", "Басымдық", "Мәртебе", "Хабарлаған", "Күні"]


class StatCard(QFrame):
    """Статистика карточкасы. Басқанда — сол мәртебе бойынша сүзеді."""

    clicked = Signal(object)

    def __init__(self, label: str, status: str | None):
        super().__init__()
        self.status = status
        self.setObjectName("statCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.value = QLabel("0")
        self.value.setObjectName("statValue")
        caption = QLabel()
        themed_text(caption, label)
        caption.setObjectName("statLabel")
        box = QVBoxLayout(self)
        box.setContentsMargins(16, 10, 16, 10)
        box.addWidget(self.value)
        box.addWidget(caption)

    def set_value(self, number: int, color: str):
        self.value.setText(str(number))
        self.value.setStyleSheet(f"color: {color};")

    def mousePressEvent(self, event):
        self.clicked.emit(self.status)


class IssuesPage(QWidget):
    def __init__(self, api: ApiClient):
        super().__init__()
        self.api = api
        self.issues: list[dict] = []
        self.stats: dict = {}

        # --- Тақырып және «Жаңа өтінім» ---
        self.heading = QLabel("Өтінімдер")
        self.heading.setObjectName("pageTitle")
        self.subheading = QLabel()
        self.subheading.setObjectName("subtitle")
        new_btn = QPushButton()
        themed_text(new_btn, "＋  Жаңа өтінім")
        new_btn.clicked.connect(self.create_issue)
        glow(new_btn, 0.8)
        top = QHBoxLayout()
        titles = QVBoxLayout()
        titles.addWidget(self.heading)
        titles.addWidget(self.subheading)
        top.addLayout(titles)
        top.addStretch()
        top.addWidget(new_btn)

        # --- Статистика карточкалары ---
        self.cards = {
            None: StatCard("Барлығы", None),
            "new": StatCard("Жаңа", "new"),
            "in_progress": StatCard("Жөнделуде", "in_progress"),
            "resolved": StatCard("Жөнделді", "resolved"),
            "rejected": StatCard("Қабылданбады", "rejected"),
            "overdue": StatCard("Мерзімі өткен", "overdue"),   # SLA: басымдыққа қарай 1/3/7/14 күн
        }
        cards_row = QHBoxLayout()
        for card in self.cards.values():
            card.clicked.connect(self.filter_by_status)
            cards_row.addWidget(card)

        # --- Іздеу, сүзгілер, сұрыптау ---
        self.search = make_input("🔍  Іздеу: тақырып, аудитория, ғимарат, адам...")
        self.status = make_combo(STATUS_NAMES, first="Барлық мәртебе")
        self.priority = make_combo(PRIORITY_NAMES, first="Барлық басымдық")
        self.category = make_combo({}, first="Барлық санат")
        self.sort = make_combo(SORT_OPTIONS)
        self.order_btn = QPushButton("↓")
        self.order_btn.setObjectName("secondary")
        self.order_btn.setToolTip("Сұрыптау бағыты: кемуі / өсуі")
        self.order_btn.setFixedWidth(44)
        self.order_btn.setCheckable(True)
        self.overdue_only = QCheckBox("Тек мерзімі өткендер")
        self.overdue_only.toggled.connect(self.refresh)
        reset_btn = QPushButton("Тазалау")
        reset_btn.setObjectName("link")

        # Іздеу әр әріптен кейін емес, 300 мс тоқтағанда іске қосылады
        self.search_timer = QTimer(self, singleShot=True, interval=300)
        self.search_timer.timeout.connect(self.refresh)
        self.search.textChanged.connect(self.search_timer.start)
        for combo in (self.status, self.priority, self.category, self.sort):
            combo.currentIndexChanged.connect(self.refresh)
        self.order_btn.toggled.connect(self.on_order_toggled)
        reset_btn.clicked.connect(self.reset_filters)

        filters = QHBoxLayout()
        filters.addWidget(self.search, 2)
        filters.addWidget(self.status)
        filters.addWidget(self.priority)
        filters.addWidget(self.category)
        filters.addWidget(self.overdue_only)
        sort_label = QLabel("Сұрыптау:")
        sort_label.setObjectName("subtitle")
        filters.addWidget(sort_label)
        filters.addWidget(self.sort)
        filters.addWidget(self.order_btn)
        filters.addWidget(reset_btn)

        # --- Кесте ---
        self.table = make_table(COLUMNS, stretch_column=1)
        self.table.doubleClicked.connect(self.open_selected)
        self.empty = QLabel("Өтінімдер табылмады")
        self.empty.setObjectName("subtitle")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.hide()
        self.message = MessageLabel()
        hint = QLabel("Толық мәлімет үшін жолды екі рет басыңыз")
        hint.setObjectName("subtitle")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)
        layout.addLayout(top)
        layout.addLayout(cards_row)
        layout.addLayout(filters)
        layout.addWidget(self.message)
        layout.addWidget(self.table, 1)
        layout.addWidget(self.empty)
        layout.addWidget(hint)

        # Тақырып ауысса — түстерді қайта саламыз
        theme_manager.changed.connect(self.render)

    # ---------- Жүктеу ----------

    def on_show(self):
        """Бет ашылғанда шақырылады."""
        is_admin = self.api.is_admin
        themed_text(self.heading, "Барлық өтінімдер" if is_admin else "Менің өтінімдерім",
                    decorate=True)
        self.subheading.setText("Аудиториялардағы ақаулар және олардың жөнделу барысы" if is_admin
                                else "Сіз хабарлаған ақаулар және олардың жөнделу барысы")
        self.load_categories()
        self.refresh()

    def load_categories(self):
        if self.category.count() > 1:
            return
        try:
            categories = self.api.categories()
        except ApiError:
            return
        self.category.blockSignals(True)
        for c in categories:
            self.category.addItem(c["name"], c["id"])
        self.category.blockSignals(False)

    def filters(self) -> dict:
        return {
            "q": self.search.text().strip(),
            "status": self.status.currentData(),
            "priority": self.priority.currentData(),
            "category_id": self.category.currentData(),
            "sort": self.sort.currentData(),
            "order": "asc" if self.order_btn.isChecked() else "desc",
            "overdue": "true" if self.overdue_only.isChecked() else None,
        }

    def refresh(self):
        if not self.api.token:
            return
        try:
            self.issues = self.api.issues(**self.filters())
            self.stats = self.api.issue_stats()
        except ApiError as e:
            self.message.show_error(str(e))
            return
        self.message.hide()
        self.render()

    # ---------- Көрсету ----------

    def render(self):
        tm = theme_manager
        for status, card in self.cards.items():
            key = status or "total"
            color = (tm.palette["danger"] if status == "overdue"
                     else tm.status_color(status) if status else tm.palette["link"])
            card.set_value(self.stats.get(key, 0), color)

        self.table.setRowCount(len(self.issues))
        for row, issue in enumerate(self.issues):
            values = [
                table_item(issue["id"], data=issue["id"]),
                # Мерзімі өткен ашық өтінім — қызыл түспен және ⏰ белгісімен
                table_item(("⏰ " if issue.get("overdue") else "") + issue["title"], bold=True,
                           color=tm.palette["danger"] if issue.get("overdue") else None),
                table_item(f"{issue['building']} · {issue['room']}"),
                table_item(issue["category"] or "—"),
                table_item(PRIORITY_NAMES[issue["priority"]], tm.priority_color(issue["priority"])),
                table_item("● " + STATUS_NAMES[issue["status"]], tm.status_color(issue["status"]),
                           bold=True),
                table_item(issue["reporter"]),
                table_item(format_dt(issue["created_at"])),
            ]
            for col, item in enumerate(values):
                self.table.setItem(row, col, item)
        self.empty.setVisible(not self.issues)

    # ---------- Әрекеттер ----------

    def filter_by_status(self, status):
        if status == "overdue":
            self.overdue_only.setChecked(True)
            return
        set_combo_value(self.status, status)

    def filter_by_priority(self, priority):
        set_combo_value(self.priority, priority)

    def on_order_toggled(self, ascending: bool):
        self.order_btn.setText("↑" if ascending else "↓")
        self.refresh()

    def reset_filters(self):
        for combo in (self.status, self.priority, self.category, self.sort):
            combo.blockSignals(True)
            combo.setCurrentIndex(0)
            combo.blockSignals(False)
        self.overdue_only.blockSignals(True)
        self.overdue_only.setChecked(False)
        self.overdue_only.blockSignals(False)
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)
        self.order_btn.blockSignals(True)
        self.order_btn.setChecked(False)
        self.order_btn.setText("↓")
        self.order_btn.blockSignals(False)
        self.refresh()

    def create_issue(self):
        try:
            dialog = IssueFormDialog(self.api, self)
        except ApiError as e:
            self.message.show_error(str(e))
            return
        if dialog.exec():
            self.refresh()
            self.message.show_success("Өтінім сәтті жіберілді!")

    def open_selected(self):
        issue_id = selected_data(self.table)
        if issue_id is None:
            return
        try:
            dialog = IssueDetailDialog(self.api, issue_id, self)
        except ApiError as e:
            self.message.show_error(str(e))
            return
        dialog.exec()
        if dialog.modified:
            self.refresh()
