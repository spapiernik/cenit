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
    return cenit.to_text(value, **options)


def header_line(text: str) -> str:
    return next(line for line in text.splitlines() if "│" in line)


def header_block(text: str) -> str:
    lines = text.splitlines()
    start = lines.index(header_line(text))
    collected: list[str] = []
    for line in lines[start:]:
        if "│" not in line:
            break
        collected.append(line)
    return "\n".join(collected)


class ViewTest(unittest.TestCase):
    def test_view_public_api(self) -> None:
        self.assertEqual(
            cenit.view.__all__,
            ["show", "to_text", "to_html", "to_svg", "explore"],
        )
        for name in cenit.view.__all__:
            self.assertIs(getattr(cenit, name), getattr(cenit.view, name))

    def test_export_accepts_column_enum(self) -> None:
        text = cenit.to_text(
            cenit.get_by_code("1013"),
            columns=(cenit.Column.NAME, cenit.Column.CODE),
            notes=False,
        )
        self.assertIn("BANCO BBVA", text)
        self.assertIn("1013", text)
        self.assertNotIn("Operation Start", text)

    def test_account_type_and_length_expands_to_nested_columns(self) -> None:
        record = cenit.get_by_code("1013")
        grouped = cenit.to_text(
            record,
            columns=(
                cenit.Column.NAME,
                cenit.Column.ACCOUNT_TYPE_AND_LENGTH,
            ),
            notes=False,
            width=400,
        )
        explicit = cenit.to_text(
            record,
            columns=(
                cenit.Column.NAME,
                cenit.Column.AccountTypeAndLength.SAVINGS,
                cenit.Column.AccountTypeAndLength.CHECKING,
                cenit.Column.AccountTypeAndLength.ELECTRONIC_OR_LOW_VALUE_DEPOSIT,
                cenit.Column.AccountTypeAndLength.ELECTRONIC_OR_LOW_VALUE_DEPOSIT_NAME,
            ),
            notes=False,
            width=400,
        )
        self.assertEqual(grouped, explicit)
        self.assertIn("DINERO MOVIL", grouped)
        header = header_block(grouped)
        self.assertIn("Savings Account", header)
        self.assertIn("Checking Account", header)

    def test_nested_account_column_is_accepted(self) -> None:
        record = cenit.get_by_code("1013")
        nested = cenit.to_text(
            record,
            columns=(
                cenit.Column.NAME,
                cenit.Column.AccountTypeAndLength.SAVINGS,
            ),
            notes=False,
        )
        raw = cenit.to_text(record, columns=("name", "savings"), notes=False)
        self.assertEqual(nested, raw)
        self.assertNotIn("Checking Account", nested)

    def test_grouped_header_appears_with_one_account_column(self) -> None:
        text = cenit.to_text(
            cenit.get_by_code("1013"),
            columns=(
                cenit.Column.NAME,
                cenit.Column.AccountTypeAndLength.SAVINGS,
            ),
            groups=True,
            notes=False,
            width=400,
        )
        header = header_block(text)
        self.assertIn("Account Type and Length", header)
        self.assertNotIn("Savings Account", header)

    def test_single_participant_uses_rich_repr_when_printed(self) -> None:
        output = StringIO()
        Console(file=output, width=120).print(cenit.get_by_code("1013"))
        text = output.getvalue()
        self.assertIn("Participant(", text)
        self.assertNotIn("╭", text)

    def test_public_functions_have_explicit_signatures(self) -> None:
        renderers = (cenit.show, cenit.to_text, cenit.to_html, cenit.to_svg)
        for function in (*renderers, cenit.explore):
            parameters = inspect.signature(function).parameters
            self.assertIn("lang", parameters)
            self.assertIn("columns", parameters)
            self.assertNotIn("mode", parameters)
            self.assertNotIn("drop", parameters)
            self.assertNotIn("keep", parameters)
            self.assertNotIn("rows", parameters)
            self.assertNotIn("rules", parameters)
            self.assertNotIn(
                inspect.Parameter.VAR_KEYWORD,
                {parameter.kind for parameter in parameters.values()},
            )
        for function in renderers:
            self.assertIn("headers", inspect.signature(function).parameters)

    def test_explore_delegates_to_run_explorer(self) -> None:
        with patch("cenit._tui.run_explorer") as run_explorer:
            result = cenit.explore(cenit.get_by_code("1013"), width=160)
        self.assertIsNone(result)
        run_explorer.assert_called_once()

    def test_record_render_includes_default_columns(self) -> None:
        text = render_text(cenit.get_by_code("1013"), width=400)
        header = header_block(text)
        self.assertIn("Participant", text)
        self.assertIn("BANCO BBVA", text)
        self.assertIn("1013", text)
        self.assertIn("CENIT Compensation Code", header)
        self.assertIn("Operation Start", header)
        self.assertIn("Applies Debit Transactions", header)
        self.assertIn("Linked before May 2025", text)

    def test_spanish_rendering(self) -> None:
        text = render_text(cenit.get_by_code("1013"), lang="es", width=400)
        header = header_block(text)
        self.assertIn("Participante", header)
        self.assertIn("Código de Compensación CENIT", header)
        self.assertIn("Inicio de Operación", header)
        self.assertIn("Aplica Transacciones Débito", header)
        self.assertIn("Vinculación antes de mayo de 2025", text)
        row = next(line for line in text.splitlines() if "BANCO BBVA" in line)
        self.assertIn("Banco, Operador de Información", row)

    def test_boolean_values_are_not_inverted(self) -> None:
        records = cenit.all_records()
        true_record = next(record for record in records if record.supports_debit_transactions)
        false_record = next(record for record in records if not record.supports_debit_transactions)
        text = render_text(
            [true_record, false_record],
            columns=("name", "supports_debit_transactions"),
            notes=False,
            width=200,
        )
        self.assertIn("SI", text)
        self.assertIn("NO", text)
        self.assertNotIn("yes", text)
        self.assertNotIn("sí", text)

    def test_row_stripes_use_backgrounds_only(self) -> None:
        view = _Config(width=200)
        table = view._rich_table(view._sections(cenit.get_by_code("1013"))[0])
        styles = [Style.parse(item) for item in table.row_styles]
        self.assertTrue(styles)
        self.assertTrue(all(style.color is None for style in styles))
        self.assertTrue(all(style.bgcolor is not None for style in styles))

    def test_operation_start_uses_note_when_no_date(self) -> None:
        text = render_text(
            cenit.get_by_code("1013"), notes=False, width=200
        )
        row = next(line for line in text.splitlines() if "BANCO BBVA" in line)
        self.assertIn("(*)", row)
        self.assertNotIn("Operation Start Note", text)

    def test_language_aliases(self) -> None:
        self.assertEqual(_Config(lang="spa").lang, "es")
        self.assertEqual(_Config(lang="ENG").lang, "en")
        self.assertIn(
            "Vinculación antes de mayo de 2025",
            render_text(cenit.get_by_code("1013"), lang="spa"),
        )
        with self.assertRaises(ValueError):
            _Config(lang="fr")

    def test_columns_select_data_and_headers(self) -> None:
        record = cenit.get_by_code("1013")
        selected = render_text(
            record,
            columns=("name", "code"),
            notes=False,
            width=200,
        )
        header = header_block(selected)
        self.assertIn("BANCO BBVA", selected)
        self.assertIn("1013", selected)
        self.assertIn("CENIT Compensation Code", header)
        self.assertNotIn("Operation Start", selected)

        without_headers = render_text(
            record,
            columns=("name", "code"),
            headers=False,
            notes=False,
            width=200,
        )
        self.assertNotIn("CENIT Compensation Code", without_headers)
        self.assertIn("1013", without_headers)

    def test_nested_dataclasses_expand_into_columns(self) -> None:
        text = render_text(cenit.totals(), notes=False, width=200)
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
        text = render_text(cenit.get_by_code("1013"), lang="es", width=400)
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
        for language in ("en", "es"):
            text = render_text(
                [
                    cenit.get_by_code("1013"),
                    cenit.get_by_code("1070"),
                    cenit.get_by_code("1059"),
                ],
                lang=language,
                notes=False,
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
        record = cenit.get_by_code("1084")
        columns = (
            "name",
            "savings",
            "checking",
            "electronic_or_low_value_deposit",
            "electronic_or_low_value_deposit_name",
        )
        plain = render_text(
            record, columns=columns, notes=False, width=300
        )
        self.assertNotIn("N/A", plain)
        marked = render_text(
            record,
            columns=columns,
            na=True,
            notes=False,
            width=300,
        )
        row = next(line for line in marked.splitlines() if "APORTES EN LÍNEA" in line)
        self.assertEqual(row.count("N/A"), 3)

    def test_groups_require_headers(self) -> None:
        record = cenit.get_by_code("1013")
        hidden = render_text(
            record, headers=False, lang="es", notes=False, width=400
        )
        hidden_grouped = render_text(
            record,
            headers=False,
            groups=True,
            lang="es",
            notes=False,
            width=400,
        )
        self.assertEqual(hidden, hidden_grouped)

        shown = render_text(
            record, groups=True, lang="es", notes=False, width=400
        )
        self.assertIn("Tipo de Cuenta y Longitud", header_block(shown))

    def test_grouped_entity_types_stay_in_one_column(self) -> None:
        text = render_text(
            cenit.get_by_code("1013"),
            lang="es",
            groups=True,
            notes=False,
            width=400,
        )
        row = next(line for line in text.splitlines() if "BANCO BBVA" in line)
        self.assertIn("Banco, Operador de Información", row)
        self.assertNotIn("Cooperativa Financiera", text)

    def test_rule_option_is_removed(self) -> None:
        record = cenit.get_by_code("1013")
        with self.assertRaises(TypeError):
            render_text(record, rules=False)
        self.assertIn("headers", inspect.signature(cenit.to_text).parameters)

    def test_grouped_totals_are_flat(self) -> None:
        plain = render_text(cenit.totals(), notes=False, width=400)
        grouped = render_text(
            cenit.totals(), groups=True, notes=False, width=400
        )
        self.assertEqual(plain, grouped)
        self.assertIn("Banks", header_block(grouped))
        self.assertIn("50", grouped)

    def test_cells_fill_row_background(self) -> None:
        config = _Config(notes=False, width=200)
        segments = list(Console(width=200).render(config.render(cenit.get_by_code("1013"))))
        padded = [
            segment
            for segment in segments
            if segment.text and not segment.text.strip() and segment.style and segment.style.bgcolor
        ]
        self.assertTrue(padded)

    def test_footnotes_are_ordered(self) -> None:
        text = render_text(cenit.all_records(), width=400)
        block = text.split("Footnotes", 1)[1]
        definitions = FOOTNOTE_DEFINITIONS["en"]
        positions = [block.index(definition) for definition in definitions.values()]
        self.assertEqual(positions, sorted(positions))

    def test_textual_explorer_builds_tables(self) -> None:
        async def check() -> None:
            app = CenitExplorer(
                _Config(width=160), [cenit.get_by_code("1013"), cenit.totals()]
            )
            async with app.run_test():
                self.assertEqual(len(list(app.query("DataTable"))), 2)

        asyncio.run(check())

    def test_mixed_collections_have_no_rule_separators(self) -> None:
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
        record = cenit.get_by_code("1013")
        text = render_text([record, [record, cenit.totals()]], width=200)
        self.assertEqual(text.count("BANCO BBVA"), 2)
        self.assertIn("Totals", text)

    def test_cells_and_matrices(self) -> None:
        self.assertIn("7", render_text([7, 8], width=80))
        matrix = render_text([[1, 2], [3, 4]], width=80)
        self.assertIn("1", matrix)
        self.assertIn("4", matrix)

    def test_export_functions(self) -> None:
        record = cenit.get_by_code("1013")
        html = cenit.to_html(record, width=200)
        self.assertIn("<html", html)
        self.assertIn("BANCO BBVA", html)
        svg = cenit.to_svg(record)
        self.assertIn("<svg", svg)


if __name__ == "__main__":
    unittest.main()
