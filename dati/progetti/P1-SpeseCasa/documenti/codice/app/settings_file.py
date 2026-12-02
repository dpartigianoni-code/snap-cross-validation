"""Lettura del file TOML delle impostazioni e allineamento del database (RNF08).

A ogni richiesta si verifica se il file è cambiato. Se è valido, person e
category vengono aggiornati: le voci nuove sono inserite, quelle assenti
disattivate (active = 0) e i nomi modificati aggiornati. Se non è valido si
continua con l'ultima configurazione valida e si segnala l'errore.
"""

from __future__ import annotations

import threading
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from . import config
from .models import Category, Person

CODE_PATTERN = "abcdefghijklmnopqrstuvwxyz0123456789_"
LABEL_MAX = 60


class SettingsError(Exception):
    """Errore del file delle impostazioni, con chiave di traduzione."""

    def __init__(self, key: str, **params: object) -> None:
        super().__init__(key)
        self.key = key
        self.params = params


@dataclass(frozen=True)
class PersonSpec:
    name: str
    id: int | None = None


@dataclass(frozen=True)
class CategorySpec:
    code: str
    label_it: str
    label_en: str


@dataclass
class SettingsData:
    persons: list[PersonSpec] = field(default_factory=list)
    categories: list[CategorySpec] = field(default_factory=list)


def _as_list_of_tables(value: Any, missing_key: str) -> list[dict[str, Any]]:
    if not isinstance(value, list) or not value:
        raise SettingsError(missing_key)
    for entry in value:
        if not isinstance(entry, dict):
            raise SettingsError(missing_key)
    return value


