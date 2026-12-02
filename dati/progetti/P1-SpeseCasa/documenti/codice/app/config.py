"""Configurazione dell'applicazione, letta dall'ambiente.

Nessun segreto è presente nel codice: l'hash della password condivisa viene
letto dalla variabile d'ambiente SPESECASA_PASSWORD_HASH.
"""

from __future__ import annotations

import os
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
BASE_DIR = APP_DIR.parent

#: Variabile d'ambiente che contiene l'hash bcrypt della password condivisa.
PASSWORD_HASH_ENV = "SPESECASA_PASSWORD_HASH"

#: Numero di tentativi errati consentiti prima del blocco (RNF07).
MAX_FAILURES = 5

#: Durata del blocco in minuti (RNF07).
LOCK_MINUTES = 15

#: Lingue supportate; la prima è quella predefinita (RNF01).
LANGUAGES = ("it", "en")
DEFAULT_LANGUAGE = "it"

#: Limiti dei dati (RF01).
DESCR_MAX = 100
AMOUNT_MAX_CENTS = 999_999  # 9.999,99

#: Limite tecnico degli importi dei rimborsi (RF03 chiede solo > 0): serve
#: soltanto a evitare valori che il database non potrebbe conservare.
REFUND_MAX_CENTS = 99_999_999_999  # 999.999.999,99
NAME_MIN = 2
NAME_MAX = 30

#: Codice della categoria sempre presente (RNF08).
FALLBACK_CATEGORY = "altro"


def settings_file() -> Path:
    """Percorso del file TOML delle impostazioni (RNF08)."""
    return Path(os.environ.get("SPESECASA_SETTINGS", BASE_DIR / "settings.toml"))


def database_url() -> str:
    """URL SQLAlchemy del database SQLite (file unico)."""
    url = os.environ.get("SPESECASA_DATABASE_URL")
    if url:
        return url
    return "sqlite+pysqlite:///" + str(BASE_DIR / "spesecasa.db").replace("\\", "/")


def password_hash() -> str | None:
    """Hash bcrypt della password condivisa, oppure None se non configurato."""
    value = os.environ.get(PASSWORD_HASH_ENV, "").strip()
    return value or None


def font_dir() -> Path:
    """Cartella dei font usati per i PDF."""
    return APP_DIR / "fonts"
