"""Тақырыптық фон суреттері (QPainter арқылы салынады, сурет файлдары қажет емес).

Әр тақырыптың өз көрінісі бар: Minecraft — блоктар, Матрица — ағып жатқан код,
Аниме — сакура жапырақтары, Синтвейв — күн мен тор, Вайс-Сити — пальмалар т.б.
Логотиптер көшірілмейді — тек жалпы мотивтер.

SceneWidget — осы суретті көрсететін виджет:
  • animated=True  — қозғалады (кіру беті, бүйір мәзірдегі сурет)
  • animated=False — қозғалмайды, бір рет салынып сақталады (негізгі фон, тақырып карточкалары)
"""
import math
import random
from pathlib import Path

from PySide6.QtCore import QElapsedTimer, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (QBrush, QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap, QRadialGradient)
from PySide6.QtWidgets import QWidget

from ui.theme import THEMES_BY_KEY, build_palette, mix, theme_manager


def C(color: str, alpha: float = 255) -> QColor:
    c = QColor(color)
    c.setAlpha(max(0, min(255, int(alpha))))
    return c


def rpen(color, width) -> QPen:
    """Ұштары дөңгелек қалам."""
    pen = QPen(color, width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    return pen


def blob(p: QPainter, x, y, r, color, alpha):
    """Жұмсақ дөңгелек жарқыл."""
    g = QRadialGradient(QPointF(x, y), r)
    g.setColorAt(0, C(color, alpha))
    g.setColorAt(1, C(color, 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(g))
    p.drawEllipse(QPointF(x, y), r, r)


def vgradient(p: QPainter, w, h, stops):
    g = QLinearGradient(0, 0, 0, h)
    for pos, color in stops:
        g.setColorAt(pos, C(color))
    p.fillRect(QRectF(0, 0, w, h), QBrush(g))


def stars(p: QPainter, w, h, t, count, color, seed=1, twinkle=True):
    rnd = random.Random(seed)  # nosec B311 — безендіру/ЖИ үшін, криптография емес
    p.setPen(Qt.PenStyle.NoPen)
    for _ in range(count):
        x, y = rnd.random() * w, rnd.random() * h
        r = rnd.uniform(0.4, 1.7)
        base = rnd.uniform(90, 255)
        a = base * (0.55 + 0.45 * math.sin(t * rnd.uniform(1, 3) + rnd.random() * 6)) if twinkle else base
        p.setBrush(C(color, a))
        p.drawEllipse(QPointF(x, y), r, r)


def striped_sun(p: QPainter, cx, cy, r, top, bottom, gap_color):
    """Ретро күн: жоғарыдан төмен градиент, төменгі жартысында жолақтар."""
    g = QLinearGradient(0, cy - r, 0, cy + r)
    g.setColorAt(0, C(top))
    g.setColorAt(1, C(bottom))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(g))
    p.drawEllipse(QPointF(cx, cy), r, r)
    p.setBrush(C(gap_color))
    for i in range(6):
        y = cy + r * (0.1 + i * 0.16)
        p.drawRect(QRectF(cx - r, y, 2 * r, 2 + i * 1.6))


# =====================================================================
#                       ТАҚЫРЫПТАРДЫҢ СУРЕТТЕРІ
# =====================================================================

def paint_neon(p, w, h, c, t, anim):
    dark = c["mode"] == "dark"
    p.fillRect(QRectF(0, 0, w, h), C(c["bg"]))
    pulse = 1 + 0.12 * math.sin(t * 1.5)
    blob(p, w * (0.85 + 0.05 * math.sin(t * 0.3)), h * 0.1, max(w, h) * 0.55 * pulse,
         c["primary"], 70 if dark else 45)
    blob(p, w * 0.1, h * (0.95 - 0.05 * math.sin(t * 0.4)), max(w, h) * 0.5 / pulse,
         c["accent"], 60 if dark else 35)
    p.setPen(QPen(C(c["primary"], 22 if dark else 35), 1))
    shift = (t * 15) % 40  # тор баяу жылжиды
    for x in range(-40, int(w) + 40, 40):
        p.drawLine(QPointF(x + shift, 0), QPointF(x + shift, h))
    for y in range(-40, int(h) + 40, 40):
        p.drawLine(QPointF(0, y + shift), QPointF(w, y + shift))
    if anim:  # жүгіріп өтетін неон сызық
        y = (t * 90) % (h + 40) - 20
        g = QLinearGradient(0, 0, w, 0)
        g.setColorAt(0, C(c["primary"], 0))
        g.setColorAt(0.5, C(c["primary"], 200))
        g.setColorAt(1, C(c["accent"], 0))
        p.setPen(QPen(QBrush(g), 2))
        p.drawLine(QPointF(0, y), QPointF(w, y))


def paint_minecraft(p, w, h, c, t, anim):
    dark = c["mode"] == "dark"
    rnd = random.Random(7)  # nosec B311 — безендіру/ЖИ үшін, криптография емес
    px = 8  # «пиксель» өлшемі
    if dark:  # үңгір: қараңғы тас
        p.fillRect(QRectF(0, 0, w, h), C(c["bg"]))
        for _ in range(int(w * h / 700)):
            x, y = rnd.randrange(0, int(w) + px, px), rnd.randrange(0, int(h) + px, px)
            p.fillRect(QRectF(x, y, px, px), C(rnd.choice(["#3A3530", "#2A2622", "#4A443E"]), 120))
    else:  # ашық аспан және пиксель бұлттар
        vgradient(p, w, h, [(0, "#8FCBFF"), (1, c["bg"])])
        for _ in range(5):
            cx, cy = rnd.randrange(0, int(w)), rnd.randrange(0, int(h * 0.5))
            for _ in range(10):
                p.fillRect(QRectF(cx + rnd.randrange(-6, 6) * px, cy + rnd.randrange(-1, 2) * px,
                                  px * 2, px), C("#FFFFFF", 220))
    # Жер: шөп + топырақ + тас
    ground = h - min(96, h * 0.35)
    grass = [mix(c["primary"], "#000000", k) for k in (0.05, 0.15, 0.25, 0.35)]
    dirt = [mix(c["accent"], "#000000", k) for k in (0.1, 0.25, 0.4, 0.5)]
    for x in range(0, int(w) + px, px):
        top = ground + rnd.choice((0, 0, px))
        for y in range(int(top), int(h) + px, px):
            depth = (y - top) / px
            if depth < 2:
                col = rnd.choice(grass)
            elif depth < 2.5 and rnd.random() < 0.5:
                col = rnd.choice(grass)
            elif rnd.random() < 0.04:
                col = "#5DECF5"  # алмас кені :)
            elif rnd.random() < 0.15:
                col = "#7A7A7A"
            else:
                col = rnd.choice(dirt)
            p.fillRect(QRectF(x, y, px, px), C(col))
    if anim:  # жоғары ұшатын тәжірибе шарлары
        orbs = random.Random(3)  # nosec B311 — безендіру/ЖИ үшін, криптография емес
        for _ in range(18):
            ox, speed, phase = orbs.random() * w, orbs.uniform(18, 40), orbs.random() * 100
            oy = ground - ((t * speed + phase) % max(ground, 1))
            size = 6 + 2 * math.sin(t * 4 + phase)
            p.fillRect(QRectF(ox, oy, size, size), C("#B6FF3B", 220))
            p.fillRect(QRectF(ox + 2, oy + 2, size - 4, size - 4), C("#FFFFFF", 160))


def paint_anime(p, w, h, c, t, anim):
    dark = c["mode"] == "dark"
    p.fillRect(QRectF(0, 0, w, h), C(c["bg"]))
    blob(p, w * 0.2, h * 0.2, max(w, h) * 0.5, c["primary"], 55 if dark else 60)
    blob(p, w * 0.85, h * 0.85, max(w, h) * 0.45, c["accent"], 55 if dark else 45)
    # Сакура бұтағы (жоғарғы оң бұрыштан)
    branch = QPainterPath(QPointF(w, h * 0.02))
    branch.cubicTo(w * 0.85, h * 0.05, w * 0.78, h * 0.15, w * 0.62, h * 0.12)
    p.setPen(rpen(C("#3B1F2A" if dark else "#6B3B4A", 200), 5))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(branch)
    rnd = random.Random(5)  # nosec B311 — безендіру/ЖИ үшін, криптография емес
    for i in range(14):  # бұтақтағы гүлдер
        pt = branch.pointAtPercent(i / 13)
        fx, fy = pt.x() + rnd.uniform(-14, 14), pt.y() + rnd.uniform(-10, 14)
        for k in range(5):
            a = k * 72 + rnd.random() * 30
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(C(mix(c["primary"], "#FFFFFF", 0.45), 230))
            p.drawEllipse(QPointF(fx + 5 * math.cos(math.radians(a)), fy + 5 * math.sin(math.radians(a))), 4, 4)
        p.setBrush(C("#FFF3A8"))
        p.drawEllipse(QPointF(fx, fy), 1.8, 1.8)
    # Ұшып жүрген жапырақтар
    n = int(w * h / 22000) + 14
    for _ in range(n):
        x0, y0 = rnd.random() * w, rnd.random() * h
        speed, phase, size = rnd.uniform(15, 45), rnd.random() * 6.28, rnd.uniform(5, 10)
        y = (y0 + (t * speed if anim else 0)) % (h + 20) - 10
        x = x0 + math.sin(t * 0.9 + phase) * 18
        p.save()
        p.translate(x, y)
        p.rotate(math.degrees(phase + t * 0.8))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C(mix(c["primary"], "#FFFFFF", 0.35), 190))
        p.drawEllipse(QRectF(-size / 2, -size / 3, size, size * 0.66))
        p.restore()


