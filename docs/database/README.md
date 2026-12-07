# ClassFix — деректер базасы (ER-диаграмма)

PostgreSQL. Барлығы 16 кесте, 4 көрініс (VIEW) және 3 триггер бар. Схеманың толық SQL коды: [`backend/database/schema.sql`](../../backend/database/schema.sql).

## Архитектуралық диаграмма

Деректер қоры 4 деңгейден тұрады: қосымшалар → backend (ORM, қосылымдар пулы) → PostgreSQL (6 кесте тобы, триггерлер, VIEW, шектеулер) → жүргізу (миграциялар, резервтік көшірме, файлдар). Бастапқы файлы: [classfix_db_architecture.html](classfix_db_architecture.html).

![ClassFix деректер қорының архитектурасы](classfix_db_architecture.png)

## ER-диаграмма

![ClassFix ER-диаграммасы](classfix_erd.png)

## Кестелер

| Топ | Кесте | Мақсаты |
|---|---|---|
| Пайдаланушылар | `users` | admin / teacher / student, құпиясөздің тек bcrypt хэші сақталады |
| | `password_reset_codes` | «Құпиясөзді ұмыттым» коды (хэш, мерзімі, әрекет саны) |
| Орналасу | `buildings` → `floors` → `rooms` | Корпус → қабат → кабинет иерархиясы |
| Инвентарь | `categories`, `items` | Зат санаттары және кабинеттегі заттар |
| Шеберлер | `workers` | Шеберлер, әрқайсысының мамандығы бір санатқа сәйкес |
| Өтінімдер | `issues` | Жүйенің негізгі кестесі: сынған зат, сурет, басымдық, мәртебе, ЖИ нәтижесі |
| | `issue_status_history` | Мәртебенің әр өзгерісі: кім, қашан, неге |
| Шешім қабылдау (SAW) | `decision_criteria`, `repair_options`, `option_values` | Жөндеу нұсқаларын критерийлер бойынша салыстыру |
| Журналдар | `email_log`, `reports`, `action_log` | Жіберілген хаттар, жасалған есептер, пайдаланушы әрекеттері |

## Байланыстар (Mermaid, GitHub өзі сызады)

```mermaid
erDiagram
    users {
        int id PK
        varchar full_name
        varchar email UK
        varchar password_hash "bcrypt"
        varchar role "admin/teacher/student"
        varchar phone
        varchar department
        bool is_active
        timestamptz created_at
        timestamptz updated_at
    }
    password_reset_codes {
        int id PK
        int user_id FK
        varchar code_hash
        timestamptz expires_at
        smallint attempts
        bool is_used
    }
    buildings {
        int id PK
        varchar name UK
        varchar address
    }
    floors {
        int id PK
        int building_id FK
        smallint number
    }
    rooms {
        int id PK
        int building_id FK
        int floor_id FK
        varchar number
        varchar room_type
        smallint capacity
    }
    categories {
        int id PK
        varchar name UK
        varchar description
    }
    workers {
        int id PK
        varchar full_name UK
        varchar specialty
        int category_id FK
        varchar phone
        bool is_active
    }
    items {
        int id PK
        int room_id FK
        int category_id FK
        varchar name
        varchar inventory_number UK
        date purchase_date
        numeric purchase_price
        varchar condition
    }
    issues {
        int id PK
        int room_id FK
        int item_id FK
        int category_id FK
        int reporter_id FK
        int assignee_id FK
        int worker_id FK
        varchar title
        text description
        varchar photo_path
        varchar priority "low..critical"
        varchar status "new..resolved"
        numeric repair_cost
        int ai_category_id FK
        varchar ai_priority
        numeric ai_confidence
        timestamptz created_at
        timestamptz resolved_at
    }
    issue_status_history {
        int id PK
        int issue_id FK
        varchar old_status
        varchar new_status
        int changed_by FK
        text comment
        timestamptz changed_at
    }
    decision_criteria {
        int id PK
        varchar name UK
        numeric weight
        bool is_benefit
        varchar unit
    }
    repair_options {
        int id PK
        int issue_id FK
        varchar name
        numeric score
        bool is_chosen
    }
    option_values {
        int option_id PK,FK
        int criterion_id PK,FK
        numeric value
    }
    email_log {
        int id PK
        int sender_id FK
        varchar recipient
        varchar subject
        varchar email_type
        varchar status
        timestamptz sent_at
    }
    reports {
        int id PK
        int user_id FK
        varchar title
        varchar file_format "pdf/xlsx/csv"
        varchar file_path
        jsonb filters
    }
    action_log {
        int id PK
        int user_id FK
        varchar action
        varchar entity
        int entity_id
        jsonb details
        timestamptz created_at
    }

    buildings ||--o{ floors : "қабаттары"
    buildings ||--o{ rooms : "кабинеттері"
    floors ||--o{ rooms : "орналасқан"
    rooms ||--o{ items : "заттары"
    categories ||--o{ items : "санаты"
    categories |o--o{ workers : "мамандығы"
    rooms ||--o{ issues : "қай кабинетте"
    items |o--o{ issues : "қай зат"
    categories |o--o{ issues : "ақау түрі"
    users ||--o{ issues : "хабарлады"
    users |o--o{ issues : "жауапты"
    workers |o--o{ issues : "жөндейді"
    issues ||--o{ issue_status_history : "мәртебе тарихы"
    users |o--o{ issue_status_history : "өзгертті"
    issues ||--o{ repair_options : "нұсқалар"
    repair_options ||--|{ option_values : "мәндер"
    decision_criteria ||--o{ option_values : "критерий"
    users ||--o{ password_reset_codes : "қалпына келтіру"
    users |o--o{ email_log : "жіберді"
    users |o--o{ reports : "жасады"
    users |o--o{ action_log : "әрекеттері"
```

## Деректер тұтастығы

- **FK әрекеттері.** `ON DELETE CASCADE` тәуелді жазбаларды бірге жояды: қабаттар, заттар, мәртебе тарихы, нұсқалар. `RESTRICT` өтінімі бар кабинетті немесе пайдаланушыны жоюға жол бермейді. `SET NULL` шебер не зат жойылғанда өтінімді сақтап қалады.
- **CHECK шектеулері.** Рөл, мәртебе, басымдық, зат күйі және файл форматы тек рұқсат етілген мәндерді алады. Бағалар теріс болмайды, ЖИ сенімділігі 0..1 аралығында.
- **UNIQUE.** Мыналар қайталанбайды: email, корпус атауы, `(building_id, number)` кабинет нөмірі, инвентарлық нөмір, шебердің аты.
- **Триггерлер.** `updated_at` өзі жаңарады. Өтінім `resolved` болғанда `resolved_at` өзі қойылады.
