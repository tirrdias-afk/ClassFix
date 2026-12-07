"""Құпиясөзді өзгерту және «Құпиясөзді ұмыттыңыз ба?» (растау коды арқылы) терезелері."""
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QPushButton, QStackedWidget,
                               QVBoxLayout, QWidget)

from api_client import ApiClient, ApiError
from ui.theme import themed_text
from ui.widgets import MessageLabel, is_valid_email, make_input, mark_invalid

MIN_PASSWORD = 6
COMMON_PASSWORDS = {"123456", "1234567", "12345678", "123456789", "password", "qwerty",
                    "qwerty1", "qwerty123", "abc123", "111111", "000000", "password1",
                    "admin123", "123123", "1q2w3e", "1q2w3e4r", "classfix1"}


def password_problem(text: str) -> str | None:
    """Құпиясөздің әлсіздігін тексеру (сервердегі ереже сияқты)."""
    if len(text) < MIN_PASSWORD:
        return f"Құпиясөз кемінде {MIN_PASSWORD} таңбадан тұруы керек"
    if not any(ch.isalpha() for ch in text) or not any(ch.isdigit() for ch in text):
        return "Құпиясөзде кемінде бір әріп пен бір цифр болуы керек"
    if text.lower() in COMMON_PASSWORDS:
        return "Бұл құпиясөз тым оңай, басқасын таңдаңыз"
    return None


def _check_new_password(new, repeat) -> str | None:
    """Жаңа құпиясөзді тексеру. Қате болса — мәтінін қайтарады."""
    for f in (new, repeat):
        mark_invalid(f, False)
    if not new.text():
        mark_invalid(new, True)
        return "Жаңа құпиясөзді енгізіңіз"
    problem = password_problem(new.text())
    if problem:
        mark_invalid(new, True)
        return problem
    if new.text() != repeat.text():
        mark_invalid(repeat, True)
        return "Құпиясөздер сәйкес келмейді"
    return None


def _dialog_layout(dialog: QDialog, title: str) -> tuple[QVBoxLayout, MessageLabel]:
    dialog.setWindowTitle(title)
    dialog.setMinimumWidth(420)
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(26, 24, 26, 24)
    layout.setSpacing(12)
    heading = QLabel()
    heading.setObjectName("pageTitle")
    themed_text(heading, title, decorate=True)
    message = MessageLabel()
    layout.addWidget(heading)
    layout.addWidget(message)
    return layout, message


class ChangePasswordDialog(QDialog):
    """Профильден: ескі құпиясөз → жаңа құпиясөз (екі рет)."""

    def __init__(self, api: ApiClient, parent=None):
        super().__init__(parent)
        self.api = api
        layout, self.message = _dialog_layout(self, "Құпиясөзді өзгерту")
        self.old = make_input("Ескі құпиясөз", password=True)
        self.new = make_input(f"Жаңа құпиясөз (кемінде {MIN_PASSWORD} таңба)", password=True)
        self.repeat = make_input("Жаңа құпиясөзді қайталаңыз", password=True)
        self.repeat.returnPressed.connect(self.save)
        for w in (self.old, self.new, self.repeat):
            layout.addWidget(w)
        save = QPushButton("Сақтау")
        save.clicked.connect(self.save)
        cancel = QPushButton("Болдырмау")
        cancel.setObjectName("secondary")
        cancel.clicked.connect(self.reject)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(cancel)
        row.addWidget(save)
        layout.addLayout(row)

    def save(self):
        mark_invalid(self.old, not self.old.text())
        if not self.old.text():
            self.message.show_error("Ескі құпиясөзді енгізіңіз")
            return
        error = _check_new_password(self.new, self.repeat)
        if error:
            self.message.show_error(error)
            return
        try:
            self.api.change_password(self.old.text(), self.new.text())
        except ApiError as e:
            if "Ескі" in str(e):
                mark_invalid(self.old, True)
            self.message.show_error(str(e))
            return
        self.accept()


