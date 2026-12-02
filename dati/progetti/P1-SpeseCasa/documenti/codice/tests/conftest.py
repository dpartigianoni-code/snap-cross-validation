"""Configurazione comune dei test: database e impostazioni temporanei."""

from __future__ import annotations

import base64
import shutil
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path

import bcrypt
import pytest
from fastapi.testclient import TestClient
from httpx import Response

ROOT = Path(__file__).resolve().parents[1]
PASSWORD = "parola-di-casa"

#: Identificativi dei coinquilini definiti in settings.toml.
ANNA, BRUNO, CHIARA = 1, 2, 3


@pytest.fixture()
def settings_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Copia modificabile del file delle impostazioni."""
    target = tmp_path / "settings.toml"
    shutil.copyfile(ROOT / "settings.toml", target)
    monkeypatch.setenv("SPESECASA_SETTINGS", str(target))
    return target


@pytest.fixture()
def password_hash(monkeypatch: pytest.MonkeyPatch) -> str:
    value = bcrypt.hashpw(PASSWORD.encode(), bcrypt.gensalt(rounds=4)).decode()
    monkeypatch.setenv("SPESECASA_PASSWORD_HASH", value)
    return value


@pytest.fixture()
def anonymous_client(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    settings_path: Path,
    password_hash: str,
) -> Iterator[TestClient]:
    """Client senza credenziali, per i test sull'accesso."""
    from app import db
    from app.settings_file import watcher

    database = tmp_path / "test.db"
    monkeypatch.setenv("SPESECASA_DATABASE_URL", "sqlite+pysqlite:///" + database.as_posix())
    db.reset_engine()
    watcher.reset()

    from app.main import app

    with TestClient(app) as test_client:
        yield test_client

    db.reset_engine()
    watcher.reset()


@pytest.fixture()
def client(anonymous_client: TestClient) -> TestClient:
    """Client già autenticato con la password condivisa."""
    anonymous_client.headers.update(auth_header(PASSWORD))
    return anonymous_client


def auth_header(password: str, user: str = "casa") -> dict[str, str]:
    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def csrf_token(client: TestClient) -> str:
    """Legge il gettone anti-CSRF assegnato dal server."""
    from app.security import CSRF_COOKIE

    client.get("/faq")
    return client.cookies.get(CSRF_COOKIE) or ""


def post_form(
    client: TestClient, url: str, data: dict[str, object], *, token: str | None = None
) -> Response:
    payload: dict[str, object] = dict(data)
    payload["csrf_token"] = csrf_token(client) if token is None else token
    return client.post(url, data=payload, follow_redirects=False)


def today() -> date:
    return date.today()


def days_ago(count: int) -> str:
    return (today() - timedelta(days=count)).isoformat()


def add_expense(client: TestClient, **overrides: object) -> Response:
    """Registra una spesa con valori predefiniti sensati."""
    data: dict[str, object] = {
        "descr": "Spesa di prova",
        "amount": "30,00",
        "date": days_ago(1),
        "payer": str(ANNA),
        "category": "spesa_alimentare",
        "participants": [str(ANNA), str(BRUNO), str(CHIARA)],
        "split": "equal",
    }
    data.update(overrides)
    return post_form(client, "/expenses/new", data)


def add_refund(client: TestClient, **overrides: object) -> Response:
    data: dict[str, object] = {
        "from": str(BRUNO),
        "to": str(ANNA),
        "amount": "10,00",
    }
    data.update(overrides)
    return post_form(client, "/refunds/new", data)


def open_session():
    """Sessione diretta sul database dei test."""
    from app.db import get_session_factory

    return get_session_factory()()
