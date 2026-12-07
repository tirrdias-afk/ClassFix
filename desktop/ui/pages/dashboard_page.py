"""Басқару тақтасы (dashboard) — жүйеге кіргенде бірінші ашылатын бет.

«Қазір не болып жатыр?» деген сұраққа бір қарағанда жауап береді: негізгі көрсеткіштер,
назар аударатын (мерзімі өткен / шұғыл) өтінімдер, соңғы түскендер, 14 күндік динамика,
мәртебелер және шеберлердің жүктемесі. Карточканы басса — өтінімдер беті сол сүзгімен ашылады.
"""
from datetime import date, datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea,
                               QVBoxLayout, QWidget)

from api_client import ApiClient, ApiError
from config import PRIORITY_NAMES, STATUS_NAMES
from i18n import tr
from ui import charts
from ui.dialogs.issue_detail import IssueDetailDialog
from ui.dialogs.issue_form import IssueFormDialog
from ui.theme import glow, theme_manager, themed_text
from ui.widgets import MessageLabel, format_dt, make_table, selected_data, table_item

ISSUE_COLUMNS = ["№", "Тақырып", "Аудитория", "Басымдық", "Мәртебе", "Мерзімі"]
RECENT_COLUMNS = ["№", "Тақырып", "Аудитория", "Мәртебе", "Күні"]


class KpiCard(QFrame):
    """Көрсеткіш карточкасы. target берілсе — басқанда өтінімдер беті сол сүзгімен ашылады."""

    clicked = Signal(str)

    def __init__(self, caption: str, hint: str, target: str | None = None):
        super().__init__()
        self.target = target
        self.setObjectName("statCard")
        if target:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.value = QLabel("—")
        self.value.setObjectName("statValue")
        cap = QLabel()
        cap.setObjectName("statLabel")
        themed_text(cap, caption)
        self.hint = QLabel(hint)
        self.hint.setObjectName("subtitle")
        self.hint.setWordWrap(True)
        box = QVBoxLayout(self)
        box.setContentsMargins(16, 10, 16, 10)
        box.setSpacing(2)
        box.addWidget(self.value)
        box.addWidget(cap)
        box.addWidget(self.hint)

    def set(self, text: str, color: str):
        self.value.setText(text)
        self.value.setStyleSheet(f"color: {color};")

    def mousePressEvent(self, event):
        if self.target:
            self.clicked.emit(self.target)


def card(title: str, body: QWidget) -> QFrame:
    """Тақырыбы бар карточка-контейнер."""
    frame = QFrame()
    frame.setObjectName("card")
    box = QVBoxLayout(frame)
    box.setContentsMargins(14, 12, 14, 12)
    label = QLabel()
    label.setObjectName("sectionTitle")
    label.setStyleSheet("font-weight: 700; font-size: 15px;")
    themed_text(label, title)
    box.addWidget(label)
    box.addWidget(body, 1)
    return frame


def deadline_text(issue: dict) -> tuple[str, bool]:
    if issue.get("overdue"):
        return "⏰ Мерзімі өтті", True
    if not issue.get("deadline"):
        return "—", False
    return format_dt(issue["deadline"]), False


