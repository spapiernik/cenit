"""Immutable public data types returned by ``cenit``.

>>> from cenit import EntityType
>>> EntityType("seped").value
'sedpe'
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum

class EntityType(StrEnum):
    """Participant category, with ``"seped"`` accepted as an alias.

    Examples:
        >>> from cenit import EntityType
        >>> EntityType("seped").value
        'sedpe'

    """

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


class _ColumnAccountTypeAndLength(StrEnum):
    """Table columns for account type and length fields.

    Examples:
        >>> from cenit import Column
        >>> Column.AccountTypeAndLength.SAVINGS.value
        'savings'

    """

    SAVINGS = "savings"
    CHECKING = "checking"
    ELECTRONIC_OR_LOW_VALUE_DEPOSIT = "electronic_or_low_value_deposit"
    ELECTRONIC_OR_LOW_VALUE_DEPOSIT_NAME = (
        "electronic_or_low_value_deposit_name"
    )


class Column(StrEnum):
    """Column keys accepted by ``cenit.show`` and the ``to_*`` helpers.

    ``ACCOUNT_TYPE_AND_LENGTH`` expands to every account column.

    Examples:
        >>> from cenit import Column
        >>> Column.ACCOUNT_TYPE_AND_LENGTH.value
        'account_type_and_length'

    """

    ROW_NUMBER = "row_number"
    NAME = "name"
    CODE = "code"
    OPERATION_START_DATE = "operation_start_date"
    ENTITY_TYPE = "entity_types"
    SUPPORTS_DEBIT_TRANSACTIONS = "supports_debit_transactions"
    ACCOUNT_TYPE_AND_LENGTH = "account_type_and_length"


Column.AccountTypeAndLength = _ColumnAccountTypeAndLength


class AccountType(StrEnum):
    """Account family used for number-length checks.

    Examples:
        >>> from cenit import AccountType
        >>> AccountType("savings").value
        'savings'

    """

    SAVINGS = "savings"
    CHECKING = "checking"
    ELECTRONIC_OR_LOW_VALUE_DEPOSIT = "electronic_or_low_value_deposit"


class AccountNumberLengthScope(StrEnum):
    """Condition qualifying a group of account number lengths.

    Examples:
        >>> from cenit import AccountNumberLengthScope
        >>> AccountNumberLengthScope("standard").value
        'standard'

    """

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
    """Lengths, footnote markers and scope for one source group.

    Examples:
        >>> from cenit import AccountNumberLengthScope, AccountNumberLengthVariant
        >>> variant = AccountNumberLengthVariant(
        ...     lengths=(5, 7, 13),
        ...     footnote_markers=("**",),
        ...     scope=AccountNumberLengthScope.SPECIAL_COLLECTION_AGREEMENT,
        ... )
        >>> str(variant)
        '(5, 7, 13)**'

    """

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

    Examples:
        >>> from cenit import AccountNumberLengthVariant, AccountTypeAndLength
        >>> account = AccountTypeAndLength(
        ...     savings=(AccountNumberLengthVariant((10,)),),
        ...     checking=(),
        ...     electronic_or_low_value_deposit=(),
        ...     electronic_or_low_value_deposit_name=None,
        ... )
        >>> account.for_account_type("savings")[0].lengths
        (10,)

    """

    savings: tuple[AccountNumberLengthVariant, ...] = ()
    checking: tuple[AccountNumberLengthVariant, ...] = ()
    electronic_or_low_value_deposit: tuple[AccountNumberLengthVariant, ...] = ()
    electronic_or_low_value_deposit_name: str | None = None

    def for_account_type(
        self, account_type: AccountType | str
    ) -> tuple[AccountNumberLengthVariant, ...]:
        """Return the length groups for an account type.

        ## Example

        ```python
        import cenit

        account = cenit.get_by_code("1013").account_type_and_length
        account.for_account_type(account_type="savings")
        ```
        """
        key = _coerce_account_type(account_type)
        if key is AccountType.SAVINGS:
            return self.savings
        if key is AccountType.CHECKING:
            return self.checking
        return self.electronic_or_low_value_deposit


