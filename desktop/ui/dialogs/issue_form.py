"""Өтінім жасау / өзгерту терезесі.

Сатылы таңдау: Корпус → Қабат → Кабинет.
Санатты пайдаланушы таңдамайды: оны тақырып пен сипаттама бойынша ЖИ анықтайды,
ал соған қарай шақырылатын жұмысшылар (шеберлер) тізімі сүзіледі.
Сынған заттың суретін камерадан түсіруге не файлдан таңдауға болады.
"""
from pathlib import Path

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (QDialog, QFileDialog, QFormLayout, QFrame, QHBoxLayout, QLabel,
                               QPushButton, QTextEdit, QVBoxLayout)

from api_client import ApiClient, ApiError
from config import PRIORITY_NAMES
from ui.theme import glow, themed_text
from ui.widgets import MessageLabel, make_combo, make_input, mark_invalid, set_combo_value

NO_WORKER = "— Кейін тағайындалады —"
MAX_PHOTO_BYTES = 5 * 1024 * 1024


class IssueFormDialog(QDialog):
    """issue=None болса — жаңа өтінім, әйтпесе — бар өтінімді өзгерту."""

    def __init__(self, api: ApiClient, parent=None, issue: dict | None = None):
        super().__init__(parent)
        self.api = api
        self.issue = issue
        self.setWindowTitle("Өтінімді өзгерту" if issue else "Жаңа өтінім")
        self.setMinimumWidth(520)

        # Анықтамалықтарды серверден аламыз (қате болса — шақырған жер ұстайды)
        buildings = api.buildings()
        self.workers_category: object = "unset"  # жұмысшылар қай санат бойынша жүктелді
        self.photo_bytes: bytes | None = None    # жаңа таңдалған сурет (сақтағанда жіберіледі)
        self.photo_type = "image/jpeg"

        title = QLabel()
        title.setObjectName("pageTitle")
        themed_text(title, self.windowTitle(), decorate=True)
        self.message = MessageLabel()

        # Сатылы таңдау: Корпус → Қабат → Кабинет
        self.building = make_combo({b["id"]: b["name"] for b in buildings}, first="— Корпусты таңдаңыз —")
        self.floor = make_combo({}, first="— Алдымен корпусты таңдаңыз —")
        self.room = make_combo({}, first="— Алдымен қабатты таңдаңыз —")
        for combo in (self.floor, self.room):
            combo.setEnabled(False)
        self.worker = make_combo({}, first=NO_WORKER)
        self.title = make_input("Мысалы: Проектор қосылмайды")
        self.description = QTextEdit()
        self.description.setPlaceholderText("Не болды? Қашаннан бері? Қосымша мәлімет...")
        self.description.setFixedHeight(100)
        self.priority = make_combo(PRIORITY_NAMES)
        set_combo_value(self.priority, "medium")

        self.building.currentIndexChanged.connect(self.load_floors)
        self.floor.currentIndexChanged.connect(self.load_rooms)

        # --- Сурет: камерадан түсіру немесе файлдан таңдау ---
        self.photo_preview = QLabel("Сурет жоқ")
        self.photo_preview.setObjectName("muted")
        self.photo_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.photo_preview.setFixedSize(150, 100)
        self.photo_preview.setStyleSheet("border: 1px dashed palette(mid); border-radius: 6px;")
        camera_btn = QPushButton("📷  Суретке түсіру")
        camera_btn.setObjectName("secondary")
        camera_btn.clicked.connect(self.take_photo)
        file_btn = QPushButton("🖼  Файлдан таңдау")
        file_btn.setObjectName("secondary")
        file_btn.clicked.connect(self.choose_photo)
        self.clear_photo_btn = QPushButton("✕  Алып тастау")
        self.clear_photo_btn.setObjectName("secondary")
        self.clear_photo_btn.clicked.connect(self.clear_photo)
        self.clear_photo_btn.hide()
        photo_buttons = QVBoxLayout()
        for b in (camera_btn, file_btn, self.clear_photo_btn):
            photo_buttons.addWidget(b)
        photo_buttons.addStretch()
        photo_row = QHBoxLayout()
        photo_row.addWidget(self.photo_preview)
        photo_row.addLayout(photo_buttons, 1)

        # --- ЖИ ұсынысы: жазып жатқанда басымдық пен шеберді ұсынады ---
        self.ai_result: dict | None = None
        self.ai_panel = QFrame()
        self.ai_panel.setObjectName("card")
        ai_row = QHBoxLayout(self.ai_panel)
        ai_row.setContentsMargins(12, 8, 12, 8)
        self.ai_label = QLabel()
        self.ai_label.setWordWrap(True)
        self.ai_apply = QPushButton("Қолдану")
        self.ai_apply.setObjectName("secondary")
        self.ai_apply.clicked.connect(self.apply_ai)
        ai_row.addWidget(self.ai_label, 1)
        ai_row.addWidget(self.ai_apply)
        self.ai_panel.hide()
        self.ai_timer = QTimer(self, singleShot=True, interval=700)
        self.ai_timer.timeout.connect(self.ask_ai)
        self.title.textChanged.connect(self.ai_timer.start)
        self.description.textChanged.connect(self.ai_timer.start)

        form = QFormLayout()
        form.setSpacing(10)
        form.addRow("Корпус *", self.building)
        form.addRow("Қабат *", self.floor)
        form.addRow("Кабинет *", self.room)
        form.addRow("Тақырып *", self.title)
        form.addRow("Сипаттама", self.description)
        form.addRow("Басымдық", self.priority)
        form.addRow("Шебер", self.worker)
        form.addRow("Сурет", photo_row)

        save_btn = QPushButton("Сақтау")
        save_btn.clicked.connect(self.save)
        glow(save_btn, 0.6)
        cancel_btn = QPushButton("Болдырмау")
        cancel_btn.setObjectName("secondary")
        cancel_btn.clicked.connect(self.reject)
        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(cancel_btn)
        buttons.addWidget(save_btn)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)
        layout.addWidget(title)
        layout.addWidget(self.message)
        layout.addLayout(form)
        layout.addWidget(self.ai_panel)
        layout.addLayout(buttons)

        self.load_workers(None)  # бастапқыда — барлық шеберлер
        if issue:
            self.fill(issue)

    def fill(self, issue: dict):
        """Бар өтінімнің мәндерін өрістерге қою."""
        # Сатылы тізімдерді ретімен толтырамыз: корпус → қабат → кабинет
        set_combo_value(self.building, issue.get("building_id"))
        set_combo_value(self.floor, issue.get("floor"))
        set_combo_value(self.room, issue["room_id"])
        self.title.setText(issue["title"])
        self.description.setPlainText(issue["description"] or "")
        set_combo_value(self.priority, issue["priority"])
        self.load_workers(issue.get("category_id"))
        set_combo_value(self.worker, issue.get("worker_id"))
        if issue.get("has_photo"):
            try:
                self.show_preview(self.api.photo(issue["id"]))
                self.photo_preview.setToolTip("Сақталған сурет")
            except ApiError:
                pass

    # ---------- Санат пен шеберлер ----------

    def current_category(self) -> int | None:
        """Ақау түрі (санат) — ЖИ ұсынысынан."""
        if self.ai_result:
            return self.ai_result["category"].get("id")
        return None

    def load_workers(self, category_id: int | None):
        """Шеберлер тізімі — санатқа сәйкес (сантехникаға — сантехник, т.с.с.)."""
        if category_id == self.workers_category:
            return
        try:
            workers = self.api.workers(category_id)
            if category_id and not workers:
                workers = self.api.workers()  # бұл санатқа маман жоқ — барлығын көрсетеміз
        except ApiError:
            return  # шебер таңдау міндетті емес
        self.workers_category = category_id
        selected = self.worker.currentData()
        self.worker.blockSignals(True)
        self.worker.clear()
        self.worker.addItem(NO_WORKER, None)
        for w in workers:
            phone = f" · {w['phone']}" if w.get("phone") else ""
            self.worker.addItem(f"{w['full_name']} — {w['specialty']}{phone}", w["id"])
        set_combo_value(self.worker, selected)
        self.worker.blockSignals(False)

    def refresh_workers(self):
        self.load_workers(self.current_category())

    # ---------- ЖИ ----------

    def ask_ai(self):
        """Тақырып пен сипаттаманы ЖИ-ге жіберіп, ұсыныс алу."""
        text = f"{self.title.text()} {self.description.toPlainText()}".strip()
        if len(text) < 6:
            self.ai_panel.hide()
            return
        try:
            r = self.api.ai_classify(text)
        except ApiError:
            self.ai_panel.hide()  # ЖИ қолжетімсіз болса — форма бәрібір жұмыс істейді
            return
        if not r.get("ok"):
            self.ai_panel.hide()
            return
        self.ai_result = r
        self.refresh_workers()
        cat, pr = r["category"], r["priority"]
        self.ai_label.setText(
            f"🤖 <b>ЖИ ұсынысы:</b> ақау түрі — <b>{cat['name']}</b> ({cat['confidence']:.0%}), "
            f"басымдық — <b>{PRIORITY_NAMES.get(pr['value'], pr['value'])}</b> ({pr['confidence']:.0%})"
            + ("" if r.get("confident") else "<br><i>Сенімділік төмен — тексеріп алыңыз</i>"))
        self.ai_panel.show()

    def apply_ai(self):
        """ЖИ ұсынысы: басымдықты қою және сәйкес бірінші шеберді таңдау."""
        if not self.ai_result:
            return
        set_combo_value(self.priority, self.ai_result["priority"]["value"])
        self.refresh_workers()
        if self.worker.currentData() is None and self.worker.count() > 1:
            self.worker.setCurrentIndex(1)
        self.message.show_success("ЖИ ұсынысы қолданылды — қажет болса өзгерте аласыз")

    # ---------- Сурет ----------

    def show_preview(self, data: bytes) -> bool:
        image = QImage.fromData(data)
        if image.isNull():
            return False
        self.photo_preview.setPixmap(QPixmap.fromImage(image).scaled(
            self.photo_preview.size(), Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation))
        return True

    def set_photo(self, data: bytes, content_type: str):
        if len(data) > MAX_PHOTO_BYTES:
            self.message.show_error("Сурет тым үлкен (ең көбі 5 МБ)")
            return
        if not self.show_preview(data):
            self.message.show_error("Бұл файл сурет емес")
            return
        self.photo_bytes, self.photo_type = data, content_type
        self.clear_photo_btn.show()
        self.message.hide()

    def take_photo(self):
        try:  # камера модулі тек қажет кезде жүктеледі
            from ui.dialogs.camera_dialog import CameraDialog
        except ImportError:  # жүйеде мультимедиа кітапханалары жоқ (мысалы, Linux-та libpulse)
            self.message.show_error("Камера модулі бұл компьютерде қолжетімсіз — суретті файлдан таңдаңыз")
            return
        dialog = CameraDialog(self)
        if dialog.exec() and dialog.photo:
            self.set_photo(dialog.photo, "image/jpeg")

    def choose_photo(self):
        path, _ = QFileDialog.getOpenFileName(self, "Суретті таңдау", "",
                                              "Суреттер (*.jpg *.jpeg *.png)")
        if not path:
            return
        ctype = "image/png" if path.lower().endswith(".png") else "image/jpeg"
        self.set_photo(Path(path).read_bytes(), ctype)

    def clear_photo(self):
        self.photo_bytes = None
        self.photo_preview.clear()
        self.photo_preview.setText("Сурет жоқ")
        self.clear_photo_btn.hide()

    # ---------- Сатылы таңдау ----------

    @staticmethod
    def _reset(combo, placeholder: str):
        """Тізімді тазалап, тек бос нұсқасын қалдыру (сигналсыз)."""
        combo.blockSignals(True)
        combo.clear()
        combo.addItem(placeholder, None)
        combo.setEnabled(False)
        combo.blockSignals(False)

    def load_floors(self):
        """Корпус таңдалғанда — оның қабаттары."""
        self._reset(self.floor, "— Қабатты таңдаңыз —")
        self._reset(self.room, "— Алдымен қабатты таңдаңыз —")
        building_id = self.building.currentData()
        if not building_id:
            return
        try:
            floors = self.api.floors(building_id)
        except ApiError as e:
            self.message.show_error(str(e))
            return
        if not floors:
            self.message.show_error("Бұл корпусқа әлі қабаттар мен кабинеттер қосылмаған")
            return
        self.message.hide()
        self.floor.blockSignals(True)
        for f in floors:
            self.floor.addItem(f"{f['number']}-қабат", f["number"])
        self.floor.setEnabled(True)
        self.floor.blockSignals(False)

    def load_rooms(self):
        """Қабат таңдалғанда — сол қабаттағы кабинеттер (501, 502 ...)."""
        self._reset(self.room, "— Кабинетті таңдаңыз —")
        floor = self.floor.currentData()
        if floor is None:
            return
        try:
            rooms = self.api.rooms(building_id=self.building.currentData(), floor=floor)
        except ApiError as e:
            self.message.show_error(str(e))
            return
        self.room.blockSignals(True)
        for r in rooms:
            self.room.addItem(f"{r['number']}-кабинет", r["id"])
        self.room.setEnabled(bool(rooms))
        self.room.blockSignals(False)

    def save(self):
        # 1. Тексеру
        missing = [c for c in (self.building, self.floor, self.room) if c.currentData() is None]
        for c in (self.building, self.floor, self.room):
            mark_invalid(c, c in missing)
        title_ok = len(self.title.text().strip()) >= 3
        mark_invalid(self.title, not title_ok)
        if missing:
            self.message.show_error("Корпусты, қабатты және кабинетті таңдаңыз")
            return
        if not title_ok:
            self.message.show_error("Тақырыпты жазыңыз (кемінде 3 таңба)")
            return

        data = {
            "room_id": self.room.currentData(),
            # Санатты пайдаланушы таңдамайды: оны сервердегі ЖИ анықтайды
            "item_id": self.issue.get("item_id") if self.issue else None,  # бұрынғы байланысты сақтаймыз
            "worker_id": self.worker.currentData(),
            "title": self.title.text().strip(),
            "description": self.description.toPlainText().strip() or None,
            "priority": self.priority.currentData(),
        }
        # 2. Серверге жіберу
        try:
            if self.issue:
                saved = self.api.update_issue(self.issue["id"], data)
            else:
                saved = self.api.create_issue(data)
        except ApiError as e:
            self.message.show_error(str(e))
            return
        # 3. Сурет болса — жүктейміз
        if self.photo_bytes:
            try:
                self.api.upload_photo(saved["id"], self.photo_bytes, self.photo_type)
            except ApiError as e:
                self.message.show_error(f"Өтінім сақталды, бірақ сурет жүктелмеді: {e}")
                self.issue = saved  # қайта басса — жаңа өтінім емес, осыны өзгертеді
                return
        self.accept()
