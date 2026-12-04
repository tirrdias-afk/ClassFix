"""Есептер беті: нәтижелерді файлға экспорттау (PDF/Excel/CSV) және email-ге жіберу."""
from pathlib import Path

from PySide6.QtCore import QDate, QStandardPaths, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QDateEdit, QFileDialog, QFormLayout,
                               QFrame, QHBoxLayout, QLabel, QPushButton, QRadioButton, QTextEdit,
                               QVBoxLayout, QWidget)

from api_client import ApiClient, ApiError
from config import STATUS_NAMES
from ui.theme import glow, themed_text
from ui.widgets import (MessageLabel, format_dt, is_valid_email, make_combo, make_input,
                        make_table, mark_invalid, table_item)

FORMATS = {"pdf": ("PDF құжат", "PDF (*.pdf)"), "xlsx": ("Excel кесте", "Excel (*.xlsx)"),
           "csv": ("CSV (мәтін)", "CSV (*.csv)")}


def section(title: str) -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName("card")
    box = QVBoxLayout(frame)
    box.setContentsMargins(20, 16, 20, 16)
    box.setSpacing(10)
    label = QLabel()
    label.setObjectName("sectionTitle")
    themed_text(label, title)
    box.addWidget(label)
    return frame, box


class ReportsPage(QWidget):
    def __init__(self, api: ApiClient):
        super().__init__()
        self.api = api
        self.last_file: Path | None = None

        heading = QLabel()
        heading.setObjectName("pageTitle")
        themed_text(heading, "Есептер", decorate=True)
        sub = QLabel("Нәтижелерді файлға сақтау немесе электрондық поштаға жіберу")
        sub.setObjectName("subtitle")
        self.message = MessageLabel()

        # --- 1. Есеп параметрлері ---
        params_card, pbox = section("1. Есепке не кіреді")
        self.status = make_combo(STATUS_NAMES, first="Барлық мәртебе")
        self.category = make_combo({}, first="Барлық санат")
        self.use_dates = QCheckBox("Кезең бойынша")
        self.date_from = QDateEdit(QDate.currentDate().addMonths(-3))
        self.date_to = QDateEdit(QDate.currentDate())
        for d in (self.date_from, self.date_to):
            d.setCalendarPopup(True)
            d.setDisplayFormat("dd.MM.yyyy")
            d.setEnabled(False)
        self.use_dates.toggled.connect(lambda on: (self.date_from.setEnabled(on), self.date_to.setEnabled(on)))
        dates = QHBoxLayout()
        dates.addWidget(self.use_dates)
        dates.addWidget(self.date_from)
        dates.addWidget(QLabel("—"))
        dates.addWidget(self.date_to)
        dates.addStretch()
        self.format_group = QButtonGroup(self)
        fmt_row = QHBoxLayout()
        for i, (key, (name, _)) in enumerate(FORMATS.items()):
            rb = QRadioButton(name)
            rb.setProperty("fmt", key)
            rb.setChecked(i == 0)
            self.format_group.addButton(rb)
            fmt_row.addWidget(rb)
        fmt_row.addStretch()
        form = QFormLayout()
        form.addRow("Мәртебе", self.status)
        form.addRow("Санат", self.category)
        form.addRow("Кезең", dates)
        form.addRow("Файл форматы", fmt_row)
        pbox.addLayout(form)

        # --- 2. Файлға сақтау ---
        save_card, sbox = section("2. Файлға сақтау")
        hint = QLabel("Сақтау орны мен файл атауын өзіңіз таңдайсыз. Сақталған соң есепті бірден ашып қарауға болады.")
        hint.setObjectName("subtitle")
        hint.setWordWrap(True)
        save_btn = QPushButton("💾  Есепті сақтау")
        save_btn.clicked.connect(self.save_report)
        glow(save_btn, 0.6)
        self.open_btn = QPushButton("📂  Дайын есепті қарау")
        self.open_btn.setObjectName("secondary")
        self.open_btn.clicked.connect(self.open_last)
        self.open_btn.setEnabled(False)
        self.saved_label = QLabel()
        self.saved_label.setObjectName("subtitle")
        self.saved_label.setWordWrap(True)
        row = QHBoxLayout()
        row.addWidget(save_btn)
        row.addWidget(self.open_btn)
        row.addStretch()
        sbox.addWidget(hint)
        sbox.addLayout(row)
        sbox.addWidget(self.saved_label)

        # --- 3. Email ---
        mail_card, mbox = section("3. Электрондық поштаға жіберу")
        self.recipient = make_input("Алушының поштасы, мысалы: dekanat@university.kz")
        self.mail_text = QTextEdit()
        self.mail_text.setPlaceholderText("Хат мәтіні (міндетті емес)")
        self.mail_text.setFixedHeight(70)
        send_btn = QPushButton("📧  Есепті жіберу")
        send_btn.clicked.connect(self.send_email)
        self.mail_result = MessageLabel()
        mbox.addWidget(self.recipient)
        mbox.addWidget(self.mail_text)
        mbox.addWidget(send_btn)
        mbox.addWidget(self.mail_result)

        # --- 4. Бұрынғы есептер ---
        list_card, lbox = section("Соңғы есептер")
        self.table = make_table(["Уақыт", "Формат", "Сүзгілер", "Кім жасады"], stretch_column=2)
        self.table.setMinimumHeight(160)
        lbox.addWidget(self.table)

        left = QVBoxLayout()
        left.addWidget(params_card)
        left.addWidget(save_card)
        left.addStretch()
        right = QVBoxLayout()
        right.addWidget(mail_card)
        right.addWidget(list_card, 1)
        cols = QHBoxLayout()
        cols.setSpacing(14)
        cols.addLayout(left, 1)
        cols.addLayout(right, 1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(12)
        layout.addWidget(heading)
        layout.addWidget(sub)
        layout.addWidget(self.message)
        layout.addLayout(cols, 1)

    # ---------- Жүктеу ----------

    def on_show(self):
        if self.category.count() == 1:
            try:
                for c in self.api.categories():
                    self.category.addItem(c["name"], c["id"])
            except ApiError:
                pass
        self.load_list()

    def load_list(self):
        try:
            reports = self.api.reports()
        except ApiError as e:
            self.message.show_error(str(e))
            return
        self.table.setRowCount(len(reports))
        for i, r in enumerate(reports):
            f = r["filters"] or {}
            parts = []
            if f.get("status"):
                parts.append(STATUS_NAMES.get(f["status"], f["status"]))
            if f.get("category_id"):
                parts.append(self.category.itemText(self.category.findData(int(f["category_id"]))) or "санат")
            if f.get("date_from") or f.get("date_to"):
                parts.append(f"{f.get('date_from', '…')} — {f.get('date_to', '…')}")
            filters = ", ".join(parts) or "барлық өтінімдер"
            cells = [table_item(format_dt(r["created_at"])), table_item(r["format"].upper(), bold=True),
                     table_item(filters), table_item(r["user"] or "—")]
            for j, c in enumerate(cells):
                self.table.setItem(i, j, c)

    # ---------- Көмекші ----------

    def fmt(self) -> str:
        return self.format_group.checkedButton().property("fmt")

    def filters(self) -> dict | None:
        f = {"status": self.status.currentData(), "category_id": self.category.currentData()}
        if self.use_dates.isChecked():
            if self.date_from.date() > self.date_to.date():
                self.message.show_error("Басталу күні аяқталу күнінен кейін тұр")
                return None
            f["date_from"] = self.date_from.date().toString("yyyy-MM-dd")
            f["date_to"] = self.date_to.date().toString("yyyy-MM-dd")
        return f

    # ---------- Әрекеттер ----------

    def save_report(self):
        filters = self.filters()
        if filters is None:
            return
        fmt = self.fmt()
        docs = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
        default = str(Path(docs) / f"ClassFix_есеп_{QDate.currentDate().toString('yyyy-MM-dd')}.{fmt}")
        path, _ = QFileDialog.getSaveFileName(self, "Есепті сақтау", default, FORMATS[fmt][1])
        if not path:
            return  # пайдаланушы бас тартты
        if not path.lower().endswith("." + fmt):
            path += "." + fmt
        try:
            data = self.api.export_report(fmt, **filters)
            Path(path).write_bytes(data)
        except ApiError as e:
            self.message.show_error(str(e))
            return
        except OSError as e:
            self.message.show_error(f"Файлды сақтау мүмкін болмады: {e.strerror}")
            return
        self.last_file = Path(path)
        self.open_btn.setEnabled(True)
        self.saved_label.setText(f"Сақталды: {path} ({len(data) // 1024 + 1} КБ)")
        self.message.show_success("Есеп сәтті сақталды")
        self.load_list()

    def open_last(self):
        if self.last_file and self.last_file.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.last_file)))

    def send_email(self):
        to = self.recipient.text().strip()
        mark_invalid(self.recipient, not is_valid_email(to))
        if not to:
            self.mail_result.show_error("Алушының поштасын енгізіңіз")
            return
        if not is_valid_email(to):
            self.mail_result.show_error("Электрондық пошта мекенжайы қате")
            return
        filters = self.filters()
        if filters is None:
            return
        try:
            result = self.api.email_report(to, self.fmt(), self.mail_text.toPlainText().strip() or None, filters)
        except ApiError as e:
            self.mail_result.show_error(f"Жіберілмеді: {e}")
            return
        text = result["detail"]
        if result.get("delivery") == "outbox":
            text += " (әзірлеу режимі: хат backend\\outbox папкасына сақталды)"
        self.mail_result.show_success("✔ " + text)
        self.load_list()
