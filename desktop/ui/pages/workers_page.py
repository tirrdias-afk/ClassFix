"""Шеберлер беті: ақауды жөндейтін жұмысшылар, олардың мамандығы және жүктемесі."""
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from api_client import ApiClient, ApiError
from ui.dialogs.worker_form import WorkerFormDialog
from ui.theme import glow, theme_manager, themed_text
from ui.widgets import (MessageLabel, confirm, make_combo, make_input, make_table, selected_data,
                        table_item)

COLUMNS = ["Аты-жөні", "Мамандығы", "Санат", "Телефон", "Белсенді өтінім", "Жөндеді", "Күйі"]


class WorkersPage(QWidget):
    def __init__(self, api: ApiClient):
        super().__init__()
        self.api = api
        self.workers: list[dict] = []

        heading = QLabel()
        heading.setObjectName("pageTitle")
        themed_text(heading, "Жұмысшылар (шеберлер)", decorate=True)
        sub = QLabel("Ақауды жөндейтін шеберлер және олардың мамандығы")
        sub.setObjectName("subtitle")
        self.message = MessageLabel()

        self.search = make_input("🔍  Іздеу: аты-жөні, мамандығы, телефоны...")
        self.category = make_combo({}, first="Барлық санат")
        self.show_inactive = QCheckBox("Босатылғандарды да көрсету")
        self.add_btn = QPushButton("＋ Шебер қосу")
        glow(self.add_btn, 0.6)
        self.edit_btn = QPushButton("✎")
        self.edit_btn.setObjectName("secondary")
        self.edit_btn.setToolTip("Шеберді өзгерту")
        self.del_btn = QPushButton("🗑")
        self.del_btn.setObjectName("danger")
        self.del_btn.setToolTip("Шеберді жұмыстан босату")

        self.timer = QTimer(self, singleShot=True, interval=300)
        self.timer.timeout.connect(self.refresh)
        self.search.textChanged.connect(self.timer.start)
        self.category.currentIndexChanged.connect(self.refresh)
        self.show_inactive.toggled.connect(self.refresh)
        self.add_btn.clicked.connect(lambda: self.edit(new=True))
        self.edit_btn.clicked.connect(lambda: self.edit(new=False))
        self.del_btn.clicked.connect(self.deactivate)

        bar = QHBoxLayout()
        bar.addWidget(self.search, 1)
        bar.addWidget(self.category)
        bar.addWidget(self.show_inactive)
        for b in (self.add_btn, self.edit_btn, self.del_btn):
            bar.addWidget(b)

        self.table = make_table(COLUMNS, stretch_column=0)
        self.table.doubleClicked.connect(lambda: self.edit(new=False))
        self.count = QLabel()
        self.count.setObjectName("subtitle")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 20)
        layout.setSpacing(12)
        layout.addWidget(heading)
        layout.addWidget(sub)
        layout.addWidget(self.message)
        layout.addLayout(bar)
        layout.addWidget(self.table, 1)
        layout.addWidget(self.count)
        theme_manager.changed.connect(self.render)

    def on_show(self):
        # Шеберлерді тек әкімші басқарады, мұғалім тек қарайды
        for w in (self.add_btn, self.edit_btn, self.del_btn, self.show_inactive):
            w.setVisible(self.api.is_admin)
        if self.category.count() == 1:
            try:
                for c in self.api.categories():
                    self.category.addItem(c["name"], c["id"])
            except ApiError:
                pass
        self.refresh()

    def refresh(self):
        if not self.api.token:
            return
        try:
            self.workers = self.api.workers(category_id=self.category.currentData(),
                                            q=self.search.text().strip() or None,
                                            include_inactive=self.show_inactive.isChecked())
        except ApiError as e:
            self.message.show_error(str(e))
            return
        self.message.hide()
        self.render()

    def render(self):
        p = theme_manager.palette
        self.table.setRowCount(len(self.workers))
        for r, w in enumerate(self.workers):
            busy = w.get("active_issues", 0)
            cells = [
                table_item(w["full_name"], data=w["id"], bold=True),
                table_item(w["specialty"]),
                table_item(w["category"] or "—"),
                table_item(w["phone"] or "—"),
                table_item(busy, color=p["warning"] if busy else None),
                table_item(w.get("resolved_issues", 0), color=p["success"]),
                table_item("Жұмыста" if w["is_active"] else "Жұмыстан босатылды",
                           color=p["success"] if w["is_active"] else p["muted"]),
            ]
            for c, cell in enumerate(cells):
                self.table.setItem(r, c, cell)
        self.count.setText(f"Шеберлер саны: {len(self.workers)}")

    def current(self) -> dict | None:
        wid = selected_data(self.table)
        return next((w for w in self.workers if w["id"] == wid), None)

    def edit(self, new: bool):
        if not self.api.is_admin:
            return
        worker = None if new else self.current()
        if not new and worker is None:
            self.message.show_error("Алдымен шеберді таңдаңыз")
            return
        try:
            dialog = WorkerFormDialog(self.api, self, worker)
        except ApiError as e:
            self.message.show_error(str(e))
            return
        if dialog.exec():
            self.refresh()
            self.message.show_success("Шебер сақталды")

    def deactivate(self):
        worker = self.current()
        if worker is None:
            self.message.show_error("Алдымен шеберді таңдаңыз")
            return
        if not confirm(self, f"{worker['full_name']} — жұмыстан босатылсын ба?"):
            return
        try:
            self.api.deactivate_worker(worker["id"])
        except ApiError as e:
            self.message.show_error(str(e))
            return
        self.refresh()
        self.message.show_success("Шебер жұмыстан босатылды")
