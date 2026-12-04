"""Десктоп-қосымшаның баптаулары мен аудармалары."""
import os

# Backend API мекенжайы. Басқа компьютерде болса, CLASSFIX_API_URL айнымалысы арқылы өзгертуге болады.
API_URL = os.getenv("CLASSFIX_API_URL", "http://127.0.0.1:8000")

# Десктопқа тек осы рөлдер кіре алады (студенттер — мобильді қосымшада)
ALLOWED_ROLES = ("admin", "teacher")

ROLE_NAMES = {"admin": "Әкімші", "teacher": "Мұғалім", "student": "Студент"}

STATUS_NAMES = {
    "new": "Жаңа",
    "in_progress": "Жөнделуде",
    "resolved": "Жөнделді",
    "rejected": "Қабылданбады",
}

PRIORITY_NAMES = {
    "low": "Төмен",
    "medium": "Орташа",
    "high": "Жоғары",
    "critical": "Шұғыл",
}

ROOM_TYPES = {
    "lecture": "Дәрісхана",
    "computer": "Компьютерлік",
    "laboratory": "Зертхана",
    "seminar": "Семинар",
    "other": "Басқа",
}

ITEM_CONDITIONS = {
    "working": "Жұмыс істейді",
    "broken": "Сынған",
    "in_repair": "Жөнделуде",
    "written_off": "Есептен шығарылған",
}

SORT_OPTIONS = {
    "created_at": "Күні",
    "priority": "Басымдық",
    "status": "Мәртебе",
    "title": "Тақырып",
    "room": "Аудитория",
}
