"""Есеп файлдарын қалыптастыру: CSV, Excel (XLSX), PDF.

Есептің құрамы:
  • қорытынды көрсеткіштер (барлығы, ашық, шешілу %, орташа жөндеу уақыты, шығын)
  • санаттар бойынша кесте
  • өтінімдер тізімі (сүзгілер бойынша)
"""
import csv
import io
from datetime import date, datetime, time, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Issue, Room, User
from app.routers.stats import compute_overview

STATUS = {"new": "Жаңа", "in_progress": "Жөнделуде", "resolved": "Жөнделді", "rejected": "Қабылданбады"}
PRIORITY = {"low": "Төмен", "medium": "Орташа", "high": "Жоғары", "critical": "Шұғыл"}
HEADERS = ["№", "Тақырып", "Ғимарат", "Аудитория", "Санат", "Басымдық", "Мәртебе",
           "Хабарлаған", "Құрылған", "Жөнделген", "Құны, ₸"]
MIME = {"csv": "text/csv", "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "pdf": "application/pdf"}

FONT_CANDIDATES = [
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
    ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/segoeuib.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
]


def collect(db: Session, user: User, filters: dict) -> tuple[list[Issue], dict]:
    """Сүзгілер бойынша өтінімдер және олардың статистикасы."""
    stmt = select(Issue).options(selectinload(Issue.room).selectinload(Room.building),
                                 selectinload(Issue.category), selectinload(Issue.reporter))
    if user.role != "admin":
        stmt = stmt.where(Issue.reporter_id == user.id)
    if filters.get("status"):
        stmt = stmt.where(Issue.status == filters["status"])
    if filters.get("category_id"):
        stmt = stmt.where(Issue.category_id == filters["category_id"])
    if filters.get("date_from"):
        stmt = stmt.where(Issue.created_at >= datetime.combine(filters["date_from"], time.min))
    if filters.get("date_to"):
        stmt = stmt.where(Issue.created_at < datetime.combine(filters["date_to"] + timedelta(days=1), time.min))
    issues = list(db.scalars(stmt.order_by(Issue.created_at.desc())))
    return issues, compute_overview(issues, 6)


def fmt_dt(v) -> str:
    return v.astimezone().strftime("%d.%m.%Y %H:%M") if v else ""


def rows(issues: list[Issue]) -> list[list]:
    return [[i.id, i.title, i.room.building.name, i.room.number,
             i.category.name if i.category else "", PRIORITY[i.priority], STATUS[i.status],
             i.reporter.full_name, fmt_dt(i.created_at), fmt_dt(i.resolved_at),
             float(i.repair_cost) if i.repair_cost is not None else ""] for i in issues]


def summary_lines(stats: dict) -> list[tuple[str, str]]:
    return [
        ("Барлық өтінім", str(stats["total"])),
        ("Ашық өтінімдер", str(stats["open"])),
        ("Жөнделгені", str(stats["by_status"]["resolved"])),
        ("Шешілу пайызы", f"{stats['resolution_rate']}%"),
        ("Орташа жөндеу уақыты", f"{stats['avg_repair_hours']} сағ"),
        ("Жалпы жөндеу шығыны", f"{stats['total_cost']:,.0f} ₸".replace(",", " ")),
    ]


# ---------- Форматтар ----------

def to_csv(issues, stats, title) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow([title])
    w.writerow([f"Жасалған күні: {datetime.now():%d.%m.%Y %H:%M}"])
    w.writerow([])
    for k, v in summary_lines(stats):
        w.writerow([k, v])
    w.writerow([])
    w.writerow(HEADERS)
    w.writerows(rows(issues))
    return buf.getvalue().encode("utf-8-sig")  # Excel қазақ әріптерін дұрыс ашуы үшін BOM


def to_xlsx(issues, stats, title) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = "Өтінімдер"
    ws.append([title])
    ws["A1"].font = Font(size=14, bold=True)
    ws.append([f"Жасалған күні: {datetime.now():%d.%m.%Y %H:%M}"])
    ws.append([])
    ws.append(HEADERS)
    head = PatternFill("solid", fgColor="1F2A44")
    for cell in ws[4]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = head
        cell.alignment = Alignment(horizontal="center")
    for r in rows(issues):
        ws.append(r)
    widths = [6, 34, 16, 11, 14, 11, 13, 22, 17, 17, 11]
    for i, wdt in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = wdt
    ws.freeze_panes = "A5"

    st = wb.create_sheet("Статистика")
    st.append(["Көрсеткіш", "Мәні"])
    for k, v in summary_lines(stats):
        st.append([k, v])
    st.append([])
    st.append(["Санат", "Саны", "Ашық", "Шығын, ₸"])
    for c in stats["by_category"]:
        st.append([c["name"], c["count"], c["open"], round(c["cost"])])
    st.append([])
    st.append(["Ай", "Түскен", "Жөнделген"])
    for m in stats["by_month"]:
        st.append([m["month"], m["created"], m["resolved"]])
    for cell in (st["A1"], st["B1"]):
        cell.font = Font(bold=True)
    st.column_dimensions["A"].width = 26
    st.column_dimensions["B"].width = 14
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def to_pdf(issues, stats, title) -> bytes:
    from fpdf import FPDF

    regular, bold = next(((r, b) for r, b in FONT_CANDIDATES if Path(r).exists()), (None, None))
    if regular is None:
        raise RuntimeError("PDF үшін қазақ әріптерін қолдайтын қаріп табылмады")
    pdf = FPDF(orientation="L", format="A4")
    pdf.add_font("Main", "", regular)
    pdf.add_font("Main", "B", bold if Path(bold).exists() else regular)
    pdf.set_auto_page_break(True, margin=12)
    pdf.add_page()
    pdf.set_font("Main", "B", 16)
    pdf.cell(0, 10, title, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Main", "", 9)
    pdf.cell(0, 6, f"ClassFix · жасалған күні: {datetime.now():%d.%m.%Y %H:%M}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    # Қорытынды
    pdf.set_font("Main", "B", 11)
    pdf.cell(0, 7, "Қорытынды көрсеткіштер", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Main", "", 10)
    for k, v in summary_lines(stats):
        pdf.cell(70, 6, k)
        pdf.cell(0, 6, v, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    pdf.set_font("Main", "B", 11)
    pdf.cell(0, 7, "Санаттар бойынша", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Main", "", 10)
    for c in stats["by_category"]:
        pdf.cell(70, 6, c["name"])
        pdf.cell(0, 6, f"{c['count']} өтінім, ашық: {c['open']}, шығын: {c['cost']:,.0f} ₸".replace(",", " "),
                 new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    # Кесте
    widths = [10, 66, 28, 18, 24, 18, 22, 38, 27, 27]
    heads = HEADERS[:10]
    pdf.set_font("Main", "B", 8)
    pdf.set_fill_color(31, 42, 68)
    pdf.set_text_color(255, 255, 255)
    for wdt, h in zip(widths, heads):
        pdf.cell(wdt, 7, h, border=1, fill=True, align="C")
    pdf.ln()
    pdf.set_text_color(0, 0, 0)
    pdf.set_font("Main", "", 8)
    for n, r in enumerate(rows(issues)):
        pdf.set_fill_color(240, 243, 250) if n % 2 else pdf.set_fill_color(255, 255, 255)
        for wdt, v in zip(widths, r[:10]):
            text = str(v)
            if pdf.get_string_width(text) > wdt - 2:  # ұяшыққа сыймаса — қысқартамыз
                while text and pdf.get_string_width(text + "…") > wdt - 2:
                    text = text[:-1]
                text += "…"
            pdf.cell(wdt, 6, text, border=1, fill=True)
        pdf.ln()
    return bytes(pdf.output())


BUILDERS = {"csv": to_csv, "xlsx": to_xlsx, "pdf": to_pdf}


def build(fmt: str, issues, stats, title) -> bytes:
    return BUILDERS[fmt](issues, stats, title)


def filename(fmt: str) -> str:
    return f"classfix_report_{datetime.now():%Y%m%d_%H%M}.{fmt}"
