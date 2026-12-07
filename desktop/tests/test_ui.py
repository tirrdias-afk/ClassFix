"""Интерфейс тесттері: терезелер, батырмалар, ауысулар, хабарламалар, тақырыптар."""
import pytest

from ui.theme import MODES, THEMES, build_palette, luminance, theme_manager


@pytest.fixture
def app_window(qapp, api):
    from main import App
    window = App()
    window.api = api
    for page in (window.login_page, window.register_page):
        page.api = api
    window.main_page.api = api
    for _, _, page in window.main_page.sections:
        if hasattr(page, "api"):
            page.api = api
    return window


# ---------- Кіру ----------

def test_login_empty_fields(app_window):
    lp = app_window.login_page
    lp.on_login()
    assert lp.message.text() == "Барлық өрістерді толтырыңыз"
    assert lp.email.property("invalid") is True


def test_login_bad_email_and_wrong_password(app_window):
    lp = app_window.login_page
    lp.email.setText("not-an-email")
    lp.password.setText("x")
    lp.on_login()
    assert lp.message.text() == "Электрондық пошта форматы қате"
    lp.email.setText("admin@test.kz")
    lp.password.setText("wrong")
    lp.on_login()
    assert lp.message.text() == "Құпиясөз қате"


def test_login_success_opens_main_and_logout_returns(app_window):
    lp = app_window.login_page
    lp.email.setText("admin@test.kz")
    lp.password.setText("secret1")
    lp.on_login()
    assert app_window.stack.currentWidget() is app_window.main_page
    assert app_window.main_page.user_name.text() == "Тест Әкімші"
    app_window.main_page.logged_out.emit()
    assert app_window.stack.currentWidget() is app_window.login_page
    assert app_window.api.token is None  # сеанс аяқталды
    assert ("POST", "/auth/logout") in app_window.api.calls


# ---------- Тіркелу ----------

def test_register_validation_and_success(app_window):
    app_window.login_page.go_register.emit()
    rp = app_window.register_page
    assert app_window.stack.currentWidget() is rp
    rp.full_name.setText("Нурасыл Турарбек")
    rp.email.setText("n@test.kz")
    rp.password.setText("secret1")
    rp.password2.setText("secret2")
    rp.on_register()
    assert rp.message.text() == "Құпиясөздер сәйкес келмейді"
    rp.password.setText("123")
    rp.password2.setText("123")
    rp.on_register()
    assert "кемінде 6" in rp.message.text()
    rp.password.setText("secret1")
    rp.password2.setText("secret1")
    rp.email.setText("taken@test.kz")
    rp.on_register()
    assert "бұрын тіркелген" in rp.message.text()
    rp.email.setText("n@test.kz")
    rp.on_register()
    assert app_window.stack.currentWidget() is app_window.login_page
    assert app_window.login_page.email.text() == "n@test.kz"


# ---------- Навигация ----------

def test_every_page_opens(app_window):
    app_window.api.login("admin@test.kz", "secret1")
    app_window.show_main(app_window.api.user)
    mp = app_window.main_page
    for index, (key, _, page) in enumerate(mp.sections):
        mp.open_page(index)
        assert mp.pages.currentWidget() is page, key
        assert mp.nav_buttons[index].isChecked()
    pages = {key: page for key, _, page in mp.sections}
    assert mp.sections[0][0] == "dashboard"              # кіргенде бірінші — басқару тақтасы
    assert pages["issues"].table.rowCount() == 1         # өтінімдер кестесі толды
    assert pages["stats"].grid.count() == 6              # статистикада 6 график


def test_ai_page_analyze(app_window):
    app_window.api.login("admin@test.kz", "secret1")
    app_window.show_main(app_window.api.user)
    mp = app_window.main_page
    mp.open_by_key("ai")
    ai = {key: page for key, _, page in mp.sections}["ai"]
    ai.text.setPlainText("ab")
    ai.analyze()
    assert ai.message.text() == "Талдау үшін мәтін жазыңыз"
    ai.text.setPlainText("Проектор қосылмайды")
    ai.analyze()
    assert ai.last_result["category"]["name"] == "Электроника"


# ---------- Формалар ----------

