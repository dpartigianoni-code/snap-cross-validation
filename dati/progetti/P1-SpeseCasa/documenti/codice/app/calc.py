"""Funzioni pure per quote, saldi e pagamenti suggeriti.

Tutti gli importi sono espressi in centesimi (interi). Le funzioni di questo
modulo non accedono al database né alla rete: dipendono solo dai parametri.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import ROUND_HALF_UP, Decimal
from typing import NamedTuple

#: Oltre questo numero di saldi diversi da zero si usa l'algoritmo greedy
#: (la ricerca esatta della soluzione più corta diventerebbe troppo lenta).
EXACT_SEARCH_LIMIT = 12


class Payment(NamedTuple):
    """Pagamento suggerito: ``from_id`` dà ``amount`` centesimi a ``to_id``."""

    from_id: int
    to_id: int
    amount: int


def _remainder_target(participants: Sequence[int], payer_id: int) -> int:
    """Destinatario dei centesimi di resto: il pagante, se coinvolto."""
    return payer_id if payer_id in participants else participants[0]


def split_equal(amount: int, participants: Sequence[int], payer_id: int) -> dict[int, int]:
    """Divide ``amount`` in parti uguali fra ``participants``.

    La quota intera in centesimi è uguale per tutti; il resto va al pagante
    (al primo partecipante se il pagante non è coinvolto).
    """
    if amount <= 0:
        raise ValueError("amount must be positive")
    if not participants:
        raise ValueError("at least one participant is required")
    if len(set(participants)) != len(participants):
        raise ValueError("duplicated participant")

    base, remainder = divmod(amount, len(participants))
    shares = {person_id: base for person_id in participants}
    shares[_remainder_target(participants, payer_id)] += remainder
    return shares


def split_percent(
    amount: int,
    percents: Sequence[tuple[int, Decimal]],
    payer_id: int,
) -> dict[int, int]:
    """Divide ``amount`` secondo le percentuali indicate (somma = 100).

    Ogni quota è arrotondata al centesimo; il resto va al pagante (al primo
    partecipante se il pagante non è coinvolto).
    """
    if amount <= 0:
        raise ValueError("amount must be positive")
    if not percents:
        raise ValueError("at least one participant is required")
    participants = [person_id for person_id, _ in percents]
    if len(set(participants)) != len(participants):
        raise ValueError("duplicated participant")
    total = sum((percent for _, percent in percents), Decimal(0))
    if total != Decimal(100):
        raise ValueError("percentages must sum to 100")

    shares: dict[int, int] = {}
    for person_id, percent in percents:
        quota = (Decimal(amount) * percent / Decimal(100)).quantize(
            Decimal(1), rounding=ROUND_HALF_UP
        )
        shares[person_id] = int(quota)
    shares[_remainder_target(participants, payer_id)] += amount - sum(shares.values())
    return shares


def compute_balances(
    person_ids: Sequence[int],
    paid: Mapping[int, int],
    owed: Mapping[int, int],
    refunds_given: Mapping[int, int],
    refunds_received: Mapping[int, int],
) -> dict[int, int]:
    """Saldo di ciascuno: pagato - dovuto + rimborsi dati - rimborsi ricevuti."""
    return {
        person_id: paid.get(person_id, 0)
        - owed.get(person_id, 0)
        + refunds_given.get(person_id, 0)
        - refunds_received.get(person_id, 0)
        for person_id in person_ids
    }


def _greedy(group: Sequence[tuple[int, int]]) -> list[Payment]:
    """Salda un gruppo di importi a somma zero con |gruppo| - 1 pagamenti."""
    debtors = sorted(((pid, amt) for pid, amt in group if amt < 0), key=lambda x: (x[1], x[0]))
    creditors = sorted(((pid, amt) for pid, amt in group if amt > 0), key=lambda x: (-x[1], x[0]))
    payments: list[Payment] = []
    i = j = 0
    debt = list(debtors)
    credit = list(creditors)
    while i < len(debt) and j < len(credit):
        owed_amount = -debt[i][1]
        due_amount = credit[j][1]
        transfer = min(owed_amount, due_amount)
        if transfer > 0:
            payments.append(Payment(debt[i][0], credit[j][0], transfer))
        debt[i] = (debt[i][0], debt[i][1] + transfer)
        credit[j] = (credit[j][0], credit[j][1] - transfer)
        if debt[i][1] == 0:
            i += 1
        if credit[j][1] == 0:
            j += 1
    return payments


def _zero_sum_groups(items: Sequence[tuple[int, int]]) -> list[list[tuple[int, int]]]:
    """Partiziona gli importi nel massimo numero di sottoinsiemi a somma zero.

    Massimizzare i gruppi a somma zero equivale a minimizzare il numero di
    pagamenti: ogni gruppo di k elementi si salda con k - 1 pagamenti.
    """
    n = len(items)
    amounts = [amount for _, amount in items]
    full = (1 << n) - 1

    sums = [0] * (1 << n)
    for mask in range(1, 1 << n):
        low = mask & -mask
        sums[mask] = sums[mask ^ low] + amounts[low.bit_length() - 1]

    best_count = [0] * (1 << n)
    best_sub = [0] * (1 << n)
    for mask in range(1, 1 << n):
        low = mask & -mask
        rest = mask ^ low
        chosen_count = -1
        chosen_sub = low
        sub = rest
        while True:
            candidate = sub | low
            count = (1 if sums[candidate] == 0 else 0) + best_count[mask ^ candidate]
            if count > chosen_count:
                chosen_count = count
                chosen_sub = candidate
            if sub == 0:
                break
            sub = (sub - 1) & rest
        best_count[mask] = chosen_count
        best_sub[mask] = chosen_sub

    groups: list[list[tuple[int, int]]] = []
    leftover: list[tuple[int, int]] = []
    mask = full
    while mask:
        chosen = best_sub[mask]
        members = [items[i] for i in range(n) if chosen >> i & 1]
        if sums[chosen] == 0:
            groups.append(members)
        else:
            leftover.extend(members)
        mask ^= chosen
    if leftover:
        groups.append(leftover)
    return groups


def suggest_payments(balances: Mapping[int, int]) -> list[Payment]:
    """Elenco di pagamenti, il più corto possibile, che azzera tutti i saldi."""
    items = [(person_id, amount) for person_id, amount in sorted(balances.items()) if amount != 0]
    if not items:
        return []
    if sum(amount for _, amount in items) != 0:
        raise ValueError("balances must sum to zero")

    if len(items) <= EXACT_SEARCH_LIMIT:
        groups = _zero_sum_groups(items)
    else:
        groups = [list(items)]

    payments: list[Payment] = []
    for group in groups:
        payments.extend(_greedy(group))
    payments.sort(key=lambda payment: (-payment.amount, payment.from_id, payment.to_id))
    return payments