def paint_assassin(p, w, h, c, t, anim):
    dark = c["mode"] == "dark"
    p.fillRect(QRectF(0, 0, w, h), C(c["bg"]))
    p.setPen(QPen(C(c["text"], 9 if dark else 14), 1))
    for i in range(-int(h), int(w), 26):  # диагональ штрих
        p.drawLine(i, 0, i + h, h)
    # Қызыл «жүз» ізі
    band = QPainterPath(QPointF(w * 0.66, 0))
    band.lineTo(w * 0.78, 0)
    band.lineTo(w * 0.42, h)
    band.lineTo(w * 0.33, h)
    band.closeSubpath()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(C(c["primary"], 34 if dark else 26))
    p.drawPath(band)
    p.setPen(QPen(C(c["text"], 60), 1))
    p.drawLine(QPointF(w * 0.80, 0), QPointF(w * 0.45, h))
    # Жасырын жүз (жалпы пішін)
    p.save()
    p.translate(w * 0.86, h * 0.72)
    p.rotate(-35)
    blade = QPainterPath(QPointF(0, -min(h, w) * 0.22))
    blade.lineTo(10, 0)
    blade.lineTo(-10, 0)
    blade.closeSubpath()
    p.setBrush(C("#D9D9D9", 50))
    p.drawPath(blade)
    p.fillRect(QRectF(-16, 0, 32, 10), C(c["primary"], 80))
    p.restore()
    if anim:  # аспанда айналып ұшқан құстар
        for k in range(3):
            bx = (t * (40 + k * 12) + k * w / 3) % (w + 100) - 50
            by = h * (0.18 + 0.1 * k) + math.sin(t * 1.3 + k) * 15
            flap = 6 * math.sin(t * 9 + k)
            bird = QPainterPath(QPointF(bx - 14, by - flap))
            bird.quadTo(QPointF(bx - 6, by - 4), QPointF(bx, by))
            bird.quadTo(QPointF(bx + 6, by - 4), QPointF(bx + 14, by - flap))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(rpen(C(c["text"], 150), 2.2))
            p.drawPath(bird)
    if anim:  # ауадағы шаң
        rnd = random.Random(11)  # nosec B311 — безендіру/ЖИ үшін, криптография емес
        p.setPen(Qt.PenStyle.NoPen)
        for _ in range(40):
            x = (rnd.random() * w + t * rnd.uniform(4, 14)) % w
            y = (rnd.random() * h - t * rnd.uniform(3, 9)) % h
            p.setBrush(C(c["text"], 60 + 50 * math.sin(t + x)))
            p.drawEllipse(QPointF(x, y), 1.2, 1.2)


