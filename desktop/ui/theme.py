"""Тақырыптар жүйесі.

Әр тақырып тек түс емес — толық стиль:
  • қаріптер (мәтін және тақырып үшін бөлек)
  • бұрыштардың дөңгелектігі, жиектердің қалыңдығы мен түрі
  • батырма түрі: solid / outline / bevel (Minecraft блогы) / gradient / cartoon
  • карточка түрі: plain / accent_left / double / bottom / dashed
  • тақырып жазылуы (БАС ӘРІП, «> {}_», «✿ {} ✿»...) және мәзір белгішелері
  • фондағы сурет (ui/decor.py)
Әр тақырып екі режимде: «Қара» (dark) және «Ақ» (light).
"""
import weakref
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QObject, QSettings, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase
from PySide6.QtWidgets import QApplication, QGraphicsDropShadowEffect, QWidget

from i18n import tr, translator


@dataclass(frozen=True)
class Theme:
    key: str
    name: str
    emoji: str
    tagline: str
    primary: str                       # негізгі неон түс
    accent: str                        # екінші түс
    dark_bg: str                       # қара режимдегі фон
    light_bg: str = ""                 # ақ режимдегі фон (бос болса — автоматты)
    body_font: tuple = ("Segoe UI",)   # мәтін қаріпі (бірінші табылғаны алынады)
    title_font: tuple = ("Segoe UI",)  # тақырып қаріпі
    body_size: int = 14
    title_size: int = 24
    header_size: int = 13              # кесте бағандарының тақырыбы
    radius: int = 14                   # карточкалар
    control_radius: int = 8            # батырмалар мен өрістер
    border: int = 1
    button: str = "solid"              # solid | outline | bevel | gradient | cartoon
    card: str = "plain"                # plain | accent_left | double | bottom | dashed
    upper: bool = False                # тақырыптар БАС ӘРІППЕН
    spacing: float = 0                 # тақырып әріптерінің арасы (px)
    title_fmt: str = "{}"
    nav_icons: tuple = ("📋", "🏫", "🎨")
    glass: float = 0.80                # карточкалардың мөлдірлігі (1 = мөлдір емес)


