"""Tests for rendering and explorer view behavior."""

import asyncio
import inspect
import unittest
from io import StringIO
from unittest.mock import patch

import cenit
import cenit.view
from cenit._tui import CenitExplorer
from cenit.view import FOOTNOTE_DEFINITIONS, _Config
from rich.console import Console
from rich.style import Style


def render_text(value: object, **options: object) -> str:
    """Render a value to text with cenit view defaults."""
    return cenit.to_text(value, **options)


def header_line(text: str) -> str:
    """Return the first table header line from rendered text."""
    return next(line for line in text.splitlines() if "│" in line)


def header_block(text: str) -> str:
    """Return the header block from rendered table text."""
    lines = text.splitlines()
    start = lines.index(header_line(text))
    collected: list[str] = []
    saw_leaf_divider = False
    for i, line in enumerate(lines[start:], start):
        is_divider = bool(line.strip()) and set(line.strip()) <= set("─┼├┤┡┢┣┫┪┩╇╉╈╊╋╞╡╟╢╠╣┠┨┯┷┿┳┻╂╁┰┸╀╃╄╅╆╪╫")
        if "│" in line:
            if saw_leaf_divider:
                break
            collected.append(line)
            continue
        if is_divider and collected:
            collected.append(line)
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            # leaf header divider: next row is data (no known header labels)
            header_labels = [
                "Account Type and Length", "Savings Account", "Checking Account",
                "Electronic or Low Value Deposit", "Electronic or Low Value Deposit Name",
                "Cuenta de Ahorros", "Cuenta Corriente", "Depósito Electrónico",
                "Nombre del Depósito", "Participant", "Participante", "Row", "Fila",
                "CENIT Compensation Code", "Código de Compensación CENIT",
                "Operation Start", "Inicio de Operación", "Entity Type", "Tipo de Entidad",
                "Applies Debit Transactions", "Aplica Transacciones Débito",
            ]
            if "│" in nxt and not any(lbl in nxt for lbl in header_labels):
                saw_leaf_divider = True
            continue
        break
    return "\n".join(collected)


