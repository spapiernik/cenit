"""Rendering implementation behind ``cenit.show`` and the ``to_*`` helpers.

Use the top-level functions; importing this module is not needed.

>>> import cenit
>>> "50" in cenit.to_text(cenit.totals())
True
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, fields, is_dataclass
from datetime import date
from enum import Enum
from io import StringIO
from typing import Any, Literal

from rich import box
from rich.console import Console, ConsoleOptions, Group, RenderableType, RenderResult
from rich.panel import Panel
from rich.segment import Segment
from rich.style import Style
from rich.table import Table
from rich.text import Text

from ._types import (
    AccountNumberLengthScope,
    AccountNumberLengthVariant,
    AccountType,
    AccountTypeAndLength,
    Column,
    EntityType,
    EntityTypeTotals,
    Participant,
    Totals,
)

Language = Literal["en", "es", "eng", "spa"]
ColumnKey = str | Column | Column.AccountTypeAndLength

LANGUAGE_ALIASES = {"en": "en", "eng": "en", "es": "es", "spa": "es"}

LABELS: dict[str, dict[str, str]] = {
    "en": {
        "row_number": "Row",
        "name": "Participant",
        "code": "CENIT Compensation Code",
        "operation_start_date": "Operation Start",
        "entity_types": "Entity Type",
        "supports_debit_transactions": "Applies Debit Transactions",
        "account_type_and_length": "Account Type and Length",
        "electronic_or_low_value_deposit_name": "Electronic or Low Value Deposit Name",
        "footnotes": "Footnotes",
        "participants": "Participants",
        "bank": "Banks",
        "financial_cooperative": "Financial Cooperative",
        "financial_corporation": "Financial Corporation",
        "financing_company": "Financing Company",
        "government_entity": "Government Entity",
        "information_operator": "Information Operator",
        "sedpe": "SEDPE",
        "savings": "Savings Account",
        "checking": "Checking Account",
        "electronic_or_low_value_deposit": "Electronic or Low Value Deposit",
        "lengths": "Lengths",
        "footnote_markers": "Markers",
        "scope": "Scope",
        "account_type": "Account Type",
        "field": "Field",
        "value": "Value",
        "values": "Values",
        "mapping": "Mapping",
    },
    "es": {
        "row_number": "Fila",
        "name": "Participante",
        "code": "Código de Compensación CENIT",
        "operation_start_date": "Inicio de Operación",
        "entity_types": "Tipo de Entidad",
        "supports_debit_transactions": "Aplica Transacciones Débito",
        "account_type_and_length": "Tipo de Cuenta y Longitud",
        "electronic_or_low_value_deposit_name": "Nombre del Depósito Electrónico o de Bajo Monto",
        "footnotes": "Notas",
        "participants": "Participantes",
        "bank": "Bancos",
        "financial_cooperative": "Cooperativa Financiera",
        "financial_corporation": "Corporación Financiera",
        "financing_company": "Compañía de Financiamiento",
        "government_entity": "Entidad del Estado",
        "information_operator": "Operador de Información",
        "sedpe": "SEDPE",
        "savings": "Cuenta de Ahorros",
        "checking": "Cuenta Corriente",
        "electronic_or_low_value_deposit": "Depósito Electrónico o de Bajo Monto",
        "lengths": "Longitudes",
        "footnote_markers": "Marcadores",
        "scope": "Alcance",
        "account_type": "Tipo de Cuenta",
        "field": "Campo",
        "value": "Valor",
        "values": "Valores",
        "mapping": "Mapa",
    },
}

FOOTNOTE_DEFINITIONS: dict[str, dict[str, str]] = {
    "en": {
        "(*)": "Linked before May 2025",
        "(**)": "Used for special collection agreements",
        "(***)": "Includes leading zeros",
        "(****)": "Electronic deposit service available but not enabled in CENIT",
    },
    "es": {
        "(*)": "Vinculación antes de mayo de 2025",
        "(**)": "Utilizadas para convenios especiales de recaudo",
        "(***)": "Incluye ceros iniciales",
        "(****)": "La entidad cuenta con el servicio de Depósitos Electrónicos pero no estará habilitado en CENIT",
    },
}

SCOPE_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "standard": "standard",
        "special_collection_agreement": "special collection agreement",
        "includes_leading_zeros": "includes leading zeros",
        "electronic_deposit_not_enabled_in_cenit": "not enabled in CENIT",
        "linked_before_may_2025": "linked before May 2025",
    },
    "es": {
        "standard": "estándar",
        "special_collection_agreement": "convenio especial de recaudo",
        "includes_leading_zeros": "incluye ceros iniciales",
        "electronic_deposit_not_enabled_in_cenit": "no habilitado en CENIT",
        "linked_before_may_2025": "vinculado antes de mayo de 2025",
    },
}

ENTITY_TYPE_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "bank": "Bank",
        "financial_cooperative": "Financial Cooperative",
        "financial_corporation": "Financial Corporation",
        "financing_company": "Financing Company",
        "government_entity": "Government Entity",
        "information_operator": "Information Operator",
        "sedpe": "SEDPE",
    },
    "es": {
        "bank": "Banco",
        "financial_cooperative": "Cooperativa Financiera",
        "financial_corporation": "Corporación Financiera",
        "financing_company": "Compañía de Financiamiento",
        "government_entity": "Entidad del Estado",
        "information_operator": "Operador de Información",
        "sedpe": "SEDPE",
    },
}

ACCOUNT_TYPE_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "savings": "savings",
        "checking": "checking",
        "electronic_or_low_value_deposit": "electronic or low value deposit",
    },
    "es": {
        "savings": "ahorros",
        "checking": "corriente",
        "electronic_or_low_value_deposit": "depósito electrónico o de bajo valor",
    },
}

COLUMN_STYLES: dict[str, str] = {
    "name": "bold bright_white",
    "code": "bright_cyan",
    "operation_start_date": "bright_green",
    "footnotes": "bright_magenta",
    "scope": "bright_magenta",
    "row_number": "bright_white",
    "participants": "bold bright_cyan",
}

TABLE_STYLE: dict[str, Any] = {
    "style": "bright_white",
    "border_style": "bright_black",
    "header_style": "bold bright_cyan",
    "title_style": "bold bright_magenta",
    "row_styles": ("on #1b2130", "on #242c3e"),
    "box": box.ROUNDED,
}

DEFAULT_COLUMNS: dict[type, tuple[str, ...]] = {
    Participant: (
        Column.ROW_NUMBER.value,
        Column.NAME.value,
        Column.CODE.value,
        Column.OPERATION_START_DATE.value,
        Column.ENTITY_TYPE.value,
        Column.SUPPORTS_DEBIT_TRANSACTIONS.value,
        *(item.value for item in Column.AccountTypeAndLength),
    ),
    Totals: ("participants", *(item.value for item in EntityType)),
    EntityTypeTotals: tuple(item.value for item in EntityType),
    AccountTypeAndLength: tuple(
        item.value for item in Column.AccountTypeAndLength
    ),
    AccountNumberLengthVariant: ("lengths", "footnote_markers", "scope"),
}

ACCOUNT_COLUMN_KEYS = tuple(
    item.value for item in Column.AccountTypeAndLength
)

ACCOUNT_LENGTH_COLUMNS = ACCOUNT_COLUMN_KEYS[:-1]

NA_TEXT = "N/A"

@dataclass(frozen=True)
class _TableSection:
    title: str
    columns: tuple[tuple[str, str], ...]
    rows: tuple[tuple[str, ...], ...]
    groups: tuple[tuple[str, int, int, bool], ...] = ()


class _GroupedTable:
    def __init__(
        self,
        *,
        title: str,
        labels: tuple[str, ...],
        rows: tuple[tuple[str, ...], ...],
        groups: tuple[tuple[str, int, int, bool], ...],
        styles: tuple[str, ...],
        show_header: bool,
        show_lines: bool,
        header_style: str,
        title_style: str,
        border_style: str,
        row_styles: tuple[str, ...],
        width: int | None,
        table_box: Any = box.ROUNDED,
    ) -> None:
        self.title = title
        self.labels = labels
        self.rows = rows
        self.groups = groups
        self.styles = styles
        self.show_header = show_header
        self.show_lines = show_lines
        self.header_style = header_style
        self.title_style = title_style
        self.border_style = border_style
        self.row_styles = row_styles
        self.width = width
        self.table_box = table_box

    def __rich_console__(self, console: Console, options: ConsoleOptions) -> RenderResult:
        chosen_box = self.table_box.substitute(options)
        border_style = console.get_style(self.border_style)
        header_style = console.get_style(self.header_style)
        widths = self._column_widths(console, options)
        group_widths = tuple(
            sum(widths[start:end]) + end - start - 1
            for _, start, end, _ in self.groups
        )
        top = (
            chosen_box.top_left,
            chosen_box.top,
            chosen_box.top_divider,
            chosen_box.top_right,
        )
        divider = (
            chosen_box.head_row_left,
            chosen_box.head_row_horizontal,
            chosen_box.head_row_cross,
            chosen_box.head_row_right,
        )
        bottom = (
            chosen_box.bottom_left,
            chosen_box.bottom,
            chosen_box.bottom_divider,
            chosen_box.bottom_right,
        )
        lines: list[list[Segment]] = []
        if self.title:
            total = sum(widths) + len(widths) + 1
            lines.extend(
                console.render_lines(
                    Text(self.title, style=self.title_style),
                    options.update(width=total, justify="center"),
                )
            )
        lines.append(self._border(group_widths, top, border_style))
        if self.show_header:
            spans = tuple(
                (label, start, end)
                for label, start, end, parent in self.groups
                if parent
            )
            if spans:
                group_labels = tuple(
                    label if parent else self.labels[start]
                    for label, start, _, parent in self.groups
                )
                lines.extend(
                    self._row(
                        [
                            self._cell(console, options, label, width, header_style, "center")
                            for label, width in zip(group_labels, group_widths)
                        ],
                        group_widths,
                        chosen_box.head_vertical,
                        border_style,
                        align="bottom",
                        fill_style=header_style,
                    )
                )
                lines.append(self._border(group_widths, divider, border_style))
                leaf_labels = tuple(
                    label
                    if any(start <= index < end and end - start > 1 for _, start, end in spans)
                    else ""
                    for index, label in enumerate(self.labels)
                )
            else:
                leaf_labels = self.labels
            lines.extend(
                self._row(
                    [
                        self._cell(console, options, label, width, header_style, "center")
                        for label, width in zip(leaf_labels, widths)
                    ],
                    widths,
                    chosen_box.head_vertical,
                    border_style,
                    align="bottom",
                    fill_style=header_style,
                )
            )
            lines.append(self._border(widths, divider, border_style))
        for index, row in enumerate(self.rows):
            row_style = (
                console.get_style(self.row_styles[index % len(self.row_styles)])
                if self.row_styles
                else console.get_style("")
            )
            cells = [
                self._cell(
                    console,
                    options,
                    value,
                    width,
                    console.get_style(self.styles[column]) + row_style,
                )
                for column, (value, width) in enumerate(zip(row, widths))
            ]
            lines.extend(
                self._row(
                    cells,
                    widths,
                    chosen_box.mid_vertical,
                    border_style,
                    fill_style=row_style,
                )
            )
            if self.show_lines and index < len(self.rows) - 1:
                lines.append(self._border(widths, divider, border_style))
        lines.append(self._border(widths, bottom, border_style))
        for line in lines:
            yield from line
            yield Segment.line()

    def _column_widths(self, console: Console, options: ConsoleOptions) -> tuple[int, ...]:
        probe = Table(
            box=self.table_box,
            show_header=self.show_header,
            pad_edge=True,
            expand=False,
        )
        for label, style in zip(self.labels, self.styles):
            probe.add_column(Text(label), style=style, overflow="fold", vertical="middle")
        for row in self.rows:
            probe.add_row(*row)
        available = options.max_width if self.width is None else min(self.width, options.max_width)
        available = max(1, available - probe._extra_width)
        widths = list(probe._calculate_column_widths(console, options.update_width(available)))
        excess = sum(widths) - available
        while excess > 0 and len(widths) > 1:
            largest = max(range(len(widths)), key=widths.__getitem__)
            if widths[largest] <= 1:
                break
            widths[largest] -= 1
            excess -= 1
        return tuple(max(1, width) for width in widths)

    @staticmethod
    def _cell(
        console: Console,
        options: Any,
        value: str,
        width: int,
        style: Style,
        justify: str = "left",
    ) -> list[Segment]:
        inner = max(1, width - 2)
        lines = console.render_lines(
            Text(value),
            options.update(width=inner, justify=justify, overflow="fold", highlight=False),
            style=style,
        )
        return [
            [Segment(" ", style)]
            + Segment.adjust_line_length(line, inner, style)
            + [Segment(" ", style)]
            for line in lines
        ]

    @staticmethod
    def _border(
        widths: Sequence[int], chars: tuple[str, str, str, str], style: Style
    ) -> list[Segment]:
        left, fill, cross, right = chars
        parts = [Segment(left, style)]
        for index, width in enumerate(widths):
            parts.append(Segment(fill * width, style))
            if index < len(widths) - 1:
                parts.append(Segment(cross, style))
        parts.append(Segment(right, style))
        return parts

    @staticmethod
    def _row(
        cells: Sequence[Sequence[Segment]],
        widths: Sequence[int],
        divider: str,
        style: Style,
        align: str = "top",
        fill_style: Style | None = None,
    ) -> list[list[Segment]]:
        fill = style if fill_style is None else fill_style
        height = max((len(cell) for cell in cells), default=1)
        result: list[list[Segment]] = []
        for line_no in range(height):
            parts = [Segment(divider, style)]
            for cell, width in zip(cells, widths):
                index = line_no - (height - len(cell)) if align == "bottom" else line_no
                parts.extend(cell[index] if 0 <= index < len(cell) else [Segment(" " * width, fill)])
                parts.append(Segment(divider, style))
            result.append(parts)
        return result


@dataclass(frozen=True)
class _Config:
    """Internal rendering configuration."""

    language: Language = "en"
    columns: tuple[str, ...] | None = None
    headers: bool = True
    title: str | None = None
    na: bool = False
    width: int | None = None

    def __post_init__(self) -> None:
        try:
            normalized = LANGUAGE_ALIASES[self.language.lower()]
        except (AttributeError, KeyError) as exc:
            raise ValueError(f"unsupported language: {self.language}") from exc
        object.__setattr__(self, "language", normalized)

    def render(self, value: Any) -> RenderableType:
        """Return a Rich renderable for ``value``."""
        sections = self._sections(value)
        if not sections:
            return Group()
        renderables: list[RenderableType] = []
        for section in sections:
            if self.headers and section.groups:
                renderables.append(self._grouped_table(section))
            else:
                renderables.append(self._rich_table(section))
        if len(renderables) == 1:
            return renderables[0]
        return Group(*renderables)

    def _sections(self, value: Any) -> tuple[_TableSection, ...]:
        if is_dataclass(value) and not isinstance(value, type):
            return (self._records_section([value], type(value)),)
        if isinstance(value, Mapping):
            return (self._mappings_section([value]),)
        if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
            items = list(value)
            if not items:
                return ()
            if all(
                isinstance(item, Sequence) and not isinstance(item, (str, bytes))
                for item in items
            ):
                return (self._matrix_section(items),)
            sections: list[_TableSection] = []
            for kind, group_items, cls in self._group_items(items):
                if kind == "nested":
                    sections.extend(self._sections(group_items[0]))
                elif kind == "records":
                    sections.append(self._records_section(group_items, cls or type(group_items[0])))
                elif kind == "mappings":
                    sections.append(self._mappings_section(group_items))
                else:
                    sections.append(self._scalar_section(group_items))
            return tuple(sections)
        if isinstance(value, Enum):
            return (self._enum_section(value),)
        return (self._scalar_section([value]),)

    def _footnote_items(self, value: Any) -> tuple[tuple[str, str], ...]:
        definitions = FOOTNOTE_DEFINITIONS[self.language]
        markers = sorted(
            self._collect_markers(value, []),
            key=lambda marker: (len(marker), marker),
        )
        return tuple((marker, definitions[marker]) for marker in markers if marker in definitions)

    def export(self, value: Any, format: str) -> str:
        console = Console(record=True, width=self.width, file=StringIO())
        console.print(self.render(value))
        if format == "text":
            return console.export_text()
        if format == "html":
            return console.export_html(inline_styles=True)
        if format == "svg":
            return console.export_svg(title=self.title or "cenit")
        raise ValueError(f"unsupported export format: {format}")

    def _collect_markers(self, value: Any, found: list[str]) -> list[str]:
        if is_dataclass(value) and not isinstance(value, type):
            footnotes = getattr(value, "footnotes", ())
            if isinstance(footnotes, (tuple, list, set, frozenset)):
                for marker in footnotes:
                    self._collect_markers(marker, found)
            for item in fields(value):
                self._collect_markers(getattr(value, item.name), found)
        elif isinstance(value, Mapping):
            for item in value.values():
                self._collect_markers(item, found)
        elif isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
            for item in value:
                self._collect_markers(item, found)
        elif isinstance(value, str) and value.startswith("(") and value.endswith(")"):
            if value not in found:
                found.append(value)
        return found

    def _footnote_block(self, items: tuple[tuple[str, str], ...]) -> Panel:
        table = Table.grid(padding=(0, 1))
        for marker, definition in items:
            table.add_row(Text(marker, style="bright_magenta"), definition)
        return Panel(table, title=self._label("footnotes"), border_style="bright_black")

    def _label(self, name: str) -> str:
        return LABELS[self.language].get(name, name.replace("_", " ").title())

    def _format(self, value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, date):
            return value.isoformat()
        if isinstance(value, bool):
            return "SI" if value else "NO"
        if isinstance(value, AccountNumberLengthScope):
            return SCOPE_LABELS[self.language].get(value.value, value.value)
        if isinstance(value, AccountType):
            return ACCOUNT_TYPE_LABELS[self.language].get(value.value, value.value)
        if isinstance(value, EntityType):
            return ENTITY_TYPE_LABELS[self.language].get(value.value, value.value)
        if isinstance(value, Enum):
            return str(value.value)
        if isinstance(value, AccountNumberLengthVariant):
            return str(value)
        if isinstance(value, Mapping):
            return ", ".join(f"{key}: {self._format(item)}" for key, item in value.items())
        if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
            return ", ".join(self._format(item) for item in value)
        if is_dataclass(value) and not isinstance(value, type):
            data = self._flatten_record(value)
            return ", ".join(f"{key}={self._format(item)}" for key, item in data.items())
        if isinstance(value, str):
            return ENTITY_TYPE_LABELS[self.language].get(value, value)
        return str(value)

    def _flatten_record(self, value: Any) -> dict[str, Any]:
        data: dict[str, Any] = {}
        for item in fields(value):
            child = getattr(value, item.name)
            if is_dataclass(child) and not isinstance(child, type):
                for key, nested in self._flatten_record(child).items():
                    data[key if key not in data else f"{item.name}.{key}"] = nested
            else:
                data[item.name] = child
        return data

    def _title_for(self, cls: type, count: int) -> str:
        if self.title and count == 1:
            return self.title
        name = cls.__name__
        return f"{name} ({count})" if count > 1 else name

    def _column_groups(
        self, names: Sequence[str]
    ) -> tuple[tuple[str, int, int, bool], ...]:
        if not names:
            return ()
        groups: list[tuple[str, int, int, bool]] = []
        index = 0
        while index < len(names):
            if names[index] in ACCOUNT_COLUMN_KEYS:
                start = index
                while index < len(names) and names[index] in ACCOUNT_COLUMN_KEYS:
                    index += 1
                groups.append(
                    (self._label("account_type_and_length"), start, index, True)
                )
            else:
                groups.append((self._label(names[index]), index, index + 1, False))
                index += 1
        return tuple(groups)

    def _records_section(self, items: Sequence[Any], cls: type) -> _TableSection:
        records = [self._flatten_record(item) for item in items]
        available = tuple(dict.fromkeys(name for record in records for name in record))
        base = self.columns or DEFAULT_COLUMNS.get(cls, available)
        column_names = tuple(name for name in base if name in available)
        rows = tuple(
            tuple(self._record_cell(record, name) for name in column_names)
            for record in records
        )
        return _TableSection(
            self._title_for(cls, len(items)),
            tuple((name, self._label(name)) for name in column_names),
            rows,
            self._column_groups(column_names),
        )

    def _record_cell(self, record: Mapping[str, Any], name: str) -> str:
        formatted = self._format(record.get(name))
        if self.na and name in ACCOUNT_LENGTH_COLUMNS and not formatted:
            return NA_TEXT
        return formatted

    def _mappings_section(self, items: Sequence[Mapping[Any, Any]]) -> _TableSection:
        keys = list(dict.fromkeys(key for item in items for key in item))
        if self.columns:
            keys = [key for key in keys if str(key) in self.columns]
        rows = tuple(
            (self._label("value"),)
            + tuple(self._format(item.get(key)) if key in item else "" for key in keys)
            for item in items
        )
        columns = (("field", self._label("field")),) + tuple(
            (str(key), self._label(str(key))) for key in keys
        )
        return _TableSection(self.title or self._label("mapping"), columns, rows)

    def _matrix_section(self, rows: Sequence[Sequence[Any]]) -> _TableSection:
        width = max((len(row) for row in rows), default=0)
        keys = [str(index + 1) for index in range(width)]
        if self.columns:
            keys = [key for key in keys if key in self.columns]
        formatted = tuple(
            tuple(self._format(row[index]) if index < len(row) else "" for index in range(len(keys)))
            for row in rows
        )
        return _TableSection(
            self.title or self._label("values"),
            tuple((key, self._label(key)) for key in keys),
            formatted,
        )

    def _scalar_section(self, items: Sequence[Any]) -> _TableSection:
        keys = [str(index + 1) for index in range(len(items))]
        if self.columns:
            keys = [key for key in keys if key in self.columns]
        row = tuple(self._format(item) for item in items[: len(keys)])
        return _TableSection(
            self.title or self._label("values"),
            tuple((key, self._label(key)) for key in keys),
            (row,),
        )

    def _enum_section(self, value: Enum) -> _TableSection:
        key = "scope" if isinstance(value, AccountNumberLengthScope) else "account_type"
        return _TableSection(
            self.title or self._label(key),
            ((key, self._label(key)),),
            ((self._format(value),),),
        )

    def _group_items(self, items: Sequence[Any]) -> list[tuple[str, list[Any], type | None]]:
        groups: list[tuple[str, list[Any], type | None]] = []
        for item in items:
            if is_dataclass(item) and not isinstance(item, type):
                if groups and groups[-1][0] == "records" and groups[-1][2] is type(item):
                    groups[-1][1].append(item)
                else:
                    groups.append(("records", [item], type(item)))
            elif isinstance(item, Mapping):
                if groups and groups[-1][0] == "mappings":
                    groups[-1][1].append(item)
                else:
                    groups.append(("mappings", [item], None))
            elif isinstance(item, Sequence) and not isinstance(item, (str, bytes)):
                groups.append(("nested", [item], None))
            elif groups and groups[-1][0] == "scalars":
                groups[-1][1].append(item)
            else:
                groups.append(("scalars", [item], None))
        return groups

    def _grouped_table(self, section: _TableSection) -> _GroupedTable:
        style = TABLE_STYLE
        return _GroupedTable(
            title=section.title,
            labels=tuple(label for _, label in section.columns),
            rows=section.rows,
            groups=section.groups,
            styles=tuple(
                COLUMN_STYLES.get(key, "white") for key, _ in section.columns
            ),
            show_header=self.headers,
            show_lines=False,
            header_style=style["header_style"],
            title_style=style["title_style"],
            border_style=style["border_style"],
            row_styles=style["row_styles"],
            width=self.width,
            table_box=style["box"],
        )

    def _rich_table(self, section: _TableSection) -> Table:
        style = TABLE_STYLE
        table = Table(
            title=section.title,
            show_header=self.headers,
            box=style["box"],
            style=style["style"],
            border_style=style["border_style"],
            header_style=style["header_style"],
            title_style=style["title_style"],
            row_styles=style["row_styles"],
            show_lines=False,
            expand=False,
            pad_edge=True,
        )
        for key, label in section.columns:
            table.add_column(
                label,
                style=COLUMN_STYLES.get(key, "white"),
                overflow="fold",
                vertical="middle",
            )
        for row in section.rows:
            table.add_row(*row)
        return table


__all__ = ["show", "to_text", "to_html", "to_svg", "explore"]


def _column_keys(
    columns: ColumnKey | Iterable[ColumnKey] | None,
) -> tuple[str, ...] | None:
    if columns is None:
        return None
    if isinstance(columns, (str, Enum)):
        columns = (columns,)
    keys: list[str] = []
    for column in columns:
        value = column.value if isinstance(column, Enum) else str(column)
        if value == Column.ACCOUNT_TYPE_AND_LENGTH.value:
            keys.extend(ACCOUNT_COLUMN_KEYS)
        else:
            keys.append(value)
    return tuple(dict.fromkeys(keys))


def _config(
    *,
    language: Language,
    columns: ColumnKey | Iterable[ColumnKey] | None,
    headers: bool,
    title: str | None,
    na: bool,
    width: int | None,
) -> _Config:
    return _Config(
        language=language,
        columns=_column_keys(columns),
        headers=headers,
        title=title,
        na=na,
        width=width,
    )


def show(
    value: Any,
    *,
    language: Language = "en",
    columns: ColumnKey | Iterable[ColumnKey] | None = None,
    headers: bool = True,
    title: str | None = None,
    na: bool = False,
    width: int | None = None,
    console: Console | None = None,
) -> None:
    """
    ## Example

        ```python
        import cenit

        cenit.show(
            cenit.get_by_code("1013"),
            language="es",
            columns=(
                cenit.Column.ROW_NUMBER,
                cenit.Column.NAME,
                cenit.Column.CODE,
                cenit.Column.OPERATION_START_DATE,
                cenit.Column.ENTITY_TYPE,
                cenit.Column.SUPPORTS_DEBIT_TRANSACTIONS,
                cenit.Column.ACCOUNT_TYPE_AND_LENGTH,
            ),
            headers=True,
            title="BBVA",
            na=True,
        )
        ```

    """
    config = _config(
        language=language,
        columns=columns,
        headers=headers,
        title=title,
        na=na,
        width=width,
    )
    (console or Console(width=width)).print(config.render(value))


def to_text(
    value: Any,
    *,
    language: Language = "en",
    columns: ColumnKey | Iterable[ColumnKey] | None = None,
    headers: bool = True,
    title: str | None = None,
    na: bool = False,
    width: int | None = None,
) -> str:
    """Return the table as plain text.

    ## Example

    ```python
    import cenit

    cenit.to_text(
        cenit.get_by_code("1013"),
        language="es",
        columns=(
            cenit.Column.ROW_NUMBER,
            cenit.Column.NAME,
            cenit.Column.CODE,
            cenit.Column.OPERATION_START_DATE,
            cenit.Column.ENTITY_TYPE,
            cenit.Column.SUPPORTS_DEBIT_TRANSACTIONS,
            cenit.Column.ACCOUNT_TYPE_AND_LENGTH,
        ),
        headers=True,
        title="BBVA",
        na=True,
    )
    ```
    """
    config = _config(
        language=language,
        columns=columns,
        headers=headers,
        title=title,
        na=na,
        width=width,
    )
    return config.export(value, "text")


def to_html(
    value: Any,
    *,
    language: Language = "en",
    columns: ColumnKey | Iterable[ColumnKey] | None = None,
    headers: bool = True,
    title: str | None = None,
    na: bool = False,
    width: int | None = None,
) -> str:
    """Return the table as an HTML document.

    ## Example

    ```python
    import cenit

    cenit.to_html(
        cenit.get_by_code("1013"),
        language="es",
        columns=(
            cenit.Column.ROW_NUMBER,
            cenit.Column.NAME,
            cenit.Column.CODE,
            cenit.Column.OPERATION_START_DATE,
            cenit.Column.ENTITY_TYPE,
            cenit.Column.SUPPORTS_DEBIT_TRANSACTIONS,
            cenit.Column.ACCOUNT_TYPE_AND_LENGTH,
        ),
        headers=True,
        title="BBVA",
        na=True,
    )
    ```
    """
    config = _config(
        language=language,
        columns=columns,
        headers=headers,
        title=title,
        na=na,
        width=width,
    )
    return config.export(value, "html")


def to_svg(
    value: Any,
    *,
    language: Language = "en",
    columns: ColumnKey | Iterable[ColumnKey] | None = None,
    headers: bool = True,
    title: str | None = None,
    na: bool = False,
    width: int | None = None,
) -> str:
    """Return the table as an SVG document.

    ## Example

    ```python
    import cenit

    cenit.to_svg(
        cenit.get_by_code("1013"),
        language="es",
        columns=(
            cenit.Column.ROW_NUMBER,
            cenit.Column.NAME,
            cenit.Column.CODE,
            cenit.Column.OPERATION_START_DATE,
            cenit.Column.ENTITY_TYPE,
            cenit.Column.SUPPORTS_DEBIT_TRANSACTIONS,
            cenit.Column.ACCOUNT_TYPE_AND_LENGTH,
        ),
        headers=True,
        title="BBVA",
        na=True,
    )
    ```
    """
    config = _config(
        language=language,
        columns=columns,
        headers=headers,
        title=title,
        na=na,
        width=width,
    )
    return config.export(value, "svg")


def explore(
    value: Any,
    *,
    language: Language = "en",
    columns: ColumnKey | Iterable[ColumnKey] | None = None,
    title: str | None = None,
    width: int | None = None
) -> None:
    """Open the interactive table explorer.

    ## Example

    ```python
    import cenit

    cenit.explore(
        cenit.get_by_code("1013"),
        language="es",
        columns=(
            cenit.Column.ROW_NUMBER,
            cenit.Column.NAME,
            cenit.Column.CODE,
            cenit.Column.OPERATION_START_DATE,
            cenit.Column.ENTITY_TYPE,
            cenit.Column.SUPPORTS_DEBIT_TRANSACTIONS,
            cenit.Column.ACCOUNT_TYPE_AND_LENGTH,
        ),
        title="BBVA",
    )
    ```
    """
    from ._tui import run_explorer

    config = _config(
        language=language,
        columns=columns,
        headers=True,
        title=title,
        na=False,
        width=width,
    )
    run_explorer(config, value)