class ForgotPasswordDialog(QDialog):
    """1-қадам: пошта → код жіберу. 2-қадам: растау коды + жаңа құпиясөз."""

    def __init__(self, api: ApiClient, email: str = "", parent=None):
        super().__init__(parent)
        self.api = api
        self.done_email: str | None = None
        layout, self.message = _dialog_layout(self, "Құпиясөзді қалпына келтіру")

        self.steps = QStackedWidget()
        # --- 1-қадам ---
        step1 = QWidget()
        s1 = QVBoxLayout(step1)
        s1.setContentsMargins(0, 0, 0, 0)
        hint1 = QLabel("Тіркелген поштаңызды енгізіңіз — оған 6 таңбалы растау коды жіберіледі.")
        hint1.setObjectName("subtitle")
        hint1.setWordWrap(True)
        self.email = make_input("Электрондық пошта")
        self.email.setText(email)
        self.email.returnPressed.connect(self.send_code)
        self.send_btn = QPushButton("Код жіберу")
        self.send_btn.clicked.connect(self.send_code)
        for w in (hint1, self.email, self.send_btn):
            s1.addWidget(w)
        # --- 2-қадам ---
        step2 = QWidget()
        s2 = QVBoxLayout(step2)
        s2.setContentsMargins(0, 0, 0, 0)
        self.hint2 = QLabel()
        self.hint2.setObjectName("subtitle")
        self.hint2.setWordWrap(True)
        self.code = make_input("Растау коды (6 сан)")
        self.code.setMaxLength(6)
        self.new = make_input(f"Жаңа құпиясөз (кемінде {MIN_PASSWORD} таңба)", password=True)
        self.repeat = make_input("Жаңа құпиясөзді қайталаңыз", password=True)
        self.repeat.returnPressed.connect(self.reset)
        reset_btn = QPushButton("Құпиясөзді жаңарту")
        reset_btn.clicked.connect(self.reset)
        again = QPushButton("Кодты қайта жіберу")
        again.setObjectName("link")
        again.clicked.connect(self.send_code)
        for w in (self.hint2, self.code, self.new, self.repeat, reset_btn, again):
            s2.addWidget(w)

        self.steps.addWidget(step1)
        self.steps.addWidget(step2)
        layout.addWidget(self.steps)

    def send_code(self):
        email = self.email.text().strip()
        mark_invalid(self.email, not is_valid_email(email))
        if not is_valid_email(email):
            self.message.show_error("Электрондық поштаны дұрыс енгізіңіз")
            return
        self.send_btn.setEnabled(False)
        try:
            result = self.api.forgot_password(email)
        except ApiError as e:
            self.message.show_error(str(e))
            return
        finally:
            self.send_btn.setEnabled(True)
        text = f"Код {email} поштасына жіберілді. Ол 10 минут жарамды."
        if result.get("delivery") == "outbox":
            text += ("\n(Әзірлеу режимі: SMTP бапталмаған, сондықтан хат "
                     "backend\\outbox папкасына .eml файл болып сақталды — кодты сол жерден қараңыз.)")
        self.hint2.setText(text)
        self.message.show_success("Растау коды жіберілді")
        self.steps.setCurrentIndex(1)
        self.code.setFocus()

    def reset(self):
        code = self.code.text().strip()
        ok = code.isdigit() and len(code) == 6
        mark_invalid(self.code, not ok)
        if not ok:
            self.message.show_error("Растау коды 6 саннан тұрады")
            return
        error = _check_new_password(self.new, self.repeat)
        if error:
            self.message.show_error(error)
            return
        try:
            self.api.reset_password(self.email.text().strip(), code, self.new.text())
        except ApiError as e:
            mark_invalid(self.code, "Код" in str(e))
            self.message.show_error(str(e))
            return
        self.done_email = self.email.text().strip()
        self.accept()