def paint_witcher(p, w, h, c, t, anim):
    dark = c["mode"] == "dark"
    p.fillRect(QRectF(0, 0, w, h), C(c["bg"]))
    if dark:
        blob(p, w * 0.5, h * 0.45, max(w, h) * 0.7, mix(c["bg"], c["primary"], 0.25), 120)
    else:  # пергамент дақтары
        rnd = random.Random(9)  # nosec B311 — безендіру/ЖИ үшін, криптография емес
        for _ in range(int(w * h / 1500)):
            p.fillRect(QRectF(rnd.random() * w, rnd.random() * h, 2, 2), C("#7A5A2A", 25))
    if anim:  # жылжып жүрген тұман
        for k in range(4):
            fx = (t * (12 + k * 5) + k * w / 4) % (w + 400) - 200
            blob(p, fx, h * (0.55 + 0.12 * k), 220 + k * 40,
                 "#C8B89A" if dark else "#FFFFFF", 26 if dark else 60)
    gold = c["primary"]
    # Медальон (жалпы пішін): шеңберлер, белгілер, үшбұрыш
    cx, cy, R = w * 0.84, h * 0.76, min(w, h) * 0.26
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(C(gold, 60), 6))
    p.drawEllipse(QPointF(cx, cy), R, R)
    p.setPen(QPen(C(gold, 45), 2))
    p.drawEllipse(QPointF(cx, cy), R * 0.8, R * 0.8)
    rot = t * 0.15 if anim else 0
    for i in range(24):
        a = rot + i * math.tau / 24
        p.drawLine(QPointF(cx + math.cos(a) * R * 0.82, cy + math.sin(a) * R * 0.82),
                   QPointF(cx + math.cos(a) * R * 0.94, cy + math.sin(a) * R * 0.94))
    tri = QPainterPath()
    for i in range(3):
        a = -math.pi / 2 + i * math.tau / 3 + math.pi
        pt = QPointF(cx + math.cos(a) * R * 0.5, cy + math.sin(a) * R * 0.5)
        tri.moveTo(pt) if i == 0 else tri.lineTo(pt)
    tri.closeSubpath()
    p.setPen(QPen(C(gold, 75), 3))
    p.drawPath(tri)
    # Алтын қос жақтау
    p.setPen(QPen(C(gold, 70), 1))
    p.drawRect(QRectF(8, 8, w - 16, h - 16))
    p.drawRect(QRectF(13, 13, w - 26, h - 26))
    if anim:  # жоғары ұшқан ұшқындар
        rnd = random.Random(4)  # nosec B311 — безендіру/ЖИ үшін, криптография емес
        p.setPen(Qt.PenStyle.NoPen)
        for _ in range(28):
            x0, speed, phase = rnd.random() * w, rnd.uniform(15, 45), rnd.random() * h
            y = h - ((t * speed + phase) % h)
            x = x0 + math.sin(t * 2 + phase) * 8
            p.setBrush(C("#FF8A3D", 230 * (y / h)))
            p.drawEllipse(QPointF(x, y), 1.8, 1.8)


