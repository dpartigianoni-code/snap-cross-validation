"""RNF06 riepilogo e saldi scaricabili in PDF e CSV, nella lingua dell'utente."""

from __future__ import annotations

from datetime import date

from .conftest import ANNA, BRUNO, add_expense, add_refund

CURRENT_MONTH = date.today().strftime("%Y-%m")
ENGLISH = {"Accept-Language": "en-GB,en;q=0.9"}


def csv_text(response) -> str:
    return response.content.decode("utf-8-sig")


def seed(client) -> None:
    add_expense(
        client,
        descr="Pane e latte",
        amount="30,00",
        date=f"{CURRENT_MONTH}-03",
        category="spesa_alimentare",
    )
    add_expense(
        client, descr="Luce", amount="60,00", date=f"{CURRENT_MONTH}-05", category="bollette"
    )
    add_refund(client, **{"from": str(BRUNO), "to": str(ANNA), "amount": "5,00"})


class TestSummaryDownloads:
    def test_csv_contains_the_expenses_and_the_totals(self, client):
        seed(client)
        response = client.get(f"/summary.csv?month={CURRENT_MONTH}")
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/csv")
        assert "attachment" in response.headers["content-disposition"]

        text = csv_text(response)
        assert "Pane e latte" in text and "Luce" in text
        assert "Totale del mese;90,00" in text
        assert "Bollette;60,00" in text

    def test_csv_follows_the_language(self, client):
        seed(client)
        text = csv_text(client.get(f"/summary.csv?month={CURRENT_MONTH}", headers=ENGLISH))
        assert "Month total,90.00" in text
        assert "Utilities,60.00" in text
        assert "Date,Description,Category,Paid by,Amount" in text

    def test_csv_respects_the_category_filter(self, client):
        seed(client)
        text = csv_text(client.get(f"/summary.csv?month={CURRENT_MONTH}&category=bollette"))
        assert "Luce" in text
        assert "Pane e latte" not in text

    def test_pdf_is_produced(self, client):
        seed(client)
        response = client.get(f"/summary.pdf?month={CURRENT_MONTH}")
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/pdf"
        assert response.content.startswith(b"%PDF")
        assert len(response.content) > 1000

    def test_pdf_declares_the_language(self, client):
        seed(client)
        italian = client.get(f"/summary.pdf?month={CURRENT_MONTH}").content
        english = client.get(f"/summary.pdf?month={CURRENT_MONTH}", headers=ENGLISH).content
        assert b"/Lang (it)" in italian
        assert b"/Lang (en)" in english

    def test_downloads_work_for_an_empty_month(self, client):
        assert client.get("/summary.csv?month=2020-01").status_code == 200
        assert client.get("/summary.pdf?month=2020-01").status_code == 200


class TestBalancesDownloads:
    def test_csv_contains_balances_and_payments(self, client):
        seed(client)
        text = csv_text(client.get("/balances.csv"))
        assert "Coinquilino;Pagato;Dovuto;Rimborsi dati;Rimborsi ricevuti;Saldo" in text
        assert "Pagamenti suggeriti" in text
        assert "Anna" in text and "Bruno" in text and "Chiara" in text

    def test_csv_follows_the_language(self, client):
        seed(client)
        text = csv_text(client.get("/balances.csv", headers=ENGLISH))
        assert "Housemate,Paid,Owed,Refunds given,Refunds received,Balance" in text
        assert "Suggested payments" in text

    def test_pdf_is_produced(self, client):
        seed(client)
        response = client.get("/balances.pdf")
        assert response.status_code == 200
        assert response.content.startswith(b"%PDF")

    def test_file_name_follows_the_language(self, client):
        italian = client.get("/balances.csv").headers["content-disposition"]
        english = client.get("/balances.csv", headers=ENGLISH).headers["content-disposition"]
        assert "saldi.csv" in italian
        assert "balances.csv" in english
