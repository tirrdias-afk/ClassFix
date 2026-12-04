"""Демо (тест) деректерін толтыру скрипті.

Қосады:
  • 12 демо пайдаланушы (6 мұғалім, 6 студент) — пошта: ...@demo.classfix.kz
  • қосымша ғимарат пен аудиториялар
  • әр аудиторияға заттар (инвентарь)
  • соңғы 6 айдағы ~60 өтінім, олардың мәртебе тарихы және әрекеттер журналы

Барлық демо пайдаланушылардың құпиясөзі: Test1234

Іске қосу (backend папкасынан):
    python seed_demo.py
Қайта іске қоссаңыз, ештеңе қайталанбайды (демо бар болса, тоқтайды).
"""
import random
import sys
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select

from app.database import SessionLocal
from app.models import (ActionLog, Building, Category, Issue, IssueStatusHistory, Item, Room,
                        User)
from app.security import hash_password

DEMO_DOMAIN = "demo.classfix.kz"
DEMO_PASSWORD = "Test1234"
rnd = random.Random(2026)  # бірдей нәтиже беру үшін тұрақты «тұқым»

TEACHERS = [
    ("Айгүл Нұрланова", "Ақпараттық жүйелер кафедрасы"),
    ("Ерлан Жұмабаев", "Математика кафедрасы"),
    ("Сәуле Әбенова", "Физика кафедрасы"),
    ("Бауыржан Төлеген", "Ақпараттық жүйелер кафедрасы"),
    ("Гүлнар Исаева", "Химия кафедрасы"),
    ("Нұрлан Ахметов", "Шет тілдері кафедрасы"),
]
STUDENTS = [
    "Әлихан Қайратұлы", "Аружан Ерланқызы", "Темірлан Нұрболұлы",
    "Дана Бекзатқызы", "Ерасыл Маратұлы", "Жансая Асхатқызы",
]
LATIN = str.maketrans({"ә": "a", "ғ": "g", "қ": "q", "ң": "n", "ө": "o", "ұ": "u", "ү": "u",
                       "һ": "h", "і": "i", "а": "a", "б": "b", "в": "v", "г": "g", "д": "d",
                       "е": "e", "ж": "zh", "з": "z", "и": "i", "й": "i", "к": "k", "л": "l",
                       "м": "m", "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t",
                       "у": "u", "ф": "f", "х": "h", "ц": "ts", "ч": "ch", "ш": "sh",
                       "щ": "sh", "ы": "y", "э": "e", "ю": "yu", "я": "ya", " ": "."})

DEMO_ROOMS = 16  # 7-корпустың қанша кабинетіне зат пен өтінім толтырамыз
ROOM_KINDS = [("lecture", 80), ("computer", 30), ("seminar", 30), ("laboratory", 20)]

# (атауы, санат, баға_мин, баға_макс)
COMMON_ITEMS = [
    ("Проектор Epson EB-X41", "Электроника", 250_000, 400_000),
    ("Проекциялық экран", "Электроника", 40_000, 80_000),
    ("Маркерлік тақта", "Жиһаз", 60_000, 120_000),
    ("Оқытушы үстелі", "Жиһаз", 50_000, 90_000),
    ("Кондиционер LG", "Басқа", 250_000, 450_000),
    ("Розетка блогы", "Электр", 3_000, 8_000),
    ("LED шамдар", "Электр", 15_000, 30_000),
    ("Радиатор", "Сантехника", 40_000, 70_000),
    ("Терезе блогы", "Терезе/Есік", 80_000, 150_000),
    ("Кіреберіс есік", "Терезе/Есік", 60_000, 120_000),
    ("Wi-Fi нүктесі TP-Link", "Желі", 30_000, 60_000),
]
TYPE_ITEMS = {
    "lecture": [("Студент парталары", "Жиһаз", 300_000, 600_000),
                ("Орындықтар жиынтығы", "Жиһаз", 200_000, 400_000),
                ("Динамиктер жүйесі", "Электроника", 80_000, 150_000)],
    "seminar": [("Дөңгелек үстел", "Жиһаз", 90_000, 160_000),
                ("Smart TV 65\"", "Электроника", 350_000, 500_000)],
    "computer": [(f"Компьютер ПК-{n}", "Электроника", 300_000, 500_000) for n in range(1, 5)]
                + [("Монитор Dell 24\"", "Электроника", 80_000, 120_000),
                   ("Желілік коммутатор", "Желі", 60_000, 110_000)],
    "laboratory": [("Микроскоп Levenhuk", "Басқа", 150_000, 300_000),
                   ("Зертханалық раковина", "Сантехника", 70_000, 120_000),
                   ("Сорғыш шкаф", "Жиһаз", 400_000, 700_000)],
    "other": [],
}