class ViewTest(unittest.TestCase):
    """Verify view rendering, formatting, and TUI behavior."""

    def test_view_public_api(self) -> None:
        """Expose the expected public view API."""
        self.assertEqual(
            cenit.view.__all__,
            ["show", "to_text", "to_html", "to_svg", "explore"],
        )
        for name in cenit.view.__all__:
            self.assertIs(getattr(cenit, name), getattr(cenit.view, name))

    def test_export_accepts_column_enum(self) -> None:
        """Accept Column enums when exporting rendered output."""
        text = cenit.to_text(
            cenit.get_by_code("1013"),
            columns=(cenit.Column.NAME, cenit.Column.CODE),
        )
        self.assertIn("BANCO BBVA", text)
        self.assertIn("1013", text)
        self.assertNotIn("Operation Start", text)

    def test_columns_accept_single_value(self) -> None:
        """Accept a single column value."""
        record = cenit.get_by_code("1013")
        text = cenit.to_text(record, columns=cenit.Column.NAME, width=80)
        self.assertIn("BANCO BBVA", text)
        self.assertNotIn("CENIT Compensation Code", text)

    def test_account_type_and_length_expands_to_nested_columns(self) -> None:
        """Expand account group selection to nested columns."""
        record = cenit.get_by_code("1013")
        grouped = cenit.to_text(
            record,
            language="en",
            columns=(
                cenit.Column.NAME,
                cenit.Column.ACCOUNT_TYPE_AND_LENGTH,
            ),
            width=400,
        )
        explicit = cenit.to_text(
            record,
            language="en",
            columns=(
                cenit.Column.NAME,
                cenit.Column.AccountTypeAndLength.SAVINGS,
                cenit.Column.AccountTypeAndLength.CHECKING,
                cenit.Column.AccountTypeAndLength.ELECTRONIC_OR_LOW_VALUE_DEPOSIT,
                cenit.Column.AccountTypeAndLength.ELECTRONIC_OR_LOW_VALUE_DEPOSIT_NAME,
            ),
            width=400,
        )
        self.assertEqual(grouped, explicit)
        self.assertIn("DINERO MOVIL", grouped)
        header = header_block(grouped)
        self.assertIn("Savings Account", header)
        self.assertIn("Checking Account", header)

    def test_nested_account_column_is_accepted(self) -> None:
        """Accept nested account column selections."""
        record = cenit.get_by_code("1013")
        nested = cenit.to_text(
            record,
            columns=(
                cenit.Column.NAME,
                cenit.Column.AccountTypeAndLength.SAVINGS,
            ),
        )
        raw = cenit.to_text(record, columns=("name", "savings"))
        self.assertEqual(nested, raw)
        self.assertNotIn("Checking Account", nested)

    def test_grouped_header_appears_with_one_account_column(self) -> None:
        """Render grouped account header for a single account column."""
        text = cenit.to_text(
            cenit.get_by_code("1013"),
            language="en",
            columns=(
                cenit.Column.NAME,
                cenit.Column.AccountTypeAndLength.SAVINGS,
            ),
            width=400,
        )
        header = header_block(text)
        self.assertIn("Account Type and Length", header)
        self.assertNotIn("Savings Account", header)

    def test_grouped_header_ignores_account_column_order(self) -> None:
        """Keep grouped account headers stable regardless of column order."""
        record = cenit.get_by_code("1013")
        ordered = cenit.to_text(
            record,
            language="en",
            columns=(
                cenit.Column.ROW_NUMBER,
                cenit.Column.NAME,
                cenit.Column.CODE,
                cenit.Column.OPERATION_START_DATE,
                cenit.Column.ENTITY_TYPE,
                cenit.Column.AccountTypeAndLength.SAVINGS,
                cenit.Column.AccountTypeAndLength.CHECKING,
            ),
            width=400,
        )
        reordered = cenit.to_text(
            record,
            language="en",
            columns=(
                cenit.Column.ROW_NUMBER,
                cenit.Column.NAME,
                cenit.Column.CODE,
                cenit.Column.OPERATION_START_DATE,
                cenit.Column.ENTITY_TYPE,
                cenit.Column.AccountTypeAndLength.CHECKING,
                cenit.Column.AccountTypeAndLength.SAVINGS,
            ),
            width=400,
        )
        for text in (ordered, reordered):
            header = header_block(text)
            self.assertIn("Account Type and Length", header)
            self.assertIn("Savings Account", header)
            self.assertIn("Checking Account", header)

    def test_single_participant_uses_rich_repr_when_printed(self) -> None:
        """Use Rich repr for single participant console output."""
        output = StringIO()
        Console(file=output, width=120).print(cenit.get_by_code("1013"))
        text = output.getvalue()
        self.assertIn("Participant(", text)
        self.assertNotIn("╭", text)

    def test_public_functions_have_explicit_signatures(self) -> None:
        """Keep public view function signatures explicit."""
        renderers = (cenit.show, cenit.to_text, cenit.to_html, cenit.to_svg)
        for function in (*renderers, cenit.explore):
            parameters = inspect.signature(function).parameters
            self.assertIn("language", parameters)
            self.assertIn("columns", parameters)
            self.assertNotIn("mode", parameters)
            self.assertNotIn("drop", parameters)
            self.assertNotIn("keep", parameters)
            self.assertNotIn("rows", parameters)
            self.assertNotIn("rules", parameters)
            self.assertNotIn("groups", parameters)
            self.assertNotIn("notes", parameters)
            self.assertNotIn(
                inspect.Parameter.VAR_KEYWORD,
                {parameter.kind for parameter in parameters.values()},
            )
        for function in renderers:
            self.assertIn("headers", inspect.signature(function).parameters)

    def test_language_defaults_to_spanish(self) -> None:
        """Use Spanish as the default rendering language."""
        for function in (
            cenit.show,
            cenit.to_text,
            cenit.to_html,
            cenit.to_svg,
            cenit.explore,
        ):
            parameter = inspect.signature(function).parameters["language"]
            self.assertEqual(parameter.default, "es")
        self.assertEqual(
            inspect.signature(cenit.footnotes).parameters["language"].default,
            "es",
        )

    def test_explore_delegates_to_run_explorer(self) -> None:
        """Delegate explore to the TUI runner."""
        with patch("cenit._tui.run_explorer") as run_explorer:
            result = cenit.explore(cenit.get_by_code("1013"), width=160)
        self.assertIsNone(result)
        run_explorer.assert_called_once()

    def test_record_render_includes_default_columns(self) -> None:
        """Render default participant columns."""
        text = render_text(cenit.get_by_code("1013"), width=400)
        header = header_block(text)
        self.assertIn("Participante", text)
        self.assertIn("BANCO BBVA", text)
        self.assertIn("1013", text)
        self.assertIn("Código de Compensación CENIT", header)
        self.assertIn("Inicio de Operación", header)
        self.assertIn("Aplica Transacciones Débito", header)
        self.assertNotIn("Footnotes", text)

    def test_spanish_rendering(self) -> None:
        """Render Spanish labels and localized values by default."""
        text = render_text(cenit.get_by_code("1013"), width=400)
        header = header_block(text)
        self.assertIn("Participante", header)
        self.assertIn("Código de Compensación CENIT", header)
        self.assertIn("Inicio de Operación", header)
        self.assertIn("Aplica Transacciones Débito", header)
        self.assertNotIn("Footnotes", text)
        self.assertNotIn("Notas", text)
        row = next(line for line in text.splitlines() if "BANCO BBVA" in line)
        self.assertIn("Banco, Operador de Información", row)

    def test_boolean_values_are_not_inverted(self) -> None:
        """Preserve boolean semantics in rendered output."""
        records = cenit.all_records()
        true_record = next(record for record in records if record.supports_debit_transactions)
        false_record = next(record for record in records if not record.supports_debit_transactions)
        text = render_text(
            [true_record, false_record],
            columns=("name", "supports_debit_transactions"),
            width=200,
        )
        self.assertIn("SI", text)
        self.assertIn("NO", text)
        self.assertNotIn("yes", text)
        self.assertNotIn("sí", text)

    def test_row_stripes_use_backgrounds_only(self) -> None:
        """Use background-only row stripe styles."""
        view = _Config(width=200)
        table = view._rich_table(view._sections(cenit.get_by_code("1013"))[0])
        styles = [Style.parse(item) for item in table.row_styles]
        self.assertTrue(styles)
        self.assertTrue(all(style.color is None for style in styles))
        self.assertTrue(all(style.bgcolor is not None for style in styles))

    def test_operation_start_uses_note_when_no_date(self) -> None:
        """Render operation start footnote markers when no date exists."""
        text = render_text(
            cenit.get_by_code("1013"), width=200
        )
        row = next(line for line in text.splitlines() if "BANCO BBVA" in line)
        self.assertIn("(*)", row)
        self.assertNotIn("Operation Start Note", text)

    def test_language_aliases(self) -> None:
        """Normalize supported language aliases."""
        self.assertEqual(_Config(language="spa").language, "es")
        self.assertEqual(_Config(language="ENG").language, "en")
        text = render_text(cenit.get_by_code("1013"), language="spa")
        self.assertNotIn("Notas", text)
        with self.assertRaises(ValueError):
            _Config(language="fr")

    def test_columns_select_data_and_headers(self) -> None:
        """Select rendered data and headers by column."""
        record = cenit.get_by_code("1013")
        selected = render_text(
            record,
            language="en",
            columns=("name", "code"),
            width=200,
        )
        header = header_block(selected)
        self.assertIn("BANCO BBVA", selected)
        self.assertIn("1013", selected)
        self.assertIn("CENIT Compensation Code", header)
        self.assertNotIn("Operation Start", selected)

        without_headers = render_text(
            record,
            language="en",
            columns=("name", "code"),
            headers=False,
            width=200,
        )
        self.assertNotIn("CENIT Compensation Code", without_headers)
        self.assertIn("1013", without_headers)

    def test_nested_dataclasses_expand_into_columns(self) -> None:
        """Expand nested dataclass fields into columns."""
        text = render_text(cenit.totals(), language="en", width=200)
        header = header_block(text)
        self.assertNotIn("EntityTypeTotals(", text)
        for label in (
            "Banks",
            "Financial Cooperative",
            "Financial Corporation",
            "Financing Company",
            "Government Entity",
            "Information Operator",
            "SEDPE",
        ):
            self.assertIn(label, header)

    def test_account_subcolumns(self) -> None:
        """Render account subcolumns with localized labels."""
        text = render_text(cenit.get_by_code("1013"), language="es", width=400)
        header = header_block(text)
        for label in (
            "Cuenta de Ahorros",
            "Cuenta Corriente",
            "Depósito Electrónico o de Bajo Monto",
            "Nombre del Depósito Electrónico o de Bajo Monto",
        ):
            self.assertIn(label, header)
        row = next(line for line in text.splitlines() if "BANCO BBVA" in line)
        self.assertIn("(5, 7, 13)**, 9, 10, 12, 14, 16", row)
        self.assertIn("(5, 7)**", row)
        self.assertIn("DINERO MOVIL", row)

    def test_account_lengths_have_no_inline_footnote_explanations(self) -> None:
        """Avoid inline account footnote explanations."""
        for language in ("en", "es"):
            text = render_text(
                [
                    cenit.get_by_code("1013"),
                    cenit.get_by_code("1070"),
                    cenit.get_by_code("1059"),
                ],
                language=language,
                width=400,
            )
            for explanation in (
                "convenio especial de recaudo",
                "special collection agreement",
                "incluye ceros iniciales",
                "includes leading zeros",
                "no habilitado en CENIT",
                "not enabled in CENIT",
            ):
                self.assertNotIn(explanation, text)
            self.assertIn("12***", text)
            self.assertIn("(****)", text)

    def test_empty_account_lengths_can_render_as_na(self) -> None:
        """Render empty account lengths as N/A when requested."""
        record = cenit.get_by_code("1084")
        columns = (
            "name",
            "savings",
            "checking",
            "electronic_or_low_value_deposit",
            "electronic_or_low_value_deposit_name",
        )
        plain = render_text(
            record, columns=columns, width=300
        )
        self.assertNotIn("N/A", plain)
        marked = render_text(
            record,
            columns=columns,
            na=True,
            width=300,
        )
        row = next(line for line in marked.splitlines() if "APORTES EN LÍNEA" in line)
        self.assertEqual(row.count("N/A"), 3)

    def test_groups_require_headers(self) -> None:
        """Show grouped headers only when headers are enabled."""
        record = cenit.get_by_code("1013")
        hidden = render_text(
            record, headers=False, language="es", width=400
        )
        shown = render_text(
            record, language="es", width=400
        )
        self.assertNotIn("Tipo de Cuenta y Longitud", hidden)
        self.assertIn("Tipo de Cuenta y Longitud", header_block(shown))

    def test_grouped_entity_types_stay_in_one_column(self) -> None:
        """Keep grouped entity types in a single column."""
        text = render_text(
            cenit.get_by_code("1013"),
            language="es",
            width=400,
        )
        row = next(line for line in text.splitlines() if "BANCO BBVA" in line)
        self.assertIn("Banco, Operador de Información", row)
        self.assertNotIn("Cooperativa Financiera", text)

    def test_rule_option_is_removed(self) -> None:
        """Reject removed rule rendering option."""
        record = cenit.get_by_code("1013")
        with self.assertRaises(TypeError):
            render_text(record, rules=False)
        self.assertIn("headers", inspect.signature(cenit.to_text).parameters)

    def test_grouped_totals_are_flat(self) -> None:
        """Render grouped totals as flat columns."""
        plain = render_text(cenit.totals(), language="en", width=400)
        self.assertIn("Banks", header_block(plain))
        self.assertIn(str(cenit.totals().participants), plain)

    def test_cells_fill_row_background(self) -> None:
        """Fill padded table cells with row backgrounds."""
        config = _Config(width=200)
        segments = list(Console(width=200).render(config.render(cenit.get_by_code("1013"))))
        padded = [
            segment
            for segment in segments
            if segment.text and not segment.text.strip() and segment.style and segment.style.bgcolor
        ]
        self.assertTrue(padded)

    def test_notes_disabled_by_default(self) -> None:
        """Keep footnote rendering disabled by default."""
        text = render_text(cenit.all_records(), width=400)
        self.assertNotIn("Footnotes", text)
        self.assertNotIn("Linked before May 2025", text)

    def test_textual_explorer_builds_tables(self) -> None:
        """Build Textual data tables for explorer sections."""
        async def check() -> None:
            app = CenitExplorer(
                _Config(width=160), [cenit.get_by_code("1013"), cenit.totals()]
            )
            async with app.run_test():
                self.assertEqual(len(list(app.query("DataTable"))), 2)

        asyncio.run(check())

    def test_mixed_collections_have_no_rule_separators(self) -> None:
        """Render mixed collections without rule separators."""
        text = render_text(
            [cenit.get_by_code("1013"), cenit.totals()],
            width=200,
        )
        self.assertIn("Participant", text)
        self.assertIn("Totals", text)
        self.assertFalse(
            any(set(line.strip()) == {"─"} for line in text.splitlines())
        )

    def test_nested_collections(self) -> None:
        """Render nested collections."""
        record = cenit.get_by_code("1013")
        text = render_text([record, [record, cenit.totals()]], width=200)
        self.assertEqual(text.count("BANCO BBVA"), 2)
        self.assertIn("Totals", text)

    def test_cells_and_matrices(self) -> None:
        """Render scalar cells and matrix values."""
        self.assertIn("7", render_text([7, 8], width=80))
        matrix = render_text([[1, 2], [3, 4]], width=80)
        self.assertIn("1", matrix)
        self.assertIn("4", matrix)

    def test_export_functions(self) -> None:
        """Export rendered views to HTML and SVG."""
        record = cenit.get_by_code("1013")
        html = cenit.to_html(record, width=200)
        self.assertIn("<html", html)
        self.assertIn("BANCO BBVA", html)
        svg = cenit.to_svg(record)
        self.assertIn("<svg", svg)


if __name__ == "__main__":
    unittest.main()
