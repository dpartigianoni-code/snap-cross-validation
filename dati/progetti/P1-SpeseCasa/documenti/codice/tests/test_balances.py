"""RF05 saldi e pagamenti suggeriti."""

from __future__ import annotations

import re

from .conftest import ANNA, BRUNO, CHIARA, add_expense, add_refund


def balance_of(text: str, name: str) -> str:
    """Ultimo importo della riga della tabella dei saldi (colonna Saldo)."""
    row = re.search(rf"<th scope=\"row\">\s*{name}.*?</tr>", text, re.S)
    assert row is not None
    amounts = re.findall(r'<td class="numeric">([^<]+)</td>', row.group(0))
    return amounts[-1].strip()


class TestBalancesPage:
    def test_without_data_every_balance_is_zero(self, client):
        page = client.get("/balances")
        assert page.status_code == 200
        for name in ("Anna", "Bruno", "Chiara"):
            assert balance_of(page.text, name).startswith("0,00")
        assert "Tutti i saldi sono a zero" in page.text

    def test_balance_formula(self, client):
        # Anna paga 30,00 diviso in tre: 10,00 a testa.
        add_expense(client, amount="30,00", payer=str(ANNA))
        page = client.get("/balances")
        assert balance_of(page.text, "Anna").startswith("20,00")
        assert balance_of(page.text, "Bruno").startswith("-10,00")
        assert balance_of(page.text, "Chiara").startswith("-10,00")

    def test_refunds_change_the_balances(self, client):
        add_expense(client, amount="30,00", payer=str(ANNA))
        add_refund(client, **{"from": str(BRUNO), "to": str(ANNA), "amount": "10,00"})
        page = client.get("/balances")
        assert balance_of(page.text, "Bruno").startswith("0,00")
        assert balance_of(page.text, "Anna").startswith("10,00")

    def test_suggested_payments_settle_everything(self, client):
        add_expense(client, amount="30,00", payer=str(ANNA))
        page = client.get("/balances")
        assert "Pagamenti suggeriti" in page.text
        assert page.text.count("dà a Anna") == 2

    def test_no_payments_when_everything_is_even(self, client):
        add_expense(client, amount="30,00", payer=str(ANNA))
        add_refund(client, **{"from": str(BRUNO), "to": str(ANNA), "amount": "10,00"})
        add_refund(client, **{"from": str(CHIARA), "to": str(ANNA), "amount": "10,00"})
        page = client.get("/balances")
        assert "Tutti i saldi sono a zero" in page.text

    def test_payments_use_the_shortest_list(self, client):
        # Bruno deve 10,00 ad Anna e Chiara deve 10,00 ad Anna: due pagamenti.
        add_expense(client, amount="30,00", payer=str(ANNA))
        page = client.get("/balances")
        payments = re.findall(r"<li>[^<]*dà a[^<]*</li>", page.text)
        assert len(payments) == 2

    def test_help_icon_explains_the_balances(self, client):
        page = client.get("/balances")
        assert "help-icon" in page.text
        assert "Il saldo è pagato meno dovuto" in page.text