THEMES: list[Theme] = [
    Theme("neon", "Неон", "⚡", "Классикалық неон жарық",
          "#00E5FF", "#FF2BD6", "#07070D",
          title_font=("Exo 2",), nav_icons=("⚡", "🏢", "🎛")),
    Theme("minecraft", "Minecraft", "⛏", "Блоктардан тұрған әлем",
          "#5BE33B", "#B97A3A", "#15110D", light_bg="#BFE3FF",
          body_font=("Cascadia Mono", "Consolas"), title_font=("Press Start 2P",),
          body_size=13, title_size=17, header_size=9, radius=0, control_radius=0, border=3,
          button="bevel", card="plain", nav_icons=("⛏", "🧱", "🎨"), glass=0.86),
    Theme("anime", "Аниме", "🌸", "Сакура гүлдеген кез",
          "#FF5FCB", "#8C7BFF", "#160B1C", light_bg="#FFF0F8",
          body_font=("Comfortaa",), title_font=("Comfortaa",), body_size=13, title_size=24,
          radius=24, control_radius=20, border=2, button="gradient", title_fmt="✿ {} ✿",
          nav_icons=("🌸", "🏯", "🎀"), glass=0.76),
    Theme("assassin", "Ассасин", "🗡", "Ештеңе ақиқат емес — бәріне рұқсат",
          "#E3121B", "#ECECEC", "#0A0A0B", light_bg="#F2EFEA",
          body_font=("Palatino Linotype", "Cambria"), title_font=("Trajan Pro 3", "Palatino Linotype"),
          title_size=22, radius=0, control_radius=0, button="solid", card="accent_left",
          upper=True, spacing=3, nav_icons=("🗡", "🏛", "🦅")),
    Theme("witcher", "Ведьмак", "🐺", "Ақ Қасқырдың жолы",
          "#D8A93B", "#9FB3C2", "#100D09", light_bg="#EFE4CC",
          body_font=("Palatino Linotype", "Cambria"), title_font=("Cormorant SC", "Palatino Linotype"),
          title_size=30, header_size=15, radius=3, control_radius=3, border=2, button="gradient",
          card="double", title_fmt="⚔ {} ⚔", nav_icons=("📜", "🏰", "🐺")),
    Theme("cyberpunk", "Киберпанк", "🤖", "Түнгі неон қала, 2077",
          "#FCEE0A", "#00F0FF", "#0A0A06", light_bg="#FFFBE0",
          body_font=("Bahnschrift",), title_font=("Exo 2", "Bahnschrift"),
          title_size=26, radius=0, control_radius=0, border=2, button="solid", card="bottom",
          upper=True, spacing=2, title_fmt="// {}", nav_icons=("⚠", "🏙", "🦾")),
    Theme("matrix", "Матрица", "💊", "Ақ қоянның соңынан ер",
          "#00FF41", "#9DFFB5", "#000400", light_bg="#E9FFEE",
          body_font=("Cascadia Mono", "Consolas"), title_font=("Cascadia Code", "Consolas"),
          body_size=13, title_size=22, radius=0, control_radius=0, button="outline", card="dashed",
          title_fmt="> {}_", nav_icons=("📟", "🖥", "🐇"), glass=0.82),
    Theme("naruto", "Наруто", "🍥", "Ниндзя жолынан тайма!",
          "#FF8A00", "#2F80FF", "#140B03", light_bg="#FFF3E0",
          body_font=("Segoe UI Semibold", "Segoe UI"), title_font=("Rubik Mono One",),
          title_size=22, radius=12, control_radius=10, border=2, button="cartoon",
          nav_icons=("🍥", "🏯", "🦊")),
    Theme("starwars", "Жұлдызды соғыстар", "🌌", "Күш сенімен бірге болсын",
          "#3DA9FF", "#FF3B3B", "#02040A", light_bg="#F6E9D2",
          body_font=("Segoe UI Light", "Segoe UI"), title_font=("Exo 2",),
          title_size=24, radius=4, control_radius=22, button="outline", upper=True, spacing=5,
          nav_icons=("🌌", "🛰", "⚔"), glass=0.76),
    Theme("synthwave", "Синтвейв", "🌇", "80-жылдардың ретро түні",
          "#FF3EA5", "#FFB400", "#12051F", light_bg="#FFE9F6",
          body_font=("Exo 2",), title_font=("Exo 2",), title_size=26, radius=8, control_radius=6,
          border=2, button="gradient", card="bottom", upper=True, spacing=3,
          nav_icons=("🌇", "📼", "🕹"), glass=0.76),
    Theme("vicecity", "Вайс-Сити", "🌴", "Майами түндері",
          "#FF4FA3", "#25E6D5", "#0D0A1A", light_bg="#FFF1F7",
          body_font=("Segoe UI",), title_font=("Pacifico",), title_size=28, radius=16,
          control_radius=14, button="gradient", nav_icons=("🌴", "🏖", "🕶"), glass=0.76),
    Theme("space", "Ғарыш", "🚀", "Жұлдыздар арасында",
          "#A07CFF", "#3DFFD8", "#04030C", light_bg="#EEF0FF",
          body_font=("Segoe UI Light", "Segoe UI"), title_font=("Exo 2",), title_size=24,
          radius=20, control_radius=20, button="gradient", upper=True, spacing=4,
          nav_icons=("🚀", "🛸", "🪐"), glass=0.66),
]
THEMES_BY_KEY = {t.key: t for t in THEMES}
MODES = {"dark": "Қара", "light": "Ақ"}

FONTS_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"


def load_fonts():
    """assets/fonts ішіндегі қаріптерді қосымшаға тіркеу (QApplication жасалғаннан кейін)."""
    if FONTS_DIR.exists():
        for path in FONTS_DIR.glob("*.[ot]tf"):
            QFontDatabase.addApplicationFont(str(path))


def pick_font(candidates: tuple) -> str:
    """Тізімдегі бірінші бар қаріпті таңдау."""
    families = set(QFontDatabase.families()) if QApplication.instance() else set()
    for name in candidates:
        if name in families:
            return name
    return "Segoe UI"


# ---------- Түстермен жұмыс ----------

def _rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _hex(r: float, g: float, b: float) -> str:
    return "#{:02X}{:02X}{:02X}".format(*(max(0, min(255, round(c))) for c in (r, g, b)))