def test_issue_form_requires_room_and_title(qapp, api):
    from ui.dialogs.issue_form import IssueFormDialog
    dialog = IssueFormDialog(api)
    dialog.save()
    assert dialog.message.text() == "Корпусты, қабатты және кабинетті таңдаңыз"
    dialog.title.setText("Проектор қосылмайды")
    dialog.ask_ai()
    dialog.apply_ai()
    assert not hasattr(dialog, "category")                   # санат өрісі алынып тасталды
    assert dialog.worker.currentData() == 1                  # ЖИ: электроника → IT-маман
    assert dialog.priority.currentData() == "high"


def test_issue_form_worker_by_ai_and_photo(qapp, api, tmp_path):
    """ЖИ анықтаған ақау түріне сай шебер; сурет сақтағаннан кейін жүктеледі."""
    from PySide6.QtGui import QColor, QImage
    from ui.dialogs.camera_dialog import image_to_jpeg
    from ui.dialogs.issue_form import IssueFormDialog
    from ui.widgets import set_combo_value
    d = IssueFormDialog(api)
    assert d.worker.count() == 3                             # «кейін» + барлық шеберлер
    set_combo_value(d.building, 1)
    set_combo_value(d.floor, 1)
    set_combo_value(d.room, 1)
    d.title.setText("Проектор қосылмайды")
    d.ask_ai()                                               # ЖИ: электроника
    assert [d.worker.itemData(i) for i in range(d.worker.count())] == [None, 1]
    set_combo_value(d.worker, 1)
    d.set_photo(b"not an image", "image/png")
    assert d.message.text() == "Бұл файл сурет емес" and d.photo_bytes is None
    img = QImage(40, 30, QImage.Format.Format_RGB32)
    img.fill(QColor("red"))
    jpeg = image_to_jpeg(img)
    assert jpeg[:3] == bytes([0xFF, 0xD8, 0xFF])
    d.set_photo(jpeg, "image/jpeg")
    d.save()
    assert d.result() == 1
    assert ("POST", "/issues") in api.calls
    assert api.uploaded == (jpeg, "image/jpeg")


def test_issue_detail_shows_worker_and_photo(qapp, api):
    from PySide6.QtGui import QColor, QImage
    from conftest import ISSUE
    from ui.dialogs.camera_dialog import image_to_jpeg
    from ui.dialogs.issue_detail import IssueDetailDialog, worker_text
    img = QImage(40, 30, QImage.Format.Format_RGB32)
    img.fill(QColor("blue"))
    api.photo_data = image_to_jpeg(img)
    ISSUE.update(worker="Ержан Сейітов", worker_specialty="IT-маман", worker_phone="+7 701",
                 has_photo=True)
    try:
        assert worker_text(ISSUE) == "Ержан Сейітов (IT-маман) · +7 701"
        IssueDetailDialog(api, 1)
        assert ("GET", "/issues/1/photo") in api.calls
    finally:
        for k in ("worker", "worker_specialty", "worker_phone", "has_photo"):
            ISSUE.pop(k)
    assert worker_text(ISSUE) == "Тағайындалмаған"


def test_decision_dialog_validation(qapp, api):
    from conftest import ISSUE
    from ui.dialogs.decision_dialog import DecisionDialog
    api.login("admin@test.kz", "secret1")
    dialog = DecisionDialog(api, ISSUE)
    dialog.add_row("Жөндеу", [100, 8])
    assert dialog.read_rows() is None
    assert "кемінде екі" in dialog.message.text()
    dialog.add_row("Жаңасы", [200, 10])
    assert len(dialog.read_rows()) == 2
    dialog.table.item(1, 1).setText("абв")
    assert dialog.read_rows() is None
    assert "сан болуы керек" in dialog.message.text()


def test_reports_email_validation(qapp, api):
    from ui.pages.reports_page import ReportsPage
    page = ReportsPage(api)
    page.send_email()
    assert page.mail_result.text() == "Алушының поштасын енгізіңіз"
    page.recipient.setText("bad@")
    page.send_email()
    assert page.mail_result.text() == "Электрондық пошта мекенжайы қате"


def test_change_password_dialog_validation(qapp, api):
    from ui.dialogs.password_dialogs import ChangePasswordDialog
    d = ChangePasswordDialog(api)
    d.save()
    assert d.message.text() == "Ескі құпиясөзді енгізіңіз"
    d.old.setText("old")
    d.new.setText("abcdef")
    d.repeat.setText("abcdef")
    d.save()
    assert d.message.text() == "Құпиясөзде кемінде бір әріп пен бір цифр болуы керек"
    d.new.setText("qwerty123")
    d.repeat.setText("qwerty123")
    d.save()
    assert d.message.text() == "Бұл құпиясөз тым оңай, басқасын таңдаңыз"
    d.new.setText("abcde1")
    d.repeat.setText("abcde2")
    d.save()
    assert d.message.text() == "Құпиясөздер сәйкес келмейді"


