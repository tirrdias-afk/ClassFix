"""Тіл ауыстыру (қазақша / орысша / ағылшынша).

Қалай жұмыс істейді:
  * Бағдарламаның бастапқы тілі — қазақша; барлық мәтін кодта қазақша жазылған.
  * Төмендегі сөздікте әр қазақша мәтіннің орысша және ағылшынша аудармасы бар.
  * Translator барлық терезелердегі жазуларды (батырма, белгі, өріс, кесте...) өзі
    тауып, таңдалған тілге аударады. Тілді қайта қазақшаға ауыстырса — бастапқы
    мәтін қайтарылады. Сондықтан әр терезенің кодын өзгертудің қажеті жоқ.
  * Динамикалық мәтіндер (мысалы «5-қабат», «Өтінім №12») PATTERNS арқылы аударылады.
  * Серверден келген қате хабарламалары да осы сөздікпен аударылады.
"""
import re

from PySide6.QtCore import QEvent, QObject, QSettings, QTimer, Signal
from PySide6.QtWidgets import (QAbstractButton, QApplication, QComboBox, QGroupBox, QLabel, QLineEdit,
                               QListWidget, QPlainTextEdit, QTableWidget, QTabWidget, QTextEdit, QWidget)

LANGUAGES = {"kk": "Қазақша", "ru": "Русский", "en": "English"}

