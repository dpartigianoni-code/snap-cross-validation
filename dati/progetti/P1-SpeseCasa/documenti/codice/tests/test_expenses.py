"""RF01 inserimento spesa, RF02 eliminazione, RF03 rimborso."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.models import Expense, Refund, Share

from .conftest import ANNA, BRUNO, CHIARA, add_expense, add_refund, open_session, post_form


def stored_expenses():
    with open_session() as session:
        return list(session.scalars(select(Expense)))


def stored_shares(expense_id: int) -> dict[int, int]:
    with open_session() as session:
        rows = session.scalars(select(Share).where(Share.expense_id == expense_id))
        return {row.person_id: row.amount for row in rows}


class TestCreateExpense:
    def test_equal_split_is_stored_in_cents(self, client):
        response = add_expense(client, amount="30,00")
        assert response.status_code == 303

        expenses = stored_expenses()
        assert len(expenses) == 1
        assert expenses[0].amount == 3000
        assert expenses[0].descr == "Spesa di prova"
        assert stored_shares(expenses[0].id) == {ANNA: 1000, BRUNO: 1000, CHIARA: 1000}

    def test_leftover_cents_go_to_the_payer(self, client):
        add_expense(client, amount="10,00", payer=str(BRUNO))
        expense = stored_expenses()[0]
        shares = stored_shares(expense.id)
        assert shares == {ANNA: 333, BRUNO: 334, CHIARA: 333}
        assert sum(shares.values()) == expense.amount

    def test_percentage_split(self, client):
        response = add_expense(
            client,
            amount="100,00",
            split="percent",
            participants=[str(ANNA), str(BRUNO)],
            percent_1="70",
            percent_2="30",
        )
        assert response.status_code == 303
        expense = stored_expenses()[0]
        assert stored_shares(expense.id) == {ANNA: 7000, BRUNO: 3000}

    def test_percentages_must_sum_to_one_hundred(self, client):
        response = add_expense(
            client,
            split="percent",
            participants=[str(ANNA), str(BRUNO)],
            percent_1="70",
            percent_2="20",
        )
        assert response.status_code == 400
        assert "100" in response.text
        assert stored_expenses() == []

    def test_only_selected_participants_get_a_share(self, client):
        add_expense(client, participants=[str(ANNA), str(BRUNO)])
        expense = stored_expenses()[0]
        assert set(stored_shares(expense.id)) == {ANNA, BRUNO}

    def test_shares_always_add_up_to_the_amount(self, client):
        add_expense(client, amount="0,01", participants=[str(ANNA), str(BRUNO)])
        expense = stored_expenses()[0]
        assert sum(stored_shares(expense.id).values()) == expense.amount == 1

    @pytest.mark.parametrize(
        ("overrides", "field"),
        [
            ({"descr": ""}, "descr"),
            ({"descr": "x" * 101}, "descr"),
            ({"amount": "0"}, "amount"),
            ({"amount": "-5"}, "amount"),
            ({"amount": "10000,00"}, "amount"),
            ({"amount": "1,234"}, "amount"),
            ({"amount": "abc"}, "amount"),
            ({"amount": ""}, "amount"),
            ({"date": ""}, "date"),
            ({"date": "non-una-data"}, "date"),
            ({"payer": ""}, "payer"),
            ({"payer": "999"}, "payer"),
            ({"category": ""}, "category"),
            ({"category": "inesistente"}, "category"),
            ({"participants": []}, "participants"),
            ({"split": "altro"}, "split"),
        ],
    )
    def test_invalid_input_is_refused(self, client, overrides, field):
        response = add_expense(client, **overrides)
        assert response.status_code == 400
        assert f'id="error-{field}"' in response.text
        assert stored_expenses() == []

    def test_future_date_is_refused(self, client):
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        response = add_expense(client, date=tomorrow)
        assert response.status_code == 400
        assert "error-date" in response.text
        assert stored_expenses() == []

    @pytest.mark.parametrize("value", ["--5", "-", "3.5", "1e3", " 2 2 "])
    def test_malformed_identifiers_give_a_field_error_not_a_crash(self, client, value):
        response = add_expense(client, payer=value)
        assert response.status_code == 400
        assert 'id="error-payer"' in response.text

    def test_malformed_participants_give_a_field_error(self, client):
        response = add_expense(client, participants=["--5"])
        assert response.status_code == 400
        assert 'id="error-participants"' in response.text

    def test_maximum_amount_is_accepted(self, client):
        assert add_expense(client, amount="9.999,99").status_code == 303
        assert stored_expenses()[0].amount == 999_999

    def test_submitted_values_are_kept_after_an_error(self, client):
        response = add_expense(client, descr="Pizza del venerdì", amount="")
        assert response.status_code == 400
        assert "Pizza del venerdì" in response.text


class TestDeleteExpense:
    def test_confirmation_page_is_shown_first(self, client):
        add_expense(client)
        expense_id = stored_expenses()[0].id

        page = client.get(f"/expenses/{expense_id}/delete")
        assert page.status_code == 200
        assert "Spesa di prova" in page.text
        assert f'action="/expenses/{expense_id}/delete"' in page.text
        # Finché non si conferma la spesa resta registrata.
        assert len(stored_expenses()) == 1

    def test_confirmed_deletion_removes_expense_and_shares(self, client):
        add_expense(client)
        expense_id = stored_expenses()[0].id

        response = post_form(client, f"/expenses/{expense_id}/delete", {})
        assert response.status_code == 303
        assert stored_expenses() == []
        assert stored_shares(expense_id) == {}

    def test_unknown_expense_gives_a_clear_page(self, client):
        assert client.get("/expenses/999/delete").status_code == 404


class TestRefund:
    def test_refund_is_stored(self, client):
        assert add_refund(client, amount="12,34").status_code == 303
        with open_session() as session:
            refunds = list(session.scalars(select(Refund)))
        assert len(refunds) == 1
        assert (refunds[0].from_id, refunds[0].to_id, refunds[0].amount) == (BRUNO, ANNA, 1234)

    def test_a_refund_may_settle_more_than_one_expense(self, client):
        # RF03 chiede solo un importo maggiore di zero: il limite delle spese
        # (9.999,99) non deve impedire di saldare un debito accumulato.
        assert add_refund(client, amount="15.000,00").status_code == 303
        with open_session() as session:
            assert session.scalars(select(Refund)).one().amount == 1_500_000

    @pytest.mark.parametrize("value", ["--5", "0.5", "x"])
    def test_malformed_identifiers_give_a_field_error_not_a_crash(self, client, value):
        response = add_refund(client, **{"from": value})
        assert response.status_code == 400
        assert 'id="error-from"' in response.text

    def test_sender_and_receiver_must_differ(self, client):
        response = add_refund(client, **{"from": str(ANNA), "to": str(ANNA)})
        assert response.status_code == 400
        assert "error-to" in response.text
        with open_session() as session:
            assert list(session.scalars(select(Refund))) == []

    @pytest.mark.parametrize(
        ("overrides", "field"),
        [
            ({"amount": "0"}, "amount"),
            ({"amount": "-3"}, "amount"),
            ({"amount": ""}, "amount"),
            ({"from": ""}, "from"),
            ({"to": ""}, "to"),
            ({"from": "999"}, "from"),
        ],
    )
    def test_invalid_refund_is_refused(self, client, overrides, field):
        response = add_refund(client, **overrides)
        assert response.status_code == 400
        assert f"error-{field}" in response.text