def mix(a: str, b: str, t: float) -> str:
    """Екі түсті араластыру: t=0 → a, t=1 → b."""
    ra, ga, ba = _rgb(a)
    rb, gb, bb = _rgb(b)
    return _hex(ra + (rb - ra) * t, ga + (gb - ga) * t, ba + (bb - ba) * t)


def luminance(color: str) -> float:
    r, g, b = (c / 255 for c in _rgb(color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def rgba(color: str, alpha: float) -> str:
    r, g, b = _rgb(color)
    return f"rgba({r}, {g}, {b}, {int(alpha * 255)})"


def build_palette(theme: Theme, mode: str) -> dict:
    """Тақырып пен режимнен нақты түстер жиынын жасайды."""
    p = theme.primary
    if mode == "dark":
        bg = theme.dark_bg
        pal = {
            "bg": bg,
            "surface": mix(bg, p, 0.07),
            "surface2": mix(bg, p, 0.14),
            "text": "#F3F5FA",
            "muted": mix("#9AA3B5", p, 0.18),
            "border": mix(bg, p, 0.45),
            "link": p,
            "success": "#2BF5A3",
            "warning": "#FFC23D",
            "danger": "#FF3B6B",
        }
    else:
        bg = theme.light_bg or mix("#FFFFFF", p, 0.06)
        pal = {
            "bg": bg,
            "surface": mix("#FFFFFF", bg, 0.25),
            "surface2": mix("#FFFFFF", p, 0.10),
            "text": "#15131C",
            "muted": "#5D6475",
            "border": mix("#FFFFFF", p, 0.60),
            # ақ фонда ашық неон мәтін көрінбейді — қоюлатамыз
            "link": mix(p, "#000000", 0.45) if luminance(p) > 0.5 else p,
            "success": "#0E9F6E",
            "warning": "#C27C00",
            "danger": "#D7143F",
        }
    pal["primary"] = p
    pal["accent"] = theme.accent
    pal["on_primary"] = "#0A0A0F" if luminance(p) > 0.45 else "#FFFFFF"
    pal["mode"] = mode
    pal["body_font"] = pick_font(theme.body_font)
    pal["title_font"] = pick_font(theme.title_font)
    return pal


# ---------- QSS стилі ----------

def _button_qss(t: Theme, c: dict) -> str:
    """Негізгі батырманың стилі — тақырыптың батырма түріне қарай."""
    p, r = c["primary"], t.control_radius
    if t.button == "outline":
        return f"""
QPushButton {{ background: transparent; color: {c['link']}; border: {max(t.border, 1)}px solid {p};
    border-radius: {r}px; padding: 9px 18px; font-weight: 700; }}
QPushButton:hover {{ background: {rgba(p, 0.16)}; }}
QPushButton:pressed {{ background: {rgba(p, 0.30)}; }}"""
    if t.button == "bevel":  # Minecraft: көлемді тас батырма
        light, dark = mix(p, "#FFFFFF", 0.45), mix(p, "#000000", 0.55)
        return f"""
QPushButton {{ background: {mix(p, '#000000', 0.15)}; color: #FFFFFF; border: 3px solid;
    border-top-color: {light}; border-left-color: {light};
    border-bottom-color: {dark}; border-right-color: {dark};
    border-radius: 0; padding: 8px 14px; font-family: "{c['title_font']}"; font-size: 10px; }}
QPushButton:hover {{ background: {p}; color: #0A0A0A; }}
QPushButton:pressed {{ border-top-color: {dark}; border-left-color: {dark};
    border-bottom-color: {light}; border-right-color: {light}; }}"""
    if t.button == "gradient":
        a = c["accent"]
        return f"""
QPushButton {{ color: {c['on_primary']}; border: none; border-radius: {r}px; padding: 10px 18px;
    font-weight: 700;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {p}, stop:1 {a}); }}
QPushButton:hover {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
    stop:0 {mix(p, '#FFFFFF', 0.2)}, stop:1 {mix(a, '#FFFFFF', 0.2)}); }}
QPushButton:pressed {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {a}, stop:1 {p}); }}"""
    if t.button == "cartoon":  # Наруто: қалың қара контур, «басылатын» батырма
        ink = "#1A1208" if c["mode"] == "dark" else "#2A1A08"
        return f"""
QPushButton {{ background: {p}; color: {c['on_primary']}; border: 2px solid {ink};
    border-bottom: 5px solid {ink}; border-radius: {r}px; padding: 8px 16px; font-weight: 800; }}
QPushButton:hover {{ background: {mix(p, '#FFFFFF', 0.15)}; }}
QPushButton:pressed {{ border-bottom: 2px solid {ink}; padding-top: 11px; }}"""
    # solid
    return f"""
QPushButton {{ background: {p}; color: {c['on_primary']}; border: 1px solid {p};
    border-radius: {r}px; padding: 9px 18px; font-weight: 700; }}
QPushButton:hover {{ background: {mix(p, '#FFFFFF', 0.18)}; }}
QPushButton:pressed {{ background: {mix(p, '#000000', 0.2)}; }}"""


def _card_qss(t: Theme, c: dict, selector: str) -> str:
    surface = rgba(c["surface"], t.glass)
    base = f"background: {surface}; border-radius: {t.radius}px;"
    b, p = c["border"], c["primary"]
    if t.card == "accent_left":
        return f"{selector} {{ {base} border: 1px solid {b}; border-left: 4px solid {p}; }}"
    if t.card == "double":
        return f"{selector} {{ {base} border: 4px double {mix(b, p, 0.6)}; }}"
    if t.card == "bottom":
        return f"{selector} {{ {base} border: 1px solid {b}; border-bottom: 3px solid {p}; }}"
    if t.card == "dashed":
        return f"{selector} {{ {base} border: 1px dashed {p}; }}"
    if t.button == "bevel":  # Minecraft карточкасы — қараңғы «инвентарь» ұяшығы
        return (f"{selector} {{ {base} border: 3px solid; border-top-color: {mix(c['bg'], '#000000', 0.5)};"
                f" border-left-color: {mix(c['bg'], '#000000', 0.5)};"
                f" border-bottom-color: {mix(c['surface2'], '#FFFFFF', 0.25)};"
                f" border-right-color: {mix(c['surface2'], '#FFFFFF', 0.25)}; }}")
    return f"{selector} {{ {base} border: {t.border}px solid {b}; }}"


def build_qss(t: Theme, c: dict) -> str:
    r, cr = t.radius, t.control_radius
    field_border = f"{t.border if t.button == 'bevel' else 1}px solid {c['border']}"
    return f"""
* {{ font-family: "{c['body_font']}"; font-size: {t.body_size}px; }}
QWidget {{ color: {c['text']}; background: transparent; }}
QMainWindow, QDialog, QMessageBox {{ background: {c['bg']}; }}
QToolTip {{ background: {c['surface2']}; color: {c['text']}; border: 1px solid {c['primary']}; padding: 4px; }}

{_card_qss(t, c, "QFrame#card")}
{_card_qss(t, c, "QFrame#statCard")}
QFrame#sidebar {{ background: {rgba(c['surface'], min(1, t.glass + 0.05))}; border-right: {t.border}px solid {c['border']}; }}

QLabel {{ background: transparent; }}
QLabel#title, QLabel#pageTitle, QLabel#logo {{
    font-family: "{c['title_font']}"; font-size: {t.title_size}px; color: {c['link']}; font-weight: 700; }}
QLabel#logo {{ font-size: {max(14, t.title_size - 4)}px; }}
QLabel#subtitle {{ color: {c['muted']}; }}
QLabel#statValue {{ font-family: "{c['title_font']}"; font-size: {t.title_size + 2}px; font-weight: 800; }}
QLabel#statLabel {{ color: {c['muted']}; font-size: 12px; }}
QLabel#sectionTitle {{ font-family: "{c['title_font']}"; font-size: {max(11, t.header_size + 2)}px;
    font-weight: 700; color: {c['link']}; }}
QLabel#error {{ color: {c['danger']}; background: {rgba(c['danger'], 0.12)};
    border: 1px solid {rgba(c['danger'], 0.5)}; border-radius: {cr}px; }}
QLabel#success {{ color: {c['success']}; background: {rgba(c['success'], 0.12)};
    border: 1px solid {rgba(c['success'], 0.5)}; border-radius: {cr}px; }}

QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit {{
    background: {rgba(c['surface2'], max(t.glass, 0.9))}; border: {field_border};
    border-radius: {cr}px; padding: 7px 10px;
    selection-background-color: {c['primary']}; selection-color: {c['on_primary']}; }}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus,
QSpinBox:focus, QDoubleSpinBox:focus, QDateEdit:focus {{ border: {max(t.border, 1)}px solid {c['primary']}; }}
QLineEdit[invalid="true"], QComboBox[invalid="true"], QTextEdit[invalid="true"] {{ border: 2px solid {c['danger']}; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox QAbstractItemView, QComboBox QFrame {{ background: {c['surface']}; border: 1px solid {c['primary']};
    selection-background-color: {c['primary']}; selection-color: {c['on_primary']}; outline: none; }}
QCalendarWidget, QCalendarWidget QWidget {{ background: {c['surface']}; }}
QMenu {{ background: {c['surface']}; border: 1px solid {c['primary']}; }}

{_button_qss(t, c)}
QPushButton:disabled {{ background: {c['surface2']}; color: {c['muted']}; border-color: {c['border']}; }}
QPushButton#secondary {{ background: transparent; color: {c['link']}; border: {max(1, min(t.border, 2))}px solid {c['primary']};
    border-radius: {cr}px; padding: 9px 14px; }}
QPushButton#secondary:hover {{ background: {rgba(c['primary'], 0.14)}; }}
QPushButton#secondary:checked {{ background: {c['primary']}; color: {c['on_primary']}; }}
QPushButton#secondary:disabled {{ color: {c['muted']}; border-color: {c['border']}; background: transparent; }}
QRadioButton, QCheckBox {{ background: transparent; spacing: 6px; }}
QPushButton#link {{ background: transparent; color: {c['link']}; border: none; font-weight: 400; padding: 4px;
    font-family: "{c['body_font']}"; font-size: {t.body_size}px; }}
QPushButton#link:hover {{ text-decoration: underline; }}
QPushButton#danger {{ background: {c['danger']}; border: 1px solid {c['danger']}; color: white;
    border-radius: {cr}px; padding: 9px 14px; }}
QPushButton#danger:hover {{ background: {mix(c['danger'], '#FFFFFF', 0.15)}; }}

QPushButton#nav {{ background: transparent; color: {c['muted']}; border: none; border-left: 4px solid transparent;
    border-radius: 0; padding: 12px 18px; text-align: left; font-weight: 600;
    font-family: "{c['body_font']}"; font-size: {t.body_size}px; }}
QPushButton#nav:hover {{ color: {c['text']}; background: {rgba(c['primary'], 0.10)}; }}
QPushButton#nav:checked {{ color: {c['link']}; background: {rgba(c['primary'], 0.18)}; border-left: 4px solid {c['primary']}; }}

QTableWidget, QTableView, QListWidget {{
    background: {rgba(c['surface'], t.glass)}; alternate-background-color: {rgba(c['surface2'], t.glass)};
    border: {field_border}; border-radius: {min(r, 14)}px; gridline-color: transparent;
    selection-background-color: {rgba(c['primary'], 0.32)}; selection-color: {c['text']}; outline: none; }}
QTableWidget::item, QListWidget::item {{ padding: 6px; border: none; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: {rgba(c['surface2'], 0.95)}; color: {c['link']}; border: none;
    border-bottom: 2px solid {c['primary']}; padding: 8px;
    font-family: "{c['title_font']}"; font-size: {t.header_size}px; font-weight: 700; }}
QTableCornerButton::section {{ background: {c['surface2']}; border: none; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {c['border']}; border-radius: {min(cr, 4)}px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {c['primary']}; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {c['border']}; border-radius: {min(cr, 4)}px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QSplitter::handle {{ background: transparent; }}
QCheckBox::indicator {{ width: 16px; height: 16px; }}
"""


# ---------- Неон жарқылы (glow) ----------

_glowing = weakref.WeakSet()


def glow(widget: QWidget, strength: float = 1.0) -> QWidget:
    """Виджетке неон жарқылын қосады. Тақырып ауысса, түсі де өзгереді."""
    effect = QGraphicsDropShadowEffect(widget)
    effect.setOffset(0, 0)
    widget.setGraphicsEffect(effect)
    widget.setProperty("glowStrength", strength)
    _glowing.add(widget)
    _update_glow(widget)
    return widget


def _update_glow(widget: QWidget):
    try:
        effect = widget.graphicsEffect()
    except RuntimeError:  # виджет жойылған
        return
    if not isinstance(effect, QGraphicsDropShadowEffect):
        return
    pal, th = theme_manager.palette, theme_manager.theme
    strength = widget.property("glowStrength") or 1.0
    if th.button == "bevel":  # Minecraft — жарқыл емес, қатты қара көлеңке
        effect.setColor(QColor(0, 0, 0, 160))
        effect.setBlurRadius(0)
        effect.setOffset(4, 4)
        return
    effect.setOffset(0, 0)
    color = QColor(pal["primary"])
    color.setAlpha(int((150 if pal["mode"] == "dark" else 90) * min(strength, 1.5)))
    effect.setColor(color)
    effect.setBlurRadius(28 * strength)


# ---------- Тақырыпқа тәуелді мәтіндер ----------

_texts = weakref.WeakKeyDictionary()  # виджет → (бастапқы мәтін, безендіру керек пе)


def _reapply_texts(_lang=None):
    """Тіл ауысқанда тақырыпқа сай безендірілген мәтіндерді қайта жазу."""
    for w in list(_texts.keys()):
        _apply_text(w)


translator.changed.connect(_reapply_texts)


def themed_text(widget, text: str, decorate: bool = False):
    """Виджет мәтінін тақырыпқа сай көрсету: БАС ӘРІП, «> {}_» үлгісі, әріп аралығы.
    Тақырып ауысқанда автоматты жаңарады."""
    _texts[widget] = (text, decorate)
    _apply_text(widget)
    return widget


def _apply_text(widget):
    try:
        text, decorate = _texts[widget]
        text = tr(text)  # таңдалған тілге аударамыз
        th = theme_manager.theme
        if th.upper:
            text = text.upper()
        if decorate:
            text = th.title_fmt.format(text)
        widget.setText(text)
        if decorate:
            font = widget.font()
            font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, th.spacing)
            widget.setFont(font)
    except (RuntimeError, KeyError):
        pass


# ---------- Тақырып менеджері ----------

class ThemeManager(QObject):
    """Ағымдағы тақырыпты сақтайды және бүкіл қосымшаға қолданады."""

    changed = Signal()

    def __init__(self):
        super().__init__()
        self.settings = QSettings("ClassFix", "Desktop")
        self.theme = THEMES_BY_KEY.get(self.settings.value("theme", "neon"), THEMES[0])
        mode = self.settings.value("mode", "dark")
        self.mode = mode if mode in MODES else "dark"
        # Фон анимациясы (әлсіз компьютерде өшіруге болады)
        self.animate = self.settings.value("animate", True, type=bool)
        self.palette = build_palette(self.theme, self.mode)

    def set_animate(self, on: bool):
        self.animate = on
        self.settings.setValue("animate", on)
        self.changed.emit()

    def set_theme(self, key: str | None = None, mode: str | None = None):
        if key:
            self.theme = THEMES_BY_KEY[key]
            self.settings.setValue("theme", key)
        if mode:
            self.mode = mode
            self.settings.setValue("mode", mode)
        self.apply()

    def apply(self):
        self.palette = build_palette(self.theme, self.mode)
        app = QApplication.instance()
        if app:
            app.setStyleSheet(build_qss(self.theme, self.palette))
        for widget in list(_glowing):
            _update_glow(widget)
        for widget in list(_texts.keys()):
            _apply_text(widget)
        self.changed.emit()

    def status_color(self, status: str) -> str:
        p = self.palette
        return {"new": p["accent"] if self.mode == "dark" else p["link"],
                "in_progress": p["warning"], "resolved": p["success"],
                "rejected": p["muted"]}.get(status, p["text"])

    def priority_color(self, priority: str) -> str:
        p = self.palette
        return {"low": p["muted"], "medium": p["text"],
                "high": p["warning"], "critical": p["danger"]}.get(priority, p["text"])


theme_manager = ThemeManager()
