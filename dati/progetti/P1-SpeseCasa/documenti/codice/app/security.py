"""Accesso con password condivisa, blocco dei tentativi e protezione CSRF.

L'autenticazione è HTTP Basic con un'unica password condivisa: l'hash bcrypt
è letto dall'ambiente e non compare mai nel codice. Cinque tentativi errati
dallo stesso indirizzo di rete bloccano l'accesso per 15 minuti; i blocchi sono
conservati nel database (RNF07).
"""

from __future__ import annotations

import base64
import binascii
import hmac
import math
import os
import re
import secrets
from datetime import UTC, datetime, timedelta

import bcrypt
from sqlalchemy.orm import Session

from . import config
from .models import LoginBlock

CSRF_COOKIE = "spesecasa_csrf"
CSRF_FIELD = "csrf_token"
_TOKEN_PATTERN = re.compile(r"^[A-Za-z0-9_-]{22,128}$")


class AuthProblem(Exception):
    """Problema di accesso da mostrare all'utente."""

    def __init__(self, kind: str, minutes: int = 0) -> None:
        super().__init__(kind)
        self.kind = kind
        self.minutes = minutes


def client_key(client_host: str | None) -> str:
    """Indirizzo di rete usato per contare i tentativi errati.

    Si usa l'indirizzo della connessione e non intestazioni come
    X-Forwarded-For, che il chiamante può falsificare.
    """
    return (client_host or "unknown")[:64]


def _now() -> datetime:
    return datetime.now(UTC)


def _parse_instant(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _decode_basic(header: str | None) -> tuple[str, str] | None:
    """Estrae utente e password da un'intestazione HTTP Basic."""
    if not header:
        return None
    scheme, _, payload = header.partition(" ")
    if scheme.lower() != "basic" or not payload:
        return None
    try:
        decoded = base64.b64decode(payload.strip(), validate=True).decode("utf-8")
    except (binascii.Error, ValueError, UnicodeDecodeError):
        return None
    user, separator, password = decoded.partition(":")
    if not separator:
        return None
    return user, password


def verify_password(password: str, stored_hash: str) -> bool:
    """Confronta la password con l'hash bcrypt configurato."""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), stored_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def authenticate(session: Session, client_host: str | None, header: str | None) -> None:
    """Verifica l'accesso; solleva :class:`AuthProblem` se non consentito."""
    stored_hash = config.password_hash()
    if not stored_hash:
        raise AuthProblem("misconfigured")

    client = client_key(client_host)
    row = session.get(LoginBlock, client)
    now = _now()

    locked_until = _parse_instant(row.locked_until) if row else None
    if locked_until and locked_until > now:
        remaining = math.ceil((locked_until - now).total_seconds() / 60)
        raise AuthProblem("blocked", minutes=max(1, remaining))

    credentials = _decode_basic(header)
    if credentials is None:
        # Prima richiesta del browser, ancora senza credenziali: non è un
        # tentativo errato, non si conta e non si annota nulla.
        raise AuthProblem("unauthorized")

    if row is None:
        row = LoginBlock(client=client, failures=0, locked_until=None)
        session.add(row)
    if locked_until:
        # Il blocco precedente è scaduto: si riparte da zero.
        row.failures = 0
        row.locked_until = None

    if verify_password(credentials[1], stored_hash):
        row.failures = 0
        row.locked_until = None
        session.commit()
        return

    row.failures += 1
    if row.failures >= config.MAX_FAILURES:
        row.locked_until = (now + timedelta(minutes=config.LOCK_MINUTES)).isoformat()
    session.commit()
    if row.locked_until:
        raise AuthProblem("blocked", minutes=config.LOCK_MINUTES)
    raise AuthProblem("unauthorized")


def new_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def is_token_shaped(value: str | None) -> bool:
    return bool(value and _TOKEN_PATTERN.match(value))


def csrf_is_valid(cookie_token: str | None, form_token: str | None) -> bool:
    if not is_token_shaped(cookie_token) or not form_token:
        return False
    return hmac.compare_digest(cookie_token or "", form_token)


def secure_cookies() -> bool:
    """True se i cookie devono essere marcati Secure (installazione in HTTPS)."""
    return os.environ.get("SPESECASA_SECURE_COOKIES", "").strip().lower() in {
        "1",
        "true",
        "yes",
    }
