"""Жасанды интеллект беті:
  • Интеллектуалды талдау — мәтіннен санат пен басымдықты анықтау + түсіндірме
  • Болжам — келесі айдағы өтінімдер саны (график)
  • Ұсыныстар — деректер негізінде, әрқайсысының себебімен
  • Модель туралы және шектеулер
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QProgressBar,
                               QPushButton, QScrollArea, QTextEdit, QVBoxLayout, QWidget)

from api_client import ApiClient, ApiError
from config import PRIORITY_NAMES
from ui import charts
from ui.pages.stats_page import month_label
from ui.theme import glow, rgba, theme_manager, themed_text
from ui.widgets import MessageLabel

EXAMPLES = [
    "Радиатордан су ағып жатыр, еден су болды",
    "Проектор қосылмайды, сабақты өткізу мүмкін емес",
    "Розеткадан ұшқын шығып, күйік иісі шықты",
    "Wi-Fi жоқ, онлайн тест өткізе алмаймыз",
]


def card(title: str) -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName("card")
    box = QVBoxLayout(frame)
    box.setContentsMargins(20, 16, 20, 16)
    box.setSpacing(10)
    label = QLabel()
    label.setObjectName("sectionTitle")
    themed_text(label, title)
    box.addWidget(label)
    return frame, box


def clear(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            w = item.widget()
            w.setParent(None)  # бірден экраннан алып тастау
            w.deleteLater()
        elif item.layout():
            clear(item.layout())


class AiPage(QWidget):
    def __init__(self, api: ApiClient):
        super().__init__()
        self.api = api
        self.insights: dict | None = None
        self.model: dict | None = None
        self.last_result: dict | None = None

        heading = QLabel()
        heading.setObjectName("pageTitle")
        themed_text(heading, "Жасанды интеллект", decorate=True)
        sub = QLabel("Өтінім мәтінін талдау, келесі айды болжау және деректер негізіндегі ұсыныстар")
        sub.setObjectName("subtitle")
        self.message = MessageLabel()

        # --- 1. Интеллектуалды талдау ---
        analyze_card, a = card("🤖 Интеллектуалды талдау")
        hint = QLabel("Ақауды өз сөзіңізбен жазыңыз — ЖИ санатын, басымдығын анықтап, неге солай шешкенін түсіндіреді.")
        hint.setObjectName("subtitle")
        hint.setWordWrap(True)
        self.text = QTextEdit()
        self.text.setPlaceholderText("Мысалы: Радиатордан су ағып жатыр…")
        self.text.setFixedHeight(90)
        ex_row = QHBoxLayout()
        for ex in EXAMPLES[:3]:
            b = QPushButton(ex[:24] + "…")
            b.setObjectName("link")
            b.setToolTip(ex)
            b.clicked.connect(lambda _=False, t=ex: (self.text.setPlainText(t), self.analyze()))
            ex_row.addWidget(b)
        ex_row.addStretch()
        analyze_btn = QPushButton("🔍  Талдау")
        analyze_btn.clicked.connect(self.analyze)
        glow(analyze_btn, 0.6)
        self.result_box = QVBoxLayout()
        a.addWidget(hint)
        a.addWidget(self.text)
        a.addLayout(ex_row)
        a.addWidget(analyze_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        a.addLayout(self.result_box)

        # --- 2. Модель туралы ---
        model_card, m = card("🧠 Модель туралы")
        self.model_label = QLabel("…")
        self.model_label.setWordWrap(True)
        m.addWidget(self.model_label)
        m.addStretch()

        # --- 3. Болжам ---
        self.forecast_card, self.forecast_box = card("📈 Болжам: келесі ай")
        # --- 4. Ұсыныстар ---
        self.recs_card, self.recs_box = card("💡 ЖИ ұсыныстары")
        # --- 5. Шектеулер ---
        self.limits_card, self.limits_box = card("⚠ ЖИ нәтижелерінің шектеулері")

        grid_host = QWidget()
        grid = QGridLayout(grid_host)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(14)
        grid.addWidget(analyze_card, 0, 0)
        grid.addWidget(model_card, 0, 1)
        grid.addWidget(self.forecast_card, 1, 0)
        grid.addWidget(self.recs_card, 1, 1)
        grid.addWidget(self.limits_card, 2, 0, 1, 2)
        grid.setColumnStretch(0, 3)
        grid.setColumnStretch(1, 2)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(grid_host)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(12)
        layout.addWidget(heading)
        layout.addWidget(sub)
        layout.addWidget(self.message)
        layout.addWidget(scroll, 1)
        theme_manager.changed.connect(self.render_all)

    # ---------- Жүктеу ----------

    def on_show(self):
        try:
            self.insights = self.api.ai_insights()
            self.model = self.api.ai_model()
        except ApiError as e:
            self.message.show_error(str(e))
            return
        self.message.hide()
        self.render_all()

    def render_all(self):
        self.render_model()
        self.render_forecast()
        self.render_recs()
        self.render_limits()
        if self.last_result:
            self.render_result(self.last_result)

    # ---------- Талдау ----------

    def analyze(self):
        text = self.text.toPlainText().strip()
        if len(text) < 3:
            self.message.show_error("Талдау үшін мәтін жазыңыз")
            return
        try:
            self.last_result = self.api.ai_classify(text)
        except ApiError as e:
            self.message.show_error(str(e))
            return
        self.message.hide()
        self.render_result(self.last_result)

    def bar(self, value: float, color: str) -> QProgressBar:
        pb = QProgressBar()
        pb.setRange(0, 100)
        pb.setValue(round(value * 100))
        pb.setFormat(f"{value:.0%}")
        pb.setFixedHeight(18)
        pb.setStyleSheet(f"""
            QProgressBar {{ background: {rgba(theme_manager.palette['surface2'], 0.9)}; border: none;
                           border-radius: 6px; text-align: center; color: {theme_manager.palette['text']}; }}
            QProgressBar::chunk {{ background: {color}; border-radius: 6px; }}""")
        return pb

    def render_result(self, r: dict):
        clear(self.result_box)
        p = theme_manager.palette
        if not r.get("ok"):
            msg = QLabel(r.get("message", "Талдау мүмкін болмады"))
            msg.setObjectName("subtitle")
            self.result_box.addWidget(msg)
            return
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        rows = [("Санат", r["category"]["name"], r["category"]["confidence"], p["primary"]),
                ("Басымдық", PRIORITY_NAMES.get(r["priority"]["value"], r["priority"]["value"]),
                 r["priority"]["confidence"], theme_manager.priority_color(r["priority"]["value"]))]
        for alt in r.get("alternatives", [])[:2]:
            rows.append(("баламасы", alt["name"], alt["confidence"], p["muted"]))
        for i, (label, value, conf, color) in enumerate(rows):
            name = QLabel(label)
            name.setObjectName("subtitle")
            val = QLabel(value)
            val.setStyleSheet(f"font-weight: 700; color: {color};")
            grid.addWidget(name, i, 0)
            grid.addWidget(val, i, 1)
            grid.addWidget(self.bar(conf, color), i, 2)
        grid.setColumnStretch(2, 1)
        self.result_box.addLayout(grid)

        # Кілт сөздер — «чиптер»
        if r.get("keywords"):
            chips = QHBoxLayout()
            title = QLabel("Әсер еткен сөздер:")
            title.setObjectName("subtitle")
            chips.addWidget(title)
            for k in r["keywords"]:
                chip = QLabel(f"{k['word']}…  +{k['weight']}")
                chip.setStyleSheet(f"background: {rgba(p['primary'], 0.18)}; color: {p['link']};"
                                   f"border: 1px solid {p['primary']}; border-radius: 9px; padding: 2px 8px;")
                chips.addWidget(chip)
            chips.addStretch()
            self.result_box.addLayout(chips)

        explanation = QLabel("💬 " + r["explanation"])
        explanation.setWordWrap(True)
        self.result_box.addWidget(explanation)
        if not r.get("confident"):
            warn = QLabel("⚠ Сенімділік төмен — мәтінді толығырақ жазыңыз немесе санатты қолмен таңдаңыз.")
            warn.setStyleSheet(f"color: {p['warning']};")
            warn.setWordWrap(True)
            self.result_box.addWidget(warn)

    # ---------- Модель, болжам, ұсыныстар ----------

    def render_model(self):
        m = self.model
        if not m:
            return
        acc = lambda v: f"{v:.0%}" if v is not None else "— (деректер аз)"
        self.model_label.setText(
            f"<b>Әдіс:</b> {m['method']}<br><br>"
            f"<b>Үйретілген мысалдар:</b> {m['examples']} өтінім + бастапқы сөздік<br>"
            f"<b>Санатты анықтау дәлдігі:</b> {acc(m['category_accuracy'])}<br>"
            f"<b>Басымдықты анықтау дәлдігі:</b> {acc(m['priority_accuracy'])}<br><br>"
            "<i>Дәлдік 5-fold кросс-валидациямен есептелді: модель деректердің 4/5 бөлігінде "
            "үйреніп, қалған 1/5 бөлігінде тексеріледі.</i>")

    def render_forecast(self):
        ins = self.insights
        clear(self.forecast_box)
        title = QLabel()
        title.setObjectName("sectionTitle")
        themed_text(title, "📈 Болжам: келесі ай")
        self.forecast_box.addWidget(title)
        if not ins:
            return
        p = theme_manager.palette
        hist = ins["history"]
        fc = ins["forecast"]
        labels = [month_label(h["month"]) for h in hist] + [month_label(fc["month"]) + " *"]
        actual = [h["created"] for h in hist] + [None]
        predicted = [None] * (len(hist) - 1) + [hist[-1]["created"], fc["next"]]
        self.forecast_box.addWidget(charts.lines(
            "Өтінімдер саны: нақты және болжам", labels,
            [("Нақты", actual, p["primary"], False), ("Болжам", predicted, p["warning"], True)]))
        trend = "өсуде 📈" if fc["slope"] > 0.05 else ("азаюда 📉" if fc["slope"] < -0.05 else "тұрақты")
        text = QLabel(f"Келесі айда шамамен <b>{fc['next']:.0f}</b> өтінім күтіледі (±{fc['error']:.0f}). "
                      f"Жалпы тренд: <b>{trend}</b>.<br>"
                      + "<br>".join(f"• {c['name']}: ~{c['next']:.0f} өтінім, {c['trend']}"
                                    for c in ins["by_category"]))
        text.setWordWrap(True)
        self.forecast_box.addWidget(text)

    def render_recs(self):
        clear(self.recs_box)
        title = QLabel()
        title.setObjectName("sectionTitle")
        themed_text(title, "💡 ЖИ ұсыныстары")
        self.recs_box.addWidget(title)
        if not self.insights:
            return
        p = theme_manager.palette
        colors = {"high": p["danger"], "medium": p["warning"], "low": p["success"]}
        icons = {"high": "🔴", "medium": "🟠", "low": "🟢"}
        recs = self.insights["recommendations"] or []
        if not recs:
            self.recs_box.addWidget(QLabel("Қазір ерекше ұсыныс жоқ — бәрі қалыпты 👍"))
        for r in recs[:8]:
            item = QLabel(f"{icons[r['severity']]} <b style='color:{colors[r['severity']]}'>{r['title']}</b>"
                          f"<br><span style='color:{p['muted']}'>Себебі: {r['reason']}</span>")
            item.setWordWrap(True)
            self.recs_box.addWidget(item)
        self.recs_box.addStretch()

    def render_limits(self):
        clear(self.limits_box)
        title = QLabel()
        title.setObjectName("sectionTitle")
        themed_text(title, "⚠ ЖИ нәтижелерінің шектеулері")
        self.limits_box.addWidget(title)
        if not self.insights:
            return
        for lim in self.insights["limitations"]:
            label = QLabel("• " + lim)
            label.setWordWrap(True)
            label.setObjectName("subtitle")
            self.limits_box.addWidget(label)
