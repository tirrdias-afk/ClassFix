"""Жеке профиль: мәліметтерді көрсету, өзгерту, құпиясөзді ауыстыру."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QFormLayout, QFrame, QHBoxLayout, QLabel, QPushButton,
                               QVBoxLayout, QWidget)

from api_client import ApiClient, ApiError
from config import ROLE_NAMES
from ui.dialogs.password_dialogs import ChangePasswordDialog
from ui.theme import glow, theme_manager, themed_text
from ui.widgets import MessageLabel, format_dt, make_input, mark_invalid


class ProfilePage(QWidget):
    def __init__(self, api: ApiClient, on_user_changed=None):
        super().__init__()
        self.api = api
        self.on_user_changed = on_user_changed  # бүйір мәзірдегі атты жаңарту үшін
        self.editing = False

        heading = QLabel()
        heading.setObjectName("pageTitle")
        themed_text(heading, "Жеке профиль", decorate=True)
        self.message = MessageLabel()

        # --- Карточка ---
        card = QFrame()
        card.setObjectName("card")
        card.setMaximumWidth(640)
        glow(card, 0.5)
        box = QVBoxLayout(card)
        box.setContentsMargins(28, 24, 28, 24)
        box.setSpacing(14)

        top = QHBoxLayout()
        self.avatar = QLabel()
        self.avatar.setFixedSize(84, 84)
        self.avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        names = QVBoxLayout()
        self.name_label = QLabel()
        self.name_label.setObjectName("title")
        self.role_label = QLabel()
        self.role_label.setObjectName("subtitle")
        names.addWidget(self.name_label)
        names.addWidget(self.role_label)
        top.addWidget(self.avatar)
        top.addSpacing(12)
        top.addLayout(names, 1)
        box.addLayout(top)

        self.full_name = make_input("Аты-жөні")
        self.email = QLabel()
        self.phone = make_input("+7 7XX XXX XX XX")
        self.department = make_input("Кафедра / бөлім")
        self.created = QLabel()
        form = QFormLayout()
        form.setSpacing(10)
        form.addRow("Аты-жөні", self.full_name)
        form.addRow("Электрондық пошта", self.email)
        form.addRow("Телефон", self.phone)
        form.addRow("Кафедра", self.department)
        form.addRow("Тіркелген күні", self.created)
        box.addLayout(form)

        self.edit_btn = QPushButton()
        self.edit_btn.clicked.connect(self.toggle_edit)
        self.cancel_btn = QPushButton("Болдырмау")
        self.cancel_btn.setObjectName("secondary")
        self.cancel_btn.clicked.connect(self.cancel)
        pw_btn = QPushButton("🔑  Құпиясөзді өзгерту")
        pw_btn.setObjectName("secondary")
        pw_btn.clicked.connect(self.change_password)
        buttons = QHBoxLayout()
        buttons.addWidget(self.edit_btn)
        buttons.addWidget(self.cancel_btn)
        buttons.addStretch()
        buttons.addWidget(pw_btn)
        box.addLayout(buttons)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)
        layout.addWidget(heading)
        layout.addWidget(self.message)
        layout.addWidget(card)
        layout.addStretch()
        theme_manager.changed.connect(self.paint_avatar)

    def on_show(self):
        self.message.hide()
        self.set_editing(False)
        self.fill()

    def fill(self):
        u = self.api.user or {}
        self.name_label.setText(u.get("full_name", ""))
        self.role_label.setText(ROLE_NAMES.get(u.get("role"), ""))
        self.full_name.setText(u.get("full_name", ""))
        self.email.setText(u.get("email", ""))
        self.phone.setText(u.get("phone") or "")
        self.department.setText(u.get("department") or "")
        self.created.setText(format_dt(u.get("created_at")))
        self.paint_avatar()

    def paint_avatar(self):
        """Аты-жөнінің бас әріптерінен дөңгелек аватар."""
        u = self.api.user or {}
        initials = "".join(p[0] for p in (u.get("full_name") or "?").split()[:2]).upper()
        pal = theme_manager.palette
        self.avatar.setText(initials)
        self.avatar.setStyleSheet(
            f"background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 {pal['primary']}, stop:1 {pal['accent']});"
            f"color: {pal['on_primary']}; border-radius: 42px; font-size: 30px; font-weight: 800;")

    def set_editing(self, on: bool):
        self.editing = on
        for f in (self.full_name, self.phone, self.department):
            f.setReadOnly(not on)
            mark_invalid(f, False)
        self.edit_btn.setText("💾  Сақтау" if on else "✎  Профильді өзгерту")
        self.cancel_btn.setVisible(on)

    def toggle_edit(self):
        if not self.editing:
            self.set_editing(True)
            self.full_name.setFocus()
            return
        name = self.full_name.text().strip()
        mark_invalid(self.full_name, len(name) < 2)
        if len(name) < 2:
            self.message.show_error("Аты-жөні бос болмауы керек")
            return
        try:
            self.api.update_profile(name, self.phone.text().strip() or None,
                                    self.department.text().strip() or None)
        except ApiError as e:
            self.message.show_error(str(e))
            return
        self.set_editing(False)
        self.fill()
        self.message.show_success("Профиль сақталды")
        if self.on_user_changed:
            self.on_user_changed(self.api.user)

    def cancel(self):
        self.set_editing(False)
        self.fill()
        self.message.hide()

    def change_password(self):
        if ChangePasswordDialog(self.api, self).exec():
            self.message.show_success("Құпиясөз сәтті өзгертілді")