# Санат бойынша ақау үлгілері: (тақырып, сипаттама, басымдық)
TEMPLATES = {
    "Электроника": [
        ("Проектор қосылмайды", "Проектор қуат алмайды, индикатор жанбайды.", "high"),
        ("Проектор кескіні бұлыңғыр", "Кескін анық емес, фокус реттелмейді.", "medium"),
        ("Компьютер іске қосылмайды", "Қуат батырмасын басқанда ештеңе болмайды.", "high"),
        ("Монитор жыпылықтайды", "Экран жиі өшіп-жанады, жұмыс істеу қиын.", "medium"),
        ("Динамиктен дыбыс шықпайды", "Видео көрсеткенде дыбыс жоқ.", "low"),
    ],
    "Жиһаз": [
        ("Парта сынған", "Партаның аяғы босап, қатты шайқалады.", "medium"),
        ("Орындықтың арқасы сынған", "Отыру қауіпті, студент құлап қалуы мүмкін.", "high"),
        ("Тақтадағы маркер өшпейді", "Тақта беті бүлінген, жазу өшпейді.", "low"),
        ("Шкаф есігі ашылмайды", "Құлып тұрып қалған.", "low"),
    ],
    "Электр": [
        ("Розетка істемейді", "Терезе жанындағы розеткада ток жоқ.", "medium"),
        ("Шамдар жанбайды", "Аудиторияның артқы жағындағы шамдар жанбайды.", "medium"),
        ("Ажыратқыш ұшқын шығарады", "Қауіпті! Ажыратқышты басқанда ұшқын шығады.", "critical"),
    ],
    "Сантехника": [
        ("Радиатор жылытпайды", "Аудиторияда суық, радиатор салқын.", "high"),
        ("Радиатордан су ағады", "Еденге су тамып тұр, шұғыл көмек керек.", "critical"),
        ("Раковина бітелген", "Су кетпейді.", "medium"),
    ],
    "Терезе/Есік": [
        ("Терезе жабылмайды", "Терезенің тұтқасы сынған, жел кіреді.", "medium"),
        ("Есік құлпы бұзылған", "Аудиторияны жабу мүмкін емес.", "high"),
        ("Терезе әйнегі жарылған", "Әйнекте үлкен жарық бар.", "high"),
    ],
    "Желі": [
        ("Wi-Fi ұстамайды", "Аудиторияда сымсыз желі жоқ.", "medium"),
        ("Интернет өте баяу", "Онлайн тест өткізу мүмкін емес.", "medium"),
    ],
    "Басқа": [
        ("Кондиционер шулайды", "Сабақ кезінде қатты шу шығарады.", "low"),
        ("Кондиционер суытпайды", "Аудиторияда өте ыстық.", "medium"),
        ("Жалюзи сынған", "Күн көзі тақтаға түсіп, көру қиын.", "low"),
    ],
}
COST_RANGE = {"Электроника": (5_000, 60_000), "Жиһаз": (3_000, 25_000),
              "Электр": (2_000, 15_000), "Сантехника": (5_000, 40_000),
              "Терезе/Есік": (5_000, 45_000), "Желі": (0, 20_000), "Басқа": (3_000, 30_000)}
COMMENTS_IN_PROGRESS = ["Шебер жіберілді", "Қосалқы бөлшек тапсырыс берілді",
                        "Жөндеу басталды", "Тексеру жүріп жатыр"]
COMMENTS_RESOLVED = ["Жөнделді, тексерілді", "Бөлшек ауыстырылды", "Жаңасымен ауыстырылды",
                     "Реттелді, жұмыс істейді"]
COMMENTS_REJECTED = ["Ақау табылмады", "Қайталанған өтінім", "Пайдаланушы қатесі"]


