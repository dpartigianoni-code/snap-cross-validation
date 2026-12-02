"""RNF01 lingua e formati, RNF03 errori accanto al campo, RNF05 aiuto e FAQ."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.i18n import (
    AmountError,
    format_iso_date,
    format_money,
    negotiate_language,
    parse_decimal_input,
)

from .conftest import add_expense, add_refund

ENGLISH = {"Accept-Language": "en-GB,en;q=0.9"}
ITALIAN = {"Accept-Language": "it-IT,it;q=0.9"}
OTHER = {"Accept-Language": "de-DE,de;q=0.9"}


class TestLanguageChoice:
    @pytest.mark.parametrize(
        ("header", "expected"),
        [
            ("it-IT,it;q=0.9", "it"),
            ("en-US,en;q=0.9", "en"),
            ("en", "en"),
            ("de-DE,de;q=0.9", "it"),
            ("de;q=0.9,en;q=0.8", "en"),
            ("fr-FR,en-GB;q=0.7,it;q=0.9", "it"),
            (None, "it"),
            ("", "it"),
            ("*", "it"),
        ],
    )
    def test_language_follows_the_browser_with_italian_as_default(self, header, expected):
        assert negotiate_language(header) == expected

    def test_pages_are_translated(self, client):
        assert "Riepilogo del mese" in client.get("/", headers=ITALIAN).text
        assert "Monthly summary" in client.get("/", headers=ENGLISH).text

    def test_unsupported_language_falls_back_to_italian(self, client):
        assert "Riepilogo del mese" in client.get("/", headers=OTHER).text

    def test_the_page_declares_its_language(self, client):
        assert '<html lang="it">' in client.get("/", headers=ITALIAN).text
        assert '<html lang="en">' in client.get("/", headers=ENGLISH).text

    def test_category_labels_follow_the_language(self, client):
        assert "Spesa alimentare" in client.get("/expenses/new", headers=ITALIAN).text
        assert "Groceries" in client.get("/expenses/new", headers=ENGLISH).text


class TestFormats:
    def test_amounts(self):
        assert format_money(123450, "it") == "1.234,50 €"
        assert format_money(123450, "en") == "€1,234.50"

    def test_dates(self):
        assert format_iso_date("2025-12-31", "it") == "31/12/2025"
        assert format_iso_date("2025-12-31", "en") == "12/31/2025"

    def test_amounts_are_shown_in_the_users_format(self, client):
        add_expense(client, amount="1.234,50")
        italian = client.get("/", headers=ITALIAN).text
        english = client.get("/", headers=ENGLISH).text
        assert "1.234,50 €" in italian
        assert "€1,234.50" in english

    @pytest.mark.parametrize(
        ("text", "lang", "expected"),
        [
            ("12,50", "it", Decimal("12.50")),
            ("12.50", "it", Decimal("12.50")),
            ("1.234,50", "it", Decimal("1234.50")),
            ("1.234", "it", Decimal("1234")),
            ("1,234.50", "en", Decimal("1234.50")),
            ("1,234", "en", Decimal("1234")),
            ("0,01", "it", Decimal("0.01")),
        ],
    )
    def test_amount_input_accepts_the_local_format(self, text, lang, expected):
        assert parse_decimal_input(text, lang) == expected

    @pytest.mark.parametrize(
        ("text", "lang"),
        [("1,234", "it"), ("1.234", "en"), ("12,345", "it"), ("abc", "it"), ("", "it")],
    )
    def test_amount_input_refuses_the_rest(self, text, lang):
        with pytest.raises(AmountError):
            parse_decimal_input(text, lang)


class TestErrorMessages:
    def test_errors_are_next_to_the_field(self, client):
        response = add_expense(client, amount="")
        assert 'id="error-amount"' in response.text
        assert 'aria-describedby="hint-amount error-amount"' in response.text
        assert 'aria-invalid="true"' in response.text

    def test_errors_are_in_the_users_language(self, client):
        client.headers.update(ENGLISH)
        response = add_refund(client, amount="")
        assert "Please enter the amount." in response.text
        client.headers.update(ITALIAN)
        response = add_refund(client, amount="")
        assert "Inserisci l&#39;importo." in response.text

    def test_errors_have_no_technical_codes(self, client):
        response = add_expense(client, amount="abc", descr="")
        for noise in ("Traceback", "ValueError", "422", "None", "Exception"):
            assert noise not in response.text

    def test_too_many_decimals_is_explained(self, client):
        response = add_expense(client, amount="12,345")
        assert "al massimo due decimali" in response.text
        client.headers.update(ENGLISH)
        response = add_expense(client, amount="12.345")
        assert "two decimal places at most" in response.text

    def test_a_summary_links_to_each_wrong_field(self, client):
        response = add_expense(client, descr="", amount="")
        assert 'role="alert"' in response.text
        assert 'href="#field-descr"' in response.text
        assert 'href="#field-amount"' in response.text


class TestHelpAndFaq:
    def test_help_icon_next_to_the_split(self, client):
        page = client.get("/expenses/new")
        assert "help-icon" in page.text
        assert "In parti uguali l" in page.text

    def test_help_icon_next_to_the_balances(self, client):
        assert "help-icon" in client.get("/balances").text

    def test_faq_has_at_least_three_questions(self, client):
        page = client.get("/faq")
        assert page.status_code == 200
        assert page.text.count("<dt>") >= 3

    def test_faq_is_available_in_both_languages(self, client):
        assert "Domande frequenti" in client.get("/faq", headers=ITALIAN).text
        assert "Frequently asked questions" in client.get("/faq", headers=ENGLISH).text