# қазақша | орысша | ағылшынша
_DATA = """
Тіркелу сәтті өтті! Енді жүйеге кіріңіз.|Регистрация прошла успешно! Теперь войдите в систему.|Registration successful! Now sign in.
Әкімші|Администратор|Administrator
Мұғалім|Преподаватель|Teacher
Студент|Студент|Student
Жаңа|Новая|New
Жөнделуде|В ремонте|In progress
Жөнделді|Отремонтировано|Resolved
Қабылданбады|Отклонена|Rejected
Төмен|Низкий|Low
Орташа|Средний|Medium
Жоғары|Высокий|High
Шұғыл|Срочный|Critical
Дәрісхана|Лекционная|Lecture hall
Компьютерлік|Компьютерный|Computer lab
Зертхана|Лаборатория|Laboratory
Семинар|Семинарская|Seminar room
Басқа|Другое|Other
Жұмыс істейді|Работает|Working
Сынған|Сломано|Broken
Есептен шығарылған|Списано|Written off
Күні|Дата|Date
Басымдық|Приоритет|Priority
Мәртебе|Статус|Status
Тақырып|Тема|Title
Аудитория|Аудитория|Room
Суретке түсіру|Сделать фото|Take a photo
Түсіру|Снять|Capture
Қайта түсіру|Переснять|Retake
Қолдану|Применить|Apply
Болдырмау|Отмена|Cancel
Сурет түсірілді. «Қолдану» басыңыз немесе қайта түсіріңіз.|Фото сделано. Нажмите «Применить» или переснимите.|Photo taken. Press “Apply” or retake it.
Камера табылмады. «Файлдан таңдау» батырмасын пайдаланыңыз.|Камера не найдена. Используйте кнопку «Выбрать файл».|No camera found. Use the “Choose file” button.
Камера әлі дайын емес, бір сәт күтіңіз|Камера ещё не готова, подождите секунду|The camera is not ready yet, wait a moment
Суретке түсіру мүмкін болмады|Не удалось сделать фото|Could not take the photo
Камера қатесі: камера бос емес не рұқсат жоқ|Ошибка камеры: камера занята или нет доступа|Camera error: the camera is busy or access is denied
Жөндеу (өз шебері)|Ремонт (свой мастер)|Repair (own technician)
Жаңасын сатып алу|Купить новое|Buy a new one
Сервис орталығы|Сервисный центр|Service centre
Нұсқаларды салыстыру|Сравнение вариантов|Compare options
Салыстыру критерийлері|Критерии сравнения|Comparison criteria
Нұсқалар|Варианты|Options
Нұсқа|Вариант|Option
Жолды жою|Удалить строку|Delete row
Мысал толтыру|Заполнить пример|Fill in an example
Есептеу|Рассчитать|Calculate
Жабу|Закрыть|Close
Салмақтар сақталды|Веса сохранены|Weights saved
Есептелді: ең тиімді нұсқа анықталды|Рассчитано: определён лучший вариант|Calculated: the best option is found
Нәтиже|Результат|Result
Нұсқалардың балдары|Баллы вариантов|Option scores
↑ көп болған жақсы|↑ чем больше, тем лучше|↑ higher is better
↓ аз болған жақсы|↓ чем меньше, тем лучше|↓ lower is better
Салмақтарды сақтау|Сохранить веса|Save weights
Нұсқаларды тек әкімші енгізіп, есептей алады.|Вводить и рассчитывать варианты может только администратор.|Only the administrator can enter and calculate options.
Салыстыру үшін кемінде екі нұсқа енгізіңіз|Введите не менее двух вариантов для сравнения|Enter at least two options to compare
Балл|Балл|Score
Нұсқа атауы|Название варианта|Option name
Орын|Место|Rank
Тағайындалмаған|Не назначен|Not assigned
Мәртебе тарихы|История статусов|Status history
Мәртебені өзгерту|Изменить статус|Change status
Түсініктеме (міндетті емес)|Комментарий (необязательно)|Comment (optional)
Сақтау|Сохранить|Save
Ақау түрі|Тип неисправности|Fault type
Зат|Предмет|Item
Шебер|Мастер|Technician
Хабарлаған|Сообщил|Reported by
Құрылған|Создана|Created
Жөнделген|Отремонтирована|Resolved
Жөндеу құны|Стоимость ремонта|Repair cost
Сипаттама жоқ|Нет описания|No description
Өңдеу|Изменить|Edit
Жою|Удалить|Delete
Жаңа мәртебені таңдаңыз|Выберите новый статус|Choose a new status
Өтінім сақталды|Заявка сохранена|Request saved
Сынған заттың суреті|Фото сломанного предмета|Photo of the broken item
Сурет жүктелмеді|Фото не загрузилось|Photo failed to load
— Кейін тағайындалады —|— Назначить позже —|— Assign later —
Мысалы: Проектор қосылмайды|Например: Проектор не включается|E.g.: The projector does not turn on
Не болды? Қашаннан бері? Қосымша мәлімет...|Что случилось? С какого времени? Подробности...|What happened? Since when? More details...
Сурет жоқ|Нет фото|No photo
Файлдан таңдау|Выбрать файл|Choose file
Алып тастау|Убрать|Remove
Корпус|Корпус|Building
Қабат|Этаж|Floor
Кабинет|Кабинет|Room
Сипаттама|Описание|Description
Сурет|Фото|Photo
ЖИ ұсынысы қолданылды — қажет болса өзгерте аласыз|Совет ИИ применён — при необходимости можно изменить|AI suggestion applied — you can change it if needed
Суретті таңдау|Выбор фото|Choose a photo
Суреттер (*.jpg *.jpeg *.png)|Изображения (*.jpg *.jpeg *.png)|Images (*.jpg *.jpeg *.png)
— Қабатты таңдаңыз —|— Выберите этаж —|— Choose a floor —
— Алдымен қабатты таңдаңыз —|— Сначала выберите этаж —|— Choose a floor first —
— Кабинетті таңдаңыз —|— Выберите кабинет —|— Choose a room —
Өтінімді өзгерту|Изменить заявку|Edit request
Жаңа өтінім|Новая заявка|New request
— Корпусты таңдаңыз —|— Выберите корпус —|— Choose a building —
— Алдымен корпусты таңдаңыз —|— Сначала выберите корпус —|— Choose a building first —
Сурет тым үлкен (ең көбі 5 МБ)|Фото слишком большое (максимум 5 МБ)|The photo is too large (max 5 MB)
Бұл файл сурет емес|Этот файл не является изображением|This file is not an image
Бұл корпусқа әлі қабаттар мен кабинеттер қосылмаған|В этот корпус ещё не добавлены этажи и кабинеты|No floors or rooms have been added to this building yet
Корпусты, қабатты және кабинетті таңдаңыз|Выберите корпус, этаж и кабинет|Choose a building, floor and room
Тақырыпты жазыңыз (кемінде 3 таңба)|Введите тему (не менее 3 символов)|Enter a title (at least 3 characters)
Сақталған сурет|Сохранённое фото|Saved photo
Сенімділік төмен — тексеріп алыңыз|Низкая уверенность — проверьте|Low confidence — please check
Жаңа құпиясөзді енгізіңіз|Введите новый пароль|Enter a new password
Құпиясөздер сәйкес келмейді|Пароли не совпадают|Passwords do not match
Құпиясөзді өзгерту|Сменить пароль|Change password
Ескі құпиясөз|Старый пароль|Old password
Жаңа құпиясөзді қайталаңыз|Повторите новый пароль|Repeat the new password
Құпиясөзді қалпына келтіру|Восстановление пароля|Password recovery
Тіркелген поштаңызды енгізіңіз — оған 6 таңбалы растау коды жіберіледі.|Введите почту, указанную при регистрации, — на неё придёт 6-значный код.|Enter your registered email — a 6-digit code will be sent to it.
Электрондық пошта|Электронная почта|Email
Код жіберу|Отправить код|Send code
Растау коды (6 сан)|Код подтверждения (6 цифр)|Verification code (6 digits)
Құпиясөзді жаңарту|Обновить пароль|Update password
Кодты қайта жіберу|Отправить код повторно|Resend code
Растау коды жіберілді|Код подтверждения отправлен|Verification code sent
Ескі құпиясөзді енгізіңіз|Введите старый пароль|Enter the old password
Электрондық поштаны дұрыс енгізіңіз|Введите корректную почту|Enter a valid email
Растау коды 6 саннан тұрады|Код подтверждения состоит из 6 цифр|The verification code has 6 digits
Ескі|Старый|Old
Код|Код|Code
Мысалы: 501 (5-қабат, 1-кабинет)|Например: 501 (5-й этаж, 1-й кабинет)|E.g.: 501 (floor 5, room 1)
Нөмірі|Номер|Number
Қабаты|Этаж|Floor
Түрі|Тип|Type
Сыйымдылығы|Вместимость|Capacity
Мысалы: Проектор Epson EB-X41|Например: Проектор Epson EB-X41|E.g.: Epson EB-X41 projector
Мысалы: INV-2024-0153 (міндетті емес)|Например: INV-2024-0153 (необязательно)|E.g.: INV-2024-0153 (optional)
Сатып алынған күні белгілі|Дата покупки известна|Purchase date is known
Атауы|Название|Name
Санат|Категория|Category
Инв. нөмірі|Инв. номер|Inv. number
Сатып алынған|Куплено|Purchased
Бағасы|Цена|Price
Күйі|Состояние|Condition
Аудиторияны өзгерту|Изменить аудиторию|Edit room
Жаңа аудитория|Новая аудитория|New room
Аудитория нөмірін жазыңыз|Введите номер аудитории|Enter the room number
Затты өзгерту|Изменить предмет|Edit item
Жаңа зат|Новый предмет|New item
Заттың атауын жазыңыз|Введите название предмета|Enter the item name
Жүйеге кіру|Вход в систему|Sign in
Құпиясөз|Пароль|Password
Кіру|Войти|Sign in
Аккаунтыңыз жоқ па? Тіркелу|Нет аккаунта? Регистрация|No account? Sign up
Құпиясөзді ұмыттыңыз ба?|Забыли пароль?|Forgot password?
Тексерілуде...|Проверка...|Checking...
Құпиясөз жаңартылды. Жаңа құпиясөзбен кіріңіз.|Пароль обновлён. Войдите с новым паролем.|Password updated. Sign in with the new password.
Барлық өрістерді толтырыңыз|Заполните все поля|Fill in all fields
Электрондық пошта форматы қате|Неверный формат почты|Invalid email format
Десктоп-қосымша тек әкімші мен мұғалімдерге арналған. Мобильді қосымшаны пайдаланыңыз.|Настольное приложение только для администраторов и преподавателей. Используйте мобильное приложение.|The desktop app is only for administrators and teachers. Please use the mobile app.
Аккаунттан шығу|Выйти из аккаунта|Sign out
Өтінімдер|Заявки|Requests
Басқару тақтасы|Панель управления|Dashboard
Сәлеметсіз бе|Здравствуйте|Hello
жаңа + жөнделуде|новые + в ремонте|new + in progress
Бүгін түскен|Поступило сегодня|Received today
соңғы тәулік|за сутки|last 24 hours
жоғары және шұғыл басымдық|высокий и критический приоритет|high and critical priority
7 күнде жөнделді|Отремонтировано за 7 дней|Resolved in 7 days
соңғы апта|за неделю|last week
Орташа жөндеу|Средний ремонт|Average repair
соңғы 30 күн|за 30 дней|last 30 days
Назар аударыңыз: мерзімі өткен және шұғыл өтінімдер|Внимание: просроченные и срочные заявки|Attention: overdue and urgent requests
Соңғы 14 күн|Последние 14 дней|Last 14 days
Соңғы өтінімдер|Последние заявки|Recent requests
Мәртебелер|Статусы|Statuses
Шеберлердің жүктемесі|Загрузка мастеров|Technician workload
Назар аударатын өтінім жоқ — бәрі уақытында|Нет заявок, требующих внимания — всё в срок|Nothing needs attention — all on time
Статистика|Статистика|Statistics
ЖИ талдау|Анализ ИИ|AI analysis
Аудиториялар|Аудитории|Rooms
Тарих|История|History
Есептер|Отчёты|Reports
Профиль|Профиль|Profile
Тақырыптар|Темы|Themes
Шеберлер|Мастера|Technicians
Ақ режим|Светлый режим|Light mode
Қара режим|Тёмный режим|Dark mode
Жасанды интеллект|Искусственный интеллект|Artificial intelligence
Өтінім мәтінін талдау, келесі айды болжау және деректер негізіндегі ұсыныстар|Анализ текста заявки, прогноз на следующий месяц и рекомендации на основе данных|Request text analysis, next-month forecast and data-driven recommendations
Интеллектуалды талдау|Интеллектуальный анализ|Smart analysis
Ақауды өз сөзіңізбен жазыңыз — ЖИ санатын, басымдығын анықтап, неге солай шешкенін түсіндіреді.|Опишите неисправность своими словами — ИИ определит категорию и приоритет и объяснит своё решение.|Describe the fault in your own words — the AI will find its category and priority and explain why.
Мысалы: Радиатордан су ағып жатыр…|Например: Из радиатора течёт вода…|E.g.: Water is leaking from the radiator…
Талдау|Анализ|Analyse
Модель туралы|О модели|About the model
Болжам: келесі ай|Прогноз: следующий месяц|Forecast: next month
ЖИ ұсыныстары|Рекомендации ИИ|AI recommendations
ЖИ нәтижелерінің шектеулері|Ограничения результатов ИИ|Limitations of the AI results
өсуде 📈|растёт 📈|rising 📈
Талдау үшін мәтін жазыңыз|Введите текст для анализа|Enter text to analyse
Әсер еткен сөздер:|Повлиявшие слова:|Influential words:
Сенімділік төмен — мәтінді толығырақ жазыңыз немесе санатты қолмен таңдаңыз.|Низкая уверенность — опишите подробнее или выберите категорию вручную.|Low confidence — describe it in more detail or choose the category manually.
— (деректер аз)|— (мало данных)|— (not enough data)
Өтінімдер саны: нақты және болжам|Количество заявок: факт и прогноз|Number of requests: actual and forecast
азаюда 📉|снижается 📉|falling 📉
тұрақты|стабильно|stable
Талдау мүмкін болмады|Анализ не удался|Analysis failed
баламасы|альтернатива|alternative
Қазір ерекше ұсыныс жоқ — бәрі қалыпты 👍|Сейчас особых рекомендаций нет — всё в норме 👍|No special recommendations right now — all is fine 👍
Нақты|Факт|Actual
Болжам|Прогноз|Forecast
Шығу|Выход|Sign out
Тіркелу|Регистрация|Sign up
Қосу|Добавление|Create
Өзгерту|Изменение|Update
Шешім|Решение|Decision
Есеп|Отчёт|Report
Хат|Письмо|Email
ЖИ|ИИ|AI
Қалпына келтіру|Восстановление|Recovery
Заттар|Предметы|Items
Аккаунт|Аккаунт|Account
ЖИ болжамы|Прогноз ИИ|AI forecast
Критерийлер|Критерии|Criteria
Әрекеттер тарихы|История действий|Activity history
Іздеу: адам, тақырып, мәтін...|Поиск: человек, тема, текст...|Search: person, title, text...
Кезең:|Период:|Period:
Тазалау|Сбросить|Clear
Әрекет туралы|О действии|About the action
Барлық әрекет|Все действия|All actions
Барлық нысан|Все объекты|All objects
Уақыт|Время|Time
Пайдаланушы|Пользователь|User
Әрекет|Действие|Action
Нысан|Объект|Object
Жүйедегі барлық пайдаланушылардың әрекеттері|Действия всех пользователей системы|Actions of all users in the system
Сіздің жүйедегі әрекеттеріңіз|Ваши действия в системе|Your actions in the system
Басталу күні аяқталу күнінен кейін тұр|Дата начала позже даты окончания|The start date is after the end date
Іздеу: тақырып, аудитория, ғимарат, адам...|Поиск: тема, аудитория, корпус, человек...|Search: title, room, building, person...
Сұрыптау бағыты: кемуі / өсуі|Направление сортировки: по убыванию / возрастанию|Sort direction: descending / ascending
Сұрыптау:|Сортировка:|Sort by:
Өтінімдер табылмады|Заявки не найдены|No requests found
Толық мәлімет үшін жолды екі рет басыңыз|Дважды щёлкните строку, чтобы открыть подробности|Double-click a row for details
Барлығы|Всего|Total
Барлық мәртебе|Все статусы|All statuses
Барлық басымдық|Все приоритеты|All priorities
Барлық санат|Все категории|All categories
Барлық өтінімдер|Все заявки|All requests
Менің өтінімдерім|Мои заявки|My requests
Аудиториялардағы ақаулар және олардың жөнделу барысы|Неисправности в аудиториях и ход их ремонта|Faults in rooms and their repair progress
Сіз хабарлаған ақаулар және олардың жөнделу барысы|Сообщённые вами неисправности и ход их ремонта|Faults you reported and their repair progress
Өтінім сәтті жіберілді!|Заявка успешно отправлена!|Request sent successfully!
Жеке профиль|Личный профиль|Personal profile
Аты-жөні|ФИО|Full name
Кафедра / бөлім|Кафедра / отдел|Department
Телефон|Телефон|Phone
Кафедра|Кафедра|Department
Тіркелген күні|Дата регистрации|Registered on
Профиль сақталды|Профиль сохранён|Profile saved
Профильді өзгерту|Изменить профиль|Edit profile
Аты-жөні бос болмауы керек|ФИО не может быть пустым|Full name cannot be empty
Құпиясөз сәтті өзгертілді|Пароль успешно изменён|Password changed successfully
PDF құжат|Документ PDF|PDF document
Excel кесте|Таблица Excel|Excel spreadsheet
CSV (мәтін)|CSV (текст)|CSV (text)
Нәтижелерді файлға сақтау немесе электрондық поштаға жіберу|Сохранение результатов в файл или отправка по почте|Save results to a file or send them by email
1. Есепке не кіреді|1. Что войдёт в отчёт|1. What goes into the report
Кезең бойынша|За период|For a period
Кезең|Период|Period
Файл форматы|Формат файла|File format
2. Файлға сақтау|2. Сохранить в файл|2. Save to a file
Сақтау орны мен файл атауын өзіңіз таңдайсыз. Сақталған соң есепті бірден ашып қарауға болады.|Место и имя файла выбираете сами. После сохранения отчёт можно сразу открыть.|You choose the folder and file name. Once saved, you can open the report right away.
Есепті сақтау|Сохранить отчёт|Save report
Дайын есепті қарау|Открыть готовый отчёт|Open the saved report
3. Электрондық поштаға жіберу|3. Отправить по почте|3. Send by email
Алушының поштасы, мысалы: dekanat@university.kz|Почта получателя, например: dekanat@university.kz|Recipient email, e.g.: dekanat@university.kz
Хат мәтіні (міндетті емес)|Текст письма (необязательно)|Message text (optional)
Есепті жіберу|Отправить отчёт|Send report
Соңғы есептер|Последние отчёты|Recent reports
Есеп сәтті сақталды|Отчёт успешно сохранён|Report saved successfully
Формат|Формат|Format
Сүзгілер|Фильтры|Filters
Кім жасады|Кто создал|Created by
барлық өтінімдер|все заявки|all requests
Алушының поштасын енгізіңіз|Введите почту получателя|Enter the recipient's email
Электрондық пошта мекенжайы қате|Неверный адрес почты|Invalid email address
санат|категория|category
Ашық өтінім|Открытые|Open
Инв. №|Инв. №|Inv. No.
Аудиториялар мен ондағы заттар (инвентарь)|Аудитории и предметы в них (инвентарь)|Rooms and their items (inventory)
Кабинет нөмірі немесе корпус...|Номер кабинета или корпус...|Room number or building...
Аудитория|Аудитория|Room
Таңдалған аудиторияны өзгерту|Изменить выбранную аудиторию|Edit the selected room
Таңдалған аудиторияны жою|Удалить выбранную аудиторию|Delete the selected room
Барлық қабат|Все этажи|All floors
Аудитория жойылды|Аудитория удалена|Room deleted
Зат жойылды|Предмет удалён|Item deleted
Барлық корпус|Все корпуса|All buildings
Заттар (аудиторияны таңдаңыз)|Предметы (выберите аудиторию)|Items (choose a room)
Алдымен аудиторияны таңдаңыз|Сначала выберите аудиторию|Choose a room first
Аудитория сақталды|Аудитория сохранена|Room saved
Алдымен затты таңдаңыз|Сначала выберите предмет|Choose an item first
Зат сақталды|Предмет сохранён|Item saved
Өтінімдер, жөндеу уақыты және шығындар бойынша қорытынды көрсеткіштер|Итоговые показатели по заявкам, времени ремонта и затратам|Summary of requests, repair time and costs
Жаңарту|Обновить|Refresh
Мәртебе бойынша|По статусу|By status
Санаттар бойынша|По категориям|By category
Айлар бойынша динамика|Динамика по месяцам|Monthly trend
Ең жиі сынатын аудиториялар|Чаще всего ломается в аудиториях|Rooms with the most faults
Басымдық бойынша|По приоритету|By priority
Санаттар бойынша шығын (мың ₸)|Затраты по категориям (тыс. ₸)|Cost by category (thousand ₸)
Барлық өтінім|Всего заявок|All requests
Ашық өтінімдер|Открытые заявки|Open requests
Шешілу пайызы|Процент решённых|Resolution rate
Орташа жөндеу уақыты|Среднее время ремонта|Average repair time
Жалпы шығын|Общие затраты|Total cost
Орташа жөндеу құны|Средняя стоимость ремонта|Average repair cost
Ашық|Открыто|Open
Түскен|Поступило|Received
Шығын|Затраты|Cost
Әр тақырыптың өз қаріпі, батырмалары, жиектері және фондағы суреті бар|У каждой темы свой шрифт, кнопки, рамки и фоновое изображение|Each theme has its own font, buttons, borders and background image
Режим:|Режим:|Mode:
Анимация: қосулы|Анимация: вкл.|Animation: on
Анимация: өшірулі|Анимация: выкл.|Animation: off
Мұғалім аккаунтын жасау|Создание аккаунта преподавателя|Create a teacher account
Құпиясөзді қайталаңыз|Повторите пароль|Repeat the password
Аккаунтыңыз бар ма? Кіру|Уже есть аккаунт? Войти|Already have an account? Sign in
Аты-жөні тым қысқа|ФИО слишком короткое|Full name is too short
Қара|Тёмный|Dark
Ақ|Светлый|Light
Неон|Неон|Neon
Классикалық неон жарық|Классический неоновый свет|Classic neon glow
Блоктардан тұрған әлем|Мир из блоков|A world made of blocks
Аниме|Аниме|Anime
Сакура гүлдеген кез|Время цветения сакуры|Cherry blossom season
Ассасин|Ассасин|Assassin
Ештеңе ақиқат емес — бәріне рұқсат|Ничто не истинно — всё дозволено|Nothing is true — everything is permitted
Ведьмак|Ведьмак|Witcher
Ақ Қасқырдың жолы|Путь Белого Волка|The path of the White Wolf
Киберпанк|Киберпанк|Cyberpunk
Түнгі неон қала, 2077|Ночной неоновый город, 2077|Neon night city, 2077
Матрица|Матрица|Matrix
Ақ қоянның соңынан ер|Следуй за белым кроликом|Follow the white rabbit
Наруто|Наруто|Naruto
Ниндзя жолынан тайма!|Не сворачивай с пути ниндзя!|Never give up the ninja way!
Жұлдызды соғыстар|Звёздные войны|Star Wars
Күш сенімен бірге болсын|Да пребудет с тобой Сила|May the Force be with you
Синтвейв|Синтвейв|Synthwave
80-жылдардың ретро түні|Ретро-ночь 80-х|Retro night of the 80s
Вайс-Сити|Вайс-Сити|Vice City
Майами түндері|Ночи Майами|Miami nights
Ғарыш|Космос|Space
Жұлдыздар арасында|Среди звёзд|Among the stars
Қате|Ошибка|Error
Растау|Подтверждение|Confirmation
Тіл:|Язык:|Language:
Мерзімі өткен|Просрочено|Overdue
Тек мерзімі өткендер|Только просроченные|Overdue only
Мерзімі өткен өтінімдер|Просроченные заявки|Overdue requests
Жұмысшылар (шеберлер)|Работники (мастера)|Workers (technicians)
Ақауды жөндейтін шеберлер және олардың мамандығы|Мастера, которые устраняют неисправности, и их специальности|Technicians who fix faults and their specialities
Шебер қосу|Добавить мастера|Add technician
Шеберді өзгерту|Изменить мастера|Edit technician
Жаңа шебер|Новый мастер|New technician
Мамандығы|Специальность|Speciality
Мамандығы *|Специальность *|Speciality *
Аты-жөні *|ФИО *|Full name *
Белсенді|Активен|Active
Белсенді емес|Неактивен|Inactive
Жұмыста|Работает|Active
Жұмыстан босатылды|Уволен|Dismissed
Белсенді өтінім|Активные заявки|Active requests
Жөндеді|Отремонтировал|Fixed
Шебер сақталды|Мастер сохранён|Technician saved
Шебер жұмыстан босатылды|Мастер деактивирован|Technician deactivated
Алдымен шеберді таңдаңыз|Сначала выберите мастера|Choose a technician first
Шеберді жұмыстан босату|Деактивировать мастера|Deactivate technician
Шебердің аты-жөнін жазыңыз|Введите ФИО мастера|Enter the technician's full name
Мамандығын жазыңыз|Введите специальность|Enter the speciality
Жаңа өтінімдер түсті|Поступили новые заявки|New requests have arrived
Шешімі жоқ санат|Без категории|No category
Мерзімі өтті|Просрочено|Overdue
Барлық шебер|Все мастера|All technicians
Іздеу: аты-жөні, мамандығы, телефоны...|Поиск: ФИО, специальность, телефон...|Search: name, speciality, phone...
Электроника|Электроника|Electronics
Жиһаз|Мебель|Furniture
Электр|Электрика|Electrical
Сантехника|Сантехника|Plumbing
Терезе/Есік|Окна/Двери|Windows/Doors
Желі|Сеть|Network
Электрик|Электрик|Electrician
Сантехник|Сантехник|Plumber
IT-маман|IT-специалист|IT specialist
Желі әкімшісі|Сетевой администратор|Network administrator
Ұста (жиһаз)|Столяр (мебель)|Carpenter (furniture)
Терезе-есік шебері|Мастер по окнам и дверям|Window and door technician
Шаруашылық қызметкері|Хозяйственный работник|Maintenance worker
Мына өрістер қате толтырылған: |Неверно заполнены поля: |These fields are filled in incorrectly:
Деректер базасы бұл әрекетті қабылдамады: мәндер қайталанады немесе басқа жазбалармен байланысты|База данных отклонила действие: значения повторяются или связаны с другими записями|The database rejected this action: the values are duplicated or linked to other records
Деректер базасы қолжетімсіз|База данных недоступна|The database is unavailable
Сеанс аяқталды|Сеанс завершён|Session ended
Құпиясөз өзгертілді|Пароль изменён|Password changed
Растау коды поштаға жіберілді|Код подтверждения отправлен на почту|The verification code was sent by email
Құпиясөз жаңартылды. Енді жүйеге кіре аласыз|Пароль обновлён. Теперь можно войти|Password updated. You can sign in now
Ескі құпиясөз қате|Старый пароль неверен|The old password is incorrect
Жаңа құпиясөз ескісінен өзгеше болуы керек|Новый пароль должен отличаться от старого|The new password must differ from the old one
Бұл пошта тіркелмеген|Эта почта не зарегистрирована|This email is not registered
Алдымен растау кодын сұратыңыз|Сначала запросите код подтверждения|Request a verification code first
Кодтың мерзімі өтіп кетті, жаңасын сұратыңыз|Срок действия кода истёк, запросите новый|The code has expired, request a new one
Тым көп қате әрекет. Жаңа код сұратыңыз|Слишком много неверных попыток. Запросите новый код|Too many wrong attempts. Request a new code
Бұл электрондық пошта бұрын тіркелген|Эта почта уже зарегистрирована|This email is already registered
Құпиясөз қате|Неверный пароль|Wrong password
Пошта немесе құпиясөз қате|Неверная почта или пароль|Wrong email or password
Камера модулі бұл компьютерде қолжетімсіз — суретті файлдан таңдаңыз|Модуль камеры недоступен на этом компьютере — выберите фото из файла|The camera module is not available on this computer — choose a photo from a file
Құпиясөзде кемінде бір әріп пен бір цифр болуы керек|Пароль должен содержать хотя бы одну букву и одну цифру|The password must contain at least one letter and one digit
Бұл құпиясөз тым оңай, басқасын таңдаңыз|Этот пароль слишком простой, выберите другой|This password is too easy, choose another one
Аккаунт бұғатталған|Аккаунт заблокирован|The account is blocked
Өтінім табылмады|Заявка не найдена|Request not found
Критерий табылмады|Критерий не найден|Criterion not found
Барлық критерий бойынша мән енгізіңіз|Введите значения по всем критериям|Enter values for all criteria
Мәндер теріс болмауы керек|Значения не могут быть отрицательными|Values cannot be negative
Нұсқа табылмады|Вариант не найден|Option not found
Салыстыру үшін кемінде екі нұсқа қосыңыз|Добавьте не менее двух вариантов для сравнения|Add at least two options to compare
Жүйеге кірді|Вошёл в систему|Signed in
Жүйеден шықты|Вышел из системы|Signed out
Тіркелді|Зарегистрировался|Signed up
Қосты|Добавил|Added
Өзгертті|Изменил|Changed
Жойды|Удалил|Deleted
Мәртебені өзгертті|Изменил статус|Changed the status
Құпиясөзді өзгертті|Сменил пароль|Changed the password
Құпиясөзді қалпына келтірді|Восстановил пароль|Recovered the password
Қалпына келтіру кодын сұрады|Запросил код восстановления|Requested a recovery code
Есеп жасады|Создал отчёт|Created a report
Хат жіберді|Отправил письмо|Sent an email
ЖИ талдауын қарады|Просмотрел анализ ИИ|Viewed the AI analysis
Шешім қабылдады|Принял решение|Made a decision
өтінім|заявка|request
аудитория|аудитория|room
зат|предмет|item
пайдаланушы|пользователь|user
профиль|профиль|profile
есеп|отчёт|report
нұсқа|вариант|option
критерий|критерий|criterion
болжам|прогноз|forecast
жұмысшы|мастер|technician
Сурет сақталды|Фото сохранено|Photo saved
Аудитория табылмады|Аудитория не найдена|Room not found
Санат табылмады|Категория не найдена|Category not found
Өтінім қазір осы мәртебеде тұр|Заявка уже в этом статусе|The request already has this status
Өңделіп жатқан өтінімді өзгертуге болмайды|Нельзя изменить заявку, которая уже в работе|A request that is being processed cannot be changed
Тек JPEG немесе PNG сурет жүктеуге болады|Можно загружать только фото JPEG или PNG|Only JPEG or PNG photos can be uploaded
Сурет бос|Фото пустое|The photo is empty
Файл сурет емес|Файл не является изображением|The file is not an image
Тақырып тым қысқа|Тема слишком короткая|The title is too short
Таңдалған зат бұл аудиторияда жоқ|Выбранного предмета нет в этой аудитории|The selected item is not in this room
Жұмысшы табылмады|Мастер не найден|Technician not found
Өтінім жасалды|Заявка создана|Request created
Басталу күні аяқталу күнінен кейін болмауы керек|Дата начала не может быть позже даты окончания|The start date cannot be after the end date
Алушының электрондық поштасы қате|Неверная почта получателя|The recipient's email is invalid
Корпус табылмады|Корпус не найден|Building not found
Бұл корпуста мұндай нөмірлі кабинет бар|В этом корпусе уже есть кабинет с таким номером|This building already has a room with this number
Бұл аудиторияда өтінімдер бар — алдымен оларды жойыңыз|В этой аудитории есть заявки — сначала удалите их|This room has requests — delete them first
Мұндай инвентарлық нөмір бар|Такой инвентарный номер уже есть|This inventory number already exists
Белгісіз|Неизвестно|Unknown
Мұндай жұмысшы бар|Такой мастер уже есть|This technician already exists
Жүйеге кіру қажет|Необходимо войти в систему|You need to sign in
Сеанс мерзімі бітті, қайта кіріңіз|Сеанс истёк, войдите снова|The session has expired, sign in again
Бұл әрекетке рұқсатыңыз жоқ|У вас нет прав на это действие|You do not have permission for this action
Мәтін тым қысқа — ЖИ талдай алмады|Текст слишком короткий — ИИ не смог проанализировать|The text is too short — the AI could not analyse it
SMTP логин немесе құпиясөз қате|Неверный логин или пароль SMTP|Wrong SMTP login or password
Алушының мекенжайын сервер қабылдамады|Сервер не принял адрес получателя|The server rejected the recipient's address
Салыстыру үшін кемінде бір нұсқа керек|Для сравнения нужен хотя бы один вариант|At least one option is needed to compare
Критерийлер жоқ|Нет критериев|There are no criteria
Критерийлердің салмақтары нөлден үлкен болуы керек|Веса критериев должны быть больше нуля|Criterion weights must be greater than zero
Модель тек жүйедегі өтінімдер мен бастапқы мысалдардан үйренеді — деректер аз болса, қателесуі мүмкін.|Модель учится только на заявках системы и начальных примерах — при малом объёме данных возможны ошибки.|The model learns only from the system's requests and starter examples — with little data it can be wrong.
Қазақ тілінің жалғаулары қарапайым тәсілмен (сөздің алғашқы 6 әрпі) өңделеді.|Окончания казахских слов обрабатываются упрощённо (первые 6 букв слова).|Kazakh word endings are handled in a simple way (the first 6 letters of a word).
Бұрын кездеспеген сөздер есепке алынбайды; өте қысқа мәтінде сенімділік төмен болады.|Незнакомые слова не учитываются; на очень коротком тексте уверенность низкая.|Unseen words are ignored; very short texts give low confidence.
Болжам сызықтық трендке негізделген — маусымдық өзгерістерді (қыс, каникул) толық ескермейді.|Прогноз основан на линейном тренде — сезонность (зима, каникулы) учитывается не полностью.|The forecast is based on a linear trend — it does not fully account for seasons (winter, holidays).
ЖИ тек ұсыныс береді — соңғы шешімді әрқашан адам қабылдайды.|ИИ только советует — окончательное решение всегда принимает человек.|The AI only advises — a person always makes the final decision.
Серверге қосылу мүмкін емес. Backend іске қосылғанын тексеріңіз.|Не удаётся подключиться к серверу. Проверьте, что backend запущен.|Cannot connect to the server. Check that the backend is running.
Сервер жауап бермеді. Кейінірек қайталаңыз.|Сервер не ответил. Повторите позже.|The server did not respond. Try again later.
Белгісіз қате|Неизвестная ошибка|Unknown error
Мерзімі|Срок|Deadline
Босатылғандарды да көрсету|Показать уволенных|Show dismissed
Мысалы: Серік Ахметов|Например: Серик Ахметов|E.g.: Serik Akhmetov
Мысалы: Электрик|Например: Электрик|E.g.: Electrician
Мерзімі өткен өтінімдер бар|Есть просроченные заявки|There are overdue requests
"""


