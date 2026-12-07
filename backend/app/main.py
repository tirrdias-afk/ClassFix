"""ClassFix API — бағдарламаның кіру нүктесі.

Іске қосу (backend папкасынан):
    uvicorn app.main:app --reload
Құжаттама: http://127.0.0.1:8000/docs
"""
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, OperationalError

from app.database import Base, engine
from app.routers import ai, auth, dashboard, decision, history, issues, reports, rooms, stats, workers

# Кестелер жоқ болса, жасаймыз (негізгі схема — database/schema.sql)
Base.metadata.create_all(bind=engine)

app = FastAPI(title="ClassFix API", version="1.0.0")

# Модульдерді (роутерлерді) қосамыз
for module in (auth, dashboard, issues, rooms, stats, decision, ai, history, reports, workers):
    app.include_router(module.router)


# Өрістер атауларын қазақшаға аудару (қате хабарламалары үшін)
FIELD_NAMES = {
    "full_name": "Аты-жөні",
    "email": "Электрондық пошта",
    "password": "Құпиясөз",  # nosec B105 — аударма белгісі, құпиясөз емес
    "role": "Рөл",
    "title": "Тақырып",
    "description": "Сипаттама",
    "priority": "Басымдық",
    "status": "Мәртебе",
    "room_id": "Аудитория",
    "category_id": "Санат",
    "item_id": "Зат",
    "number": "Нөмір",
    "floor": "Қабат",
    "capacity": "Сыйымдылық",
    "building_id": "Ғимарат",
    "name": "Атауы",
    "purchase_price": "Бағасы",
    "repair_cost": "Жөндеу құны",
    "phone": "Телефон",
    "department": "Кафедра",
    "old_password": "Ескі құпиясөз",  # nosec B105 — аударма белгісі, құпиясөз емес
    "new_password": "Жаңа құпиясөз",  # nosec B105 — аударма белгісі, құпиясөз емес
    "code": "Растау коды",
    "text": "Мәтін",
    "to": "Алушы",
    "weight": "Салмақ",
    "values": "Мәндер",
    "format": "Формат",
}


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    """Енгізілген деректер қате болса, түсінікті хабарлама қайтарамыз."""
    fields, reasons = [], []
    for err in exc.errors():
        name = str(err["loc"][-1])
        fields.append(FIELD_NAMES.get(name, name))
        # Өзіміз жазған тексеріс (мысалы, әлсіз құпиясөз) — себебін де көрсетеміз
        if err.get("type") == "value_error":
            reasons.append(str(err["msg"]).removeprefix("Value error, "))
    detail = "Мына өрістер қате толтырылған: " + ", ".join(dict.fromkeys(fields))
    if reasons:
        detail += ". " + "; ".join(dict.fromkeys(reasons))
    return JSONResponse(status_code=422, content={"detail": detail})


@app.exception_handler(IntegrityError)
async def integrity_error_handler(request: Request, exc: IntegrityError):
    """Деректер базасының шектеуі бұзылса (қайталанған мән, байланысты жазба...)."""
    return JSONResponse(status_code=409, content={
        "detail": "Деректер базасы бұл әрекетті қабылдамады: мәндер қайталанады "
                  "немесе басқа жазбалармен байланысты"})


@app.exception_handler(OperationalError)
async def db_down_handler(request: Request, exc: OperationalError):
    """Деректер базасы қолжетімсіз болса."""
    return JSONResponse(status_code=503, content={"detail": "Деректер базасы қолжетімсіз"})


@app.get("/")
def root():
    """Сервер жұмыс істеп тұрғанын тексеру."""
    return {"status": "ok", "app": "ClassFix API"}
