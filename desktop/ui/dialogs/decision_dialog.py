"""Нұсқаларды салыстыру терезесі (шешім қабылдау, SAW әдісі).

Әкімші өтінім бойынша бірнеше нұсқа енгізеді (мысалы: «жөндеу», «жаңасын сатып алу»,
«басқа шебер»), әр нұсқаның критерийлер бойынша мәнін жазады, «Есептеу» басқанда
сервер SAW әдісімен балл есептеп, ең тиімді нұсқаны анықтайды.
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (QDialog, QDoubleSpinBox, QFrame, QGridLayout, QHBoxLayout,
                               QLabel, QPushButton, QScrollArea, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from api_client import ApiClient, ApiError
from ui import charts
from ui.theme import glow, rgba, theme_manager, themed_text
from ui.widgets import MessageLabel, confirm, make_table, table_item

EXAMPLE = [  # (атауы, баға, мерзім, сапа, кепілдік) — критерийлер реті бойынша
    ("Жөндеу (өз шебері)", [15000, 2, 6, 3]),
    ("Жаңасын сатып алу", [250000, 7, 10, 24]),
    ("Сервис орталығы", [22000, 1, 7, 6]),
]


class DecisionDialog(QDialog):
    def __init__(self, api: ApiClient, issue: dict, parent=None):
        super().__init__(parent)
        self.api, self.issue = api, issue
        self.modified = False
        self.setWindowTitle("Нұсқаларды салыстыру")
        self.setMinimumSize(900, 760)
        self.criteria = api.criteria()
        admin = api.is_admin

        heading = QLabel()
        heading.setObjectName("pageTitle")
        themed_text(heading, "Нұсқаларды салыстыру", decorate=True)
        sub = QLabel(f"Өтінім №{issue['id']} · {issue['title']} — әдіс: SAW (салмақталған қосынды)")
        sub.setObjectName("subtitle")
        self.message = MessageLabel()

        # --- Критерийлер және салмақтар ---
        crit_card = QFrame()
        crit_card.setObjectName("card")
        cg = QGridLayout(crit_card)
        cg.setContentsMargins(16, 12, 16, 12)
        t = QLabel()
        t.setObjectName("sectionTitle")
        themed_text(t, "Салыстыру критерийлері")
        cg.addWidget(t, 0, 0, 1, 4)
        self.weight_boxes = {}
        for col, c in enumerate(self.criteria):
            kind = "↑ көп болған жақсы" if c["is_benefit"] else "↓ аз болған жақсы"
            name = QLabel(f"<b>{c['name']}</b> ({c['unit'] or ''})<br><span style='font-size:11px'>{kind}</span>")
            box = QDoubleSpinBox()
            box.setRange(0.01, 1.0)
            box.setSingleStep(0.05)
            box.setDecimals(2)
            box.setValue(c["weight"])
            box.setPrefix("салмақ ")
            box.setMinimumHeight(36)
            box.setEnabled(admin)
            self.weight_boxes[c["id"]] = box
            cg.addWidget(name, 1, col)
            cg.addWidget(box, 2, col)
        if admin:
            save_w = QPushButton("Салмақтарды сақтау")
            save_w.setObjectName("secondary")
            save_w.clicked.connect(self.save_weights)
            cg.addWidget(save_w, 2, len(self.criteria))

        # --- Нұсқалар кестесі (өңделеді) ---
        opt_title = QLabel()
        opt_title.setObjectName("sectionTitle")
        themed_text(opt_title, "Нұсқалар")
        self.table = QTableWidget(0, 1 + len(self.criteria))
        self.table.setHorizontalHeaderLabels(["Нұсқа атауы"] + [f"{c['name']}, {c['unit'] or ''}" for c in self.criteria])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setDefaultSectionSize(150)
        self.table.setColumnWidth(0, 230)
        self.table.verticalHeader().setVisible(False)
        self.table.setMinimumHeight(150)
        if not admin:
            self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

        row_btns = QHBoxLayout()
        add = QPushButton("＋ Нұсқа")
        add.setObjectName("secondary")
        add.clicked.connect(lambda: self.add_row())
        remove = QPushButton("🗑 Жолды жою")
        remove.setObjectName("secondary")
        remove.clicked.connect(self.remove_row)
        example = QPushButton("Мысал толтыру")
        example.setObjectName("link")
        example.clicked.connect(self.fill_example)
        calc = QPushButton("⚖  Есептеу")
        calc.clicked.connect(self.calculate)
        glow(calc, 0.6)
        for b in (add, remove, example):
            row_btns.addWidget(b)
            b.setVisible(admin)
        row_btns.addStretch()
        row_btns.addWidget(calc)
        calc.setVisible(admin)
        if not admin:
            note = QLabel("Нұсқаларды тек әкімші енгізіп, есептей алады.")
            note.setObjectName("subtitle")
            row_btns.insertWidget(0, note)

        # --- Нәтиже ---
        self.result_card = QFrame()
        self.result_card.setObjectName("card")
        self.result_box = QVBoxLayout(self.result_card)
        self.result_box.setContentsMargins(16, 12, 16, 12)
        self.result_card.hide()

        close = QPushButton("Жабу")
        close.setObjectName("secondary")
        close.clicked.connect(self.accept)

        # Мазмұн ұзын болуы мүмкін — айналдыру аймағына саламыз
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(24, 20, 24, 10)
        layout.setSpacing(10)
        for w in (heading, sub, self.message, crit_card, opt_title, self.table):
            layout.addWidget(w)
        layout.addLayout(row_btns)
        layout.addWidget(self.result_card)
        layout.addStretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(content)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 14)
        outer.addWidget(scroll, 1)
        outer.addWidget(close, alignment=Qt.AlignmentFlag.AlignRight)
        close.setFixedWidth(120)

        self.load()

    # ---------- Кесте ----------

    def add_row(self, name: str = "", values: list | None = None):
        r = self.table.rowCount()
        self.table.insertRow(r)
        self.table.setItem(r, 0, QTableWidgetItem(name))
        for j in range(len(self.criteria)):
            v = values[j] if values else ""
            self.table.setItem(r, j + 1, QTableWidgetItem("" if v == "" else f"{v:g}"))

    def remove_row(self):
        r = self.table.currentRow()
        if r >= 0:
            self.table.removeRow(r)

    def fill_example(self):
        self.table.setRowCount(0)
        for name, vals in EXAMPLE:
            self.add_row(name, vals)

    def load(self):
        try:
            options = self.api.options(self.issue["id"])
        except ApiError as e:
            self.message.show_error(str(e))
            return
        self.table.setRowCount(0)
        for o in options:
            self.add_row(o["name"], [o["values"].get(c["id"], o["values"].get(str(c["id"]), ""))
                                     for c in self.criteria])
        if any(o["score"] is not None for o in options):
            self.show_saved_scores(options)

    def read_rows(self) -> list[tuple[str, dict]] | None:
        rows = []
        for r in range(self.table.rowCount()):
            name = (self.table.item(r, 0).text() if self.table.item(r, 0) else "").strip()
            if len(name) < 2:
                self.message.show_error(f"{r + 1}-жолда нұсқа атауын жазыңыз")
                return None
            values = {}
            for j, c in enumerate(self.criteria):
                cell = self.table.item(r, j + 1)
                text = (cell.text() if cell else "").replace(" ", "").replace(",", ".")
                try:
                    v = float(text)
                except ValueError:
                    self.message.show_error(f"«{name}»: «{c['name']}» мәні сан болуы керек")
                    return None
                if v < 0:
                    self.message.show_error(f"«{name}»: мәндер теріс болмауы керек")
                    return None
                values[c["id"]] = v
            rows.append((name, values))
        if len(rows) < 2:
            self.message.show_error("Салыстыру үшін кемінде екі нұсқа енгізіңіз")
            return None
        return rows

    # ---------- Әрекеттер ----------

    def save_weights(self):
        try:
            for cid, box in self.weight_boxes.items():
                self.criteria = self.api.set_weight(cid, box.value())
        except ApiError as e:
            self.message.show_error(str(e))
            return
        self.message.show_success("Салмақтар сақталды")

    def calculate(self):
        rows = self.read_rows()
        if rows is None:
            return
        try:
            self.save_weights()
            # Кестедегі нұсқаларды серверге қайта жазамыз
            for o in self.api.options(self.issue["id"]):
                self.api.delete_option(o["id"])
            for name, values in rows:
                self.api.add_option(self.issue["id"], name, values)
            result = self.api.decide(self.issue["id"])
        except ApiError as e:
            self.message.show_error(str(e))
            return
        self.modified = True
        self.message.show_success("Есептелді: ең тиімді нұсқа анықталды")
        self.show_result(result)

    # ---------- Нәтижені көрсету ----------

    def _clear_result(self):
        while self.result_box.count():
            item = self.result_box.takeAt(0)
            if item.widget():
                w = item.widget()
                w.setParent(None)
                w.deleteLater()

    def show_result(self, result: dict):
        self._clear_result()
        p = theme_manager.palette
        crit = result["criteria"]
        title = QLabel()
        title.setObjectName("sectionTitle")
        themed_text(title, "Нәтиже")
        headers = ["Орын", "Нұсқа"] + [f"{c['name']} (норм.)" for c in crit] + ["Балл"]
        table = make_table(headers, stretch_column=1)
        table.setRowCount(len(result["ranking"]))
        for i, r in enumerate(result["ranking"]):
            best = i == 0
            color = p["success"] if best else None
            cells = [table_item(("🏆 " if best else "") + str(i + 1), color, bold=best),
                     table_item(r["name"], color, bold=best)]
            cells += [table_item(f"{r['normalized'].get(str(c['id']), r['normalized'].get(c['id'], 0)):.3f}")
                      for c in crit]
            cells.append(table_item(f"{r['score']:.3f}", color, bold=True))
            for j, cell in enumerate(cells):
                table.setItem(i, j, cell)
        table.setFixedHeight(48 + 38 * len(result["ranking"]))

        weights = ", ".join(f"{c['name']} {result['weights'].get(str(c['id']), result['weights'].get(c['id'], 0)):.2f}"
                            for c in crit)
        formula = QLabel(f"<b>Формула:</b> S = Σ wⱼ·rⱼ;  пайда: r = x/max,  шығын: r = min/x.  "
                         f"<b>Салмақтар:</b> {weights}")
        formula.setWordWrap(True)
        formula.setObjectName("subtitle")
        explanation = QLabel("💬 " + result["explanation"])
        explanation.setWordWrap(True)
        explanation.setStyleSheet(f"color: {p['success']}; font-weight: 600;")
        chart = charts.bars("Нұсқалардың балдары", [r["name"] for r in result["ranking"]],
                            [("Балл", [round(r["score"] * 100) for r in result["ranking"]], p["primary"])])
        chart.setFixedHeight(230)
        for w in (title, table, formula, explanation, chart):
            self.result_box.addWidget(w)
        self.result_card.show()

    def show_saved_scores(self, options: list[dict]):
        """Бұрын есептелген нәтижені қысқаша көрсету."""
        self._clear_result()
        p = theme_manager.palette
        ranked = sorted(options, key=lambda o: -(o["score"] or 0))
        lines = [f"{'🏆 ' if o['is_chosen'] else ''}<b>{o['name']}</b> — {o['score']:.3f} балл"
                 for o in ranked if o["score"] is not None]
        label = QLabel("<b>Соңғы есептеу нәтижесі:</b><br>" + "<br>".join(lines))
        label.setStyleSheet(f"color: {p['text']};")
        self.result_box.addWidget(label)
        self.result_card.show()
