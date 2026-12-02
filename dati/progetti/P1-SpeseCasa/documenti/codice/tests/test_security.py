"""Controlli di sicurezza (OWASP Top 10) senza funzioni aggiuntive."""

from __future__ import annotations

from sqlalchemy import select

from app.models import Expense, Person

from .conftest import ANNA, add_expense, open_session, post_form


class TestSecurityHeaders:
    def test_headers_are_present_on_every_page(self, client):
        for url in ("/", "/expenses/new", "/balances", "/faq"):
            headers = client.get(url).headers
            assert "default-src 'self'" in headers["content-security-policy"]
            assert "frame-ancestors 'none'" in headers["content-security-policy"]
            assert headers["x-content-type-options"] == "nosniff"
            assert headers["x-frame-options"] == "DENY"
            assert headers["referrer-policy"] == "no-referrer"
            assert headers["cache-control"] == "no-store"

    def test_scripts_and_styles_come_only_from_the_application(self, client):
        policy = client.get("/").headers["content-security-policy"]
        assert "script-src 'self'" in policy
        assert "unsafe-inline" not in policy
        assert "unsafe-eval" not in policy

    def test_no_external_resource_is_requested(self, client):
        text = client.get("/").text
        assert "http://" not in text
        assert "https://" not in text


class TestCrossSiteRequestForgery:
    def test_a_form_without_the_token_is_refused(self, client):
        response = post_form(client, "/expenses/new", {"descr": "x"}, token="")
        assert response.status_code == 400
        with open_session() as session:
            assert list(session.scalars(select(Expense))) == []

    def test_a_form_with_a_wrong_token_is_refused(self, client):
        response = post_form(
            client, "/expenses/new", {"descr": "x"}, token="un-gettone-qualsiasi-lungo-abbastanza"
        )
        assert response.status_code == 400

    def test_deletion_requires_the_token(self, client):
        add_expense(client)
        with open_session() as session:
            expense_id = session.scalars(select(Expense)).one().id

        response = post_form(client, f"/expenses/{expense_id}/delete", {}, token="")
        assert response.status_code == 400
        with open_session() as session:
            assert session.get(Expense, expense_id) is not None

    def test_the_token_cookie_is_protected(self, client):
        response = client.get("/faq")
        cookie = response.headers.get("set-cookie", "")
        if cookie:
            assert "HttpOnly" in cookie
            assert "SameSite=strict" in cookie.replace("samesite", "SameSite")


class TestInputHandling:
    def test_dangerous_text_is_escaped_not_executed(self, client):
        add_expense(client, descr="<script>alert(1)</script>")
        text = client.get("/").text
        assert "<script>alert(1)</script>" not in text
        assert "&lt;script&gt;" in text

    def test_sql_injection_attempts_are_treated_as_data(self, client):
        add_expense(client, descr="Robert'); DROP TABLE expense;--")
        with open_session() as session:
            expenses = list(session.scalars(select(Expense)))
            assert len(expenses) == 1
            assert session.get(Person, ANNA) is not None

    def test_unknown_addresses_give_a_clear_page(self, client):
        response = client.get("/una-pagina-inesistente")
        assert response.status_code == 404
        assert "Pagina non trovata" in response.text
        assert "Traceback" not in response.text

    def test_no_automatic_documentation_is_published(self, client):
        for url in ("/docs", "/redoc", "/openapi.json"):
            assert client.get(url).status_code == 404

    def test_static_files_cannot_escape_their_folder(self, client):
        response = client.get("/static/../settings.toml")
        assert response.status_code in {307, 404}
        assert "SPESECASA" not in response.text
