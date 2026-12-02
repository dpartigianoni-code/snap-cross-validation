"""Funzioni pure di calcolo: quote (RF01) e saldi con pagamenti (RF05)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.calc import (
    Payment,
    compute_balances,
    split_equal,
    split_percent,
    suggest_payments,
)


class TestSplitEqual:
    def test_divide_exactly(self):
        shares = split_equal(3000, [1, 2, 3], payer_id=1)
        assert shares == {1: 1000, 2: 1000, 3: 1000}

    def test_remainder_goes_to_the_payer(self):
        shares = split_equal(1000, [1, 2, 3], payer_id=2)
        assert shares == {1: 333, 2: 334, 3: 333}
        assert sum(shares.values()) == 1000

    def test_remainder_goes_to_first_participant_when_payer_not_involved(self):
        shares = split_equal(1000, [2, 3], payer_id=1)
        assert shares == {2: 500, 3: 500}
        shares = split_equal(1001, [2, 3], payer_id=1)
        assert shares == {2: 501, 3: 500}

    def test_single_participant_takes_everything(self):
        assert split_equal(1234, [5], payer_id=5) == {5: 1234}

    @pytest.mark.parametrize("amount", [0, -1])
    def test_amount_must_be_positive(self, amount):
        with pytest.raises(ValueError):
            split_equal(amount, [1], payer_id=1)

    def test_at_least_one_participant(self):
        with pytest.raises(ValueError):
            split_equal(100, [], payer_id=1)


class TestSplitPercent:
    def test_simple_percentages(self):
        shares = split_percent(
            10000, [(1, Decimal("50")), (2, Decimal("30")), (3, Decimal("20"))], payer_id=1
        )
        assert shares == {1: 5000, 2: 3000, 3: 2000}

    def test_rounding_remainder_goes_to_the_payer(self):
        shares = split_percent(
            1000,
            [
                (1, Decimal("33.33")),
                (2, Decimal("33.33")),
                (3, Decimal("33.34")),
            ],
            payer_id=2,
        )
        assert sum(shares.values()) == 1000
        assert shares == {1: 333, 2: 334, 3: 333}

    def test_remainder_to_first_when_payer_not_involved(self):
        shares = split_percent(
            1000, [(2, Decimal("33.33")), (3, Decimal("66.67"))], payer_id=9
        )
        assert sum(shares.values()) == 1000
        assert shares[2] == 333

    def test_percentages_must_sum_to_one_hundred(self):
        with pytest.raises(ValueError):
            split_percent(1000, [(1, Decimal("50")), (2, Decimal("40"))], payer_id=1)


class TestBalances:
    def test_formula(self):
        result = compute_balances(
            [1, 2],
            paid={1: 3000},
            owed={1: 1000, 2: 2000},
            refunds_given={2: 500},
            refunds_received={1: 500},
        )
        assert result == {1: 3000 - 1000 + 0 - 500, 2: 0 - 2000 + 500 - 0}

    def test_balances_sum_to_zero(self):
        result = compute_balances(
            [1, 2, 3],
            paid={1: 3001},
            owed={1: 1001, 2: 1000, 3: 1000},
            refunds_given={},
            refunds_received={},
        )
        assert sum(result.values()) == 0


class TestSuggestPayments:
    def test_nothing_to_settle(self):
        assert suggest_payments({1: 0, 2: 0}) == []

    def test_single_payment(self):
        assert suggest_payments({1: 1000, 2: -1000}) == [Payment(2, 1, 1000)]

    def test_payments_cancel_every_balance(self):
        balances = {1: 5000, 2: -2000, 3: -1500, 4: -1500}
        payments = suggest_payments(balances)
        settled = dict(balances)
        for payment in payments:
            settled[payment.from_id] += payment.amount
            settled[payment.to_id] -= payment.amount
        assert all(value == 0 for value in settled.values())

    def test_uses_the_shortest_list(self):
        # Due coppie che si compensano: bastano due pagamenti, non tre.
        payments = suggest_payments({1: 1000, 2: -1000, 3: 2500, 4: -2500})
        assert len(payments) == 2
        assert set(payments) == {Payment(2, 1, 1000), Payment(4, 3, 2500)}

    def test_prefers_exact_matches_over_chains(self):
        payments = suggest_payments({1: 300, 2: 700, 3: -300, 4: -700})
        assert len(payments) == 2

    def test_at_most_one_payment_less_than_the_people_involved(self):
        payments = suggest_payments({1: 700, 2: 300, 3: -250, 4: -750})
        assert len(payments) <= 3
        assert sum(payment.amount for payment in payments) == 1000

    def test_unbalanced_input_is_rejected(self):
        with pytest.raises(ValueError):
            suggest_payments({1: 100, 2: 50})

    def test_large_group_is_still_settled(self):
        balances = {index: 100 for index in range(1, 11)}
        balances[11] = -1000
        payments = suggest_payments(balances)
        settled = dict(balances)
        for payment in payments:
            settled[payment.from_id] += payment.amount
            settled[payment.to_id] -= payment.amount
        assert all(value == 0 for value in settled.values())