def paint_cyberpunk(p, w, h, c, t, anim):
    dark = c["mode"] == "dark"
    yellow, cyan = c["primary"], c["accent"]
    p.fillRect(QRectF(0, 0, w, h), C(c["bg"]))
    # Қала силуэті және жарықтанған терезелер
    rnd = random.Random(21)  # nosec B311 — безендіру/ЖИ үшін, криптография емес
    flick = random.Random(int(t * 2) if anim else 0)  # nosec B311 — безендіру/ЖИ үшін, криптография емес
    x = 0
    while x < w:
        bw, bh = rnd.randint(30, 80), rnd.uniform(0.15, 0.45) * h
        p.fillRect(QRectF(x, h - bh, bw - 4, bh), C(mix(c["bg"], cyan, 0.10 if dark else 0.15)))
        for wy in range(int(h - bh + 8), int(h), 12):
            for wx in range(int(x + 6), int(x + bw - 8), 10):
                if rnd.random() < 0.25 and flick.random() > 0.08:
                    p.fillRect(QRectF(wx, wy, 4, 5), C(rnd.choice([yellow, cyan]), 150))
        x += bw
    if anim:  # ұшатын көліктер
        cars = random.Random(31)  # nosec B311 — безендіру/ЖИ үшін, криптография емес
        for _ in range(6):
            lane, speed, ph = cars.uniform(0.15, 0.6), cars.uniform(60, 160), cars.random() * w
            direction = cars.choice((1, -1))
            cx = (ph + direction * t * speed) % (w + 80) - 40
            cy = h * lane
            p.fillRect(QRectF(cx - 14, cy - 3, 28, 6), C(mix(c["bg"], cyan, 0.3)))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(C(yellow if direction > 0 else "#FF2A6D", 230))
            p.drawEllipse(QPointF(cx + 14 * direction, cy), 3, 3)
            tail = QLinearGradient(QPointF(cx, cy), QPointF(cx - direction * 70, cy))
            tail.setColorAt(0, C(cyan, 120))
            tail.setColorAt(1, C(cyan, 0))
            p.fillRect(QRectF(min(cx, cx - direction * 70), cy - 1, 70, 2), QBrush(tail))
        sy = (t * 120) % h
        p.fillRect(QRectF(0, sy, w, 3), C(cyan, 60))
    # Сканер сызықтары
    p.setPen(QPen(C("#000000" if not dark else cyan, 14), 1))
    for y in range(0, int(h), 4):
        p.drawLine(0, y, w, y)
    # Жоғарғы «қауіп» жолағы
    p.fillRect(QRectF(0, 0, w, 12), C(yellow))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(C("#0A0A06"))
    for i in range(-20, int(w) + 20, 22):
        stripe = QPainterPath(QPointF(i, 0))
        stripe.lineTo(i + 10, 0)
        stripe.lineTo(i + 2, 12)
        stripe.lineTo(i - 8, 12)
        stripe.closeSubpath()
        p.drawPath(stripe)
    # Бұрыштардағы неон жақшалар
    p.setPen(QPen(C(cyan, 200), 3))
    L = 26
    for (cx, cy, dx, dy) in ((6, 18, 1, 1), (w - 6, 18, -1, 1), (6, h - 6, 1, -1), (w - 6, h - 6, -1, -1)):
        p.drawLine(QPointF(cx, cy), QPointF(cx + dx * L, cy))
        p.drawLine(QPointF(cx, cy), QPointF(cx, cy + dy * L))
    # Глитч
    g = random.Random(int(t * 6) if anim else 0)  # nosec B311 — безендіру/ЖИ үшін, криптография емес
    for _ in range(7):
        p.fillRect(QRectF(g.random() * w, g.random() * h, g.uniform(30, 200), g.uniform(2, 9)),
                   C(g.choice([yellow, cyan, "#FF2A6D"]), 110))


MATRIX_CHARS = "ｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿﾀﾁﾂﾃﾄﾅﾆﾇﾈﾉﾊﾋﾌﾍﾎ0123456789ZXCVBNM<>*+=:"