def _load():
    table = {"ru": {}, "en": {}}
    for line in _DATA.strip("\n").split("\n"):
        kk, ru, en = line.split("|")
        table["ru"][kk] = ru
        table["en"][kk] = en
    return table


TABLE = _load()
# Бас әріппен жазылған мәтінді (кейбір тақырыптарда мәзір БАС ӘРІППЕН) табу үшін
_UPPER = {lang: {k.upper(): v.upper() for k, v in t.items()} for lang, t in TABLE.items()}


def _tw(word: str, lang: str) -> str:
    return TABLE[lang].get(word, word)


# Динамикалық мәтіндер: (үлгі, {тіл: ауыстыру}) — ауыстыру жол немесе функция болуы мүмкін
PATTERNS = [
    (r"^(-?\d+)-қабат$", {"ru": r"\1-й этаж", "en": r"Floor \1"}),
    (r"^(-?\d+)-қабат \((\d+) кабинет\)$", {"ru": r"\1-й этаж (\2 каб.)", "en": r"Floor \1 (\2 rooms)"}),
    (r"^(\S+)-кабинет$", {"ru": r"Кабинет \1", "en": r"Room \1"}),
    (r"(\d+)-корпус", {"ru": r"Корпус \1", "en": r"Building \1"}),
    (r"^Өтінім №(\d+)$", {"ru": r"Заявка №\1", "en": r"Request #\1"}),
    (r"^Басымдық: (.+)$", {"ru": lambda m: "Приоритет: " + _tw(m[1], "ru"), "en": lambda m: "Priority: " + _tw(m[1], "en")}),
    (r"^Мәртебе өзгертілді: (.+)$", {"ru": lambda m: "Статус изменён: " + _tw(m[1], "ru"),
                                     "en": lambda m: "Status changed: " + _tw(m[1], "en")}),
    (r"^№(\d+) өтінімді жоясыз ба\? Бұл әрекетті қайтару мүмкін емес\.$",
     {"ru": r"Удалить заявку №\1? Это действие нельзя отменить.", "en": r"Delete request #\1? This cannot be undone."}),
    (r"^Өтінім сақталды, бірақ сурет жүктелмеді: (.+)$",
     {"ru": lambda m: "Заявка сохранена, но фото не загрузилось: " + tr(m[1], "ru"),
      "en": lambda m: "The request was saved, but the photo failed to upload: " + tr(m[1], "en")}),
    (r"^Құпиясөз кемінде (\d+) таңбадан тұруы керек$",
     {"ru": r"Пароль должен содержать не менее \1 символов", "en": r"The password must have at least \1 characters"}),
    (r"^Жаңа құпиясөз \(кемінде (\d+) таңба\)$", {"ru": r"Новый пароль (не менее \1 символов)", "en": r"New password (at least \1 characters)"}),
    (r"^Құпиясөз \(кемінде (\d+) таңба\)$", {"ru": r"Пароль (не менее \1 символов)", "en": r"Password (at least \1 characters)"}),
    (r"^Код (\S+) поштасына жіберілді\. Ол 10 минут жарамды\.$",
     {"ru": r"Код отправлен на \1. Он действует 10 минут.", "en": r"The code was sent to \1. It is valid for 10 minutes."}),
    (r"^Көрсетілді: (\d+) жазба · толық мәлімет үшін жолды екі рет басыңыз$",
     {"ru": r"Показано записей: \1 · дважды щёлкните строку для подробностей",
      "en": r"Shown: \1 records · double-click a row for details"}),
    (r"^Сақталды: (.+) \((\d+) КБ\)$", {"ru": r"Сохранено: \1 (\2 КБ)", "en": r"Saved: \1 (\2 KB)"}),
    (r"^Файлды сақтау мүмкін болмады: (.+)$", {"ru": r"Не удалось сохранить файл: \1", "en": r"Could not save the file: \1"}),
    (r"^Жіберілмеді: (.+)$", {"ru": lambda m: "Не отправлено: " + tr(m[1], "ru"), "en": lambda m: "Not sent: " + tr(m[1], "en")}),
    (r"^Заттар · (.+)$", {"ru": r"Предметы · \1", "en": r"Items · \1"}),
    (r"^(.+) сағ$", {"ru": r"\1 ч", "en": r"\1 h"}),
    (r"^(\d+) күн$", {"ru": r"\1 дн.", "en": r"\1 d"}),
    (r"^(.+) \(норм\.\)$", {"ru": r"\1 (норм.)", "en": r"\1 (norm.)"}),
    (r"^(\d+)-жолда нұсқа атауын жазыңыз$", {"ru": r"Введите название варианта в строке \1", "en": r"Enter the option name in row \1"}),
    (r"^«(.+)»: мәндер теріс болмауы керек$", {"ru": r"«\1»: значения не могут быть отрицательными", "en": r"“\1”: values cannot be negative"}),
    (r"^Мына өрістер қате толтырылған: (.+)$",
     {"ru": lambda m: "Неверно заполнены поля: " + ", ".join(_tw(x, "ru") for x in m[1].split(", ")),
      "en": lambda m: "These fields are filled in incorrectly: " + ", ".join(_tw(x, "en") for x in m[1].split(", "))}),
    (r"^Шеберлер саны: (\d+)$", {"ru": r"Мастеров: \1", "en": r"Technicians: \1"}),
    (r"^(.+) — жұмыстан босатылсын ба\?$", {"ru": r"\1 — деактивировать мастера?", "en": r"\1 — deactivate this technician?"}),
    (r"^(.+)   ⏰ Мерзімі өтті$", {"ru": r"\1   ⏰ Просрочено", "en": r"\1   ⏰ Overdue"}),
    (r"^Мерзімі өткен: (\d+)$", {"ru": r"Просрочено: \1", "en": r"Overdue: \1"}),
    (r"^Жаңа өтінімдер: \+(\d+)$", {"ru": r"Новые заявки: +\1", "en": r"New requests: +\1"}),
]
PATTERNS = [(re.compile(p), r) for p, r in PATTERNS]
# Қосымша: өріс атаулары (валидация хабарламалары үшін)
for _kk, _ru, _en in (("Аудитория", "Аудитория", "Room"), ("Нөмір", "Номер", "Number"),
                      ("Сыйымдылық", "Вместимость", "Capacity"), ("Ғимарат", "Корпус", "Building"),
                      ("Жаңа құпиясөз", "Новый пароль", "New password"), ("Растау коды", "Код подтверждения", "Code"),
                      ("Мәтін", "Текст", "Text"), ("Алушы", "Получатель", "Recipient"), ("Салмақ", "Вес", "Weight"),
                      ("Мәндер", "Значения", "Values"), ("Рөл", "Роль", "Role"), ("Жұмысшы", "Мастер", "Technician")):
    TABLE["ru"].setdefault(_kk, _ru)
    TABLE["en"].setdefault(_kk, _en)

