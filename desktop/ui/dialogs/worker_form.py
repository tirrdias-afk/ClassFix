"""Шебер (жұмысшы) қосу / өзгерту терезесі (тек әкімші)."""
from PySide6.QtWidgets import QCheckBox

from api_client import ApiClient, ApiError
from ui.dialogs.room_forms import _BaseForm
from ui.widgets import make_combo, make_input, mark_invalid, set_combo_value


class WorkerFormDialog(_BaseForm):
    def __init__(self, api: ApiClient, parent=None, worker: dict | None = None):
        super().__init__("Шеберді өзгерту" if worker else "Жаңа шебер", parent)
        self.api, self.worker = api, worker

        self.full_name = make_input("Мысалы: Серік Ахметов")
        self.specialty = make_input("Мысалы: Электрик")
        # Санат — шебер қай техниканы жөндейді (өтінім формасында осы бойынша сүзіледі)
        self.category = make_combo({c["id"]: c["name"] for c in api.categories()}, first="Басқа")
        self.phone = make_input("+7 701 000 00 00")
        self.active = QCheckBox("Жұмыста")
        self.active.setChecked(True)

        self.form.addRow("Аты-жөні *", self.full_name)
        self.form.addRow("Мамандығы *", self.specialty)
        self.form.addRow("Санат", self.category)
        self.form.addRow("Телефон", self.phone)
        self.form.addRow("", self.active)

        if worker:
            self.full_name.setText(worker["full_name"])
            self.specialty.setText(worker["specialty"])
            set_combo_value(self.category, worker["category_id"])
            self.phone.setText(worker.get("phone") or "")
            self.active.setChecked(worker["is_active"])

    def save(self):
        name, spec = self.full_name.text().strip(), self.specialty.text().strip()
        mark_invalid(self.full_name, len(name) < 2)
        mark_invalid(self.specialty, len(spec) < 2)
        if len(name) < 2:
            self.message.show_error("Шебердің аты-жөнін жазыңыз")
            return
        if len(spec) < 2:
            self.message.show_error("Мамандығын жазыңыз")
            return
        data = {"full_name": name, "specialty": spec, "category_id": self.category.currentData(),
                "phone": self.phone.text().strip() or None, "is_active": self.active.isChecked()}
        try:
            self.api.save_worker(data, self.worker["id"] if self.worker else None)
        except ApiError as e:
            self.message.show_error(str(e))
            return
        self.accept()
