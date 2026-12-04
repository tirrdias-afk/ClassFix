"""Статистика беті: негізгі көрсеткіштер және 4 график."""
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
                               QScrollArea, QVBoxLayout, QWidget)

from api_client import ApiClient, ApiError
from config import PRIORITY_NAMES, STATUS_NAMES
from ui import charts
from ui.theme import theme_manager, themed_text
from ui.widgets import MessageLabel

MONTHS = ["қаң", "ақп", "нау", "сәу", "мам", "мау", "шіл", "там", "қыр", "қаз", "қар", "жел"]


def month_label(key: str) -> str:
    y, m = key.split("-")
    return f"{MONTHS[int(m) - 1]} {y[2:]}"


class Kpi(QFrame):
    """Бір көрсеткіштің карточкасы."""

    def __init__(self, caption: str):
        super().__init__()
        self.setObjectName("statCard")
        box = QVBoxLayout(self)
        box.setContentsMargins(16, 10, 16, 10)
        self.value = QLabel("—")
        self.value.setObjectName("statValue")
        self.caption = QLabel()
        self.caption.setObjectName("statLabel")
        themed_text(self.caption, caption)
        box.addWidget(self.value)
        box.addWidget(self.caption)

    def set(self, text: str, color: str):
        self.value.setText(text)
        self.value.setStyleSheet(f"color: {color};")


class StatsPage(QWidget):
    def __init__(self, api: ApiClient):
        super().__init__()
        self.api = api
        self.data: dict | None = None

        heading = QLabel()
        heading.setObjectName("pageTitle")
        themed_text(heading, "Статистика", decorate=True)
        sub = QLabel("Өтінімдер, жөндеу уақыты және шығындар бойынша қорытынды көрсеткіштер")
        sub.setObjectName("subtitle")
        refresh = QPushButton("⟳  Жаңарту")
        refresh.setObjectName("secondary")
        refresh.clicked.connect(self.refresh)
        top = QHBoxLayout()
        titles = QVBoxLayout()
        titles.addWidget(heading)
        titles.addWidget(sub)
        top.addLayout(titles, 1)
        top.addWidget(refresh)
        self.message = MessageLabel()

        self.kpis = {k: Kpi(c) for k, c in (
            ("total", "Барлық өтінім"), ("open", "Ашық өтінімдер"), ("rate", "Шешілу пайызы"),
            ("hours", "Орташа жөндеу уақыты"), ("cost", "Жалпы шығын"), ("avg_cost", "Орташа жөндеу құны"))}
        kpi_row = QHBoxLayout()
        for k in self.kpis.values():
            kpi_row.addWidget(k)

        # Графиктер торы (әр жаңартуда қайта салынады)
        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setSpacing(14)
        self.grid.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(self.grid_host)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)
        layout.addLayout(top)
        layout.addWidget(self.message)
        layout.addLayout(kpi_row)
        layout.addWidget(scroll, 1)
        theme_manager.changed.connect(self.render)

    def on_show(self):
        self.refresh()

    def refresh(self):
        try:
            self.data = self.api.stats()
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
        money = lambda v: f"{v:,.0f} ₸".replace(",", " ")
        self.kpis["total"].set(str(d["total"]), p["link"])
        self.kpis["open"].set(str(d["open"]), p["warning"])
        self.kpis["rate"].set(f"{d['resolution_rate']}%", p["success"])
        self.kpis["hours"].set(f"{d['avg_repair_hours']} сағ", p["accent"] if p["mode"] == "dark" else p["link"])
        self.kpis["cost"].set(money(d["total_cost"]), p["link"])
        self.kpis["avg_cost"].set(money(d["avg_cost"]), p["muted"])

        # Ескі графиктерді өшіріп, жаңасын саламыз
        while self.grid.count():
            w = self.grid.takeAt(0).widget()
            if w:
                w.setParent(None)
                w.deleteLater()

        tm = theme_manager
        status_items = [(STATUS_NAMES[s], d["by_status"][s], tm.status_color(s)) for s in STATUS_NAMES]
        cats = d["by_category"]
        months = d["by_month"]
        rooms = list(reversed(d["top_rooms"][:6]))
        prio = [(PRIORITY_NAMES[k], d["by_priority"][k], tm.priority_color(k)) for k in PRIORITY_NAMES]

        widgets = [
            charts.donut("Мәртебе бойынша", status_items),
            charts.bars("Санаттар бойынша", [c["name"] for c in cats],
                        [("Барлығы", [c["count"] for c in cats], p["primary"]),
                         ("Ашық", [c["open"] for c in cats], p["warning"])]),
            charts.lines("Айлар бойынша динамика", [month_label(m["month"]) for m in months],
                         [("Түскен", [m["created"] for m in months], p["primary"], False),
                          ("Жөнделген", [m["resolved"] for m in months], p["success"], False)]),
            charts.bars("Ең жиі сынатын аудиториялар", [r["room"] for r in rooms],
                        [("Өтінімдер", [r["total"] for r in rooms], p["accent"])], horizontal=True),
            charts.donut("Басымдық бойынша", prio),
            charts.bars("Санаттар бойынша шығын (мың ₸)", [c["name"] for c in cats],
                        [("Шығын", [round(c["cost"] / 1000) for c in cats], p["success"])]),
        ]
        for i, w in enumerate(widgets):
            frame = QFrame()
            frame.setObjectName("card")
            box = QVBoxLayout(frame)
            box.setContentsMargins(8, 8, 8, 8)
            box.addWidget(w)
            self.grid.addWidget(frame, i // 2, i % 2)
