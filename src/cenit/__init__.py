"""Offline lookups for versioned CENIT compensation codes.

Each release bundles one immutable Banrep snapshot. Everything public is
available from ``cenit`` directly.

>>> import cenit
>>> cenit.get_by_code("1013").name
'BANCO BBVA'
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime
from types import MappingProxyType
from typing import TypeVar, overload

from rapidfuzz import distance, fuzz

from . import _data
from ._types import (
    AccountNumberLengthScope,
    AccountNumberLengthVariant,
    AccountType,
    AccountTypeAndLength,
    Column,
    EntityType,
    EntityTypeTotals,
    Participant,
    Source,
    Totals,
    normalize_name,
)
from .view import (
    FOOTNOTE_DEFINITIONS,
    LANGUAGE_ALIASES,
    explore,
    show,
    to_html,
    to_svg,
    to_text,
)

_MISSING = object()
_T = TypeVar("_T")


class ParticipantNotFound(KeyError):
    """Raised when a lookup finds no participant.

    Examples:
        >>> import cenit
        >>> try:
        ...     cenit.get_by_code("9999")
        ... except cenit.ParticipantNotFound:
        ...     print("not found")
        not found

    """


__all__ = [
    "AccountNumberLengthScope",
    "AccountNumberLengthVariant",
    "AccountType",
    "AccountTypeAndLength",
    "Column",
    "EntityType",
    "EntityTypeTotals",
    "Participant",
    "ParticipantNotFound",
    "Source",
    "Totals",
    "all_records",
    "explore",
    "footnotes",
    "get_by_code",
    "get_by_name",
    "normalize_name",
    "show",
    "source",
    "to_html",
    "to_svg",
    "to_text",
    "totals",
    "version"
]


def _code_text(code: str | int) -> str:
    if isinstance(code, bool):
        raise TypeError("code must be a string or integer, not bool")
    if isinstance(code, int):
        return str(code)
    if isinstance(code, str):
        return code.strip()
    raise TypeError("code must be a string or integer")


def _jaro_winkler(left: str, right: str) -> float:
    return distance.JaroWinkler.similarity(left, right) * 100


def _best_name_match(
    key: str, scorer: Callable[[str, str], float], cutoff: float
) -> Participant | None:
    best_score = -1.0
    best_row = 0
    best: Participant | None = None
    for normalized, record in _data.CODES_BY_NAME.items():
        score = scorer(key, normalized)
        if score < cutoff:
            continue
        if score > best_score or (score == best_score and record.row_number < best_row):
            best_score = score
            best_row = record.row_number
            best = record
    return best


@overload
def get_by_code(code: str | int) -> Participant: ...


@overload
def get_by_code(code: str | int, default: _T) -> Participant | _T: ...


def get_by_code(code: str | int, default: object = _MISSING) -> Participant | object:
    """Find a participant by exact CENIT code, or return ``default``.

    ## Example

    ```python
    import cenit

    cenit.get_by_code(code="1013", default=None)
    ```
    """
    record = _data.CODES_BY_CENIT_CODE.get(_code_text(code))
    if record is None:
        if default is not _MISSING:
            return default
        raise ParticipantNotFound(f"unknown CENIT code: {code!r}")
    return record


@overload
def get_by_name(name: str) -> Participant: ...


@overload
def get_by_name(name: str, default: _T) -> Participant | _T: ...


def get_by_name(name: str, default: object = _MISSING) -> Participant | object:
    """Find a participant by name, or return ``default``.

    ## Example

    ```python
    import cenit

    cenit.get_by_name(name="Banco BBVA", default=None)
    ```
    """
    key = normalize_name(name)
    record = _data.CODES_BY_NAME.get(key)
    if record is None and key:
        record = _best_name_match(key, fuzz.WRatio, 90)
    if record is None and len(key) >= 4:
        record = _best_name_match(key, _jaro_winkler, 69)
    if record is None:
        if default is not _MISSING:
            return default
        raise ParticipantNotFound(f"unknown participant name: {name!r}")
    return record


def all_records() -> tuple[Participant, ...]:
    """Return all participants in source order.

    ## Example

    ```python
    import cenit

    cenit.all_records()
    ```
    """
    return _data.RECORDS


def footnotes(language: str = "en") -> Mapping[str, str]:
    """Return footnote definitions for a language.

    ## Example

    ```python
    import cenit

    cenit.footnotes(language="es")
    ```
    """
    key = LANGUAGE_ALIASES.get(str(language).strip().lower())
    if key is None:
        raise ValueError(f"unsupported language: {language!r}")
    return MappingProxyType(FOOTNOTE_DEFINITIONS[key])


def totals() -> Totals:
    """Return the bundled totals row.

    ## Example

    ```python
    import cenit

    cenit.totals()
    ```
    """
    return _data.TOTALS


def version() -> str:
    """Return the package version.

    ## Example

    ```python
    import cenit

    cenit.version()
    ```
    """
    return _data.VERSION


def source() -> Source:
    """Return the bundled data provenance.

    ## Example

    ```python
    import cenit

    cenit.source()
    ```
    """
    return Source(
        url=_data.SOURCE_URL,
        sha256=_data.SOURCE_SHA256,
        document_date=_data.SOURCE_DATE,
        fetched_at=datetime.fromisoformat(_data.SOURCE_FETCHED_AT),
        schema_version=_data.SCHEMA_VERSION,
    )
