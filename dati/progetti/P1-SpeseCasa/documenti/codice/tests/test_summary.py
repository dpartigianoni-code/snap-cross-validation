"""RF04 riepilogo del mese: elenco, filtro, totali e grafico."""

from __future__ import annotations

import json
import re
from datetime import date

from .conftest import add_expense

CURRENT_MONTH = date.today().strftime("%Y-%m")


def body(text: str) -> str:
    return text[text.find("<h1>") :]


def chart_payload(text: str) -> list[dict]:
    match = re.search(
        r'<script id="chart-data" type="application/json">(.*?)</script>', text, re.S
    )
    assert match is not None, "il server deve fornire i totali del grafico in JSON"
    return json.loads(match.group(1))


def seed(client) -> None:
    add_expense(client, descr="Pane", amount="10,00", date=f"{CURRENT_MONTH}-02",
                category="spesa_alimentare")
    add_expense(client, descr="Luce", amount="60,00", date=f"{CURRENT_MONTH}-05",
                category="bollette")
    add_expense(client, descr="Frutta", amount="20,00", date=f"{CURRENT_MONTH}-09",
                category="spesa_alimentare")


class TestMonthlySummary:
    def test_expenses_are_listed_from_the_most_recent(self, client):
        seed(client)
        page = client.get(f"/?month={CURRENT_MONTH}")
        assert page.status_code == 200
        text = body(page.text)
        assert text.index("Frutta") < text.index("Luce") < text.index("Pane")

    def test_only_the_chosen_month_is_shown(self, client):
        add_expense(client, descr="Vecchia", amount="5,00", date="2024-03-04")
        add_expense(client, descr="Nuova", amount="5,00", date=f"{CURRENT_MONTH}-01")

        page = client.get("/?month=2024-03")
        assert "Vecchia" in page.text and "Nuova" not in body(page.text)

        page = client.get(f"/?month={CURRENT_MONTH}")
        assert "Nuova" in page.text and "Vecchia" not in body(page.text)

    def test_category_filter(self, client):
        seed(client)
        page = client.get(f"/?month={CURRENT_MONTH}&category=bollette")
        text = body(page.text)
        assert "Luce" in text
        assert "Pane" not in text and "Frutta" not in text

    def test_unknown_category_falls_back_to_all(self, client):
        seed(client)
        page = client.get(f"/?month={CURRENT_MONTH}&category=inesistente")
        text = body(page.text)
        assert "Luce" in text and "Pane" in text

    def test_month_total(self, client):
        seed(client)
        page = client.get(f"/?month={CURRENT_MONTH}")
        assert "90,00" in page.text

    def test_totals_by_category(self, client):
        seed(client)
        payload = chart_payload(client.get(f"/?month={CURRENT_MONTH}").text)
        totals = {row["label"]: row["value"] for row in payload}
        assert totals == {"Bollette": 60.0, "Spesa alimentare": 30.0}

    def test_chart_has_an_equivalent_table(self, client):
        seed(client)
        text = client.get(f"/?month={CURRENT_MONTH}").text
        assert "<canvas" in text
        # Ogni voce del grafico compare anche nella tabella leggibile.
        for row in chart_payload(text):
            assert row["label"] in text
            assert row["text"] in text

    def test_empty_month(self, client):
        page = client.get("/?month=2020-01")
        assert page.status_code == 200
        assert "Nessuna spesa registrata" in page.text
        assert "chart-data" not in page.text

    def test_invalid_month_shows_a_message_and_the_current_month(self, client):
        page = client.get("/?month=non-valido")
        assert page.status_code == 200
        assert "Scegli un mese valido." in page.text
        assert f'value="{CURRENT_MONTH}"' in page.text

    def test_default_month_is_the_current_one(self, client):
        page = client.get("/")
        assert f'value="{CURRENT_MONTH}"' in page.text

    def test_every_expense_can_be_deleted_from_the_list(self, client):
        add_expense(client, descr="Pane", date=f"{CURRENT_MONTH}-02")
        page = client.get(f"/?month={CURRENT_MONTH}")
        assert "/delete" in page.text
