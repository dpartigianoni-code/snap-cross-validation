"""Operazioni sui dati: spese, rimborsi, riepilogo del mese e saldi."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from . import calc
from .models import Category, Expense, Person, Refund, Share


@dataclass(frozen=True)
class ExpenseRow:
    id: int
    descr: str
    amount: int
    date: str
    payer_name: str
    payer_active: int
    category_code: str
    label_it: str
    label_en: str


@dataclass(frozen=True)
class CategoryTotal:
    code: str
    label_it: str
    label_en: str
    total: int


@dataclass(frozen=True)
class BalanceRow:
    person_id: int
    name: str
    active: int
    paid: int
    owed: int
    refunds_given: int
    refunds_received: int
    balance: int


def month_bounds(year: int, month: int) -> tuple[str, str]:
    """Primo giorno del mese e primo giorno del mese successivo (AAAA-MM-GG)."""
    start = date(year, month, 1)
    if month == 12:
        end = date(year + 1, 1, 1)
    else:
        end = date(year, month + 1, 1)
    return start.isoformat(), end.isoformat()


def parse_month(value: str | None, today: date) -> tuple[int, int] | None:
    """Interpreta un mese in formato AAAA-MM; None se il valore non è valido."""
    if value is None or value == "":
        return today.year, today.month
    if len(value) != 7 or value[4] != "-":
        return None
    year_part, month_part = value[:4], value[5:]
    if not year_part.isdigit() or not month_part.isdigit():
        return None
    year, month = int(year_part), int(month_part)
    if not 1 <= month <= 12 or not 1970 <= year <= 9999:
        return None
    return year, month


def month_value(year: int, month: int) -> str:
    return f"{year:04d}-{month:02d}"


def active_persons(session: Session) -> list[Person]:
    return list(session.scalars(select(Person).where(Person.active == 1).order_by(Person.name)))


def all_persons(session: Session) -> list[Person]:
    return list(session.scalars(select(Person).order_by(Person.name)))


def active_categories(session: Session) -> list[Category]:
    return list(
        session.scalars(select(Category).where(Category.active == 1).order_by(Category.code))
    )


def categories_for_filter(session: Session, year: int, month: int) -> list[Category]:
    """Categorie attive più quelle usate nel mese, anche se disattivate."""
    start, end = month_bounds(year, month)
    used = select(Expense.category_code).where(Expense.date >= start, Expense.date < end)
    statement = (
        select(Category)
        .where((Category.active == 1) | Category.code.in_(used))
        .order_by(Category.code)
    )
    return list(session.scalars(statement))


def list_expenses(
    session: Session, year: int, month: int, category_code: str | None
) -> list[ExpenseRow]:
    """Spese del mese, dalla più recente, eventualmente filtrate per categoria."""
    start, end = month_bounds(year, month)
    statement = (
        select(Expense, Person, Category)
        .join(Person, Person.id == Expense.payer_id)
        .join(Category, Category.code == Expense.category_code)
        .where(Expense.date >= start, Expense.date < end)
        .order_by(Expense.date.desc(), Expense.id.desc())
    )
    if category_code:
        statement = statement.where(Expense.category_code == category_code)
    return [
        ExpenseRow(
            id=expense.id,
            descr=expense.descr,
            amount=expense.amount,
            date=expense.date,
            payer_name=person.name,
            payer_active=person.active,
            category_code=category.code,
            label_it=category.label_it,
            label_en=category.label_en,
        )
        for expense, person, category in session.execute(statement)
    ]


def month_total(session: Session, year: int, month: int) -> int:
    start, end = month_bounds(year, month)
    total = session.scalar(
        select(func.coalesce(func.sum(Expense.amount), 0)).where(
            Expense.date >= start, Expense.date < end
        )
    )
    return int(total or 0)


def totals_by_category(session: Session, year: int, month: int) -> list[CategoryTotal]:
    start, end = month_bounds(year, month)
    statement = (
        select(
            Category.code,
            Category.label_it,
            Category.label_en,
            func.sum(Expense.amount),
        )
        .join(Expense, Expense.category_code == Category.code)
        .where(Expense.date >= start, Expense.date < end)
        .group_by(Category.code, Category.label_it, Category.label_en)
    )
    rows = [
        CategoryTotal(code=code, label_it=label_it, label_en=label_en, total=int(total))
        for code, label_it, label_en, total in session.execute(statement)
    ]
    rows.sort(key=lambda row: (-row.total, row.code))
    return rows


def get_expense(session: Session, expense_id: int) -> ExpenseRow | None:
    statement = (
        select(Expense, Person, Category)
        .join(Person, Person.id == Expense.payer_id)
        .join(Category, Category.code == Expense.category_code)
        .where(Expense.id == expense_id)
    )
    found = session.execute(statement).first()
    if found is None:
        return None
    expense, person, category = found
    return ExpenseRow(
        id=expense.id,
        descr=expense.descr,
        amount=expense.amount,
        date=expense.date,
        payer_name=person.name,
        payer_active=person.active,
        category_code=category.code,
        label_it=category.label_it,
        label_en=category.label_en,
    )


def create_expense(
    session: Session,
    *,
    descr: str,
    amount: int,
    day: str,
    payer_id: int,
    category_code: str,
    shares: dict[int, int],
) -> int:
    """Registra una spesa con le sue quote, in un'unica transazione."""
    expense = Expense(
        descr=descr,
        amount=amount,
        date=day,
        payer_id=payer_id,
        category_code=category_code,
    )
    session.add(expense)
    session.flush()
    for person_id, share_amount in shares.items():
        session.add(Share(expense_id=expense.id, person_id=person_id, amount=share_amount))
    session.commit()
    return expense.id


def delete_expense(session: Session, expense_id: int) -> bool:
    """Elimina la spesa e le sue quote in un'unica transazione."""
    expense = session.get(Expense, expense_id)
    if expense is None:
        return False
    session.execute(delete(Share).where(Share.expense_id == expense_id))
    session.delete(expense)
    session.commit()
    return True


def create_refund(session: Session, *, from_id: int, to_id: int, amount: int, day: str) -> int:
    refund = Refund(from_id=from_id, to_id=to_id, amount=amount, date=day)
    session.add(refund)
    session.commit()
    return refund.id


def _sum_by(session: Session, column, value_column) -> dict[int, int]:
    statement = select(column, func.sum(value_column)).group_by(column)
    return {int(key): int(total) for key, total in session.execute(statement)}


def balances(session: Session) -> list[BalanceRow]:
    """Saldo di ogni coinquilino, compresi quelli non più attivi ma coinvolti."""
    paid = _sum_by(session, Expense.payer_id, Expense.amount)
    owed = _sum_by(session, Share.person_id, Share.amount)
    given = _sum_by(session, Refund.from_id, Refund.amount)
    received = _sum_by(session, Refund.to_id, Refund.amount)

    persons = all_persons(session)
    involved = set(paid) | set(owed) | set(given) | set(received)
    selected = [person for person in persons if person.active == 1 or person.id in involved]

    values = calc.compute_balances(
        [person.id for person in selected], paid, owed, given, received
    )
    return [
        BalanceRow(
            person_id=person.id,
            name=person.name,
            active=person.active,
            paid=paid.get(person.id, 0),
            owed=owed.get(person.id, 0),
            refunds_given=given.get(person.id, 0),
            refunds_received=received.get(person.id, 0),
            balance=values[person.id],
        )
        for person in selected
    ]


def suggested_payments(rows: Sequence[BalanceRow]) -> list[calc.Payment]:
    return calc.suggest_payments({row.person_id: row.balance for row in rows})