def test_password_problem_rules():
    from ui.dialogs.password_dialogs import password_problem
    assert password_problem("a1") is not None
    assert password_problem("abcdefg") is not None
    assert password_problem("1234567") is not None
    assert password_problem("Password1") is not None
    assert password_problem("Aud1toriya") is None


# ---------- Тақырыптар ----------

@pytest.mark.parametrize("theme", THEMES, ids=[t.key for t in THEMES])
@pytest.mark.parametrize("mode", list(MODES))
def test_every_theme_applies_and_is_readable(qapp, theme, mode):
    theme_manager.set_theme(key=theme.key, mode=mode)
    assert qapp.styleSheet()  # стиль қолданылды
    pal = build_palette(theme, mode)
    # Мәтін мен фонның жарықтығы жеткілікті ерекшеленуі керек (оқылуы үшін)
    assert abs(luminance(pal["text"]) - luminance(pal["bg"])) > 0.5
    theme_manager.set_theme(key="neon", mode="dark")


def test_issue_form_cascade(qapp, api):
    """Корпус → Қабат → Кабинет: әр таңдау келесі тізімді толтырады; «Сынған зат» өрісі жоқ."""
    from ui.dialogs.issue_form import IssueFormDialog
    from ui.widgets import set_combo_value
    d = IssueFormDialog(api)
    assert not d.floor.isEnabled() and not d.room.isEnabled()
    set_combo_value(d.building, 1)
    assert d.floor.isEnabled() and d.floor.count() == 2      # «таңдаңыз» + 1-қабат
    set_combo_value(d.floor, 1)
    assert d.room.isEnabled() and d.room.itemText(1) == "205-кабинет"
    set_combo_value(d.room, 1)
    assert not hasattr(d, "item")
    d.title.setText("Проектор қосылмайды")
    d.save()
    assert d.result() == 1                                    # сақталды (accept)
    set_combo_value(d.building, None)                         # корпус алынса — бәрі тазаланады
    assert not d.floor.isEnabled() and d.room.count() == 1


def test_i18n_translate_and_restore(qapp, api):
    """Тіл ауыстыру: мәтіндер аударылады, қазақшаға қайтқанда бастапқы мәтін қалпына келеді."""
    from PySide6.QtCore import QSettings
    from i18n import tr, translator
    from ui.main_window import MainWindow
    assert tr("Өтінімдер", "ru") == "Заявки" and tr("Өтінімдер", "en") == "Requests"
    assert tr("📋   ӨТІНІМДЕР", "en") == "📋   REQUESTS"          # белгіше + БАС ӘРІП
    assert tr("Корпус *", "ru") == "Корпус *" and tr("Қабат *", "en") == "Floor *"
    assert tr("5-қабат", "en") == "Floor 5" and tr("7-корпус · 506", "en") == "Building 7 · 506"
    assert tr("Мына өрістер қате толтырылған: Тақырып, Басымдық", "en") == \
        "These fields are filled in incorrectly: Title, Priority"
    assert tr("Мүлде белгісіз мәтін", "en") == "Мүлде белгісіз мәтін"  # аудармасы жоқ — өзгеріссіз

    translator.settings = QSettings("ClassFix", "DesktopTests")
    api.login("admin@test.kz", "secret1")
    w = MainWindow(api)
    w.set_user(api.user)
    w.show()
    try:
        btn = w.nav_buttons[[k for k, _, _ in w.sections].index("issues")]
        kk_text = btn.text()
        translator.set_language("en")
        translator.translate_tree(w)
        assert "Requests" in btn.text()
        assert w.issues_page.table.horizontalHeaderItem(1).text() in ("Title", "TITLE")
        translator.set_language("kk")
        assert btn.text() == kk_text
    finally:
        translator.set_language("kk")
        w.stop_notifications()
        w.close()