# Мәтіннің басындағы белгіше/бос орын және соңындағы « *», «:» бөліктері
_EDGES = re.compile(r"^([^0-9A-Za-zА-Яа-яЁёӘәҒғҚқҢңӨөҰұҮүҺһІі—«(<]*)(.*?)(\s*[*:]?)$", re.S)

_current = "kk"


def current() -> str:
    return _current


def tr(text: str, lang: str | None = None) -> str:
    """Қазақша мәтінді таңдалған тілге аудару (табылмаса — өзгеріссіз қайтарады)."""
    lang = lang or _current
    if lang == "kk" or not text:
        return text
    table = TABLE[lang]
    if text in table:
        return table[text]
    m = _EDGES.match(text)
    if m and m[2]:
        prefix, core, suffix = m[1], m[2], m[3]
        if core in table:
            return prefix + table[core] + suffix
        if core.isupper() and core in _UPPER[lang]:
            return prefix + _UPPER[lang][core] + suffix
        for rx, repl in PATTERNS:
            if rx.search(core):
                r = repl.get(lang)
                out = rx.sub(r, core) if r is not None else core
                if out != core:
                    return prefix + out + suffix
    if "<" in text:  # HTML мәтін: тегтердің арасындағы бөліктерді аударамыз
        return re.sub(r">([^<>]+)<", lambda mm: ">" + tr(mm[1], lang) + "<", text)
    return text


