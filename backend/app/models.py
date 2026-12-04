"""Деректер базасының кестелері (модельдер).
Толық SQL схема: database/schema.sql — бұл класстар соған сәйкес келеді."""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (JSON, Boolean, Date, DateTime, ForeignKey, Numeric, SmallInteger,
                        String, Text, func)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

# Пайдаланушы рөлдері:
#   admin   — әкімші (десктоп): барлық өтінімдерді басқарады
#   teacher — мұғалім (десктоп): ақау туралы хабарлайды
#   student — студент (мобильді қосымша): ақау туралы хабарлайды
ROLES = ("admin", "teacher", "student")

# Өтінім мәртебелері мен басымдықтары
STATUSES = ("new", "in_progress", "resolved", "rejected")
PRIORITIES = ("low", "medium", "high", "critical")
ROOM_TYPES = ("lecture", "computer", "laboratory", "seminar", "other")


class User(Base):
    """users — жүйенің пайдаланушылары."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    # Құпиясөздің өзі емес, тек bcrypt хэші сақталады
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="student")
    phone: Mapped[str | None] = mapped_column(String(20))
    department: Mapped[str | None] = mapped_column(String(100))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Building(Base):
    """buildings — университет ғимараттары."""

    __tablename__ = "buildings"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    address: Mapped[str | None] = mapped_column(String(255))


class Floor(Base):
    """floors — корпустың қабаттары (корпус → қабат → кабинет)."""

    __tablename__ = "floors"

    id: Mapped[int] = mapped_column(primary_key=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="CASCADE"))
    number: Mapped[int] = mapped_column(SmallInteger)

    building: Mapped[Building] = relationship()


class Room(Base):
    """rooms — кабинеттер (аудиториялар). Нөмірі: қабат·100 + реттік нөмір (501, 502...)."""

    __tablename__ = "rooms"

    id: Mapped[int] = mapped_column(primary_key=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id"))
    floor_id: Mapped[int] = mapped_column(ForeignKey("floors.id"))
    number: Mapped[str] = mapped_column(String(20))
    room_type: Mapped[str] = mapped_column(String(30), default="lecture")
    capacity: Mapped[int | None] = mapped_column(SmallInteger)

    building: Mapped[Building] = relationship()
    floor_rel: Mapped[Floor] = relationship(lazy="selectin")

    @property
    def floor(self) -> int:
        """Қабат нөмірі (бұрынғы кодпен үйлесімділік үшін)."""
        return self.floor_rel.number


class Category(Base):
    """categories — зат санаттары (жиһаз, электроника...)."""

    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)
    description: Mapped[str | None] = mapped_column(String(255))


class Worker(Base):
    """workers — жөндеуге шақырылатын жұмысшылар (шеберлер)."""

    __tablename__ = "workers"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(100), unique=True)
    specialty: Mapped[str] = mapped_column(String(50))
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"))
    phone: Mapped[str | None] = mapped_column(String(20))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    category: Mapped[Category | None] = relationship()


class Item(Base):
    """items — аудиториядағы заттар (инвентарь)."""

    __tablename__ = "items"

    id: Mapped[int] = mapped_column(primary_key=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id", ondelete="CASCADE"))
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    name: Mapped[str] = mapped_column(String(100))
    inventory_number: Mapped[str | None] = mapped_column(String(50), unique=True)
    purchase_date: Mapped[date | None] = mapped_column(Date)
    purchase_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    condition: Mapped[str] = mapped_column(String(20), default="working")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    category: Mapped[Category] = relationship()


class Issue(Base):
    """issues — сынған зат туралы өтінім (жүйенің негізгі кестесі)."""

    __tablename__ = "issues"

    id: Mapped[int] = mapped_column(primary_key=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id"))
    item_id: Mapped[int | None] = mapped_column(ForeignKey("items.id", ondelete="SET NULL"))
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"))
    reporter_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    assignee_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    worker_id: Mapped[int | None] = mapped_column(ForeignKey("workers.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(150))
    description: Mapped[str | None] = mapped_column(Text)
    photo_path: Mapped[str | None] = mapped_column(String(255))
    priority: Mapped[str] = mapped_column(String(10), default="medium")
    status: Mapped[str] = mapped_column(String(20), default="new")
    repair_cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    ai_category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"))
    ai_priority: Mapped[str | None] = mapped_column(String(10))
    ai_confidence: Mapped[Decimal | None] = mapped_column(Numeric(4, 3))
    ai_explanation: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    room: Mapped[Room] = relationship()
    item: Mapped[Item | None] = relationship()
    category: Mapped[Category | None] = relationship(foreign_keys=[category_id])
    reporter: Mapped[User] = relationship(foreign_keys=[reporter_id])
    assignee: Mapped[User | None] = relationship(foreign_keys=[assignee_id])
    worker: Mapped[Worker | None] = relationship()
    history: Mapped[list["IssueStatusHistory"]] = relationship(
        order_by="IssueStatusHistory.changed_at", cascade="all, delete-orphan", passive_deletes=True
    )


class IssueStatusHistory(Base):
    """issue_status_history — өтінім мәртебесінің өзгеру тарихы."""

    __tablename__ = "issue_status_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    issue_id: Mapped[int] = mapped_column(ForeignKey("issues.id", ondelete="CASCADE"))
    old_status: Mapped[str | None] = mapped_column(String(20))
    new_status: Mapped[str] = mapped_column(String(20))
    changed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    comment: Mapped[str | None] = mapped_column(Text)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped[User | None] = relationship()


class PasswordResetCode(Base):
    """password_reset_codes — «Құпиясөзді ұмыттыңыз ба?» коды (тек хэші сақталады)."""

    __tablename__ = "password_reset_codes"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    code_hash: Mapped[str] = mapped_column(String(255))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(SmallInteger, default=0)
    is_used: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DecisionCriterion(Base):
    """decision_criteria — шешім қабылдау критерийлері (баға, мерзім, сапа...)."""

    __tablename__ = "decision_criteria"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)
    weight: Mapped[Decimal] = mapped_column(Numeric(4, 3))
    is_benefit: Mapped[bool] = mapped_column(Boolean)  # True: көп болған жақсы
    unit: Mapped[str | None] = mapped_column(String(20))


class RepairOption(Base):
    """repair_options — өтінім бойынша салыстырылатын нұсқалар."""

    __tablename__ = "repair_options"

    id: Mapped[int] = mapped_column(primary_key=True)
    issue_id: Mapped[int] = mapped_column(ForeignKey("issues.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    score: Mapped[Decimal | None] = mapped_column(Numeric(6, 4))
    is_chosen: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    values: Mapped[list["OptionValue"]] = relationship(cascade="all, delete-orphan",
                                                       passive_deletes=True)


class OptionValue(Base):
    """option_values — нұсқаның әр критерий бойынша мәні."""

    __tablename__ = "option_values"

    option_id: Mapped[int] = mapped_column(ForeignKey("repair_options.id", ondelete="CASCADE"),
                                           primary_key=True)
    criterion_id: Mapped[int] = mapped_column(ForeignKey("decision_criteria.id", ondelete="CASCADE"),
                                              primary_key=True)
    value: Mapped[Decimal] = mapped_column(Numeric(12, 2))


class EmailLog(Base):
    """email_log — жіберілген хаттар журналы."""

    __tablename__ = "email_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    sender_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    recipient: Mapped[str] = mapped_column(String(255))
    subject: Mapped[str] = mapped_column(String(255))
    email_type: Mapped[str] = mapped_column(String(20), default="report")
    status: Mapped[str] = mapped_column(String(10))
    error_text: Mapped[str | None] = mapped_column(Text)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Report(Base):
    """reports — жасалған (экспортталған) есептер."""

    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(150))
    file_format: Mapped[str] = mapped_column(String(10))
    file_path: Mapped[str | None] = mapped_column(String(255))
    filters: Mapped[dict | None] = mapped_column(JSON().with_variant(JSONB, "postgresql"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ActionLog(Base):
    """action_log — пайдаланушылардың әрекеттер тарихы."""

    __tablename__ = "action_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(30))
    entity: Mapped[str | None] = mapped_column(String(30))
    entity_id: Mapped[int | None]
    # PostgreSQL-де JSONB, басқа базада қарапайым JSON
    details: Mapped[dict | None] = mapped_column(JSON().with_variant(JSONB, "postgresql"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
