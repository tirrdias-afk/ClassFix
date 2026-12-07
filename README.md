<div align="center">

# ⚡ ClassFix

### Университет аудиториясындағы сынған заттарды хабарлап, жөнделгенше бақылайтын жүйе

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![PySide6](https://img.shields.io/badge/PySide6-Qt%206-41CD52?logo=qt&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-API-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-ДБ-4169E1?logo=postgresql&logoColor=white)
[![ClassFix tests](https://github.com/tirrdias-afk/ClassFix/actions/workflows/tests.yml/badge.svg)](https://github.com/tirrdias-afk/ClassFix/actions/workflows/tests.yml)
![Tests](https://img.shields.io/badge/тесттер-123%20өтті-22C55E)

**Турарбек Нурасыл** — Frontend &nbsp;·&nbsp; **Халила Диас** — Backend

### 🎬 [Бейнеролигін көру / жүктеу](../../releases/latest)

<img src="docs/screenshots/04_issues.png" alt="ClassFix — өтінімдер беті" width="900">

</div>

---

## 📌 Жоба туралы

Аудиторияда проектор, розетка, парта не кран сынса — мұғалім **ClassFix** арқылы бірнеше секундта хабарлайды.
Жүйенің жасанды интеллекті ақау түрін анықтап, сәйкес **шеберді** ұсынады, әкімші оны шақырып, мәртебесін
«Жаңа → Жөнделуде → Жөнделді» деп өзгертеді. Барлығы статистикаға, ЖИ болжамына және есептерге түседі.

```mermaid
flowchart LR
    D["🖥 Десктоп (PySide6)<br/>әкімші · мұғалім"] -->|HTTP + JWT| A["⚙️ FastAPI<br/>46 эндпоинт"]
    M["📱 Мобильді қосымша<br/>студенттер · кейін"] -.->|HTTP + JWT| A
    A --> P[("🐘 PostgreSQL<br/>16 кесте · 4 көрініс · 3 триггер")]
```

Деректер құрылымы: **негізгі ДБ → 1…7-корпус → қабат → кабинет**. 7-корпуста 12 қабат, әр қабатта 8 кабинет
(нөмірі = қабат·100 + n: 501…508, 1201…1208).

## ✨ Мүмкіндіктері

| | |
|---|---|
| 🔐 **Тіркеу және кіру** | bcrypt хэш, JWT токен, рөлдер (әкімші / мұғалім), құпиясөзді email-ге келген кодпен қалпына келтіру |
| 📝 **Өтінімдер** | Корпус → Қабат → Кабинет сатылы таңдауы, іздеу, сүзгі, сұрыптау, мәртебе тарихы |
| 🧑‍🔧 **Шеберлер** | ақау түріне қарай сүзілетін тізім: электрик, сантехник, IT-маман, желі әкімшісі, ұста…; «Шеберлер» беті — қосу, өзгерту, жұмыстан босату, әр шебердің жүктемесі |
| ⏰ **Мерзім (SLA)** | басымдыққа қарай шешілу мерзімі (шұғыл — 1, жоғары — 3, орташа — 7, төмен — 14 күн); мерзімі өткендер қызылмен белгіленеді, бөлек карточка мен сүзгі |
| 🔔 **Хабарландыру** | әкімшіге жаңа өтінім түскенде Windows хабарландыруы (әр 30 секунд тексереді) |
| 🌐 **3 тіл** | қазақша / русский / English — бағдарлама ішінде бір батырмамен ауысады, таңдау есте сақталады |
| 📷 **Сурет** | сынған затты камерамен түсіру немесе файлдан таңдау (JPEG/PNG, 5 МБ-қа дейін) |
| 🤖 **Өз ЖИ-іміз** | Naive Bayes — ақау түрі мен басымдық; сызықтық регрессия — келесі айдың болжамы; ұсыныстар мен түсіндірме. 3 деректер жиынында тексерілді |
| ⚖️ **Шешім қабылдау** | SAW әдісі: баға, мерзім, сапа, кепілдік бойынша ең тиімді жөндеу нұсқасы |
| 📊 **Статистика** | шешілу пайызы, орташа жөндеу уақыты, шығын, QtCharts графиктері |
| 📄 **Есептер** | PDF / XLSX / CSV экспорт және email-мен жіберу |
| 🕓 **Тарих** | әр әрекет `action_log`-қа жазылады, іздеу мен сүзгі |
| 🎨 **12 тақырып** | Неон, Minecraft, Аниме, Ассасин, Ведьмак, Киберпанк, Матрица, Наруто, Жұлдызды соғыстар, Синтвейв, Вайс-Сити, Ғарыш — ақ/қара режим, анимацияланған фон |

## 🖼 Скриншоттар

<table>
<tr>
<td width="50%"><img src="docs/animation/shots/a01_new_issue_form.png" alt="Жаңа өтінім"><br><sub>Жаңа өтінім: ЖИ ұсынысы, шебер, сурет</sub></td>
<td width="50%"><img src="docs/animation/shots/a02_issue_detail_worker_photo.png" alt="Өтінім мәліметі"><br><sub>Өтінім мәліметі: шебер, сурет, мәртебе тарихы</sub></td>
</tr>
<tr>
<td><img src="docs/screenshots/05_stats.png" alt="Статистика"><br><sub>Статистика</sub></td>
<td><img src="docs/screenshots/12_ai_analysis.png" alt="ЖИ талдау"><br><sub>Жасанды интеллект</sub></td>
</tr>
<tr>
<td><img src="docs/screenshots/15_decision_saw.png" alt="SAW"><br><sub>SAW — нұсқаларды салыстыру</sub></td>
<td><img src="docs/animation/shots/a03_rooms_floor5.png" alt="Аудиториялар"><br><sub>Аудиториялар: 7-корпус, 5-қабат</sub></td>
</tr>
<tr>
<td><img src="docs/screenshots/01_login.png" alt="Кіру"><br><sub>Кіру терезесі</sub></td>
<td><img src="docs/screenshots/11_themes.png" alt="Тақырыптар"><br><sub>12 тақырып</sub></td>
</tr>
<tr>
<td><img src="docs/screenshots/20_theme_minecraft_dark.png" alt="Minecraft"><br><sub>«Minecraft» тақырыбы</sub></td>
<td><img src="docs/screenshots/20_theme_anime_light.png" alt="Аниме"><br><sub>«Аниме» тақырыбы, ақ режим</sub></td>
</tr>
</table>

## 👥 Команда

| | Рөлі | Не істеді |
|---|---|---|
| **Турарбек Нурасыл** | Frontend | PySide6 интерфейсі: 9 бет, 8 диалог, камера терезесі, QtCharts графиктері, 12 тақырып, 3 тіл, хабарландырулар, 42 интерфейс тесті |
| **Халила Диас** | Backend | FastAPI, PostgreSQL схемасы мен триггерлері, JWT/bcrypt, SAW, өз ЖИ-і, шеберлер, SLA мерзімі, email, PDF/Excel есептер, 81 API/ДБ/қауіпсіздік тесті, жүктемелік тест, CI |

## 📁 Құрылым

```
ClassFix/
├── backend/                 ← Диас: FastAPI + PostgreSQL
│   ├── app/
│   │   ├── main.py              API кіру нүктесі, қателерді өңдеу
│   │   ├── models.py            кестелер (SQLAlchemy ORM)
│   │   ├── security.py          bcrypt, JWT, рөлдер
│   │   ├── routers/             auth, issues, rooms, workers, stats, decision, ai, history, reports
│   │   └── services/            ai.py (Naive Bayes + болжам), saw.py, emailer.py, report_builder.py
│   ├── database/                schema.sql, seed.sql, queries.sql, миграциялар
│   ├── tests/                   81 pytest тест (бөлек classfix_test базасы), оның ішінде test_lab8_*
│   ├── init_db.py · seed_demo.py · ai_evaluation.py
├── desktop/                 ← Нурасыл: PySide6
│   ├── main.py · api_client.py · config.py · i18n.py (3 тіл)
│   ├── assets/                  қаріптер, кейіпкерлер, фондар
│   ├── ui/                      theme.py, decor.py, charts.py, pages/, dialogs/
│   └── tests/                   42 интерфейс тесті
├── loadtest/                Locust жүктемелік тесті және нәтижелері (results/)
├── .github/workflows/       GitHub Actions: тесттер + Bandit
└── docs/                    есептер, ER-диаграмма (docs/database), скриншоттар
```

## 🚀 Бірінші рет іске қосу

1. Виртуалды орта және тәуелділіктер (жоба папкасынан):
   ```powershell
   python -m venv .venv
   .venv\Scripts\pip install -r backend\requirements.txt -r desktop\requirements.txt
   ```
2. `backend\.env.example` → `backend\.env` деп көшіріп, PostgreSQL құпиясөзін және `SECRET_KEY` жазыңыз.
3. Базаны және әкімшіні жасау: `cd backend` → `..\.venv\Scripts\python init_db.py`
4. (Қаласаңыз) демо деректер: `..\.venv\Scripts\python seed_demo.py` — демо мұғалім `aigul.nurlanova@demo.classfix.kz`, құпиясөз `Test1234`.

## ▶️ Күнделікті іске қосу

Терминал 1 — Backend:
```powershell
cd backend
..\.venv\Scripts\uvicorn app.main:app --reload
```
API құжаттамасы: http://127.0.0.1:8000/docs

Көп пайдаланушы бір уақытта жұмыс істесе (50+), серверді бірнеше процеспен іске қосыңыз. Жүктемелік тест бойынша 100 пайдаланушыда жауап уақыты ~6 есе қысқарады:
```powershell
..\.venv\Scripts\uvicorn app.main:app --workers 4
```

Терминал 2 — Десктоп:
```powershell
cd desktop
..\.venv\Scripts\python main.py
```

## ✉️ Электрондық пошта
`backend\.env` ішінде `SMTP_HOST` бос болса — **әзірлеу режимі**: хаттар (қалпына келтіру коды, есептер) `backend\outbox\` папкасына `.eml` файл болып сақталады.
Шын хат жіберу үшін (Gmail): `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`, `SMTP_USER=сіздің@gmail.com`, `SMTP_PASSWORD=` — Google аккаунттағы **App password** (16 таңба).

## 🧪 Тесттер
```powershell
cd backend
..\.venv\Scripts\python -m pytest -v
```
```powershell
cd desktop
..\.venv\Scripts\python -m pytest -v
```
Backend тесттері негізгі базаға тимейді — бөлек `classfix_test` базасын жасайды.

**№8 зертханалық жұмыс (интеграциялық, жүктемелік, қауіпсіздік тестілеуі):**
- `backend/tests/test_lab8_api_integration.py` — CRUD, қате сұраныстар, десктоп клиенті ↔ нақты сервер ↔ ДБ
- `backend/tests/test_lab8_database.py` — ДБ CRUD, транзакцияны кері қайтару (ROLLBACK), FK/CHECK/каскад
- `backend/tests/test_lab8_security.py` — бос/әлсіз пароль, қате логин, 401/403, токенді қолдан жасау, SQL-инъекция, логтағы құпия
- Жүктеме (5/20/50/100 пайдаланушы): `.venv\Scripts\python loadtest\run_scenarios.py` → `loadtest/results/`
- Статикалық талдау: `.venv\Scripts\bandit -r backend/app desktop -x desktop/tests,backend/tests`
- CI: әр push-та [GitHub Actions](../../actions) барлық тесттер мен Bandit-ті іске қосады
ЖИ-ді 3 деректер жиынында тексеру: `cd backend` → `..\.venv\Scripts\python ai_evaluation.py`

## 🐘 PostgreSQL-де қарау (pgAdmin)
- Кестелер: **Classfix → Schemas → public → Tables** → оң жақ батырма → **View/Edit Data → All Rows**.
- Дайын есептер: **Views** (`v_issues_full`, `v_stats_by_room`...).
- Сұраныстар: Classfix → **Query Tool** → [queries.sql](backend/database/queries.sql) → **F5**.

## 🎨 Тақырыпқа өз кейіпкері мен фонын қою
`desktop\assets\characters\<тақырып>.png` (кейіпкер) және `desktop\assets\backgrounds\<тақырып>.jpg` (фон). Толығырақ — сол папкалардағы `README.txt`.

## 🔑 Рөлдер
| Рөл | Қай жерден | Не істей алады |
|---|---|---|
| admin | десктоп | барлық өтінімдер, мәртебе, аудиториялар, SAW, барлық тарих |
| teacher | десктоп | өтінім жіберу, өз өтінімдері мен тарихы, есептер, ЖИ талдау |
| student | мобильді (кейін) | өтінім жіберу, өз өтінімдері |

## 📚 Құжаттар

- [Міндетті талаптар (19 бөлім)](REQUIREMENTS.md)
- [Деректер базасы: архитектура және ER-диаграмма](docs/database/README.md)
- [№8 зертханалық жұмыс есебі (.docx)](docs/Lab8_Есеп_ClassFix.docx)
- Жазбаша есептер: [Frontend](docs/report_frontend.md) · [Backend](docs/report_backend.md) · [ЖИ бағалауы](docs/ai_evaluation.md)
- [Анимациялық бейнеролик сценарийі (.docx)](docs/ClassFix_Анимация_сценарийі.docx)
- 🎬 [Бейнеролик — Releases](../../releases/latest)

---

<div align="center"><sub>⚡ ClassFix · Сынды — хабарла — жөнделді</sub></div>
