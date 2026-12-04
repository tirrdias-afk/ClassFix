"""Тақырыптар беті: 12 тақырып (әрқайсысының өз суреті мен қаріпі) + Ақ/Қара режим."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QPushButton, QScrollArea, QVBoxLayout, QWidget)

from ui.decor import SceneWidget
from ui.theme import MODES, THEMES, build_palette, pick_font, theme_manager, themed_text


class ThemeCard(SceneWidget):
    """Бір тақырыптың алдын ала көрінісі: өз суреті, өз қаріпі. Басқанда — қосылады."""

    clicked = Signal(str)

    def __init__(self, theme):
        super().__init__(animated=False, fade=0.30, theme_key=theme.key)
        self.theme = theme
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(170)

        self.emoji = QLabel(theme.emoji)
        self.name = QLabel()
        self.tagline = QLabel(theme.tagline)
        self.tagline.setWordWrap(True)

        top = QHBoxLayout()
        top.addWidget(self.emoji)
        top.addStretch()
        box = QVBoxLayout(self)
        box.setContentsMargins(18, 14, 18, 14)
        box.addLayout(top)
        box.addStretch()
        box.addWidget(self.name)
        box.addWidget(self.tagline)

    def paint(self, mode: str, selected: bool):
        """Жазуларды тақырыптың өз түсі мен қаріпімен безендіру."""
        p = build_palette(self.theme, mode)
        self.selected = selected
        title_font = pick_font(self.theme.title_font)
        body_font = pick_font(self.theme.body_font)
        size = min(self.theme.title_size, 22) if title_font != "Press Start 2P" else 13
        name = self.theme.name.upper() if self.theme.upper else self.theme.name
        self.name.setText(("✔ " if selected else "") + name)
        self.emoji.setStyleSheet("font-size: 30px; background: transparent;")
        self.name.setStyleSheet(f"color: {p['link']}; font-family: '{title_font}'; font-size: {size}px;"
                                f" font-weight: 700; background: transparent;")
        self.tagline.setStyleSheet(f"color: {p['text']}; font-family: '{body_font}'; font-size: 12px;"
                                   f" background: transparent;")
        self.update()

    def mousePressEvent(self, event):
        self.clicked.emit(self.theme.key)


class ThemesPage(QWidget):
    def __init__(self):
        super().__init__()
        heading = QLabel()
        heading.setObjectName("pageTitle")
        themed_text(heading, "Тақырыптар", decorate=True)
        sub = QLabel("Әр тақырыптың өз қаріпі, батырмалары, жиектері және фондағы суреті бар")
        sub.setObjectName("subtitle")

        # --- Ақ / Қара режим ---
        self.mode_group = QButtonGroup(self)
        mode_row = QHBoxLayout()
        mode_label = QLabel("Режим:")
        mode_label.setObjectName("sectionTitle")
        mode_row.addWidget(mode_label)
        self.mode_buttons = {}
        for key, icon in (("dark", "🌙"), ("light", "☀")):
            btn = QPushButton(f"{icon}  {MODES[key]}")
            btn.setObjectName("secondary")
            btn.setCheckable(True)
            btn.setFixedWidth(140)
            btn.clicked.connect(lambda _=False, k=key: theme_manager.set_theme(mode=k))
            self.mode_group.addButton(btn)
            self.mode_buttons[key] = btn
            mode_row.addWidget(btn)
        mode_row.addSpacing(24)
        # Фон анимациясын қосу/өшіру
        self.anim_btn = QPushButton()
        self.anim_btn.setObjectName("secondary")
        self.anim_btn.setCheckable(True)
        self.anim_btn.setFixedWidth(190)
        self.anim_btn.clicked.connect(lambda on: theme_manager.set_animate(on))
        mode_row.addWidget(self.anim_btn)
        mode_row.addStretch()

        # --- Тақырыптар торы ---
        grid_widget = QWidget()
        grid = QGridLayout(grid_widget)
        grid.setSpacing(16)
        self.cards = []
        for i, theme in enumerate(THEMES):
            card = ThemeCard(theme)
            card.clicked.connect(lambda key: theme_manager.set_theme(key=key))
            grid.addWidget(card, i // 3, i % 3)
            self.cards.append(card)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(grid_widget)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)
        layout.addWidget(heading)
        layout.addWidget(sub)
        layout.addLayout(mode_row)
        layout.addWidget(scroll, 1)

        theme_manager.changed.connect(self.render)
        self.render()

    def on_show(self):
        self.render()

    def render(self):
        mode = theme_manager.mode
        for key, btn in self.mode_buttons.items():
            btn.setChecked(key == mode)
        self.anim_btn.setChecked(theme_manager.animate)
        self.anim_btn.setText("✨  Анимация: қосулы" if theme_manager.animate else "⏸  Анимация: өшірулі")
        for card in self.cards:
            card.paint(mode, card.theme.key == theme_manager.theme.key)