@dataclass(frozen=True, slots=True)
class Participant:
    """One immutable participant row.

    Examples:
        >>> from datetime import date
        >>> from cenit import AccountTypeAndLength, EntityType, Participant
        >>> participant = Participant(
        ...     row_number=1,
        ...     name="Example Bank",
        ...     code="9999",
        ...     operation_start_date=date(2025, 1, 1),
        ...     entity_types=(EntityType.BANK,),
        ...     supports_debit_transactions=True,
        ...     account_type_and_length=AccountTypeAndLength(),
        ...     footnotes=(),
        ... )
        >>> participant.name
        'Example Bank'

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
        """Check whether a participant supports an account length.

        ## Example

        ```python
        import cenit

        participant = cenit.get_by_code("1013")
        participant.supports_account_number_length(
            account_type="savings",
            length=10,
            scope=cenit.AccountNumberLengthScope.STANDARD,
        )
        ```
        """
        wanted = _coerce_scope(scope)
        return any(
            int(length) in variant.lengths
            for variant in self.account_type_and_length.for_account_type(account_type)
            if wanted is None or variant.scope == wanted
        )

    @property
    def csv(self) -> str:
        """Return the exact source CSV line for this participant.

        ## Example

        ```python
        import cenit

        cenit.get_by_code("1013").csv
        ```
        """
        from . import _data

        try:
            return _data.CSV_LINES[self.code]
        except KeyError:
            raise LookupError(f"no CSV line for CENIT code {self.code!r}") from None


@dataclass(frozen=True, slots=True)
class EntityTypeTotals:
    """Participant counts by entity type.

    Examples:
        >>> from cenit import EntityTypeTotals
        >>> totals = EntityTypeTotals(
        ...     bank=1,
        ...     financial_cooperative=0,
        ...     financial_corporation=0,
        ...     financing_company=0,
        ...     government_entity=0,
        ...     information_operator=0,
        ...     sedpe=0,
        ... )
        >>> totals.bank
        1

    """

    bank: int
    financial_cooperative: int
    financial_corporation: int
    financing_company: int
    government_entity: int
    information_operator: int
    sedpe: int


@dataclass(frozen=True, slots=True)
class Totals:
    """Totals row with participant and entity-type counts.

    Examples:
        >>> from cenit import EntityTypeTotals, Totals
        >>> totals = Totals(participants=50, entity_types=EntityTypeTotals(
        ...     bank=27,
        ...     financial_cooperative=1,
        ...     financial_corporation=1,
        ...     financing_company=2,
        ...     government_entity=1,
        ...     information_operator=17,
        ...     sedpe=1,
        ... ))
        >>> totals.participants
        50

    """

    participants: int
    entity_types: EntityTypeTotals


@dataclass(frozen=True, slots=True)
class Source:
    """Provenance of the compiled snapshot.

    Examples:
        >>> from datetime import date, datetime
        >>> from cenit import Source
        >>> source = Source(
        ...     url="https://example.test/cenit.pdf",
        ...     sha256="abc123",
        ...     document_date=date(2026, 10, 7),
        ...     fetched_at=datetime(2026, 11, 29, 12, 0),
        ...     schema_version=2,
        ... )
        >>> source.schema_version
        2

    """

    url: str
    sha256: str
    document_date: date
    fetched_at: datetime
    schema_version: int


def normalize_name(value: str) -> str:
    """Return the comparison key used by ``get_by_name``.

    ## Example

    ```python
    import cenit

    cenit.normalize_name(value="Banco Popular S.A.")
    ```
    """
    decomposed = unicodedata.normalize("NFKD", value or "")
    ascii_text = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", ascii_text.lower()).split())