class Translator(QObject):
    """Барлық терезелердегі жазуларды таңдалған тілге аударады."""
    changed = Signal(str)
    SRC, OUT = "_i18n_src", "_i18n_out"

    def __init__(self):
        super().__init__()
        self.settings = QSettings("ClassFix", "Desktop")
        self.lang = self.settings.value("lang", "kk")
        if self.lang not in LANGUAGES:
            self.lang = "kk"
        self.timer = QTimer(self, interval=400)
        self.timer.timeout.connect(self.sweep)

    def install(self, app: QApplication):
        global _current
        _current = self.lang
        app.installEventFilter(self)
        self.timer.start()

    def set_language(self, lang: str):
        global _current
        if lang not in LANGUAGES or lang == self.lang:
            return
        self.lang = _current = lang
        self.settings.setValue("lang", lang)
        self.sweep()
        self.changed.emit(lang)

    # ---------- Аудару ----------

    def _swap(self, obj, key: str, text: str) -> str | None:
        """Бастапқы (қазақша) мәтінді есте сақтап, аудармасын қайтарады."""
        if not text:
            return None
        src = obj.property(self.SRC + key)
        out = obj.property(self.OUT + key)
        if src is None or text != out:   # мәтінді бағдарлама жаңадан қойған
            src = text
            obj.setProperty(self.SRC + key, src)
        new = tr(src, self.lang)
        obj.setProperty(self.OUT + key, new)
        return new if new != text else None

    def translate_widget(self, w: QWidget):
        if isinstance(w, (QLabel, QAbstractButton)):
            new = self._swap(w, "text", w.text())
            if new is not None:
                w.setText(new)
        if isinstance(w, (QLineEdit, QTextEdit, QPlainTextEdit)):
            new = self._swap(w, "ph", w.placeholderText())
            if new is not None:
                w.setPlaceholderText(new)
        if isinstance(w, QComboBox):
            for i in range(w.count()):
                new = self._swap(w, f"item{i}", w.itemText(i))
                if new is not None:
                    w.setItemText(i, new)
        if isinstance(w, QGroupBox):
            new = self._swap(w, "title", w.title())
            if new is not None:
                w.setTitle(new)
        if isinstance(w, QTabWidget):
            for i in range(w.count()):
                new = self._swap(w, f"tab{i}", w.tabText(i))
                if new is not None:
                    w.setTabText(i, new)
        if isinstance(w, QTableWidget):
            self._translate_table(w)
        if isinstance(w, QListWidget):
            for i in range(w.count()):
                self._translate_item(w.item(i))
        tip = w.toolTip()
        if tip:
            new = self._swap(w, "tip", tip)
            if new is not None:
                w.setToolTip(new)
        if w.isWindow():
            new = self._swap(w, "title", w.windowTitle())
            if new is not None:
                w.setWindowTitle(new)

    def _translate_item(self, item):
        if item is None:
            return
        text = item.text()
        if not text:
            return
        src = item.data(0x0101)    # Qt.UserRole + 1 — бастапқы мәтін
        out = item.data(0x0102)
        if src is None or text != out:
            src = text
            item.setData(0x0101, src)
        new = tr(src, self.lang)
        item.setData(0x0102, new)
        if new != text:
            item.setText(new)

    def _translate_table(self, t: QTableWidget):
        for c in range(t.columnCount()):
            self._translate_item(t.horizontalHeaderItem(c))
        if t.rowCount() * t.columnCount() > 3000:
            return  # өте үлкен кестелерді өткізіп жібереміз
        for r in range(t.rowCount()):
            for c in range(t.columnCount()):
                self._translate_item(t.item(r, c))

    def translate_tree(self, root: QWidget):
        self.translate_widget(root)
        for w in root.findChildren(QWidget):
            self.translate_widget(w)

    def sweep(self):
        """Көрініп тұрған барлық терезелерді аудару (тіл қазақша болса — бастапқы мәтінге қайтару)."""
        if self.lang == "kk" and not getattr(self, "_dirty", False):
            return
        self._dirty = self.lang != "kk"
        for top in QApplication.topLevelWidgets():
            if top.isVisible():
                self.translate_tree(top)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Show and isinstance(obj, QWidget) and obj.isWindow() and self.lang != "kk":
            self.translate_tree(obj)
        return False


translator = Translator()
