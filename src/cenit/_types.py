"""Immutable public data types returned by ``cenit``."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum

class EntityType(StrEnum):
    """Participant category. ``"seped"`` is accepted as an alias."""

    BANK = "bank"
    FINANCIAL_COOPERATIVE = "financial_cooperative"
    FINANCIAL_CORPORATION = "financial_corporation"
    FINANCING_COMPANY = "financing_company"
    GOVERNMENT_ENTITY = "government_entity"
    INFORMATION_OPERATOR = "information_operator"
    SEDPE = "sedpe"

    @classmethod
    def _missing_(cls, value: object) -> EntityType | None:
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized == "seped":
                return cls.SEDPE
            for member in cls:
                if member.value == normalized:
                    return member
        return None


class Column(StrEnum):
    """Column keys accepted by ``cenit.show`` and the ``to_*`` helpers.

    Use members instead of raw strings when you want editor completion.
    ``ACCOUNT_TYPE_AND_LENGTH`` expands to every account column. Individual
    account columns live under ``Column.AccountTypeAndLength``.

    >>> from cenit import Column
    >>> Column.NAME.value
    'name'
    >>> Column.AccountTypeAndLength.SAVINGS.value
    'savings'
    """

    ROW_NUMBER = "row_number"
    NAME = "name"
    CODE = "code"
    OPERATION_START_DATE = "operation_start_date"
    ENTITY_TYPE = "entity_types"
    SUPPORTS_DEBIT_TRANSACTIONS = "supports_debit_transactions"
    ACCOUNT_TYPE_AND_LENGTH = "account_type_and_length"

    class AccountTypeAndLength(StrEnum):
        """Table columns for account type and length fields.

        This is the column selector namespace, not the data record
        ``AccountTypeAndLength`` exported from ``cenit``.
        """

        SAVINGS = "savings"
        CHECKING = "checking"
        ELECTRONIC_OR_LOW_VALUE_DEPOSIT = "electronic_or_low_value_deposit"
        ELECTRONIC_OR_LOW_VALUE_DEPOSIT_NAME = (
            "electronic_or_low_value_deposit_name"
        )


class AccountType(StrEnum):
    """Account family used for number-length checks."""

    SAVINGS = "savings"
    CHECKING = "checking"
    ELECTRONIC_OR_LOW_VALUE_DEPOSIT = "electronic_or_low_value_deposit"


class AccountNumberLengthScope(StrEnum):
    """Condition qualifying a group of account number lengths."""

    STANDARD = "standard"
    SPECIAL_COLLECTION_AGREEMENT = "special_collection_agreement"
    INCLUDES_LEADING_ZEROS = "includes_leading_zeros"
    ELECTRONIC_DEPOSIT_NOT_ENABLED_IN_CENIT = "electronic_deposit_not_enabled_in_cenit"
    LINKED_BEFORE_MAY_2025 = "linked_before_may_2025"


def _coerce_account_type(value: AccountType | str) -> AccountType:
    if isinstance(value, AccountType):
        return value
    text = str(value).strip().lower().replace("-", "_")
    aliases = {
        "savings": AccountType.SAVINGS,
        "savings_account": AccountType.SAVINGS,
        "checking": AccountType.CHECKING,
        "checking_account": AccountType.CHECKING,
        "electronic": AccountType.ELECTRONIC_OR_LOW_VALUE_DEPOSIT,
        "electronic_deposit": AccountType.ELECTRONIC_OR_LOW_VALUE_DEPOSIT,
        "electronic_or_low_value_deposit": AccountType.ELECTRONIC_OR_LOW_VALUE_DEPOSIT,
    }
    if text in aliases:
        return aliases[text]
    try:
        return AccountType(text)
    except ValueError:
        raise ValueError(f"unknown account type: {value!r}") from None


def _coerce_scope(
    value: AccountNumberLengthScope | str | None,
) -> AccountNumberLengthScope | None:
    if value is None:
        return None
    if isinstance(value, AccountNumberLengthScope):
        return value
    try:
        return AccountNumberLengthScope(str(value).strip().lower().replace("-", "_"))
    except ValueError:
        raise ValueError(f"unknown account number length scope: {value!r}") from None


@dataclass(frozen=True, slots=True)
class AccountNumberLengthVariant:
    """Lengths, footnote markers and scope for one source group."""

    lengths: tuple[int, ...]
    footnote_markers: tuple[str, ...] = ()
    scope: AccountNumberLengthScope = AccountNumberLengthScope.STANDARD

    def __str__(self) -> str:
        markers = "".join(self.footnote_markers)
        lengths = ", ".join(str(length) for length in self.lengths)
        if not lengths:
            return f"({markers})" if markers else ""
        if not markers:
            return lengths
        if len(self.lengths) > 1:
            return f"({lengths}){markers}"
        return f"{lengths}{markers}"


@dataclass(frozen=True, slots=True)
class AccountTypeAndLength:
    """Accepted account lengths for one participant.

    This is the data record exported as ``cenit.AccountTypeAndLength``, not the
    table column selectors under ``cenit.Column.AccountTypeAndLength``.
    """

    savings: tuple[AccountNumberLengthVariant, ...] = ()
    checking: tuple[AccountNumberLengthVariant, ...] = ()
    electronic_or_low_value_deposit: tuple[AccountNumberLengthVariant, ...] = ()
    electronic_or_low_value_deposit_name: str | None = None

    def for_account_type(
        self, account_type: AccountType | str
    ) -> tuple[AccountNumberLengthVariant, ...]:
        """Return the length groups for an account type or string alias."""
        key = _coerce_account_type(account_type)
        if key is AccountType.SAVINGS:
            return self.savings
        if key is AccountType.CHECKING:
            return self.checking
        return self.electronic_or_low_value_deposit


@dataclass(frozen=True, slots=True)
class Participant:
    """One immutable participant row.

    >>> import cenit
    >>> cenit.get_by_code("1013").code
    '1013'
    """

    row_number: int
    name: str
    code: str
    operation_start_date: date | str
    entity_types: tuple[EntityType, ...]
    supports_debit_transactions: bool
    account_type_and_length: AccountTypeAndLength
    footnotes: tuple[str, ...] = ()

    def supports_account_number_length(
        self,
        account_type: AccountType | str,
        length: int,
        scope: AccountNumberLengthScope | str | None = None,
    ) -> bool:
        """Check whether an account length is accepted, optionally by scope.

        >>> import cenit
        >>> p = cenit.get_by_code("1013")
        >>> p.supports_account_number_length("savings", 10)
        True
        """
        wanted = _coerce_scope(scope)
        return any(
            int(length) in variant.lengths
            for variant in self.account_type_and_length.for_account_type(account_type)
            if wanted is None or variant.scope == wanted
        )

    @property
    def csv(self) -> str:
        """The exact source CSV line for this participant."""
        from . import _data

        try:
            return _data.CSV_LINES[self.code]
        except KeyError:
            raise LookupError(f"no CSV line for CENIT code {self.code!r}") from None


@dataclass(frozen=True, slots=True)
class EntityTypeTotals:
    """Participant counts by entity type."""

    bank: int
    financial_cooperative: int
    financial_corporation: int
    financing_company: int
    government_entity: int
    information_operator: int
    sedpe: int


@dataclass(frozen=True, slots=True)
class Totals:
    """Totals row with participant and entity-type counts."""

    participants: int
    entity_types: EntityTypeTotals


@dataclass(frozen=True, slots=True)
class Source:
    """Provenance of the compiled snapshot."""

    url: str
    sha256: str
    document_date: date
    fetched_at: datetime
    schema_version: int


def normalize_name(value: str) -> str:
    """Lowercase ASCII comparison key used by ``get_by_name``.

    >>> from cenit._types import normalize_name
    >>> normalize_name("Banco Popular S.A.")
    'banco popular s a'
    """
    decomposed = unicodedata.normalize("NFKD", value or "")
    ascii_text = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", ascii_text.lower()).split())
