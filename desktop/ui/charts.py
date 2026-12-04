"""Графиктер (QtCharts) — тақырыптың түстері мен қаріптерімен."""
from PySide6.QtCharts import (QBarCategoryAxis, QBarSeries, QBarSet, QChart, QChartView,
                              QHorizontalBarSeries, QLineSeries, QPieSeries, QValueAxis)
from PySide6.QtCore import QMargins, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen

from ui.theme import mix, theme_manager


def palette_colors(n: int) -> list[str]:
    """Тақырыптың негізгі және қосымша түстерінен n түс жасау."""
    p = theme_manager.palette
    base = [p["primary"], p["accent"], p["warning"], p["success"], p["danger"],
            mix(p["primary"], p["accent"], 0.5), mix(p["primary"], "#FFFFFF", 0.4),
            mix(p["accent"], "#000000", 0.3)]
    return [base[i % len(base)] for i in range(n)]


def _chart(title: str) -> QChart:
    p = theme_manager.palette
    chart = QChart()
    chart.setBackgroundVisible(False)
    chart.setPlotAreaBackgroundVisible(False)
    chart.setMargins(QMargins(6, 6, 6, 6))
    chart.setAnimationOptions(QChart.AnimationOption.SeriesAnimations)
    chart.setTitle(title.upper() if theme_manager.theme.upper else title)
    f = QFont(p["title_font"], 11 if p["title_font"] != "Press Start 2P" else 8)
    f.setBold(True)
    chart.setTitleFont(f)
    chart.setTitleBrush(QBrush(QColor(p["link"])))
    legend = chart.legend()
    legend.setLabelColor(QColor(p["text"]))
    legend.setFont(QFont(p["body_font"], 9))
    legend.setAlignment(Qt.AlignmentFlag.AlignBottom)
    return chart


def _style_axis(axis):
    p = theme_manager.palette
    axis.setLabelsColor(QColor(p["muted"]))
    axis.setLabelsFont(QFont(p["body_font"], 8))
    axis.setGridLineColor(QColor(mix(p["bg"], p["primary"], 0.25)))
    axis.setLinePenColor(QColor(p["border"]))


def view(chart: QChart, min_height: int = 260) -> QChartView:
    v = QChartView(chart)
    v.setRenderHint(QPainter.RenderHint.Antialiasing)
    v.setMinimumHeight(min_height)
    v.setStyleSheet("background: transparent;")
    return v


def donut(title: str, items: list[tuple[str, float, str]]) -> QChartView:
    """Дөңгелек диаграмма. items: [(атауы, мәні, түсі)]"""
    chart = _chart(title)
    series = QPieSeries()
    series.setHoleSize(0.55)
    total = sum(v for _, v, _ in items) or 1
    for label, value, color in items:
        s = series.append(f"{label} ({value:.0f})", value)
        s.setColor(QColor(color))
        s.setBorderColor(QColor(theme_manager.palette["bg"]))
        if value / total > 0.08:
            s.setLabelVisible(True)
            s.setLabel(f"{value / total:.0%}")
            s.setLabelColor(QColor(theme_manager.palette["text"]))
            s.setLabelFont(QFont(theme_manager.palette["body_font"], 8))
    chart.addSeries(series)
    # Легендада толық атау
    for marker, (label, value, _) in zip(chart.legend().markers(series), items):
        marker.setLabel(f"{label} ({value:.0f})")
    return view(chart)


def bars(title: str, categories: list[str], sets: list[tuple[str, list[float], str]],
         horizontal: bool = False) -> QChartView:
    """Бағаналы диаграмма. sets: [(атауы, мәндер, түсі)]"""
    chart = _chart(title)
    series = QHorizontalBarSeries() if horizontal else QBarSeries()
    for name, values, color in sets:
        bs = QBarSet(name)
        bs.append(values)
        bs.setColor(QColor(color))
        bs.setBorderColor(QColor(color))
        bs.setLabelColor(QColor(theme_manager.palette["text"]))
        series.append(bs)
    series.setLabelsVisible(True)
    chart.addSeries(series)
    cat_axis = QBarCategoryAxis()
    cat_axis.append(categories)
    val_axis = QValueAxis()
    val_axis.setLabelFormat("%d")
    top = max((max(v) for _, v, _ in sets if v), default=1)
    val_axis.setRange(0, max(1, top * 1.15))
    for axis in (cat_axis, val_axis):
        _style_axis(axis)
    if horizontal:
        chart.addAxis(cat_axis, Qt.AlignmentFlag.AlignLeft)
        chart.addAxis(val_axis, Qt.AlignmentFlag.AlignBottom)
    else:
        chart.addAxis(cat_axis, Qt.AlignmentFlag.AlignBottom)
        chart.addAxis(val_axis, Qt.AlignmentFlag.AlignLeft)
    series.attachAxis(cat_axis)
    series.attachAxis(val_axis)
    if len(sets) == 1:
        chart.legend().hide()
    return view(chart)


def lines(title: str, labels: list[str], sets: list[tuple[str, list[float | None], str, bool]]) -> QChartView:
    """Сызықтық график. sets: [(атауы, мәндер, түсі, үзік сызық па)]; None — нүкте жоқ."""
    chart = _chart(title)
    x_axis = QBarCategoryAxis()
    x_axis.append(labels)
    y_axis = QValueAxis()
    y_axis.setLabelFormat("%d")
    top = max((v for _, vals, _, _ in sets for v in vals if v is not None), default=1)
    y_axis.setRange(0, max(1, top * 1.2))
    for axis in (x_axis, y_axis):
        _style_axis(axis)
    chart.addAxis(x_axis, Qt.AlignmentFlag.AlignBottom)
    chart.addAxis(y_axis, Qt.AlignmentFlag.AlignLeft)
    for name, values, color, dashed in sets:
        s = QLineSeries()
        s.setName(name)
        for i, v in enumerate(values):
            if v is not None:
                s.append(i, v)
        pen = QPen(QColor(color), 3)
        if dashed:
            pen.setStyle(Qt.PenStyle.DashLine)
        s.setPen(pen)
        s.setPointsVisible(True)
        chart.addSeries(s)
        s.attachAxis(x_axis)
        s.attachAxis(y_axis)
    return view(chart)