def email_for(name: str) -> str:
    return name.lower().translate(LATIN) + "@" + DEMO_DOMAIN


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    db = SessionLocal()

    if db.scalar(select(User).where(User.email.like(f"%@{DEMO_DOMAIN}"))):
        print("Демо деректер бұрыннан бар — ештеңе қосылмады.")
        return

    admin = db.scalar(select(User).where(User.role == "admin"))
    if admin is None:
        print("Алдымен init_db.py арқылы әкімшіні жасаңыз.")
        return

    categories = {c.name: c for c in db.scalars(select(Category))}
    now = datetime.now(timezone.utc)

    # 1. Пайдаланушылар
    password_hash = hash_password(DEMO_PASSWORD)
    teachers = [User(full_name=n, email=email_for(n), password_hash=password_hash,
                     role="teacher", department=d) for n, d in TEACHERS]
    students = [User(full_name=n, email=email_for(n), password_hash=password_hash,
                     role="student", department="Студент") for n in STUDENTS]
    db.add_all(teachers + students)
    print(f"Пайдаланушылар: {len(teachers)} мұғалім, {len(students)} студент")

    # 2. Кабинеттер: seed.sql жасаған 7-корпус кабинеттерінің бір бөлігін аламыз
    all_rooms = list(db.scalars(select(Room).join(Building).where(Building.name == "7-корпус")))
    if not all_rooms:
        print("7-корпус кабинеттері жоқ — алдымен init_db.py іске қосыңыз.")
        return
    rooms = rnd.sample(all_rooms, min(DEMO_ROOMS, len(all_rooms)))
    for room in rooms:
        room.room_type, room.capacity = rnd.choice(ROOM_KINDS)
    db.flush()
    print(f"Кабинеттер: {len(rooms)} (7-корпустағы {len(all_rooms)} кабинеттің ішінен)")

    # 3. Заттар
    items_by_room: dict[int, list[Item]] = {}
    for room in rooms:
        pool = rnd.sample(COMMON_ITEMS, 7) + TYPE_ITEMS.get(room.room_type, [])
        room_items = []
        for n, (name, cat, pmin, pmax) in enumerate(pool, start=1):
            item = Item(
                room_id=room.id, category_id=categories[cat].id, name=name,
                inventory_number=f"INV-{room.id:03d}-{n:02d}",
                purchase_date=date(rnd.randint(2015, 2025), rnd.randint(1, 12), rnd.randint(1, 28)),
                purchase_price=Decimal(rnd.randrange(pmin, pmax, 1000)),
                condition="working",
            )
            room_items.append(item)
        db.add_all(room_items)
        items_by_room[room.id] = room_items
    db.flush()
    print(f"Заттар: {sum(len(v) for v in items_by_room.values())}")

    # 4. Өтінімдер + мәртебе тарихы + әрекеттер журналы
    reporters = teachers * 2 + students  # мұғалімдер жиірек хабарлайды
    count = 0
    for _ in range(60):
        room = rnd.choice(rooms)
        reporter = rnd.choice(reporters)
        # Бөлмедегі кездейсоқ зат → оның санаты бойынша ақау үлгісі
        item = rnd.choice(items_by_room[room.id]) if rnd.random() < 0.8 else None
        cat_name = next(n for n, c in categories.items() if c.id == item.category_id) if item \
            else rnd.choice(list(TEMPLATES))
        title, desc, priority = rnd.choice(TEMPLATES[cat_name])
        if rnd.random() < 0.25:  # басымдықты сәл өзгертеміз
            priority = rnd.choice(("low", "medium", "high", "critical"))

        created = now - timedelta(days=rnd.uniform(0.2, 180), hours=rnd.uniform(0, 8))
        age_days = (now - created).days
        # Ескі өтінімдер көбіне жөнделген, жаңалары — ашық
        if age_days > 30:
            final = rnd.choices(["resolved", "rejected", "in_progress"], [80, 12, 8])[0]
        elif age_days > 7:
            final = rnd.choices(["resolved", "in_progress", "new", "rejected"], [50, 30, 12, 8])[0]
        else:
            final = rnd.choices(["new", "in_progress", "resolved"], [50, 35, 15])[0]

        # Мәртебе өзгерістерінің уақыттарын алдын ала есептейміз
        steps = {"new": [], "in_progress": ["in_progress"], "resolved": ["in_progress", "resolved"],
                 "rejected": ["rejected"]}[final]
        t = created
        timeline = []  # (ескі, жаңа, уақыт, түсініктеме)
        old = "new"
        for step in steps:
            t = min(t + timedelta(hours=rnd.uniform(2, 24 * 5)), now)
            comment = rnd.choice({"in_progress": COMMENTS_IN_PROGRESS,
                                  "resolved": COMMENTS_RESOLVED,
                                  "rejected": COMMENTS_REJECTED}[step])
            timeline.append((old, step, t, comment))
            old = step

        cost = None
        if final == "resolved":
            low, high = COST_RANGE[cat_name]
            cost = Decimal(rnd.randrange(low, high + 1, 500))

        # Өтінімді бірден соңғы күйімен жазамыз (кейін UPDATE болмайды —
        # әйтпесе триггер updated_at-ті «қазір» деп қояр еді)
        issue = Issue(room_id=room.id, item_id=item.id if item else None,
                      category_id=categories[cat_name].id, reporter_id=reporter.id,
                      title=title, description=desc, priority=priority, status=final,
                      repair_cost=cost, created_at=created, updated_at=t,
                      resolved_at=t if final == "resolved" else None)
        db.add(issue)
        db.flush()

        db.add(IssueStatusHistory(issue_id=issue.id, old_status=None, new_status="new",
                                  changed_by=reporter.id, comment="Өтінім жасалды",
                                  changed_at=created))
        db.add(ActionLog(user_id=reporter.id, action="create", entity="issue",
                         entity_id=issue.id, details={"title": title}, created_at=created))
        for old_s, new_s, when, comment in timeline:
            db.add(IssueStatusHistory(issue_id=issue.id, old_status=old_s, new_status=new_s,
                                      changed_by=admin.id, comment=comment, changed_at=when))
            db.add(ActionLog(user_id=admin.id, action="status", entity="issue",
                             entity_id=issue.id, details={"from": old_s, "to": new_s},
                             created_at=when))

        if item:
            item.condition = {"new": "broken", "in_progress": "in_repair"}.get(final, "working")
        count += 1

    db.commit()
    print(f"Өтінімдер: {count} (мәртебе тарихымен)")
    print(f"\nДайын! Демо мұғалім ретінде кіру: {teachers[0].email} / {DEMO_PASSWORD}")


if __name__ == "__main__":
    main()