class DashboardPage(QWidget):
    def __init__(self, api: ApiClient, open_issues=None):
        super().__init__()
        self.api = api
        self.open_issues = open_issues   # callback(сүзгі): өтінімдер бетін сүзгімен ашу
        self.data: dict | None = None

        # --- Тақырып ---
        heading = QLabel()
        heading.setObjectName("pageTitle")
        themed_text(heading, "Басқару тақтасы", decorate=True)
        self.greeting = QLabel()
        self.greeting.setObjectName("subtitle")
        refresh = QPushButton("⟳  Жаңарту")
        refresh.setObjectName("secondary")
        refresh.clicked.connect(self.refresh)
        new_btn = QPushButton()
        themed_text(new_btn, "＋  Жаңа өтінім")
        new_btn.clicked.connect(self.create_issue)
        glow(new_btn, 0.8)
        top = QHBoxLayout()
        titles = QVBoxLayout()
        titles.addWidget(heading)
        titles.addWidget(self.greeting)
        top.addLayout(titles, 1)
        top.addWidget(refresh)
        top.addWidget(new_btn)
        self.message = MessageLabel()

        # --- Көрсеткіштер ---
        self.kpis = {
            "open": KpiCard("Ашық өтінімдер", "жаңа + жөнделуде", "open"),
            "today": KpiCard("Бүгін түскен", "соңғы тәулік", "new"),
            "urgent": KpiCard("Шұғыл", "жоғары және шұғыл басымдық", "urgent"),
            "overdue": KpiCard("Мерзімі өткен", "SLA: 1 / 3 / 7 / 14 күн", "overdue"),
            "resolved_week": KpiCard("7 күнде жөнделді", "соңғы апта", "resolved"),
            "avg_hours_30d": KpiCard("Орташа жөндеу", "соңғы 30 күн", None),
        }
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)
        for k in self.kpis.values():
            k.clicked.connect(self.go_to_issues)
            kpi_row.addWidget(k)

        # --- Кестелер ---
        self.attention = make_table(ISSUE_COLUMNS)
        self.recent = make_table(RECENT_COLUMNS)
        for table in (self.attention, self.recent):
            table.setMinimumHeight(230)
            table.doubleClicked.connect(lambda _=None, t=table: self.open_issue(t))
        self.attention_empty = QLabel("✔  Назар аударатын өтінім жоқ — бәрі уақытында")
        self.attention_empty.setObjectName("subtitle")
        attention_box = QWidget()
        ab = QVBoxLayout(attention_box)
        ab.setContentsMargins(0, 0, 0, 0)
        ab.addWidget(self.attention)
        ab.addWidget(self.attention_empty)

        # Графиктер әр жаңартуда қайта салынады
        self.trend_host = self._host()
        self.status_host = self._host()
        self.workers_host = self._host()

        grid = QGridLayout()
        grid.setSpacing(14)
        grid.addWidget(card("Назар аударыңыз: мерзімі өткен және шұғыл өтінімдер", attention_box), 0, 0)
        grid.addWidget(card("Соңғы 14 күн", self.trend_host), 0, 1)
        grid.addWidget(card("Соңғы өтінімдер", self.recent), 1, 0)
        grid.addWidget(card("Мәртебелер", self.status_host), 1, 1)
        self.workers_card = card("Шеберлердің жүктемесі", self.workers_host)
        grid.addWidget(self.workers_card, 2, 0, 1, 2)
        grid.setColumnStretch(0, 3)
        grid.setColumnStretch(1, 2)

        body = QWidget()
        bl = QVBoxLayout(body)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(14)
        bl.addLayout(kpi_row)
        bl.addLayout(grid)
        bl.addStretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(body)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)
        layout.addLayout(top)
        layout.addWidget(self.message)
        layout.addWidget(scroll, 1)
        theme_manager.changed.connect(self.render)

    @staticmethod
    def _host() -> QWidget:
        w = QWidget()
        box = QVBoxLayout(w)
        box.setContentsMargins(0, 0, 0, 0)
        return w

    @staticmethod
    def _replace(host: QWidget, widget: QWidget):
        box = host.layout()
        while box.count():
            old = box.takeAt(0).widget()
            if old:
                old.setParent(None)
                old.deleteLater()
        box.addWidget(widget)

    # ---------- Деректер ----------

    def on_show(self):
        self.refresh()

    def refresh(self):
        if not self.api.token:
            return
        try:
            self.data = self.api.dashboard()
        except ApiError as e:
            self.message.show_error(str(e))
            return
        self.message.hide()
        self.render()

    def render(self):
        d = self.data
        if not d:
            return
        p = theme_manager.palette
        tm = theme_manager
        user = self.api.user or {}
        first_name = (user.get("full_name") or "").split()[-1:] or [""]
        self.greeting.setText(tr("Сәлеметсіз бе") + f", {first_name[0]}! · {date.today():%d.%m.%Y}")

        k = d["kpi"]
        self.kpis["open"].set(str(k["open"]), p["link"])
        self.kpis["today"].set(str(k["today"]), p["primary"])
        self.kpis["urgent"].set(str(k["urgent"]), p["warning"] if k["urgent"] else p["success"])
        self.kpis["overdue"].set(str(k["overdue"]), p["danger"] if k["overdue"] else p["success"])
        self.kpis["resolved_week"].set(str(k["resolved_week"]), p["success"])
        hours = k.get("avg_hours_30d")
        self.kpis["avg_hours_30d"].set(f"{hours} сағ" if hours is not None else "—", p["muted"])

        # Назар аударатын өтінімдер
        att = d["attention"]
        self.attention.setVisible(bool(att))
        self.attention_empty.setVisible(not att)
        self.attention.setRowCount(len(att))
        for row, issue in enumerate(att):
            text, late = deadline_text(issue)
            cells = [
                table_item(issue["id"], data=issue["id"]),
                table_item(issue["title"], bold=True),
                table_item(f"{issue['building']} · {issue['room']}"),
                table_item(PRIORITY_NAMES[issue["priority"]], color=tm.priority_color(issue["priority"]), bold=True),
                table_item(STATUS_NAMES[issue["status"]], color=tm.status_color(issue["status"])),
                table_item(text, color=p["danger"] if late else None, bold=late),
            ]
            for col, item in enumerate(cells):
                self.attention.setItem(row, col, item)

        # Соңғы өтінімдер
        self.recent.setRowCount(len(d["recent"]))
        for row, issue in enumerate(d["recent"]):
            cells = [
                table_item(issue["id"], data=issue["id"]),
                table_item(("⏰ " if issue.get("overdue") else "") + issue["title"], bold=True,
                           color=p["danger"] if issue.get("overdue") else None),
                table_item(f"{issue['building']} · {issue['room']}"),
                table_item(STATUS_NAMES[issue["status"]], color=tm.status_color(issue["status"])),
                table_item(format_dt(issue["created_at"])),
            ]
            for col, item in enumerate(cells):
                self.recent.setItem(row, col, item)

        # 14 күндік динамика
        days = d["trend"]
        labels = [datetime.fromisoformat(x["date"]).strftime("%d") for x in days]
        self._replace(self.trend_host, charts.lines("", labels, [
            ("Түскен", [x["created"] for x in days], p["primary"], False),
            ("Жөнделген", [x["resolved"] for x in days], p["success"], False)]))

        # Мәртебелер
        self._replace(self.status_host, charts.donut(
            "", [(STATUS_NAMES[s], d["by_status"].get(s, 0), tm.status_color(s)) for s in STATUS_NAMES]))

        # Шеберлердің жүктемесі (тек әкімшіге)
        workers = d.get("workers") or []
        self.workers_card.setVisible(bool(workers))
        if workers:
            ws = list(reversed(workers))
            self._replace(self.workers_host, charts.bars(
                "", [w["full_name"].split()[0] for w in ws],
                [("Белсенді", [w["active"] for w in ws], p["warning"]),
                 ("Жөндеді", [w["resolved"] for w in ws], p["success"])], horizontal=True))

    # ---------- Әрекеттер ----------

    def go_to_issues(self, target: str):
        if self.open_issues:
            self.open_issues(target)

    def open_issue(self, table):
        issue_id = selected_data(table)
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

    def create_issue(self):
        if IssueFormDialog(self.api, parent=self).exec():
            self.refresh()
