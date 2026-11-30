"""Tests for the public cenit API."""

import doctest
import sys
import unittest
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path

import cenit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import generate_data


class ApiTest(unittest.TestCase):
    """Verify the top-level cenit package API."""

    def test_public_api_is_available_from_top_level_package(self) -> None:
        """Expose the expected public names from the package root."""
        for name in (
            "show", "to_text", "to_html", "to_svg", "explore",
            "Column", "Participant", "AccountNumberLengthScope", "EntityType",
            "AccountNumberLengthVariant", "AccountTypeAndLength",
            "EntityTypeTotals", "Source", "Totals",
        ):
            self.assertIn(name, cenit.__all__)
            self.assertTrue(hasattr(cenit, name))

    def test_column_enum_is_minimal(self) -> None:
        """Keep the public Column enum stable and minimal."""
        self.assertEqual(
            tuple(cenit.Column),
            (
                cenit.Column.ROW_NUMBER,
                cenit.Column.NAME,
                cenit.Column.CODE,
                cenit.Column.OPERATION_START_DATE,
                cenit.Column.ENTITY_TYPE,
                cenit.Column.SUPPORTS_DEBIT_TRANSACTIONS,
                cenit.Column.ACCOUNT_TYPE_AND_LENGTH,
            ),
        )
        self.assertEqual(
            tuple(cenit.Column.AccountTypeAndLength),
            (
                cenit.Column.AccountTypeAndLength.SAVINGS,
                cenit.Column.AccountTypeAndLength.CHECKING,
                cenit.Column.AccountTypeAndLength.ELECTRONIC_OR_LOW_VALUE_DEPOSIT,
                cenit.Column.AccountTypeAndLength.ELECTRONIC_OR_LOW_VALUE_DEPOSIT_NAME,
            ),
        )
        for name in (
            "ENTITY_TYPES", "SAVINGS", "CHECKING", "BANK", "FINANCIAL_COOPERATIVE",
            "FINANCIAL_CORPORATION", "FINANCING_COMPANY", "GOVERNMENT_ENTITY",
            "INFORMATION_OPERATOR", "SEDPE", "PARTICIPANTS", "FOOTNOTES",
            "AccountTypesAndLengths",
        ):
            self.assertFalse(hasattr(cenit.Column, name))

    def test_account_length_data_is_singular(self) -> None:
        """Expose singular account length data on participants."""
        participant = cenit.get_by_code("1013")
        self.assertIsInstance(
            participant.account_type_and_length, cenit.AccountTypeAndLength
        )
        self.assertFalse(hasattr(participant, "account_types_and_lengths"))
        self.assertFalse(hasattr(cenit, "AccountTypesAndLengths"))

    def test_docstring_examples(self) -> None:
        """Run doctest examples in public modules."""
        import cenit._types
        import cenit.view

        failed = attempted = 0
        for module in (cenit, cenit._types, cenit.view):
            module_failed, module_attempted = doctest.testmod(
                module, optionflags=doctest.ELLIPSIS
            )
            failed += module_failed
            attempted += module_attempted
        self.assertGreater(attempted, 0)
        self.assertEqual(failed, 0)

    def test_get_accepts_strings_and_integers(self) -> None:
        """Accept string and integer CENIT codes."""
        self.assertEqual(cenit.get_by_code("1059").name, "BANCAMÍA")
        self.assertEqual(cenit.get_by_code(1059).code, "1059")

    def test_get_by_code_rejects_unknown_codes(self) -> None:
        """Raise or return default for unknown CENIT codes."""
        with self.assertRaises(cenit.ParticipantNotFound):
            cenit.get_by_code("9999")
        self.assertIsNone(cenit.get_by_code("9999", default=None))
        self.assertTrue(issubclass(cenit.ParticipantNotFound, KeyError))

    def test_get_by_name_is_accent_insensitive(self) -> None:
        """Match participant names without accent sensitivity."""
        self.assertEqual(cenit.get_by_name("bancamia").code, "1059")
        self.assertEqual(cenit.get_by_name("BANCAMÍA").code, "1059")
        self.assertIsNone(cenit.get_by_name("not a participant", default=None))
        with self.assertRaises(cenit.ParticipantNotFound):
            cenit.get_by_name("not a participant")

    def test_get_by_name_uses_fuzzy_match(self) -> None:
        """Resolve close participant name matches fuzzily."""
        self.assertEqual(cenit.get_by_name("BANCOLOMBI").code, "1007")
        self.assertEqual(cenit.get_by_name("bamlom").code, "1007")
        self.assertEqual(cenit.get_by_name("bbva").code, "1013")
        self.assertEqual(cenit.get_by_name("bancol").code, "1007")
        self.assertIsNone(cenit.get_by_name("foo", default=None))
        self.assertIsNone(cenit.get_by_name("not found", default=None))

    def test_get_by_name_breaks_ties_by_row_number(self) -> None:
        """Break fuzzy name ties by row number."""
        self.assertEqual(cenit.get_by_name("banco").code, "1040")

    def test_all_returns_immutable_tuple(self) -> None:
        """Return all participants as an immutable tuple."""
        records = cenit.all_records()
        self.assertIsInstance(records, tuple)
        self.assertEqual(len(records), cenit.totals().participants)
        self.assertIs(records, cenit.all_records())

    def test_operation_start_is_date_or_note(self) -> None:
        """Expose operation start as a date or footnote marker."""
        dated = cenit.get_by_name("aval")
        self.assertEqual(dated.operation_start_date, date(2025, 7, 3))
        self.assertEqual(dated.footnotes, ())

        noted = cenit.get_by_name("bancolombia")
        self.assertEqual(noted.operation_start_date, "(*)")
        self.assertIn("(*)", noted.footnotes)
        self.assertFalse(hasattr(noted, "operation_start_note"))

    def test_special_collection_agreement_variants(self) -> None:
        """Preserve special collection agreement account variants."""
        bbva = cenit.get_by_code("1013")
        savings = bbva.account_type_and_length.savings
        self.assertEqual(len(savings), 2)
        self.assertEqual(savings[0].lengths, (5, 7, 13))
        self.assertEqual(savings[0].footnote_markers, ("**",))
        self.assertEqual(
            savings[0].scope,
            cenit.AccountNumberLengthScope.SPECIAL_COLLECTION_AGREEMENT,
        )
        self.assertEqual(savings[1].lengths, (9, 10, 12, 14, 16))
        self.assertEqual(savings[1].scope, cenit.AccountNumberLengthScope.STANDARD)
        self.assertEqual(str(savings[0]), "(5, 7, 13)**")
        self.assertEqual(str(savings[1]), "9, 10, 12, 14, 16")

        checking = bbva.account_type_and_length.checking
        self.assertEqual(checking[0].lengths, (5, 7))
        self.assertEqual(checking[0].footnote_markers, ("**",))
        self.assertIn("(**)", bbva.footnotes)

    def test_includes_leading_zeros_variant(self) -> None:
        """Preserve leading-zero account length variants."""
        lulo = cenit.get_by_code("1070")
        variants = lulo.account_type_and_length.savings
        self.assertEqual(len(variants), 1)
        self.assertEqual(variants[0].lengths, (12,))
        self.assertEqual(variants[0].footnote_markers, ("***",))
        self.assertEqual(str(variants[0]), "12***")
        self.assertEqual(
            variants[0].scope, cenit.AccountNumberLengthScope.INCLUDES_LEADING_ZEROS
        )
        self.assertIn("(***)", lulo.footnotes)

    def test_electronic_deposit_not_enabled_variant(self) -> None:
        """Preserve electronic deposit not-enabled variants."""
        bancamia = cenit.get_by_code("1059")
        variants = bancamia.account_type_and_length.electronic_or_low_value_deposit
        self.assertEqual(len(variants), 1)
        self.assertEqual(variants[0].lengths, ())
        self.assertEqual(variants[0].footnote_markers, ("****",))
        self.assertEqual(
            variants[0].scope,
            cenit.AccountNumberLengthScope.ELECTRONIC_DEPOSIT_NOT_ENABLED_IN_CENIT,
        )
        self.assertEqual(str(variants[0]), "(****)")
        self.assertIn("(****)", bancamia.footnotes)

    def test_electronic_deposit_name_is_nested(self) -> None:
        """Expose electronic deposit names under account data."""
        aval = cenit.get_by_name("aval")
        self.assertEqual(
            aval.account_type_and_length.electronic_or_low_value_deposit_name,
            "DALE",
        )
        self.assertFalse(hasattr(aval, "electronic_or_low_value_deposit_name"))

    def test_account_length_queries(self) -> None:
        """Query supported account number lengths by type and scope."""
        bbva = cenit.get_by_code("1013")
        self.assertTrue(bbva.supports_account_number_length("savings", 10))
        self.assertTrue(
            bbva.supports_account_number_length(cenit.AccountType.SAVINGS, 10)
        )
        self.assertTrue(bbva.supports_account_number_length("savings", 5))
        self.assertTrue(
            bbva.supports_account_number_length(
                "savings", 5, scope="special_collection_agreement"
            )
        )
        self.assertFalse(
            bbva.supports_account_number_length("savings", 5, scope="standard")
        )
        self.assertFalse(bbva.supports_account_number_length("savings", 999))
        antioquia = cenit.get_by_name("antioquia")
        self.assertTrue(antioquia.supports_account_number_length("savings", 11))

    def test_participant_entity_types_are_enums(self) -> None:
        """Expose participant entity types as enums."""
        record = cenit.get_by_code("1013")
        self.assertIsInstance(record, cenit.Participant)
        self.assertIn(cenit.EntityType.BANK, record.entity_types)
        self.assertIn(cenit.EntityType.INFORMATION_OPERATOR, record.entity_types)

    def test_filter_with_all_records(self) -> None:
        """Support filtering through all_records results."""
        banks = [
            record
            for record in cenit.all_records()
            if cenit.EntityType.BANK in record.entity_types
        ]
        debit_capable = [
            record for record in cenit.all_records() if record.supports_debit_transactions
        ]
        self.assertEqual(len(banks), 27)
        self.assertEqual(len(debit_capable), 38)
        self.assertFalse(hasattr(cenit, "list_participants_by_entity_type"))
        self.assertFalse(hasattr(cenit, "list_debit_capable_participants"))

    def test_sedpe_spelling_is_canonicalized(self) -> None:
        """Canonicalize SEDPE spelling across data and API."""
        self.assertEqual(cenit.EntityType.SEDPE.value, "sedpe")
        self.assertIs(cenit.EntityType("seped"), cenit.EntityType.SEDPE)
        self.assertIs(cenit.EntityType("SEDPE"), cenit.EntityType.SEDPE)
        self.assertEqual(cenit.totals().entity_types.sedpe, 1)
        self.assertEqual(
            sum(
                cenit.EntityType.SEDPE in record.entity_types
                for record in cenit.all_records()
            ),
            1,
        )
        self.assertEqual(
            generate_data.canonicalize_entity_type_key("seped"),
            "sedpe",
        )

    def test_participant_exposes_code(self) -> None:
        """Expose the CENIT code on participant records."""
        self.assertEqual(cenit.get_by_code("1059").code, "1059")

    def test_participant_csv_returns_exact_source_line(self) -> None:
        """Return the exact source CSV line for a participant."""
        lines = (
            (ROOT / "data" / "current" / "cenit.csv")
            .read_text(encoding="utf-8-sig")
            .splitlines()
        )
        expected = next(line for line in lines[1:] if ",1013," in line)
        self.assertEqual(cenit.get_by_code("1013").csv, expected)

        missing = replace(cenit.get_by_code("1013"), code="9999")
        with self.assertRaises(LookupError):
            _ = missing.csv

    def test_footnotes_totals_and_metadata(self) -> None:
        """Expose footnotes, totals, version, and source metadata."""
        self.assertEqual(
            cenit.footnotes()["(**)"],
            "Utilizadas para convenios especiales de recaudo",
        )
        self.assertEqual(
            cenit.footnotes("en")["(**)"],
            "Used for special collection agreements",
        )
        self.assertEqual(
            cenit.footnotes("es")["(*)"],
            "Vinculación antes de mayo de 2025",
        )
        self.assertEqual(cenit.footnotes("spa"), cenit.footnotes("es"))
        with self.assertRaises(ValueError):
            cenit.footnotes("fr")
        with self.assertRaises(TypeError):
            cenit.footnotes("es")["(*)"] = "changed"
        self.assertEqual(cenit.totals().participants, len(cenit.all_records()))
        self.assertEqual(cenit.totals().entity_types.bank, 27)
        self.assertEqual(cenit.EntityType.BANK.value, "bank")
        self.assertEqual(cenit.version(), "0.1.0")
        source = cenit.source()
        self.assertEqual(source.schema_version, 2)
        recorded = generate_data.read_json(generate_data.SOURCE_PATH)
        self.assertEqual(source.document_date, date.fromisoformat(recorded["document_date"]))
        self.assertIsInstance(source.fetched_at, datetime)
        self.assertEqual(source.sha256, recorded["sha256"])
        self.assertEqual(source.url, "https://www.banrep.gov.co/sites/default/files/codigos-compensacion-cenit.pdf")

    def test_generated_module_matches_versioned_json(self) -> None:
        """Keep the generated data module in sync with JSON sources."""
        dataset = generate_data.read_json(generate_data.DATA_PATH)
        source = generate_data.read_json(generate_data.SOURCE_PATH)
        generated = generate_data.render_module(dataset, source, cenit.version())
        actual = generate_data.MODULE_PATH.read_text(encoding="utf-8")
        self.assertEqual(actual, generated)


if __name__ == "__main__":
    unittest.main()