def parse_settings(raw: bytes) -> SettingsData:
    """Analizza e convalida il contenuto del file TOML."""
    try:
        document = tomllib.loads(raw.decode("utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise SettingsError("settings_error_parse", detail=str(exc)) from exc

    persons = _parse_persons(_as_list_of_tables(document.get("person"), "settings_error_person_list"))
    categories = _parse_categories(
        _as_list_of_tables(document.get("category"), "settings_error_category_list")
    )
    return SettingsData(persons=persons, categories=categories)


def _parse_persons(entries: list[dict[str, Any]]) -> list[PersonSpec]:
    persons: list[PersonSpec] = []
    seen_names: set[str] = set()
    seen_ids: set[int] = set()
    for entry in entries:
        raw_name = entry.get("name")
        if not isinstance(raw_name, str) or not raw_name.strip():
            raise SettingsError("settings_error_person_name_missing")
        name = raw_name.strip()
        if not config.NAME_MIN <= len(name) <= config.NAME_MAX:
            raise SettingsError("settings_error_person_name_length", name=name)
        if name in seen_names:
            raise SettingsError("settings_error_person_duplicate", name=name)
        seen_names.add(name)

        person_id: int | None = None
        if "id" in entry:
            raw_id = entry["id"]
            if not isinstance(raw_id, int) or isinstance(raw_id, bool) or raw_id <= 0:
                raise SettingsError("settings_error_person_id", name=name)
            if raw_id in seen_ids:
                raise SettingsError("settings_error_person_id", name=name)
            seen_ids.add(raw_id)
            person_id = raw_id
        persons.append(PersonSpec(name=name, id=person_id))

    return persons


def _parse_categories(entries: list[dict[str, Any]]) -> list[CategorySpec]:
    categories: list[CategorySpec] = []
    seen_codes: set[str] = set()
    seen_labels: set[str] = set()
    for entry in entries:
        raw_code = entry.get("code")
        code = raw_code.strip().lower() if isinstance(raw_code, str) else ""
        if not code or len(code) > 40 or any(ch not in CODE_PATTERN for ch in code):
            raise SettingsError("settings_error_category_code", code=raw_code)
        if code in seen_codes:
            raise SettingsError("settings_error_category_duplicate", code=code)
        seen_codes.add(code)

        labels: dict[str, str] = {}
        for key in ("label_it", "label_en"):
            value = entry.get(key)
            if not isinstance(value, str) or not value.strip() or len(value.strip()) > LABEL_MAX:
                raise SettingsError("settings_error_category_label", code=code)
            labels[key] = value.strip()

        for key in ("label_it", "label_en"):
            marker = f"{key}:{labels[key].casefold()}"
            if marker in seen_labels:
                raise SettingsError(
                    "settings_error_category_label_duplicate", label=labels[key]
                )
            seen_labels.add(marker)

        categories.append(
            CategorySpec(code=code, label_it=labels["label_it"], label_en=labels["label_en"])
        )

    if config.FALLBACK_CATEGORY not in seen_codes:
        raise SettingsError("settings_error_category_fallback")
    return categories


def _free_marker(reserved: set[str], base: str) -> str:
    """Valore provvisorio, unico, usato durante un rinomina incrociata."""
    candidate = base
    while candidate in reserved:
        candidate = "#" + candidate
    reserved.add(candidate)
    return candidate


def _apply_persons(session: Session, specs: list[PersonSpec]) -> None:
    rows = list(session.scalars(select(Person)))
    by_id = {row.id: row for row in rows}
    by_name = {row.name: row for row in rows}

    matched: dict[int, int] = {}  # id della riga -> posizione della voce nel file
    used_rows: set[int] = set()
    matched_specs: set[int] = set()

    # Prima le voci con codice esplicito: così un nome modificato resta
    # collegato alla stessa persona e alle spese già registrate.
    for position, spec in enumerate(specs):
        if spec.id is not None and spec.id in by_id:
            matched[spec.id] = position
            used_rows.add(spec.id)
            matched_specs.add(position)
    for position, spec in enumerate(specs):
        if position in matched_specs:
            continue
        row = by_name.get(spec.name)
        if row is not None and row.id not in used_rows:
            matched[row.id] = position
            used_rows.add(row.id)
            matched_specs.add(position)

    # I nomi che restano alle voci non elencate non possono essere riassegnati.
    untouched_names = {row.name for row in rows if row.id not in used_rows}
    for spec in specs:
        if spec.name in untouched_names:
            raise SettingsError("settings_error_person_in_use", name=spec.name)

    for row in rows:
        if row.id not in matched:
            row.active = 0

    # Nomi provvisori prima di quelli definitivi: così due coinquilini possono
    # anche scambiarsi il nome senza violare il vincolo di unicità.
    reserved = set(untouched_names) | {spec.name for spec in specs}
    renamed = [row for row in rows if row.id in matched and row.name != specs[matched[row.id]].name]
    for row in renamed:
        row.name = _free_marker(reserved, f"#{row.id}")
    if renamed:
        session.flush()

    for row in rows:
        position = matched.get(row.id)
        if position is not None:
            row.name = specs[position].name
            row.active = 1

    for position, spec in enumerate(specs):
        if position not in matched_specs:
            session.add(Person(id=spec.id, name=spec.name, active=1))


def _apply_categories(session: Session, specs: list[CategorySpec]) -> None:
    rows = list(session.scalars(select(Category)))
    by_code = {row.code: row for row in rows}
    codes = {spec.code for spec in specs}

    untouched_labels = {
        label for row in rows if row.code not in codes for label in (row.label_it, row.label_en)
    }
    for spec in specs:
        for label in (spec.label_it, spec.label_en):
            if label in untouched_labels:
                raise SettingsError("settings_error_category_label_in_use", label=label)

    for row in rows:
        if row.code not in codes:
            row.active = 0

    # Etichette provvisorie, come per i coinquilini: permettono di scambiare
    # le etichette fra due categorie.
    reserved = set(untouched_labels)
    for spec in specs:
        reserved.update((spec.label_it, spec.label_en))
    changed = [
        (by_code[spec.code], spec)
        for spec in specs
        if spec.code in by_code
        and (
            by_code[spec.code].label_it != spec.label_it
            or by_code[spec.code].label_en != spec.label_en
        )
    ]
    for row, _ in changed:
        row.label_it = _free_marker(reserved, f"#{row.code}-it")
        row.label_en = _free_marker(reserved, f"#{row.code}-en")
    if changed:
        session.flush()

    for spec in specs:
        row = by_code.get(spec.code)
        if row is None:
            session.add(
                Category(
                    code=spec.code,
                    label_it=spec.label_it,
                    label_en=spec.label_en,
                    active=1,
                )
            )
        else:
            row.label_it = spec.label_it
            row.label_en = spec.label_en
            row.active = 1


def apply_settings(session: Session, data: SettingsData) -> None:
    """Allinea person e category al contenuto del file, in un'unica transazione."""
    try:
        _apply_persons(session, data.persons)
        _apply_categories(session, data.categories)
        session.commit()
    except SettingsError:
        session.rollback()
        raise
    except SQLAlchemyError as exc:
        session.rollback()
        raise SettingsError("settings_error_apply") from exc


class SettingsWatcher:
    """Ricarica il file quando cambia e conserva l'ultimo errore rilevato."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._stamp: tuple[int, int] | None = None
        self._loaded = False
        self._error: SettingsError | None = None

    def reset(self) -> None:
        with self._lock:
            self._stamp = None
            self._loaded = False
            self._error = None

    @staticmethod
    def _stamp_of(path: Path) -> tuple[int, int] | None:
        try:
            info = path.stat()
        except OSError:
            return None
        return (info.st_mtime_ns, info.st_size)

    def refresh(self, session: Session) -> SettingsError | None:
        """Ricarica se necessario; restituisce l'errore corrente, se presente."""
        path = config.settings_file()
        stamp = self._stamp_of(path)
        with self._lock:
            if self._loaded and stamp == self._stamp:
                return self._error
            self._stamp = stamp
            self._loaded = True
            try:
                if stamp is None:
                    raise SettingsError("settings_error_missing", path=path.name)
                try:
                    raw = path.read_bytes()
                except OSError as exc:
                    raise SettingsError("settings_error_unreadable") from exc
                apply_settings(session, parse_settings(raw))
                self._error = None
            except SettingsError as exc:
                self._error = exc
            return self._error


watcher = SettingsWatcher()
