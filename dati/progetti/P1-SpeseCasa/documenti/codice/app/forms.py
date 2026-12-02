"""Controllo dei dati inseriti dall'utente.

Ogni errore è associato al campo a cui si riferisce, con il messaggio già
tradotto nella lingua dell'utente e senza codici tecnici (RNF03).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from . import calc, config, i18n
from .models import Category, Person

Errors = dict[str, str]


@dataclass
class ExpenseInput:
    descr: str
    amount: int
    day: str
    payer_id: int
    category_code: str
    shares: dict[int, int] = field(default_factory=dict)


@dataclass
class RefundInput:
    from_id: int
    to_id: int
    amount: int


def _amount_example(lang: str) -> str:
    return "12,50" if lang == "it" else "12.50"


def _parse_day(raw: str, lang: str) -> date | None:
    """Accetta AAAA-MM-GG (campo data del browser) e il formato della lingua."""
    text = raw.strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        pass
    parts = text.replace(".", "/").replace("-", "/").split("/")
    if len(parts) != 3 or not all(part.isdigit() for part in parts):
        return None
    first, second, third = (int(part) for part in parts)
    day, month = (first, second) if lang == "it" else (second, first)
    try:
        return date(third, month, day)
    except ValueError:
        return None


def _validate_amount(
    raw: str, lang: str, errors: Errors, field_name: str, maximum: int = config.AMOUNT_MAX_CENTS
) -> int | None:
    if not raw.strip():
        errors[field_name] = i18n.t(lang, "err_amount_required")
        return None
    try:
        cents = i18n.parse_amount_cents(raw, lang)
    except i18n.AmountError as exc:
        if exc.key == "err_amount_invalid":
            errors[field_name] = i18n.t(lang, "err_amount_invalid", example=_amount_example(lang))
        else:
            errors[field_name] = i18n.t(lang, exc.key)
        return None
    if cents <= 0:
        errors[field_name] = i18n.t(lang, "err_amount_positive")
        return None
    if cents > maximum:
        errors[field_name] = i18n.t(lang, "err_amount_max", max=i18n.format_money(maximum, lang))
        return None
    return cents


def validate_expense(
    data: Mapping[str, object],
    *,
    lang: str,
    persons: Sequence[Person],
    categories: Sequence[Category],
    today: date,
) -> tuple[ExpenseInput | None, Errors]:
    """Controlla i dati di una nuova spesa (RF01)."""
    errors: Errors = {}
    person_ids = {person.id for person in persons}

    descr = str(data.get("descr", "")).strip()
    if not descr:
        errors["descr"] = i18n.t(lang, "err_descr_required")
    elif len(descr) > config.DESCR_MAX:
        errors["descr"] = i18n.t(lang, "err_descr_length")

    amount = _validate_amount(str(data.get("amount", "")), lang, errors, "amount")

    raw_day = str(data.get("date", ""))
    day: date | None = None
    if not raw_day.strip():
        errors["date"] = i18n.t(lang, "err_date_required")
    else:
        day = _parse_day(raw_day, lang)
        if day is None:
            errors["date"] = i18n.t(lang, "err_date_invalid")
        elif day > today:
            errors["date"] = i18n.t(lang, "err_date_future")
            day = None

    payer_id = _as_int(data.get("payer"))
    if payer_id is None:
        errors["payer"] = i18n.t(lang, "err_payer_required")
    elif payer_id not in person_ids:
        errors["payer"] = i18n.t(lang, "err_payer_unknown")
        payer_id = None

    category_code = str(data.get("category", "")).strip()
    known_codes = {category.code for category in categories}
    if not category_code:
        errors["category"] = i18n.t(lang, "err_category_required")
    elif category_code not in known_codes:
        errors["category"] = i18n.t(lang, "err_category_unknown")
        category_code = ""

    raw_participants = data.get("participants")
    participants = _as_int_list(raw_participants)
    if not participants:
        errors["participants"] = i18n.t(lang, "err_participants_required")
    elif any(person_id not in person_ids for person_id in participants):
        errors["participants"] = i18n.t(lang, "err_participants_unknown")
        participants = []

    split = str(data.get("split", "")).strip()
    if split not in {"equal", "percent"}:
        errors["split"] = i18n.t(lang, "err_split_required")

    percents: list[tuple[int, Decimal]] = []
    if split == "percent" and participants:
        names = {person.id: person.name for person in persons}
        total = Decimal(0)
        for person_id in participants:
            raw_percent = str(data.get(f"percent_{person_id}", "")).strip()
            value = _parse_percent(raw_percent, lang)
            if value is None:
                errors[f"percent_{person_id}"] = i18n.t(
                    lang, "err_percent_invalid", name=names.get(person_id, "")
                )
                continue
            total += value
            percents.append((person_id, value))
        if len(percents) == len(participants) and total != Decimal(100):
            errors["percent_total"] = i18n.t(
                lang,
                "err_percent_sum",
                total=i18n.format_percent_value(total / Decimal(100), lang),
            )

    if errors or amount is None or day is None or payer_id is None or not participants:
        return None, errors

    if split == "equal":
        shares = calc.split_equal(amount, participants, payer_id)
    else:
        shares = calc.split_percent(amount, percents, payer_id)

    return (
        ExpenseInput(
            descr=descr,
            amount=amount,
            day=day.isoformat(),
            payer_id=payer_id,
            category_code=category_code,
            shares=shares,
        ),
        errors,
    )


def validate_refund(
    data: Mapping[str, object],
    *,
    lang: str,
    persons: Sequence[Person],
) -> tuple[RefundInput | None, Errors]:
    """Controlla i dati di un rimborso (RF03)."""
    errors: Errors = {}
    person_ids = {person.id for person in persons}

    from_id = _as_int(data.get("from"))
    if from_id is None:
        errors["from"] = i18n.t(lang, "err_from_required")
    elif from_id not in person_ids:
        errors["from"] = i18n.t(lang, "err_person_unknown")
        from_id = None

    to_id = _as_int(data.get("to"))
    if to_id is None:
        errors["to"] = i18n.t(lang, "err_to_required")
    elif to_id not in person_ids:
        errors["to"] = i18n.t(lang, "err_person_unknown")
        to_id = None

    if from_id is not None and to_id is not None and from_id == to_id:
        errors["to"] = i18n.t(lang, "err_same_person")

    amount = _validate_amount(
        str(data.get("amount", "")), lang, errors, "amount", config.REFUND_MAX_CENTS
    )

    if errors or from_id is None or to_id is None or amount is None:
        return None, errors
    return RefundInput(from_id=from_id, to_id=to_id, amount=amount), errors


def _as_int(value: object) -> int | None:
    """Identificativo inviato dal modulo; None se non è un numero positivo."""
    if value is None:
        return None
    text = str(value).strip()
    if not text.isdigit():
        return None
    return int(text)


def _as_int_list(value: object) -> list[int]:
    if value is None:
        return []
    raw_values = value if isinstance(value, (list, tuple)) else [value]
    result: list[int] = []
    for item in raw_values:
        parsed = _as_int(item)
        if parsed is None:
            return []
        if parsed not in result:
            result.append(parsed)
    return result


def _parse_percent(raw: str, lang: str) -> Decimal | None:
    if not raw:
        return None
    try:
        value = i18n.parse_decimal_input(raw.replace("%", ""), lang)
    except i18n.AmountError:
        return None
    if value < 0 or value > 100:
        return None
    return value