def paint_matrix(p, w, h, c, t, anim):
    dark = c["mode"] == "dark"
    p.fillRect(QRectF(0, 0, w, h), C(c["bg"]))
    font = QFont("MS Gothic", 12)
    p.setFont(font)
    cw, ch = 14, 16
    rnd = random.Random(13)  # nosec B311 — безендіру/ЖИ үшін, криптография емес
    green = c["primary"] if dark else mix(c["primary"], "#000000", 0.45)
    for col in range(int(w // cw) + 1):
        speed, offset, length = rnd.uniform(40, 140), rnd.uniform(0, h * 2), rnd.randint(8, 26)
        head = (offset + t * speed) % (h + length * ch)
        for k in range(length):
            y = head - k * ch
            if y < -ch or y > h + ch:
                continue
            idx = (col * 31 + int(y // ch) * 17 + (int(t * 7) if k == 0 else 0)) % len(MATRIX_CHARS)
            if k == 0:
                p.setPen(C("#E6FFE9" if dark else "#003B12", 240))
            else:
                p.setPen(C(green, 210 * (1 - k / length)))
            p.drawText(QPointF(col * cw, y), MATRIX_CHARS[idx])


def paint_naruto(p, w, h, c, t, anim):
    dark = c["mode"] == "dark"
    p.fillRect(QRectF(0, 0, w, h), C(c["bg"]))
    blob(p, w * 0.75, h * 0.7, max(w, h) * 0.6, c["primary"], 60 if dark else 50)
    cx, cy = w * 0.8, h * 0.72
    ink = "#000000" if dark else "#3A2005"
    # Аниме «жылдамдық сызықтары»
    p.setPen(QPen(C(ink if not dark else "#FFFFFF", 16), 2))
    rnd = random.Random(8)  # nosec B311 — безендіру/ЖИ үшін, криптография емес
    for _ in range(60):
        a = rnd.random() * math.tau
        r1, r2 = rnd.uniform(0.35, 0.5) * max(w, h), max(w, h)
        p.drawLine(QPointF(cx + math.cos(a) * r1, cy + math.sin(a) * r1),
                   QPointF(cx + math.cos(a) * r2, cy + math.sin(a) * r2))
    # Ирек (спираль)
    path = QPainterPath()
    rot = t * 0.6 if anim else 0
    R = min(w, h) * 0.30
    for i in range(0, 361):
        th = i / 360 * 3.2 * math.pi
        r = R * th / (3.2 * math.pi)
        pt = QPointF(cx + math.cos(th + rot) * r, cy + math.sin(th + rot) * r)
        path.moveTo(pt) if i == 0 else path.lineTo(pt)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(rpen(C(c["primary"], 110), 8))
    p.drawPath(path)
    # Көк чакра бөлшектері
    p.setPen(Qt.PenStyle.NoPen)
    for _ in range(24):
        x0, y0, ph = rnd.random() * w, rnd.random() * h, rnd.random() * 6
        x = x0 + math.cos(t + ph) * 10
        y = (y0 - (t * 20 if anim else 0)) % h
        p.setBrush(C(c["accent"], 120 + 80 * math.sin(t * 2 + ph)))
        p.drawEllipse(QPointF(x, y), 3, 3)


def paint_starwars(p, w, h, c, t, anim):
    dark = c["mode"] == "dark"
    if dark:
        vgradient(p, w, h, [(0, c["bg"]), (1, mix(c["bg"], c["primary"], 0.12))])
        stars(p, w, h, t if anim else 0, int(w * h / 3500) + 40, "#FFFFFF", seed=2)
        if anim:  # гиперкеңістік сызықтары
            cx, cy, maxr = w / 2, h / 2, math.hypot(w, h) / 2
            rnd = random.Random(6)  # nosec B311 — безендіру/ЖИ үшін, криптография емес
            for _ in range(36):
                a, ph = rnd.random() * math.tau, rnd.random()
                r1 = ((t * 0.35 + ph) % 1) ** 2 * maxr
                r2 = r1 + 8 + r1 * 0.25
                p.setPen(QPen(C("#CFE8FF", 200 * r1 / maxr), 1.5))
                p.drawLine(QPointF(cx + math.cos(a) * r1, cy + math.sin(a) * r1),
                           QPointF(cx + math.cos(a) * r2, cy + math.sin(a) * r2))
    else:  # шөл ғаламшары: екі күн, құм төбелер
        vgradient(p, w, h, [(0, c["bg"]), (1, "#F2B872")])
        blob(p, w * 0.78, h * 0.18, 70, "#FFB347", 255)
        blob(p, w * 0.86, h * 0.26, 45, "#FFE29A", 255)
        for k, col in enumerate(("#E8A867", "#D88F4E", "#C47A3B")):
            dune = QPainterPath(QPointF(0, h))
            base = h * (0.72 + k * 0.09)
            for x in range(0, int(w) + 20, 20):
                dune.lineTo(x, base + math.sin(x / (120 + k * 40) + k) * 18)
            dune.lineTo(w, h)
            dune.closeSubpath()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(C(col))
            p.drawPath(dune)
    # Жарық қылыштары (жалпы)
    for (x1, y1, x2, y2, col) in ((0.06, 0.95, 0.30, 0.55, c["primary"]),
                                  (0.30, 0.95, 0.07, 0.58, c["accent"])):
        pulse = 1 + 0.15 * math.sin(t * 8) if anim else 1
        p.setPen(rpen(C(col, 70), 12 * pulse))
        p.drawLine(QPointF(w * x1, h * y1), QPointF(w * x2, h * y2))
        p.setPen(rpen(C("#FFFFFF", 230), 3))
        p.drawLine(QPointF(w * x1, h * y1), QPointF(w * x2, h * y2))


def paint_synthwave(p, w, h, c, t, anim):
    dark = c["mode"] == "dark"
    horizon = h * 0.62
    if dark:
        vgradient(p, w, horizon, [(0, c["bg"]), (0.7, "#3A0A4A"), (1, mix(c["primary"], "#3A0A4A", 0.4))])
        stars(p, w, horizon * 0.7, t if anim else 0, 50, "#FFFFFF", seed=4)
        ground = "#0D0218"
    else:
        vgradient(p, w, horizon, [(0, c["bg"]), (1, "#FFC6A8")])
        ground = "#F3E3FF"
    sky_bottom = "#3A0A4A" if dark else "#FFC6A8"
    striped_sun(p, w * 0.5, horizon, min(w * 0.26, h * 0.32), c["accent"], c["primary"], sky_bottom)
    p.fillRect(QRectF(0, horizon, w, h - horizon), C(ground))
    # Перспективалық тор
    pen = QPen(C(c["primary"], 190), 1.5)
    p.setPen(pen)
    vx = w / 2
    for i in range(-14, 15):
        p.drawLine(QPointF(vx + i * 8, horizon), QPointF(vx + i * w * 0.12, h))
    shift = (t * 0.6) % 1 if anim else 0
    for i in range(14):
        k = (i + shift) / 14
        y = horizon + (h - horizon) * k * k
        p.drawLine(QPointF(0, y), QPointF(w, y))
    p.setPen(QPen(C(c["primary"], 255), 2))
    p.drawLine(QPointF(0, horizon), QPointF(w, horizon))


def palm(p, x, y, height, lean, color):
    """Пальма силуэті: иілген діңі + жапырақтары."""
    top = QPointF(x + lean, y - height)
    trunk = QPainterPath(QPointF(x, y))
    trunk.quadTo(QPointF(x + lean * 0.2, y - height * 0.6), top)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(rpen(C(color), max(3, height * 0.032)))
    p.drawPath(trunk)
    p.setPen(rpen(C(color), max(2, height * 0.016)))
    for ang in (-160, -130, -100, -70, -40, -15, 15):
        a = math.radians(ang)
        L = height * 0.45
        end = QPointF(top.x() + math.cos(a) * L, top.y() + math.sin(a) * L * 0.5 + L * 0.35)
        ctrl = QPointF(top.x() + math.cos(a) * L * 0.6, top.y() - L * 0.25)
        leaf = QPainterPath(top)
        leaf.quadTo(ctrl, end)
        p.drawPath(leaf)


def paint_vicecity(p, w, h, c, t, anim):
    dark = c["mode"] == "dark"
    horizon = h * 0.66
    if dark:
        vgradient(p, w, horizon, [(0, c["bg"]), (0.45, "#4A1660"), (0.8, c["primary"]), (1, "#FF9E5E")])
        sea_top, sea_bottom, sil = "#1B2F55", "#0B1026", "#12071C"
    else:
        vgradient(p, w, horizon, [(0, "#8FF0E6"), (0.6, "#FFC0DA"), (1, "#FFB37A")])
        sea_top, sea_bottom, sil = "#4FD8D0", "#2AA3B8", "#5A2A6A"
    striped_sun(p, w * 0.62, horizon, min(w * 0.18, h * 0.24), "#FFE36E", c["primary"],
                "#FF9E5E" if dark else "#FFB37A")
    g = QLinearGradient(0, horizon, 0, h)
    g.setColorAt(0, C(sea_top))
    g.setColorAt(1, C(sea_bottom))
    p.fillRect(QRectF(0, horizon, w, h - horizon), QBrush(g))
    # Толқындағы күн шағылысы
    shift = t * 30 if anim else 0
    for i in range(10):
        y = horizon + 6 + i * (h - horizon) / 11
        ww = (60 - i * 4) * (1 + 0.2 * math.sin(t * 2 + i))
        x = w * 0.62 + math.sin((shift + i * 20) / 30) * 6
        p.fillRect(QRectF(x - ww / 2, y, ww, 2), C(c["accent"] if i % 2 else "#FFE36E", 150))
    sway = (math.sin(t * 0.9) * w * 0.012) if anim else 0  # желде тербелу
    palm(p, w * 0.08, h + 5, h * 0.75, w * 0.08 + sway, sil)
    palm(p, w * 0.18, h + 5, h * 0.55, -w * 0.03 + sway * 0.8, sil)
    palm(p, w * 0.95, h + 5, h * 0.65, -w * 0.07 + sway, sil)


def paint_space(p, w, h, c, t, anim):
    dark = c["mode"] == "dark"
    p.fillRect(QRectF(0, 0, w, h), C(c["bg"]))
    blob(p, w * (0.3 + 0.08 * math.sin(t * 0.2)), h * (0.35 + 0.06 * math.cos(t * 0.17)),
         max(w, h) * 0.55, c["primary"], 70 if dark else 50)
    blob(p, w * (0.75 - 0.07 * math.sin(t * 0.15)), h * 0.75, max(w, h) * 0.45,
         c["accent"], 50 if dark else 40)
    stars(p, w, h, t if anim else 0, int(w * h / 3000) + 40, "#FFFFFF" if dark else "#6A5ACD", seed=9)
    # Сақиналы ғаламшар
    cx, cy, R = w * 0.82, h * 0.24, min(w, h) * 0.12
    ring = QRectF(cx - R * 1.9, cy - R * 0.45, R * 3.8, R * 0.9)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(C(c["accent"], 150), 3))
    p.drawEllipse(ring)
    g = QRadialGradient(QPointF(cx - R * 0.4, cy - R * 0.4), R * 1.6)
    g.setColorAt(0, C(mix(c["primary"], "#FFFFFF", 0.5)))
    g.setColorAt(1, C(mix(c["primary"], "#000000", 0.6)))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(g))
    p.drawEllipse(QPointF(cx, cy), R, R)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(C(c["accent"], 200), 3))
    p.drawArc(ring, 180 * 16, 180 * 16)  # сақинаның алдыңғы жартысы
    if anim:  # құйрықты жұлдыз
        ph = (t % 6) / 6
        if ph < 0.2:
            k = ph / 0.2
            x, y = w * (0.05 + k * 0.6), h * (0.08 + k * 0.3)
            tail = QLinearGradient(QPointF(x, y), QPointF(x - 80, y - 40))
            tail.setColorAt(0, C("#FFFFFF", 255))
            tail.setColorAt(1, C("#FFFFFF", 0))
            p.setPen(QPen(QBrush(tail), 2))
            p.drawLine(QPointF(x, y), QPointF(x - 80, y - 40))


PAINTERS = {
    "neon": paint_neon, "minecraft": paint_minecraft, "anime": paint_anime,
    "assassin": paint_assassin, "witcher": paint_witcher, "cyberpunk": paint_cyberpunk,
    "matrix": paint_matrix, "naruto": paint_naruto, "starwars": paint_starwars,
    "synthwave": paint_synthwave, "vicecity": paint_vicecity, "space": paint_space,
}


def paint_scene(p: QPainter, w: float, h: float, theme, palette: dict, t: float, animated: bool):
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    PAINTERS.get(theme.key, paint_neon)(p, w, h, palette, t, animated)


# =====================================================================
#             ӨЗ СУРЕТТЕРІҢІЗ: ФОН ЖӘНЕ БАСТЫ КЕЙІПКЕР
# =====================================================================
# desktop/assets/backgrounds/<тақырып>.png  — толық фон суреті
# desktop/assets/characters/<тақырып>.png   — кейіпкер (мөлдір фонды PNG жақсы)
# <тақырып> = neon, minecraft, anime, assassin, witcher, cyberpunk, matrix,
#             naruto, starwars, synthwave, vicecity, space

ASSETS = Path(__file__).resolve().parent.parent / "assets"
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp")
_image_cache: dict = {}


def find_image(folder: str, key: str) -> Path | None:
    for ext in IMAGE_EXTS:
        path = ASSETS / folder / f"{key}{ext}"
        if path.exists():
            return path
    return None


def scaled_image(path: Path, w: float, h: float, cover: bool) -> QPixmap | None:
    """Суретті керек өлшемге келтіру (нәтиже сақталады — әр кадрда қайта масштабталмайды)."""
    key = (str(path), path.stat().st_mtime, int(w), int(h), cover)
    if key not in _image_cache:
        if len(_image_cache) > 60:
            _image_cache.clear()
        src = QPixmap(str(path))
        if src.isNull():
            _image_cache[key] = None
        else:
            mode = (Qt.AspectRatioMode.KeepAspectRatioByExpanding if cover
                    else Qt.AspectRatioMode.KeepAspectRatio)
            _image_cache[key] = src.scaled(max(1, int(w)), max(1, int(h)), mode,
                                           Qt.TransformationMode.SmoothTransformation)
    return _image_cache[key]


def paint_user_images(p: QPainter, w, h, theme, pal, t, animated, place: str):
    """Пайдаланушы салған фон мен кейіпкерді салу.
    place: "window" (терезе фоны), "panel" (бүйір мәзір), "card" (тақырып карточкасы)."""
    bg = find_image("backgrounds", theme.key)
    if bg:
        pix = scaled_image(bg, w, h, cover=True)
        if pix:
            p.save()
            p.setOpacity(0.85)  # астынан тақырып анимациясы сәл көрініп тұрады
            p.drawPixmap(int((w - pix.width()) / 2), int((h - pix.height()) / 2), pix)
            p.restore()
    hero = find_image("characters", theme.key)
    if hero:
        if place == "window":
            box_w, box_h, margin = w * 0.42, h * 0.9, 24
        elif place == "panel":
            box_w, box_h, margin = w * 0.9, h * 0.92, 0
        else:
            box_w, box_h, margin = w * 0.45, h * 0.95, 6
        pix = scaled_image(hero, box_w, box_h, cover=False)
        if pix:
            bob = math.sin(t * 1.6) * 5 if animated else 0  # «тыныс алу» қозғалысы
            x = (w - pix.width()) / 2 if place == "panel" else w - pix.width() - margin
            y = h - pix.height() + bob + (4 if animated else 0)
            # Кейіпкердің артындағы неон жарқыл
            blob(p, x + pix.width() / 2, y + pix.height() * 0.55, max(pix.width(), pix.height()) * 0.6,
                 pal["primary"], 70)
            p.drawPixmap(int(x), int(y), pix)


# =====================================================================
#                              ВИДЖЕТ
# =====================================================================

class SceneWidget(QWidget):
    """Тақырып суретін фон ретінде салатын виджет.

    animated — қозғала ма (15 кадр/с, тек көрініп тұрғанда)
    fade     — 0..1: суретті фон түсімен жабу (мәтін анық оқылуы үшін)
    radius   — бұрыштарды дөңгелектеу; border — жиек сызу
    theme_key/caption — басқа тақырыпты көрсету (тақырып карточкалары үшін)
    """

    def __init__(self, animated=False, fade=0.0, radius=None, border=False,
                 theme_key: str | None = None, caption: bool = False, parent=None):
        super().__init__(parent)
        self.animated, self.fade, self.radius, self.border = animated, fade, radius, border
        self.theme_key, self.caption = theme_key, caption
        self.selected = False
        self._cache: tuple | None = None
        self.clock = QElapsedTimer()
        self.clock.start()
        self.timer = QTimer(self)
        self.timer.setInterval(80)  # ~12 кадр/с
        self.timer.timeout.connect(self.update)
        theme_manager.changed.connect(self._invalidate)

    def _invalidate(self):
        self._cache = None
        self._sync_timer()
        self.update()

    def _sync_timer(self):
        """Анимация тек виджет көрініп тұрғанда және баптауда қосулы болса жүреді."""
        if self.animated and theme_manager.animate and self.isVisible():
            if not self.timer.isActive():
                self.timer.start()
        else:
            self.timer.stop()

    def showEvent(self, event):
        self._sync_timer()
        super().showEvent(event)

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def resizeEvent(self, event):
        self._cache = None
        super().resizeEvent(event)

    def current(self):
        theme = THEMES_BY_KEY[self.theme_key] if self.theme_key else theme_manager.theme
        pal = build_palette(theme, theme_manager.mode) if self.theme_key else theme_manager.palette
        return theme, pal

    def _radius(self, theme) -> float:
        return theme.radius if self.radius is None else self.radius

    def paintEvent(self, event):
        theme, pal = self.current()
        w, h = self.width(), self.height()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self._radius(theme)
        if r:
            clip = QPainterPath()
            clip.addRoundedRect(QRectF(0, 0, w, h), r, r)
            p.setClipPath(clip)

        if self.animated:
            self._draw(p, theme, pal, w, h, self.clock.elapsed() / 1000)
        else:
            key = (theme.key, pal["mode"], w, h, self.fade)
            if not self._cache or self._cache[0] != key:
                pix = QPixmap(max(1, w), max(1, h))
                pix.fill(Qt.GlobalColor.transparent)
                pp = QPainter(pix)
                self._draw(pp, theme, pal, w, h, 0)
                pp.end()
                self._cache = (key, pix)
            p.drawPixmap(0, 0, self._cache[1])

        if self.caption:  # бүйір мәзірдегі суреттің астындағы жазу
            # Жазу оқылуы үшін астына күңгірт жолақ
            band = QLinearGradient(0, h - 44, 0, h)
            band.setColorAt(0, C("#000000", 0))
            band.setColorAt(1, C("#000000", 170))
            p.fillRect(QRectF(0, h - 44, w, 44), QBrush(band))
            p.setClipping(False)
            f = QFont(pal["title_font"], 7 if pal["title_font"] == "Press Start 2P" else 9)
            f.setBold(True)
            p.setFont(f)
            from i18n import tr  # сурет астындағы жазу да таңдалған тілде
            tagline = tr(theme.tagline)
            text = tagline.upper() if theme.upper else tagline
            rect = QRectF(10, h - 30, w - 20, 24)
            text = p.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, int(rect.width()))
            p.setPen(C("#000000", 200))
            p.drawText(rect.translated(1, 1), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text)
            p.setPen(C("#FFFFFF", 240))
            p.drawText(rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text)

        if self.border or self.selected:
            p.setClipping(False)
            width = 3 if self.selected else 1
            p.setPen(QPen(C(pal["primary"], 255 if self.selected else 140), width))
            p.setBrush(Qt.BrushStyle.NoBrush)
            half = width / 2
            p.drawRoundedRect(QRectF(half, half, w - width, h - width), r, r)
        p.end()

    def _draw(self, p, theme, pal, w, h, t):
        paint_scene(p, w, h, theme, pal, t, self.animated)
        place = "panel" if self.caption else ("card" if self.theme_key else "window")
        paint_user_images(p, w, h, theme, pal, t, self.animated, place)
        if self.fade:
            p.fillRect(QRectF(0, 0, w, h), C(pal["bg"], self.fade * 255))
