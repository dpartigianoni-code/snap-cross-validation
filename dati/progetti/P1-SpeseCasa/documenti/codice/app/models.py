"""Modello dati (SQLAlchemy 2).

I nomi di tabelle, colonne e valori seguono il file di architettura.
Gli importi sono in centesimi (interi), le date in formato AAAA-MM-GG.
"""

from typing import Optional

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Classe base dichiarativa."""


class Person(Base):
    __tablename__ = "person"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(30), nullable=False, unique=True)
    active: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    __table_args__ = (
        CheckConstraint("active in (0, 1)", name="ck_person_active"),
        CheckConstraint("length(name) between 2 and 30", name="ck_person_name_len"),
    )


class Category(Base):
    __tablename__ = "category"

    code: Mapped[str] = mapped_column(String(40), primary_key=True)
    label_it: Mapped[str] = mapped_column(String(60), nullable=False, unique=True)
    label_en: Mapped[str] = mapped_column(String(60), nullable=False, unique=True)
    active: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    __table_args__ = (
        CheckConstraint("active in (0, 1)", name="ck_category_active"),
    )


class Expense(Base):
    __tablename__ = "expense"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    descr: Mapped[str] = mapped_column(String(100), nullable=False)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    date: Mapped[str] = mapped_column(String(10), nullable=False)
    payer_id: Mapped[int] = mapped_column(
        ForeignKey("person.id", ondelete="RESTRICT"), nullable=False
    )
    category_code: Mapped[str] = mapped_column(
        ForeignKey("category.code", ondelete="RESTRICT"), nullable=False
    )

    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_expense_amount_positive"),
        CheckConstraint("length(descr) between 1 and 100", name="ck_expense_descr_len"),
        Index("ix_expense_date", "date"),
    )


class Share(Base):
    __tablename__ = "share"

    expense_id: Mapped[int] = mapped_column(
        ForeignKey("expense.id", ondelete="CASCADE"), primary_key=True
    )
    person_id: Mapped[int] = mapped_column(
        ForeignKey("person.id", ondelete="RESTRICT"), primary_key=True
    )
    amount: Mapped[int] = mapped_column(Integer, nullable=False)


class Refund(Base):
    __tablename__ = "refund"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    from_id: Mapped[int] = mapped_column(
        ForeignKey("person.id", ondelete="RESTRICT"), nullable=False
    )
    to_id: Mapped[int] = mapped_column(
        ForeignKey("person.id", ondelete="RESTRICT"), nullable=False
    )
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    date: Mapped[str] = mapped_column(String(10), nullable=False)

    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_refund_amount_positive"),
        CheckConstraint("from_id <> to_id", name="ck_refund_distinct"),
    )


class LoginBlock(Base):
    __tablename__ = "login_block"

    client: Mapped[str] = mapped_column(String(64), primary_key=True)
    failures: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    locked_until: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
