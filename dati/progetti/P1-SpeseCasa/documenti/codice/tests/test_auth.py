"""RNF07 password condivisa, blocco dopo 5 tentativi errati, nessun segreto in chiaro."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import bcrypt
from sqlalchemy import select

from app.models import LoginBlock

from .conftest import PASSWORD, ROOT, auth_header, open_session

PAGES = ("/", "/expenses/new", "/refunds/new", "/balances", "/faq")


def blocks() -> list[LoginBlock]:
    with open_session() as session:
        return list(session.scalars(select(LoginBlock)))


class TestPasswordIsRequired:
    def test_every_page_asks_for_the_password(self, anonymous_client):
        for url in PAGES:
            response = anonymous_client.get(url)
            assert response.status_code == 401, url
            assert response.headers["www-authenticate"].startswith("Basic")

    def test_downloads_are_protected_too(self, anonymous_client):
        for url in ("/summary.csv", "/summary.pdf", "/balances.csv", "/balances.pdf"):
            assert anonymous_client.get(url).status_code == 401, url

    def test_correct_password_opens_the_application(self, anonymous_client):
        anonymous_client.headers.update(auth_header(PASSWORD))
        assert anonymous_client.get("/").status_code == 200

    def test_wrong_password_is_refused(self, anonymous_client):
        anonymous_client.headers.update(auth_header("sbagliata"))
        assert anonymous_client.get("/").status_code == 401

    def test_missing_credentials_are_not_counted_as_a_failed_attempt(self, anonymous_client):
        for _ in range(8):
            anonymous_client.get("/")
        anonymous_client.headers.update(auth_header(PASSWORD))
        assert anonymous_client.get("/").status_code == 200

    def test_requests_without_credentials_leave_no_trace(self, anonymous_client):
        for _ in range(8):
            anonymous_client.get("/")
        assert blocks() == []


class TestLockAfterFiveFailures:
    def test_five_failures_block_the_device_for_fifteen_minutes(self, anonymous_client):
        anonymous_client.headers.update(auth_header("sbagliata"))
        for attempt in range(4):
            assert anonymous_client.get("/").status_code == 401, attempt
        blocked = anonymous_client.get("/")
        assert blocked.status_code == 403
        assert "15" in blocked.text
        # Dopo il blocco nemmeno la password giusta è accettata.
        anonymous_client.headers.update(auth_header(PASSWORD))
        assert anonymous_client.get("/").status_code == 403

    def test_the_block_is_stored_in_the_database(self, anonymous_client):
        anonymous_client.headers.update(auth_header("sbagliata"))
        for _ in range(5):
            anonymous_client.get("/")

        rows = blocks()
        assert len(rows) == 1
        assert rows[0].failures >= 5
        locked_until = datetime.fromisoformat(rows[0].locked_until)
        remaining = locked_until - datetime.now(UTC)
        assert timedelta(minutes=14) < remaining <= timedelta(minutes=15)

    def test_access_returns_after_the_block_expires(self, anonymous_client):
        anonymous_client.headers.update(auth_header("sbagliata"))
        for _ in range(5):
            anonymous_client.get("/")

        with open_session() as session:
            row = session.get(LoginBlock, "testclient")
            row.locked_until = (datetime.now(UTC) - timedelta(seconds=1)).isoformat()
            session.commit()

        anonymous_client.headers.update(auth_header(PASSWORD))
        assert anonymous_client.get("/").status_code == 200

    def test_a_correct_login_clears_the_failures(self, anonymous_client):
        anonymous_client.headers.update(auth_header("sbagliata"))
        for _ in range(3):
            anonymous_client.get("/")
        anonymous_client.headers.update(auth_header(PASSWORD))
        assert anonymous_client.get("/").status_code == 200
        assert blocks()[0].failures == 0


class TestSecretHandling:
    def test_the_password_is_never_stored_or_shown(self, client, password_hash):
        page = client.get("/")
        assert PASSWORD not in page.text
        assert password_hash not in page.text

    def test_the_stored_value_is_a_bcrypt_hash(self, password_hash):
        assert password_hash.startswith("$2")
        assert bcrypt.checkpw(PASSWORD.encode(), password_hash.encode())

    def test_no_password_appears_in_the_source_code(self):
        for path in sorted(Path(ROOT / "app").rglob("*.py")):
            text = path.read_text(encoding="utf-8")
            assert PASSWORD not in text
            assert "$2b$" not in text

    def test_without_configuration_the_application_refuses_to_work(
        self, anonymous_client, monkeypatch
    ):
        monkeypatch.delenv("SPESECASA_PASSWORD_HASH", raising=False)
        response = anonymous_client.get("/")
        assert response.status_code == 500
        assert "password condivisa" in response.text
