"""Бірнеше терезеде қолданылатын ортақ виджеттер мен функциялар."""
import re
from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFrame, QHeaderView, QLabel,
                               QLineEdit, QMessageBox, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from ui.theme import glow, theme_manager

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def is_valid_email(email: str) -> bool:
    return bool(EMAIL_RE.match(email))


def make_input(placeholder: str, password: bool = False) -> QLineEdit:
    """Енгізу өрісін жасау."""
    field = QLineEdit()
    field.setPlaceholderText(placeholder)
    if password:
        field.setEchoMode(QLineEdit.EchoMode.Password)
    return field


def make_combo(options: dict, first: str | None = None) -> QComboBox:
    """Ашылмалы тізім. options = {мән: көрінетін мәтін}. first — «Барлығы» сияқты бос нұсқа."""
    combo = QComboBox()
    if first is not None:
        combo.addItem(first, None)
    for value, text in options.items():
        combo.addItem(text, value)
    return combo


def make_lang_combo() -> QComboBox:
    """Тіл таңдау тізімі: қазақша / орысша / ағылшынша."""
    from i18n import LANGUAGES, translator
    combo = QComboBox()
    for code, name in LANGUAGES.items():
        combo.addItem(f"🌐  {name}", code)
    set_combo_value(combo, translator.lang)
    combo.currentIndexChanged.connect(lambda _i: translator.set_language(combo.currentData()))
    translator.changed.connect(lambda lang: (combo.blockSignals(True), set_combo_value(combo, lang),
                                             combo.blockSignals(False)))
    combo.setToolTip("Тіл / Язык / Language")
    return combo


def set_combo_value(combo: QComboBox, value):
    index = combo.findData(value)
    if index >= 0:
        combo.setCurrentIndex(index)


def mark_invalid(field: QWidget, invalid: bool):
    """Өрісті қызыл жиекпен белгілеу (қате болса)."""
    field.setProperty("invalid", invalid)
    field.style().unpolish(field)
    field.style().polish(field)


def format_dt(value: str | None) -> str:
    """ISO уақытты «26.11.2026 14:05» түріне келтіру."""
    if not value:
        return "—"
    try:
        return datetime.fromisoformat(value).astimezone().strftime("%d.%m.%Y %H:%M")
    except ValueError:
        return value


def table_item(text, color: str | None = None, data=None, bold: bool = False) -> QTableWidgetItem:
    """Кестеге ұяшық жасау (өзгертуге болмайтын)."""
    item = QTableWidgetItem("" if text is None else str(text))
    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
    if color:
        item.setForeground(QColor(color))
    if bold:
        font = item.font()
        font.setBold(True)
        item.setFont(font)
    if data is not None:
        item.setData(Qt.ItemDataRole.UserRole, data)
    return item


def make_table(headers: list[str], stretch_column: int = 1) -> QTableWidget:
    """Деректерді көрсетуге арналған кесте (тек оқу, жолмен таңдау)."""
    table = QTableWidget(0, len(headers))

    def set_headers():
        # Кейбір тақырыптарда (Ассасин, Киберпанк...) баған атаулары БАС ӘРІППЕН
        upper = theme_manager.theme.upper
        try:
            table.setHorizontalHeaderLabels([h.upper() if upper else h for h in headers])
        except RuntimeError:  # кесте жойылған
            pass

    set_headers()
    theme_manager.changed.connect(set_headers)
    table.verticalHeader().setVisible(False)
    table.setAlternatingRowColors(True)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setShowGrid(False)
    table.verticalHeader().setDefaultSectionSize(38)
    header = table.horizontalHeader()
    header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    header.setSectionResizeMode(stretch_column, QHeaderView.ResizeMode.Stretch)
    return table


def selected_data(table: QTableWidget):
    """Кестеде таңдалған жолдың бірінші ұяшығындағы деректі (id) қайтарады."""
    row = table.currentRow()
    if row < 0:
        return None
    item = table.item(row, 0)
    return item.data(Qt.ItemDataRole.UserRole) if item else None


def show_error(parent, text: str):
    QMessageBox.warning(parent, "Қате", text)


def show_info(parent, text: str):
    QMessageBox.information(parent, "ClassFix", text)


def confirm(parent, text: str) -> bool:
    answer = QMessageBox.question(parent, "Растау", text,
                                  QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                  QMessageBox.StandardButton.No)
    return answer == QMessageBox.StandardButton.Yes


class MessageLabel(QLabel):
    """Қате немесе сәттілік туралы хабарлама көрсететін жолақ."""

    def __init__(self):
        super().__init__()
        self.setWordWrap(True)
        self.setMargin(8)  # мәтін мен жиек арасындағы шегініс
        self.hide()

    def show_error(self, text: str):
        self._show(text, "error")

    def show_success(self, text: str):
        self._show(text, "success")

    def _show(self, text: str, kind: str):
        self.setObjectName(kind)
        self.setText(text)
        self.style().unpolish(self)
        self.style().polish(self)
        self.show()


class CenteredCard(QWidget):
    """Экран ортасындағы карточка (кіру/тіркелу). Артында — терезенің қозғалатын фоны."""

    def __init__(self, width: int = 420):
        super().__init__()
        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.card = QFrame()
        self.card.setObjectName("card")
        self.card.setFixedWidth(width)
        glow(self.card, 1.2)
        self.layout_ = QVBoxLayout(self.card)
        self.layout_.setContentsMargins(32, 32, 32, 32)
        self.layout_.setSpacing(12)
        outer.addWidget(self.card)
