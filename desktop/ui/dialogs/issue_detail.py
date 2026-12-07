"""Өтінімнің толық мәліметі: ақпарат, мәртебе тарихы, мәртебені өзгерту (әкімші)."""
from PySide6.QtWidgets import (QDialog, QDoubleSpinBox, QFrame, QGridLayout, QHBoxLayout,
                               QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPixmap

from api_client import ApiClient, ApiError
from config import PRIORITY_NAMES, ROLE_NAMES, STATUS_NAMES
from ui.dialogs.issue_form import IssueFormDialog
from ui.theme import glow, theme_manager
from ui.widgets import (MessageLabel, confirm, format_dt, make_combo, make_input,
                        set_combo_value)


def worker_text(issue: dict) -> str:
    """Шақырылған шебер: аты, мамандығы, телефоны."""
    if not issue.get("worker"):
        return "Тағайындалмаған"
    text = f"{issue['worker']} ({issue.get('worker_specialty') or ''})"
    return text + (f" · {issue['worker_phone']}" if issue.get("worker_phone") else "")


class IssueDetailDialog(QDialog):
    def __init__(self, api: ApiClient, issue_id: int, parent=None):
        super().__init__(parent)
        self.api = api
        self.issue_id = issue_id
        self.modified = False  # өзгеріс болса, тізімді жаңартамыз
        self.setWindowTitle(f"Өтінім №{issue_id}")
        self.setMinimumSize(660, 760)

        self.layout_ = QVBoxLayout(self)
        self.layout_.setContentsMargins(24, 24, 24, 24)
        self.layout_.setSpacing(12)
        self.reload()

    # ---------- Мазмұнды салу ----------

    def reload(self):
        self.issue = self.api.issue(self.issue_id)
        # Ескі мазмұнды тазалаймыз
        while self.layout_.count():
            child = self.layout_.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
            elif child.layout():
                _clear_layout(child.layout())
        self.build()

    def build(self):
        issue = self.issue
        tm = theme_manager

        title = QLabel(f"№{issue['id']} · {issue['title']}")
        title.setObjectName("pageTitle")
        title.setWordWrap(True)

        status = QLabel(f"● {STATUS_NAMES[issue['status']]}")
        status.setStyleSheet(f"color: {tm.status_color(issue['status'])}; font-weight: 700;")
        priority = QLabel(f"Басымдық: {PRIORITY_NAMES[issue['priority']]}")
        priority.setStyleSheet(f"color: {tm.priority_color(issue['priority'])}; font-weight: 600;")
        chips = QHBoxLayout()
        chips.addWidget(status)
        chips.addSpacing(16)
        chips.addWidget(priority)
        chips.addStretch()

        # Негізгі ақпарат карточкасы
        card = QFrame()
        card.setObjectName("card")
        grid = QGridLayout(card)
        grid.setContentsMargins(16, 14, 16, 14)
        grid.setVerticalSpacing(6)
        cost = issue["repair_cost"]
        rows = [
            ("Аудитория", f"{issue['building']} · {issue['room']}"),
            ("Ақау түрі", issue["category"] or "—"),
            ("Зат", issue["item"] or "—"),
            ("Шебер", worker_text(issue)),
            ("Хабарлаған", f"{issue['reporter']} ({ROLE_NAMES.get(issue['reporter_role'], '')})"),
            ("Құрылған", format_dt(issue["created_at"])),
            ("Мерзімі", format_dt(issue.get("deadline")) + ("   ⏰ Мерзімі өтті" if issue.get("overdue") else "")),
            ("Жөнделген", format_dt(issue["resolved_at"])),
            ("Жөндеу құны", f"{float(cost):,.0f} ₸".replace(",", " ") if cost is not None else "—"),
        ]
        for i, (label, value) in enumerate(rows):
            name = QLabel(label)
            name.setObjectName("subtitle")
            value_label = QLabel(str(value))
            for lbl in (name, value_label):
                lbl.setMinimumHeight(24)
            grid.addWidget(name, i, 0)
            grid.addWidget(value_label, i, 1)
        grid.setColumnStretch(1, 1)

        # Сынған заттың суреті (бар болса) — карточканың оң жағында
        if issue.get("has_photo"):
            photo = QLabel()
            photo.setAlignment(Qt.AlignmentFlag.AlignCenter)
            try:
                image = QImage.fromData(self.api.photo(issue["id"]))
                if not image.isNull():
                    photo.setPixmap(QPixmap.fromImage(image).scaled(
                        220, 165, Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation))
                    photo.setToolTip("Сынған заттың суреті")
            except ApiError:
                photo.setText("Сурет жүктелмеді")
            grid.addWidget(photo, 0, 2, len(rows), 1)

        description = QLabel(issue["description"] or "Сипаттама жоқ")
        description.setWordWrap(True)

        # Мәртебе тарихы
        history_title = QLabel("Мәртебе тарихы")
        history_title.setObjectName("sectionTitle")
        history = QListWidget()
        history.setMinimumHeight(110)
        for h in issue["history"]:
            old = STATUS_NAMES.get(h["old_status"], "") if h["old_status"] else "—"
            text = f"{format_dt(h['changed_at'])}   {old} → {STATUS_NAMES[h['new_status']]}"
            if h["changed_by"]:
                text += f"   · {h['changed_by']}"
            if h["comment"]:
                text += f"\n      «{h['comment']}»"
            row = QListWidgetItem(text)
            row.setForeground(QColor(tm.status_color(h["new_status"])))
            history.addItem(row)

        self.message = MessageLabel()

        for w in (title,):
            self.layout_.addWidget(w)
        self.layout_.addLayout(chips)
        self.layout_.addWidget(card)
        self.layout_.addWidget(description)
        self.layout_.addWidget(history_title)
        self.layout_.addWidget(history, 1)
        self.layout_.addWidget(self.message)

        # Әкімшіге — мәртебені өзгерту панелі
        if self.api.is_admin:
            self.layout_.addWidget(self.build_status_panel())

        # Төменгі батырмалар
        buttons = QHBoxLayout()
        compare_btn = QPushButton("⚖ Нұсқаларды салыстыру")
        compare_btn.setObjectName("secondary")
        compare_btn.clicked.connect(self.compare)
        buttons.addWidget(compare_btn)
        can_edit = self.api.is_admin or issue["status"] == "new"
        if can_edit:
            edit_btn = QPushButton("✎ Өңдеу")
            edit_btn.setObjectName("secondary")
            edit_btn.clicked.connect(self.edit)
            buttons.addWidget(edit_btn)
        if self.api.is_admin:
            delete_btn = QPushButton("🗑 Жою")
            delete_btn.setObjectName("danger")
            delete_btn.clicked.connect(self.delete)
            buttons.addWidget(delete_btn)
        buttons.addStretch()
        close_btn = QPushButton("Жабу")
        close_btn.clicked.connect(self.accept)
        buttons.addWidget(close_btn)
        self.layout_.addLayout(buttons)

    def build_status_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("card")
        glow(panel, 0.6)
        box = QVBoxLayout(panel)
        box.setContentsMargins(16, 12, 16, 12)
        label = QLabel("Мәртебені өзгерту")
        label.setObjectName("sectionTitle")

        self.new_status = make_combo(STATUS_NAMES)
        set_combo_value(self.new_status, self.issue["status"])
        self.comment = make_input("Түсініктеме (міндетті емес)")
        self.cost = QDoubleSpinBox()
        self.cost.setRange(0, 10_000_000)
        self.cost.setDecimals(0)
        self.cost.setSuffix(" ₸")
        self.cost.setSingleStep(1000)
        self.cost.setMinimumWidth(130)
        self.cost.setMinimumHeight(36)
        if self.issue["repair_cost"] is not None:
            self.cost.setValue(float(self.issue["repair_cost"]))
        apply_btn = QPushButton("Сақтау")
        apply_btn.clicked.connect(self.change_status)

        row = QHBoxLayout()
        row.addWidget(self.new_status)
        row.addWidget(self.comment, 1)
        row.addWidget(self.cost)
        row.addWidget(apply_btn)
        box.addWidget(label)
        box.addLayout(row)
        return panel

    # ---------- Әрекеттер ----------

    def change_status(self):
        new_status = self.new_status.currentData()
        if new_status == self.issue["status"]:
            self.message.show_error("Жаңа мәртебені таңдаңыз")
            return
        cost = self.cost.value() or None
        try:
            self.api.change_status(self.issue_id, new_status,
                                   self.comment.text().strip() or None, cost)
        except ApiError as e:
            self.message.show_error(str(e))
            return
        self.modified = True
        self.reload()
        self.message.show_success(f"Мәртебе өзгертілді: {STATUS_NAMES[new_status]}")

    def compare(self):
        """Шешім қабылдау: жөндеу нұсқаларын SAW әдісімен салыстыру."""
        from ui.dialogs.decision_dialog import DecisionDialog
        try:
            dialog = DecisionDialog(self.api, self.issue, self)
        except ApiError as e:
            self.message.show_error(str(e))
            return
        dialog.exec()
        if dialog.modified:
            self.modified = True

    def edit(self):
        try:
            dialog = IssueFormDialog(self.api, self, self.issue)
        except ApiError as e:
            self.message.show_error(str(e))
            return
        if dialog.exec():
            self.modified = True
            self.reload()
            self.message.show_success("Өтінім сақталды")

    def delete(self):
        if not confirm(self, f"№{self.issue_id} өтінімді жоясыз ба? Бұл әрекетті қайтару мүмкін емес."):
            return
        try:
            self.api.delete_issue(self.issue_id)
        except ApiError as e:
            self.message.show_error(str(e))
            return
        self.modified = True
        self.accept()


def _clear_layout(layout):
    while layout.count():
        child = layout.takeAt(0)
        if child.widget():
            w = child.widget()
            w.setParent(None)
            w.deleteLater()
        elif child.layout():
            _clear_layout(child.layout())