def test_workers_page(qapp, api, monkeypatch):
    from ui.pages.workers_page import WorkersPage
    api.login("admin@test.kz", "secret1")
    page = WorkersPage(api)
    page.on_show()
    assert page.table.rowCount() == 2 and page.add_btn.isVisibleTo(page)
    assert page.table.item(0, 4).text() == "1" and page.table.item(0, 5).text() == "3"
    page.edit(new=False)                                   # ешкім таңдалмаған
    assert page.message.text() == "Алдымен шеберді таңдаңыз"
    page.table.selectRow(0)
    monkeypatch.setattr("ui.pages.workers_page.confirm", lambda *a: True)
    page.deactivate()
    assert ("DELETE", "/workers/1") in api.calls
    assert page.message.text() == "Шебер жұмыстан босатылды"


def test_worker_form_validation(qapp, api):
    from ui.dialogs.worker_form import WorkerFormDialog
    d = WorkerFormDialog(api)
    d.save()
    assert d.message.text() == "Шебердің аты-жөнін жазыңыз"
    d.full_name.setText("Тест Шебер")
    d.save()
    assert d.message.text() == "Мамандығын жазыңыз"
    d.specialty.setText("Электрик")
    d.save()
    assert d.result() == 1 and ("POST", "/workers") in api.calls


def test_overdue_card_and_new_issue_notification(qapp, api, monkeypatch):
    from ui.main_window import MainWindow
    api.login("admin@test.kz", "secret1")
    w = MainWindow(api)
    w.set_user(api.user)
    w.open_by_key("issues")
    page = w.issues_page
    assert page.cards["overdue"].value.text() == "1"
    page.filter_by_status("overdue")                       # карточка → «тек мерзімі өткендер» сүзгісі
    assert page.overdue_only.isChecked() and page.filters()["overdue"] == "true"
    shown = []
    monkeypatch.setattr(w, "notify", lambda title, text: shown.append(text))
    assert w.poll_timer.isActive() and w.last_issue_id == 1
    w.check_new_issues()                                   # жаңа өтінім жоқ — хабар жоқ
    api.last_id = 4
    w.check_new_issues()
    assert shown == ["Жаңа өтінімдер: +3"]
    w.stop_notifications()
    assert not w.poll_timer.isActive()


# ---------- Басқару тақтасы ----------

def test_dashboard_page_shows_kpis_and_tables(qapp, api):
    from ui.main_window import MainWindow
    api.login("admin@test.kz", "secret1")
    w = MainWindow(api)
    w.set_user(api.user)
    try:
        page = w.sections[0][2]
        assert w.pages.currentWidget() is page                # кіргенде бірінші ашылады
        assert ("GET", "/dashboard") in api.calls
        assert page.kpis["open"].value.text() == "3"
        assert page.kpis["overdue"].value.text() == "1"
        assert page.kpis["avg_hours_30d"].value.text() == "30.5 сағ"
        assert page.attention.rowCount() == 1 and page.attention.isVisibleTo(page)
        assert "Мерзімі өтті" in page.attention.item(0, 5).text()
        assert page.recent.rowCount() == 1
        assert not page.workers_card.isHidden()              # әкімші шеберлердің жүктемесін көреді
    finally:
        w.stop_notifications()


def test_dashboard_card_opens_filtered_issues(qapp, api):
    from ui.main_window import MainWindow
    api.login("admin@test.kz", "secret1")
    w = MainWindow(api)
    w.set_user(api.user)
    try:
        page = w.sections[0][2]
        page.kpis["overdue"].clicked.emit("overdue")
        assert w.pages.currentWidget() is w.issues_page
        assert w.issues_page.overdue_only.isChecked()
        w.open_page(0)
        page.kpis["urgent"].clicked.emit("urgent")
        assert w.issues_page.priority.currentData() == "critical"
        assert not w.issues_page.overdue_only.isChecked()    # алдыңғы сүзгі тазаланды
    finally:
        w.stop_notifications()


def test_dashboard_empty_attention(qapp, api, monkeypatch):
    from conftest import DASHBOARD
    from ui.pages.dashboard_page import DashboardPage
    api.login("admin@test.kz", "secret1")
    monkeypatch.setattr(api, "dashboard", lambda: dict(DASHBOARD, attention=[], workers=[]))
    page = DashboardPage(api)
    page.refresh()
    assert page.attention.isHidden() and not page.attention_empty.isHidden()
    assert page.workers_card.isHidden()                        # мұғалімге шеберлер көрсетілмейді
