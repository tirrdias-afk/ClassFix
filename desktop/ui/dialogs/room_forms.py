"""Аудитория және зат қосу / өзгерту терезелері (тек әкімші)."""
from PySide6.QtCore import QDate
from PySide6.QtWidgets import (QCheckBox, QDateEdit, QDialog, QDoubleSpinBox, QFormLayout,
                               QHBoxLayout, QLabel, QPushButton, QSpinBox, QVBoxLayout)

from api_client import ApiClient, ApiError
from config import ITEM_CONDITIONS, ROOM_TYPES
from ui.theme import themed_text
from ui.widgets import MessageLabel, make_combo, make_input, mark_invalid, set_combo_value


class _BaseForm(QDialog):
    """Ортақ қаңқа: тақырып, хабарлама, форма, Сақтау/Болдырмау."""

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(420)
        heading = QLabel()
        heading.setObjectName("pageTitle")
        themed_text(heading, title, decorate=True)
        self.message = MessageLabel()
        self.form = QFormLayout()
        self.form.setSpacing(10)

        save_btn = QPushButton("Сақтау")
        save_btn.clicked.connect(self.save)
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
        layout.addWidget(heading)
        layout.addWidget(self.message)
        layout.addLayout(self.form)
        layout.addLayout(buttons)

    def save(self):
        raise NotImplementedError


class RoomFormDialog(_BaseForm):
    def __init__(self, api: ApiClient, parent=None, room: dict | None = None):
        super().__init__("Аудиторияны өзгерту" if room else "Жаңа аудитория", parent)
        self.api, self.room = api, room

        self.building = make_combo({b["id"]: b["name"] for b in api.buildings()})
        self.number = make_input("Мысалы: 501 (5-қабат, 1-кабинет)")
        self.floor = QSpinBox()
        self.floor.setRange(-5, 100)
        self.floor.setValue(1)
        self.room_type = make_combo(ROOM_TYPES)
        self.capacity = QSpinBox()
        self.capacity.setRange(0, 2000)
        self.capacity.setSpecialValueText("—")  # 0 = белгісіз

        self.form.addRow("Корпус *", self.building)
        self.form.addRow("Нөмірі *", self.number)
        self.form.addRow("Қабаты *", self.floor)
        self.form.addRow("Түрі", self.room_type)
        self.form.addRow("Сыйымдылығы", self.capacity)

        if room:
            set_combo_value(self.building, room["building_id"])
            self.number.setText(room["number"])
            self.floor.setValue(room["floor"] or 1)
            set_combo_value(self.room_type, room["room_type"])
            self.capacity.setValue(room["capacity"] or 0)

    def save(self):
        number = self.number.text().strip()
        mark_invalid(self.number, not number)
        if not number:
            self.message.show_error("Аудитория нөмірін жазыңыз")
            return
        data = {
            "building_id": self.building.currentData(),
            "number": number,
            "floor": self.floor.value(),
            "room_type": self.room_type.currentData(),
            "capacity": self.capacity.value() or None,
        }
        try:
            self.api.save_room(data, self.room["id"] if self.room else None)
        except ApiError as e:
            self.message.show_error(str(e))
            return
        self.accept()


class ItemFormDialog(_BaseForm):
    def __init__(self, api: ApiClient, room_id: int, parent=None, item: dict | None = None):
        super().__init__("Затты өзгерту" if item else "Жаңа зат", parent)
        self.api, self.room_id, self.item = api, room_id, item

        self.name = make_input("Мысалы: Проектор Epson EB-X41")
        self.category = make_combo({c["id"]: c["name"] for c in api.categories()})
        self.inventory = make_input("Мысалы: INV-2024-0153 (міндетті емес)")
        self.has_date = QCheckBox("Сатып алынған күні белгілі")
        self.purchase_date = QDateEdit(QDate.currentDate())
        self.purchase_date.setCalendarPopup(True)
        self.purchase_date.setDisplayFormat("dd.MM.yyyy")
        self.purchase_date.setEnabled(False)
        self.has_date.toggled.connect(self.purchase_date.setEnabled)
        self.price = QDoubleSpinBox()
        self.price.setRange(0, 100_000_000)
        self.price.setDecimals(0)
        self.price.setSuffix(" ₸")
        self.price.setSpecialValueText("—")
        self.condition = make_combo(ITEM_CONDITIONS)

        self.form.addRow("Атауы *", self.name)
        self.form.addRow("Санат *", self.category)
        self.form.addRow("Инв. нөмірі", self.inventory)
        self.form.addRow("", self.has_date)
        self.form.addRow("Сатып алынған", self.purchase_date)
        self.form.addRow("Бағасы", self.price)
        self.form.addRow("Күйі", self.condition)

        if item:
            self.name.setText(item["name"])
            set_combo_value(self.category, item["category_id"])
            self.inventory.setText(item["inventory_number"] or "")
            if item["purchase_date"]:
                self.has_date.setChecked(True)
                self.purchase_date.setDate(QDate.fromString(item["purchase_date"], "yyyy-MM-dd"))
            self.price.setValue(float(item["purchase_price"] or 0))
            set_combo_value(self.condition, item["condition"])

    def save(self):
        name = self.name.text().strip()
        mark_invalid(self.name, len(name) < 2)
        if len(name) < 2:
            self.message.show_error("Заттың атауын жазыңыз")
            return
        data = {
            "room_id": self.room_id,
            "category_id": self.category.currentData(),
            "name": name,
            "inventory_number": self.inventory.text().strip() or None,
            "purchase_date": (self.purchase_date.date().toString("yyyy-MM-dd")
                              if self.has_date.isChecked() else None),
            "purchase_price": self.price.value() or None,
            "condition": self.condition.currentData(),
        }
        try:
            self.api.save_item(data, self.item["id"] if self.item else None)
        except ApiError as e:
            self.message.show_error(str(e))
            return
        self.accept()
