"""Аудиториялар беті: сол жақта аудиториялар, оң жақта таңдалған аудиториядағы заттар."""
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QPushButton, QSplitter, QVBoxLayout,
                               QWidget)
from PySide6.QtCore import Qt

from api_client import ApiClient, ApiError
from config import ITEM_CONDITIONS, ROOM_TYPES
from ui.dialogs.room_forms import ItemFormDialog, RoomFormDialog
from ui.theme import glow, theme_manager, themed_text
from ui.widgets import (MessageLabel, confirm, make_combo, make_input, make_table,
                        selected_data, table_item)

ROOM_COLUMNS = ["Корпус", "Қабат", "Кабинет", "Түрі", "Орын", "Ашық өтінім", "Барлығы"]
ITEM_COLUMNS = ["Атауы", "Санат", "Инв. №", "Бағасы", "Күйі"]


class RoomsPage(QWidget):
    def __init__(self, api: ApiClient):
        super().__init__()
        self.api = api
        self.rooms: list[dict] = []
        self.items: list[dict] = []

        heading = QLabel()
        heading.setObjectName("pageTitle")
        themed_text(heading, "Аудиториялар", decorate=True)
        sub = QLabel("Аудиториялар мен ондағы заттар (инвентарь)")
        sub.setObjectName("subtitle")
        self.message = MessageLabel()

        # --- Сол жақ: аудиториялар ---
        self.search = make_input("🔍  Кабинет нөмірі немесе корпус...")
        self.building = make_combo({}, first="Барлық корпус")
        self.floor = make_combo({}, first="Барлық қабат")
        self.floor.setMinimumWidth(210)  # «12-қабат (8 кабинет)» толық көрінуі үшін
        self.add_room_btn = QPushButton("＋ Аудитория")
        self.edit_room_btn = QPushButton("✎")
        self.edit_room_btn.setObjectName("secondary")
        self.edit_room_btn.setToolTip("Таңдалған аудиторияны өзгерту")
        self.del_room_btn = QPushButton("🗑")
        self.del_room_btn.setObjectName("danger")
        self.del_room_btn.setToolTip("Таңдалған аудиторияны жою")
        glow(self.add_room_btn, 0.6)

        self.timer = QTimer(self, singleShot=True, interval=300)
        self.timer.timeout.connect(self.refresh)
        self.search.textChanged.connect(self.timer.start)
        self.building.currentIndexChanged.connect(self.load_floors)  # корпус → қабаттар тізімі
        self.floor.currentIndexChanged.connect(self.refresh)
        self.add_room_btn.clicked.connect(lambda: self.edit_room(new=True))
        self.edit_room_btn.clicked.connect(lambda: self.edit_room(new=False))
        self.del_room_btn.clicked.connect(self.delete_room)

        room_bar = QHBoxLayout()
        room_bar.addWidget(self.search, 1)
        room_bar.addWidget(self.building)
        room_bar.addWidget(self.floor)
        for b in (self.add_room_btn, self.edit_room_btn, self.del_room_btn):
            room_bar.addWidget(b)

        self.room_table = make_table(ROOM_COLUMNS, stretch_column=0)
        self.room_table.itemSelectionChanged.connect(self.load_items)
        self.room_table.doubleClicked.connect(lambda: self.edit_room(new=False))

        left = QWidget()
        left_box = QVBoxLayout(left)
        left_box.setContentsMargins(0, 0, 0, 0)
        left_box.addLayout(room_bar)
        left_box.addWidget(self.room_table)

        # --- Оң жақ: заттар ---
        self.items_title = QLabel("Заттар")
        self.items_title.setObjectName("sectionTitle")
        self.add_item_btn = QPushButton("＋ Зат")
        self.edit_item_btn = QPushButton("✎")
        self.edit_item_btn.setObjectName("secondary")
        self.del_item_btn = QPushButton("🗑")
        self.del_item_btn.setObjectName("danger")
        self.add_item_btn.clicked.connect(lambda: self.edit_item(new=True))
        self.edit_item_btn.clicked.connect(lambda: self.edit_item(new=False))
        self.del_item_btn.clicked.connect(self.delete_item)

        item_bar = QHBoxLayout()
        item_bar.addWidget(self.items_title, 1)
        for b in (self.add_item_btn, self.edit_item_btn, self.del_item_btn):
            item_bar.addWidget(b)
        self.item_table = make_table(ITEM_COLUMNS, stretch_column=0)
        self.item_table.doubleClicked.connect(lambda: self.edit_item(new=False))

        right = QWidget()
        right_box = QVBoxLayout(right)
        right_box.setContentsMargins(0, 10, 0, 0)
        right_box.addLayout(item_bar)
        right_box.addWidget(self.item_table)

        # Жоғарыда — аудиториялар, төменде — заттар (екеуі де толық енде)
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setSizes([420, 300])
        splitter.setChildrenCollapsible(False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)
        layout.addWidget(heading)
        layout.addWidget(sub)
        layout.addWidget(self.message)
        layout.addWidget(splitter, 1)

        theme_manager.changed.connect(self.render)

    # ---------- Жүктеу ----------

    def on_show(self):
        # Тек әкімші өзгерте алады, мұғалім тек қарайды
        for b in (self.add_room_btn, self.edit_room_btn, self.del_room_btn,
                  self.add_item_btn, self.edit_item_btn, self.del_item_btn):
            b.setVisible(self.api.is_admin)
        if self.building.count() == 1:
            try:
                for b in self.api.buildings():
                    self.building.addItem(b["name"], b["id"])
            except ApiError:
                pass
        self.refresh()

    def load_floors(self):
        """Корпус таңдалғанда — оның қабаттарын «Қабат» тізіміне жүктеу."""
        self.floor.blockSignals(True)
        self.floor.clear()
        self.floor.addItem("Барлық қабат", None)
        building_id = self.building.currentData()
        if building_id:
            try:
                for f in self.api.floors(building_id):
                    self.floor.addItem(f"{f['number']}-қабат ({f['rooms']} кабинет)", f["number"])
            except ApiError as e:
                self.message.show_error(str(e))
        self.floor.blockSignals(False)
        self.refresh()

    def refresh(self):
        if not self.api.token:
            return
        selected = selected_data(self.room_table)
        try:
            self.rooms = self.api.rooms(q=self.search.text().strip(),
                                        building_id=self.building.currentData(),
                                        floor=self.floor.currentData())
        except ApiError as e:
            self.message.show_error(str(e))
            return
        self.message.hide()
        self.render()
        # Бұрын таңдалған аудиторияны қайта таңдаймыз
        for row, room in enumerate(self.rooms):
            if room["id"] == selected:
                self.room_table.selectRow(row)
                break
        else:
            self.items = []
            self.render_items()

    def load_items(self):
        room = self.current_room()
        if not room:
            self.items = []
        else:
            try:
                self.items = self.api.items(room["id"])
            except ApiError as e:
                self.message.show_error(str(e))
                return
        self.render_items()

    def current_room(self) -> dict | None:
        room_id = selected_data(self.room_table)
        return next((r for r in self.rooms if r["id"] == room_id), None)

    # ---------- Көрсету ----------

    def render(self):
        pal = theme_manager.palette
        self.room_table.blockSignals(True)
        self.room_table.setRowCount(len(self.rooms))
        for row, r in enumerate(self.rooms):
            open_color = pal["danger"] if r["open_issues"] else pal["muted"]
            cells = [
                table_item(r["building"], data=r["id"]),
                table_item(f"{r['floor']}-қабат"),
                table_item(r["number"], bold=True),
                table_item(ROOM_TYPES.get(r["room_type"], r["room_type"])),
                table_item(r["capacity"] or "—"),
                table_item(r["open_issues"], open_color, bold=bool(r["open_issues"])),
                table_item(r["total_issues"]),
            ]
            for col, cell in enumerate(cells):
                self.room_table.setItem(row, col, cell)
        self.room_table.blockSignals(False)
        self.render_items()

    def render_items(self):
        pal = theme_manager.palette
        room = self.current_room()
        self.items_title.setText(
            f"Заттар · {room['building']} {room['number']}" if room else "Заттар (аудиторияны таңдаңыз)")
        for b in (self.add_item_btn, self.edit_item_btn, self.del_item_btn):
            b.setEnabled(room is not None)
        colors = {"working": pal["success"], "broken": pal["danger"],
                  "in_repair": pal["warning"], "written_off": pal["muted"]}
        self.item_table.setRowCount(len(self.items))
        for row, it in enumerate(self.items):
            price = it["purchase_price"]
            cells = [
                table_item(it["name"], data=it["id"], bold=True),
                table_item(it["category"]),
                table_item(it["inventory_number"] or "—"),
                table_item(f"{float(price):,.0f} ₸".replace(",", " ") if price else "—"),
                table_item(ITEM_CONDITIONS.get(it["condition"]), colors.get(it["condition"])),
            ]
            for col, cell in enumerate(cells):
                self.item_table.setItem(row, col, cell)

    # ---------- Аудиторияларды басқару ----------

    def edit_room(self, new: bool):
        if not self.api.is_admin:
            return
        room = None if new else self.current_room()
        if not new and room is None:
            self.message.show_error("Алдымен аудиторияны таңдаңыз")
            return
        try:
            dialog = RoomFormDialog(self.api, self, room)
        except ApiError as e:
            self.message.show_error(str(e))
            return
        if dialog.exec():
            self.refresh()
            self.message.show_success("Аудитория сақталды")

    def delete_room(self):
        room = self.current_room()
        if room is None:
            self.message.show_error("Алдымен аудиторияны таңдаңыз")
            return
        if not confirm(self, f"{room['building']} · {room['number']} аудиториясын жоясыз ба?\n"
                             "Ондағы барлық заттар да жойылады."):
            return
        try:
            self.api.delete_room(room["id"])
        except ApiError as e:
            self.message.show_error(str(e))
            return
        self.refresh()
        self.message.show_success("Аудитория жойылды")

    # ---------- Заттарды басқару ----------

    def current_item(self) -> dict | None:
        item_id = selected_data(self.item_table)
        return next((i for i in self.items if i["id"] == item_id), None)

    def edit_item(self, new: bool):
        room = self.current_room()
        if not self.api.is_admin or room is None:
            return
        item = None if new else self.current_item()
        if not new and item is None:
            self.message.show_error("Алдымен затты таңдаңыз")
            return
        try:
            dialog = ItemFormDialog(self.api, room["id"], self, item)
        except ApiError as e:
            self.message.show_error(str(e))
            return
        if dialog.exec():
            self.load_items()
            self.message.show_success("Зат сақталды")

    def delete_item(self):
        item = self.current_item()
        if item is None:
            self.message.show_error("Алдымен затты таңдаңыз")
            return
        if not confirm(self, f"«{item['name']}» затын жоясыз ба?"):
            return
        try:
            self.api.delete_item(item["id"])
        except ApiError as e:
            self.message.show_error(str(e))
            return
        self.load_items()
        self.message.show_success("Зат жойылды")
